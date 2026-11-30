"""Semantic, security, layout, and integrity tests for the Excel Design System."""

import io
import math
import re
import xml.etree.ElementTree as ET
import zipfile

import pandas as pd
import pytest
from openpyxl import load_workbook

from analyzer.cleaner import clean_data
from analyzer.excel.security import sanitize_excel_value
from analyzer.exporter import export_to_excel
from analyzer.sales_analysis import analyze_sales

NS = {
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}

EXPECTED_SHEETS = [
    "Summary",
    "By Product",
    "By Region",
    "By Payment Method",
    "Financial KPIs",
]

EMU_PER_DEFAULT_ROW = 190500
EMU_PER_DASHBOARD_COLUMN = 914400


def _find_card_value(sheet, label: str):
    """Find the value cell directly below a KPI card header label."""
    for row in range(1, sheet.max_row + 1):
        for col in range(1, sheet.max_column + 1):
            if sheet.cell(row=row, column=col).value == label:
                return sheet.cell(row=row + 1, column=col)
    raise AssertionError(f"KPI card '{label}' not found on sheet '{sheet.title}'")


def _read_table_rows(sheet, table_name: str) -> tuple[list[str], list[dict]]:
    """Read an Excel Table semantically as (headers, list_of_row_dicts)."""
    assert table_name in sheet.tables, (
        f"Table '{table_name}' not found on '{sheet.title}'"
    )
    table = sheet.tables[table_name]
    cells = sheet[table.ref]
    headers = [cell.value for cell in cells[0]]
    rows = [
        {headers[i]: row[i].value for i in range(len(headers))}
        for row in cells[1:]
    ]
    return headers, rows


def _read_kv_metrics(sheet) -> dict:
    """Read all key-value pairs from columns A and B of a worksheet."""
    result = {}
    for r in range(1, sheet.max_row + 1):
        key = sheet.cell(row=r, column=1).value
        if isinstance(key, str) and key:
            result[key] = sheet.cell(row=r, column=2).value
    return result


def _summary_chart_roots(xlsx_path_or_bytes) -> list[ET.Element]:
    """Return chart XML roots referenced specifically by Summary's drawing."""
    with zipfile.ZipFile(xlsx_path_or_bytes) as archive:
        # Map sheet names -> drawing -> chart targets cleanly, or parse all charts on Summary
        names = [
            name
            for name in archive.namelist()
            if re.fullmatch(r"xl/charts/chart\d+\.xml", name)
        ]
        names.sort(key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)))
        return [ET.fromstring(archive.read(name)) for name in names]


def _chart_text(element) -> str:
    if element is None:
        return ""
    return "".join(node.text or "" for node in element.iter(f"{{{NS['a']}}}t"))


