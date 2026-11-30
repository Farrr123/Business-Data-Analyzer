import math
import re
import xml.etree.ElementTree as ET
import zipfile

import pytest
from openpyxl import load_workbook

from analyzer.exporter import export_to_excel
from analyzer.sales_analysis import analyze_sales

NS = {
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}

GREEN = "70AD47"
BLUE = "4472C4"
PURPLE = "8064A2"

# (title, value-axis title, source sheet, data column letter, color)
EXPECTED_CHARTS = [
    ("Revenue by Product", "Revenue (EGP)", "By Product", "C", GREEN),
    ("Revenue by Region", "Revenue (EGP)", "By Region", "C", BLUE),
    (
        "Orders by Payment Method",
        "Number of Orders",
        "By Payment Method",
        "D",
        PURPLE,
    ),
]

EMU_PER_DEFAULT_ROW = 190500  # 15 pt default row height
EMU_PER_DASHBOARD_COLUMN = 914400  # approx. width of a 13-character column


def test_export_to_excel_creates_report(sample_sales_df, tmp_path):
    results = analyze_sales(sample_sales_df)

    output_file = tmp_path / "sales_report.xlsx"
    export_to_excel(results, output_file)

    assert output_file.exists()

    workbook = load_workbook(output_file)

    expected_sheets = [
        "Summary",
        "By Product",
        "By Region",
        "By Payment Method",
        "Financial KPIs",
    ]

    assert workbook.sheetnames == expected_sheets

    # Check dashboard title.
    summary_sheet = workbook["Summary"]
    assert summary_sheet["A1"].value == "SALES PERFORMANCE DASHBOARD"

    # Check KPI cards.
    assert summary_sheet["A6"].value == results["total_revenue"]
    assert summary_sheet["E6"].value == results["total_quantity_sold"]
    assert summary_sheet["I6"].value == results["total_orders"]

    assert summary_sheet["A6"].number_format == '#,##0.00 "EGP"'
    assert summary_sheet["E6"].number_format == "#,##0"
    assert summary_sheet["I6"].number_format == "#,##0"

    # Check dashboard charts.
    assert len(summary_sheet._charts) == 3

    # Check detailed worksheet headers.
    for sheet_name in expected_sheets[1:]:
        sheet = workbook[sheet_name]

        for cell in sheet[1]:
            assert cell.font.bold is True
            assert cell.fill.fgColor.rgb == "FF1F4E78"

    # Check product revenue.
    by_product_sheet = workbook["By Product"]

    laptop_revenue = None
    product_revenues = []

    for row in by_product_sheet.iter_rows(min_row=2, values_only=True):
        product, _, total_revenue = row

        product_revenues.append(total_revenue)

        if product == "Laptop":
            laptop_revenue = total_revenue

    assert laptop_revenue == 2000
    assert max(product_revenues) == 2000

    # Check total revenue formatting.
    for sheet_name in ("By Product", "By Region", "By Payment Method"):
        sheet = workbook[sheet_name]
        headers = [cell.value for cell in sheet[1]]
        revenue_column = headers.index("Total Revenue (EGP)") + 1

        for row in range(2, sheet.max_row + 1):
            assert sheet.cell(
                row=row,
                column=revenue_column,
            ).number_format == '#,##0.00 "EGP"'

    workbook.close()


@pytest.fixture
def exported_file(sample_sales_df, tmp_path):
    results = analyze_sales(sample_sales_df)
    output_file = tmp_path / "sales_report.xlsx"
    export_to_excel(results, output_file)
    return output_file


def _chart_roots(xlsx_path):
    """Return parsed chart XML roots in the order the charts were added."""

    with zipfile.ZipFile(xlsx_path) as archive:
        names = [
            name
            for name in archive.namelist()
            if re.fullmatch(r"xl/charts/chart\d+\.xml", name)
        ]
        names.sort(key=lambda name: int(re.search(r"(\d+)\.xml$", name).group(1)))
        return [ET.fromstring(archive.read(name)) for name in names]


def _text(element):
    if element is None:
        return ""
    return "".join(node.text or "" for node in element.iter(f"{{{NS['a']}}}t"))


def test_dashboard_chart_titles_and_order(exported_file):
    roots = _chart_roots(exported_file)

    assert len(roots) == 3

    titles = [_text(root.find("c:chart/c:title", NS)) for root in roots]
    assert titles == [expected[0] for expected in EXPECTED_CHARTS]


def test_dashboard_chart_layout(exported_file):
    workbook = load_workbook(exported_file)
    charts = workbook["Summary"]._charts
    workbook.close()

    first, second, third = (chart.anchor for chart in charts)

    # Row 1 holds two charts side by side on the same row.
    assert first._from.row == second._from.row
    assert first._from.col < second._from.col

    # Row 2 holds the third chart, below the first row and centered.
    assert third._from.row > first._from.row
    assert first._from.col < third._from.col < second._from.col

    # All charts share the same size.
    sizes = {(a.ext.width, a.ext.height) for a in (first, second, third)}
    assert len(sizes) == 1

    # No vertical overlap between the two chart rows.
    rows_used = math.ceil(first.ext.height / EMU_PER_DEFAULT_ROW)
    assert third._from.row >= first._from.row + rows_used

    # No horizontal overlap between the two top charts (6 columns each).
    columns_between = second._from.col - first._from.col
    assert first.ext.width <= columns_between * EMU_PER_DASHBOARD_COLUMN