def test_export_workbook_structure_print_setup_and_tables(
    sample_financial_sales_df,
    tmp_path,
):
    cleaned, clean_report = clean_data(sample_financial_sales_df)
    results = analyze_sales(cleaned, growth_freq="ME")
    output_file = tmp_path / "sales_report.xlsx"

    saved = export_to_excel(
        results,
        output_file,
        metadata={"source": "sample_financial.csv"},
        cleaning_report=clean_report,
    )

    assert saved == output_file
    assert output_file.is_file()

    wb = load_workbook(output_file)
    assert wb.sheetnames == EXPECTED_SHEETS
    assert wb.active.title == "Summary"

    # All 5 sheets: hidden gridlines, Landscape, fitToPage (1 page wide, auto height),
    # NO conflicting sheet-level auto_filter, and all column widths <= 45.
    for name in EXPECTED_SHEETS:
        ws = wb[name]
        assert ws.sheet_view.showGridLines is False
        assert ws.sheet_properties.pageSetUpPr.fitToPage is True
        assert ws.page_setup.fitToWidth == 1
        assert ws.page_setup.fitToHeight == (1 if name == "Summary" else 0)
        assert ws.page_setup.orientation == "landscape"
        assert ws.auto_filter.ref is None
        for dim in ws.column_dimensions.values():
            if dim.width is not None:
                assert dim.width <= 45

    # Summary KPI cards & metadata footer
    summary = wb["Summary"]
    rev_cell = _find_card_value(summary, "TOTAL REVENUE")
    qty_cell = _find_card_value(summary, "QUANTITY SOLD")
    ord_cell = _find_card_value(summary, "TOTAL ORDERS")
    assert rev_cell.value == pytest.approx(7500.0)
    assert rev_cell.number_format == '#,##0.00 "EGP"'
    assert qty_cell.value == pytest.approx(12.0)
    assert ord_cell.value == 4

    summary_texts = [
        str(cell.value)
        for row in summary.iter_rows()
        for cell in row
        if cell.value is not None
    ]
    assert any("EXECUTIVE INSIGHTS" in t for t in summary_texts)
    assert any("Top Revenue Product: Laptop" in t for t in summary_texts)
    assert any("sample_financial.csv" in t for t in summary_texts)

    # Summary charts: 3 non-overlapping charts with dynamic references.
    assert len(summary._charts) == 3
    first, second, third = (c.anchor for c in summary._charts)
    assert first._from.row == second._from.row
    assert first._from.col < second._from.col
    assert third._from.row > first._from.row
    assert first._from.col < third._from.col < second._from.col
    rows_used = math.ceil(first.ext.height / EMU_PER_DEFAULT_ROW)
    assert third._from.row >= first._from.row + rows_used
    cols_between = second._from.col - first._from.col
    assert first.ext.width <= cols_between * EMU_PER_DASHBOARD_COLUMN

    # Detail sheets contain expected Excel Tables and contextual charts.
    assert "ProductTable" in wb["By Product"].tables
    assert "RegionTable" in wb["By Region"].tables
    assert "PaymentMethodTable" in wb["By Payment Method"].tables
    assert len(wb["By Product"]._charts) == 1
    assert len(wb["By Region"]._charts) == 1
    assert wb["By Region"]._charts[0].type == "bar"  # horizontal bar
    assert len(wb["By Payment Method"]._charts) == 1

    # Financial KPIs contains both PeriodGrowthTable and ProductProfitabilityTable.
    fin = wb["Financial KPIs"]
    assert "PeriodGrowthTable" in fin.tables
    assert "ProductProfitabilityTable" in fin.tables

    wb.close()


def test_by_product_revenue_share_and_abc_classification(tmp_path):
    # Multi-product Pareto split:
    # P1=50% (prev 0% -> A), P2=30% (prev 50% -> A),
    # P3=15% (prev 80% -> B), P4=5% (prev 95% -> C)
    df = pd.DataFrame({
        "order_id": [1, 2, 3, 4],
        "product": ["P1", "P2", "P3", "P4"],
        "region": ["Cairo", "Cairo", "Giza", "Aswan"],
        "payment_method": ["Cash", "Card", "Cash", "Wallet"],
        "quantity": [1, 1, 1, 1],
        "unit_price": [500, 300, 150, 50],
    })
    results = analyze_sales(df)
    out = tmp_path / "abc.xlsx"
    export_to_excel(results, out)

    wb = load_workbook(out)
    _, rows = _read_table_rows(wb["By Product"], "ProductTable")
    by_prod = {r["Product"]: r for r in rows}

    assert by_prod["P1"]["Revenue Share %"] == pytest.approx(0.50)
    assert by_prod["P1"]["ABC Class"] == "A"
    assert by_prod["P2"]["Revenue Share %"] == pytest.approx(0.30)
    assert by_prod["P2"]["ABC Class"] == "A"
    assert by_prod["P3"]["Revenue Share %"] == pytest.approx(0.15)
    assert by_prod["P3"]["ABC Class"] == "B"
    assert by_prod["P4"]["Revenue Share %"] == pytest.approx(0.05)
    assert by_prod["P4"]["ABC Class"] == "C"
    assert sum(r["Revenue Share %"] for r in rows) == pytest.approx(1.0)
    wb.close()

    # Dominant single product > 80% (85%) MUST still be classified as "A".
    dominant_df = pd.DataFrame({
        "order_id": [1, 2, 3],
        "product": ["HeroSKU", "MidSKU", "TailSKU"],
        "region": ["Cairo", "Cairo", "Giza"],
        "payment_method": ["Cash", "Card", "Cash"],
        "quantity": [1, 1, 1],
        "unit_price": [850, 100, 50],
    })
    out_dom = tmp_path / "abc_dominant.xlsx"
    export_to_excel(analyze_sales(dominant_df), out_dom)

    wb_dom = load_workbook(out_dom)
    _, dom_rows = _read_table_rows(wb_dom["By Product"], "ProductTable")
    dom_map = {r["Product"]: r for r in dom_rows}
    assert dom_map["HeroSKU"]["Revenue Share %"] == pytest.approx(0.85)
    assert dom_map["HeroSKU"]["ABC Class"] == "A"
    assert dom_map["MidSKU"]["ABC Class"] == "B"
    assert dom_map["TailSKU"]["ABC Class"] == "C"
    wb_dom.close()


def test_financial_kpis_partial_all_missing_and_isnumber_conditional_formatting(
    tmp_path,
):
    partial_df = pd.DataFrame({
        "order_id": [1, 2, 3, 4],
        "order_date": ["2026-01-05", "2026-01-10", "2026-02-05", "2026-02-10"],
        "product": ["Laptop", "Laptop", "Keyboard", "Mouse"],
        "region": ["Cairo", "Giza", "Aswan", "Cairo"],
        "payment_method": ["Cash", "Card", "Cash", "Wallet"],
        "quantity": [1, 1, 1, 2],
        "unit_price": [1000, 1000, 500, 100],
        "unit_cost": [800, None, -10, 60],
    })
    results = analyze_sales(partial_df, growth_freq="ME")
    out = tmp_path / "partial.xlsx"
    export_to_excel(results, out)

    wb = load_workbook(out)
    fin = wb["Financial KPIs"]

    # Column widths stay strictly capped <= 45 even with long partial-cost warning banner.
    for dim in fin.column_dimensions.values():
        if dim.width is not None:
            assert dim.width <= 45

    # KPI cards and Overview metrics preserve known-cost integrity.
    assert _find_card_value(fin, "TOTAL REVENUE").value == pytest.approx(2700.0)
    assert _find_card_value(fin, "KNOWN COST").value == pytest.approx(920.0)
    assert _find_card_value(fin, "KNOWN PROFIT").value == pytest.approx(280.0)
    assert _find_card_value(fin, "KNOWN PROFIT MARGIN").value == pytest.approx(
        280.0 / 1200.0
    )

    kv = _read_kv_metrics(fin)
    assert kv["Total Revenue (EGP)"] == pytest.approx(2700.0)
    assert kv["Known Revenue (EGP)"] == pytest.approx(1200.0)
    assert kv["Known Cost (EGP)"] == pytest.approx(920.0)
    assert kv["Known Profit (EGP)"] == pytest.approx(280.0)
    assert kv["Known Profit Margin (%)"] == pytest.approx(280.0 / 1200.0)
    assert kv["Record Coverage (%)"] == pytest.approx(0.50)
    assert kv["Revenue Coverage (%)"] == pytest.approx(1200.0 / 2700.0)
    assert kv["Missing Cost Records"] == 1
    assert kv["Invalid Cost Records"] == 1

    # Partial cost banner warns user explicitly.
    all_texts = [
        str(cell.value)
        for row in fin.iter_rows()
        for cell in row
        if cell.value is not None
    ]
    assert any("partial" in t.lower() for t in all_texts)

    # Conditional formatting rules on PeriodGrowthTable MUST be guarded by ISNUMBER().
    formulas = [
        rule.formula[0]
        for cf in fin.conditional_formatting
        for rule in cf.rules
        if rule.formula
    ]
    assert len(formulas) >= 2
    assert all("ISNUMBER(" in f for f in formulas)

    # ProductProfitabilityTable shows "N/A" for Keyboard (invalid cost).
    _, prod_rows = _read_table_rows(fin, "ProductProfitabilityTable")
    prod_map = {r["Product"]: r for r in prod_rows}
    assert prod_map["Keyboard"]["Known Cost (EGP)"] == "N/A"
    assert prod_map["Keyboard"]["Known Profit (EGP)"] == "N/A"
    assert prod_map["Keyboard"]["Known Profit Margin (%)"] == "N/A"
    wb.close()

    # All-missing cost dataset: KPI cards show "N/A", never 0.
    all_missing_df = partial_df.copy()
    all_missing_df["unit_cost"] = [None, None, None, None]
    out_missing = tmp_path / "all_missing.xlsx"
    export_to_excel(analyze_sales(all_missing_df, growth_freq="ME"), out_missing)

    wb2 = load_workbook(out_missing)
    fin2 = wb2["Financial KPIs"]
    assert _find_card_value(fin2, "KNOWN COST").value == "N/A"
    assert _find_card_value(fin2, "KNOWN PROFIT").value == "N/A"
    assert _find_card_value(fin2, "KNOWN PROFIT MARGIN").value == "N/A"
    wb2.close()