def test_dashboard_charts_use_expected_data_columns(exported_file):
    roots = _chart_roots(exported_file)

    for root, (_, _, sheet_name, column, _) in zip(
        roots, EXPECTED_CHARTS, strict=True
    ):
        values_ref = root.find(".//c:ser/c:val/c:numRef/c:f", NS).text

        assert sheet_name in values_ref
        assert f"${column}$2:${column}$" in values_ref


def test_dashboard_value_axes_format_and_titles(exported_file):
    roots = _chart_roots(exported_file)

    for root, (_, y_title, _, _, _) in zip(
        roots, EXPECTED_CHARTS, strict=True
    ):
        value_axis = root.find(".//c:valAx", NS)

        number_format = value_axis.find("c:numFmt", NS).get("formatCode")
        assert number_format == "#,##0"
        assert "EGP" not in number_format

        assert _text(value_axis.find("c:title", NS)) == y_title


def test_dashboard_charts_show_data_labels_above_bars(exported_file):
    for root in _chart_roots(exported_file):
        labels = root.find(".//c:ser/c:dLbls", NS)

        assert labels is not None
        assert labels.find("c:showVal", NS).get("val") == "1"
        assert labels.find("c:dLblPos", NS).get("val") == "outEnd"
        assert labels.find("c:numFmt", NS).get("formatCode") == "#,##0"


def test_dashboard_chart_colors(exported_file):
    roots = _chart_roots(exported_file)

    for root, (_, _, _, _, color) in zip(
        roots, EXPECTED_CHARTS, strict=True
    ):
        fill = root.find(".//c:ser/c:spPr/a:solidFill/a:srgbClr", NS)
        assert fill.get("val") == color


def test_dashboard_preserves_kpi_layout(exported_file):
    workbook = load_workbook(exported_file)
    summary_sheet = workbook["Summary"]

    merged = {str(cell_range) for cell_range in summary_sheet.merged_cells.ranges}
    assert merged == {
        "A1:L2",
        "A3:L3",
        "A5:D5",
        "A6:D8",
        "E5:H5",
        "E6:H8",
        "I5:L5",
        "I6:L8",
    }

    assert summary_sheet["A5"].value == "TOTAL REVENUE"
    assert summary_sheet["E5"].value == "QUANTITY SOLD"
    assert summary_sheet["I5"].value == "TOTAL ORDERS"
    assert summary_sheet.freeze_panes == "A4"

    workbook.close()


def test_detail_sheets_keep_tables_and_freeze_panes(exported_file):
    workbook = load_workbook(exported_file)

    expected_tables = {
        "By Product": "ProductTable",
        "By Region": "RegionTable",
        "By Payment Method": "PaymentMethodTable",
    }

    for sheet_name, table_name in expected_tables.items():
        sheet = workbook[sheet_name]

        assert sheet.freeze_panes == "A2"
        assert set(sheet.tables.keys()) == {table_name}
        assert sheet.tables[table_name].tableStyleInfo.showRowStripes is True

    workbook.close()


def test_financial_kpis_sheet_with_cost_and_growth(
    sample_financial_sales_df,
    tmp_path,
):
    results = analyze_sales(sample_financial_sales_df, growth_freq="ME")
    output_file = tmp_path / "financial_report.xlsx"
    export_to_excel(results, output_file)

    workbook = load_workbook(output_file)
    assert "Financial KPIs" in workbook.sheetnames

    # Summary sheet structure remains intact even when unit_cost is present.
    summary = workbook["Summary"]
    assert summary["A1"].value == "SALES PERFORMANCE DASHBOARD"
    assert len(summary._charts) == 3

    # Detail sheet By Product keeps exact 3 columns for Summary charts.
    by_product = workbook["By Product"]
    assert [cell.value for cell in by_product[1]] == [
        "Product",
        "Quantity Sold",
        "Total Revenue (EGP)",
    ]

    fin_sheet = workbook["Financial KPIs"]
    metrics = {
        fin_sheet.cell(row=r, column=1).value: fin_sheet.cell(row=r, column=2).value
        for r in range(2, 11)
    }

    assert metrics["Total Revenue (EGP)"] == pytest.approx(7500.0)
    assert metrics["Total Cost (EGP)"] == pytest.approx(5400.0)
    assert metrics["Net Profit (EGP)"] == pytest.approx(2100.0)
    assert metrics["Profit Margin (%)"] == pytest.approx(2100.0 / 7500.0)
    assert metrics["Overall Revenue Growth (%)"] == pytest.approx(1.0)
    assert metrics["Overall Profit Growth (%)"] == pytest.approx(1.0)

    # Verify Period-over-Period Growth and Product Profitability sections exist.
    all_first_col = [
        fin_sheet.cell(row=r, column=1).value
        for r in range(1, fin_sheet.max_row + 1)
    ]
    assert "Period" in all_first_col
    assert "2026-01" in all_first_col
    assert "2026-02" in all_first_col
    assert "Product" in all_first_col
    assert "Laptop" in all_first_col

    workbook.close()


def test_financial_kpis_sheet_without_cost_shows_na(exported_file):
    workbook = load_workbook(exported_file)
    fin_sheet = workbook["Financial KPIs"]

    metrics = {
        fin_sheet.cell(row=r, column=1).value: fin_sheet.cell(row=r, column=2).value
        for r in range(2, 11)
    }

    assert metrics["Total Revenue (EGP)"] == pytest.approx(3100.0)
    assert metrics["Total Cost (EGP)"] == "N/A"
    assert metrics["Net Profit (EGP)"] == "N/A"
    assert metrics["Profit Margin (%)"] == "N/A"
    assert metrics["Overall Revenue Growth (%)"] == "N/A"

    workbook.close()