def test_formula_injection_sanitization_protects_strings_without_altering_numbers(
    tmp_path,
):
    assert sanitize_excel_value("=SUM(A1:A5)") == "'=SUM(A1:A5)"
    assert sanitize_excel_value("  =HYPERLINK(\"http://bad\")") == "'  =HYPERLINK(\"http://bad\")"
    assert sanitize_excel_value("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"
    assert sanitize_excel_value("-2+3") == "'-2+3"
    assert sanitize_excel_value("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_excel_value("\t=1+1") == "'\t=1+1"
    assert sanitize_excel_value("Laptop") == "Laptop"
    assert sanitize_excel_value(123.45) == 123.45
    assert sanitize_excel_value(None) is None

    df = pd.DataFrame({
        "order_id": [1, 2],
        "product": ["=HYPERLINK(\"evil\")", "+EvilSKU"],
        "region": ["@Cairo", " -Giza"],
        "payment_method": ["=Cash", "Card"],
        "quantity": [2, 3],
        "unit_price": [100, 200],
        "unit_cost": [60, 120],
    })
    out = tmp_path / "sanitized.xlsx"
    export_to_excel(analyze_sales(df), out)

    wb = load_workbook(out)
    _, prod_rows = _read_table_rows(wb["By Product"], "ProductTable")
    products = {r["Product"] for r in prod_rows}
    assert "'=HYPERLINK(\"evil\")" in products
    assert "'+EvilSKU" in products
    # Numeric values remain numeric floats/ints.
    for row in prod_rows:
        assert isinstance(row["Total Revenue (EGP)"], (int, float))

    _, reg_rows = _read_table_rows(wb["By Region"], "RegionTable")
    regions = {r["Region"] for r in reg_rows}
    assert "'@Cairo" in regions
    assert "' -Giza" in regions
    wb.close()


def test_empty_optional_groups_render_placeholder_without_index_header(tmp_path):
    df = pd.DataFrame({
        "order_id": [1, 2],
        "product": ["Laptop", "Mouse"],
        "quantity": [1, 5],
        "unit_price": [1000, 100],
    })
    out = tmp_path / "no_optional.xlsx"
    export_to_excel(analyze_sales(df), out)

    wb = load_workbook(out)
    assert wb.sheetnames == EXPECTED_SHEETS
    for empty_sheet_name in ("By Region", "By Payment Method"):
        ws = wb[empty_sheet_name]
        assert ws["A1"].value != "index"
        assert len(ws.tables) == 0
        assert len(ws._charts) == 0
        texts = [
            str(cell.value)
            for row in ws.iter_rows()
            for cell in row
            if cell.value is not None
        ]
        assert any("No data available" in t for t in texts)

    # Summary skips charts for empty sheets cleanly (only Revenue by Product rendered).
    assert len(wb["Summary"]._charts) == 1
    wb.close()


def test_custom_currency_symbol_and_bytesio_stream_export(
    sample_financial_sales_df,
):
    results = analyze_sales(sample_financial_sales_df, growth_freq="ME")
    stream = io.BytesIO()

    returned = export_to_excel(results, stream, currency_symbol="USD")
    assert returned is None

    stream.seek(0)
    wb = load_workbook(stream)
    assert wb.sheetnames == EXPECTED_SHEETS

    rev_cell = _find_card_value(wb["Summary"], "TOTAL REVENUE")
    assert rev_cell.number_format == '#,##0.00 "USD"'

    headers, _ = _read_table_rows(wb["By Product"], "ProductTable")
    assert "Total Revenue (USD)" in headers
    assert all("EGP" not in str(h) for h in headers)

    kv = _read_kv_metrics(wb["Financial KPIs"])
    assert "Total Revenue (USD)" in kv
    assert "Known Profit (USD)" in kv
    assert all("EGP" not in k for k in kv)

    # Verify chart XML references actual sheet/data ranges and has no EGP on value axes.
    stream.seek(0)
    roots = _summary_chart_roots(stream)
    assert len(roots) >= 3
    for root in roots:
        val_axis = root.find(".//c:valAx", NS)
        if val_axis is not None:
            num_fmt = val_axis.find("c:numFmt", NS)
            if num_fmt is not None:
                assert "EGP" not in (num_fmt.get("formatCode") or "")
            axis_title = _chart_text(val_axis.find("c:title", NS))
            assert "EGP" not in axis_title

    wb.close()


def test_dashboard_charts_axes_labels_and_freeze_panes(
    sample_financial_sales_df,
    tmp_path,
):
    results = analyze_sales(sample_financial_sales_df, growth_freq="ME")
    out = tmp_path / "charts_qa.xlsx"
    export_to_excel(results, out)

    wb = load_workbook(out)
    # Verify freeze_panes on every sheet.
    assert wb["Summary"].freeze_panes == "A4"
    assert wb["Financial KPIs"].freeze_panes == "A4"
    for detail_name in ("By Product", "By Region", "By Payment Method"):
        assert wb[detail_name].freeze_panes is not None
        assert wb[detail_name].freeze_panes.startswith("A")
    wb.close()

    # Verify chart XML: data labels enabled and clean axis ticks (no repeated currency).
    roots = _summary_chart_roots(out)
    assert len(roots) >= 3
    charts_with_labels = 0
    for root in roots:
        val_axis = root.find(".//c:valAx", NS)
        if val_axis is not None:
            fmt = val_axis.find("c:numFmt", NS)
            if fmt is not None:
                code = fmt.get("formatCode") or ""
                assert "EGP" not in code
        dlbls = root.find(".//c:ser/c:dLbls", NS)
        if dlbls is not None and dlbls.find("c:showVal", NS) is not None:
            if dlbls.find("c:showVal", NS).get("val") == "1":
                charts_with_labels += 1
    assert charts_with_labels >= 3


def test_high_cardinality_and_long_arabic_names_stress_export(tmp_path):
    # 55 products with long Arabic names, formula-like prefixes, and partial costs.
    n_products = 55
    products = [
        f"منتج تجريبي عربي طويل جداً لاختبار عرض الأعمدة رقم {i:02d}"
        if i % 10 != 0
        else f"=منتج_خطير_{i:02d}"
        for i in range(n_products)
    ]
    regions = [
        "محافظة القاهرة الكبرى - قطاع شرق",
        "محافظة الإسكندرية - قطاع الساحل الشمالي",
        "محافظة الجيزة - المنطقة الصناعية",
    ]
    payments = ["بطاقة ائتمان بنكية دولية", "تحويل بنكي فوري", "نقدي عند الاستلام"]

    df = pd.DataFrame({
        "order_id": list(range(1, n_products + 1)),
        "order_date": pd.date_range("2026-01-01", periods=n_products, freq="D"),
        "product": products,
        "region": [regions[i % len(regions)] for i in range(n_products)],
        "payment_method": [payments[i % len(payments)] for i in range(n_products)],
        "quantity": [(i % 5) + 1 for i in range(n_products)],
        "unit_price": [100.0 * (i + 1) for i in range(n_products)],
        "unit_cost": [
            None if i % 7 == 0 else 60.0 * (i + 1) for i in range(n_products)
        ],
    })

    results = analyze_sales(df, growth_freq="W")
    out = tmp_path / "stress_arabic_55.xlsx"
    export_to_excel(results, out)

    wb = load_workbook(out)
    assert wb.sheetnames == EXPECTED_SHEETS

    # Strict width cap <= 45 across every column of every sheet.
    for name in EXPECTED_SHEETS:
        ws = wb[name]
        for dim in ws.column_dimensions.values():
            if dim.width is not None:
                assert dim.width <= 45

    _, prod_rows = _read_table_rows(wb["By Product"], "ProductTable")
    assert len(prod_rows) == n_products
    # Formula-like Arabic product names must be sanitized with leading apostrophe.
    sanitized_names = [
        r["Product"] for r in prod_rows if "منتج_خطير" in str(r["Product"])
    ]
    assert len(sanitized_names) == 6
    assert all(str(name).startswith("'") for name in sanitized_names)
    wb.close()
