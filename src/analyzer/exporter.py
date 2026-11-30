from pathlib import Path

import pandas as pd
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText, Text
from openpyxl.chart.title import Title
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import (
    CharacterProperties,
    Paragraph,
    ParagraphProperties,
    RegularTextRun,
)
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.filters import AutoFilter, FilterColumn
from openpyxl.worksheet.table import Table, TableStyleInfo

from analyzer.config import DEFAULT_DATA_FILE, EXPORTS_DIR

NAVY = "17365D"
HEADER_BLUE = "FF1F4E78"
BLUE = "4472C4"
GREEN = "70AD47"
PURPLE = "8064A2"
LIGHT_BLUE = "D9EAF7"
LIGHT_GRAY = "F2F5F9"
WARNING_BG = "FFF2CC"
WHITE = "FFFFFF"
DARK = "263238"
GRID_GRAY = "D9D9D9"

# Dashboard chart layout (sizes in cm). The dashboard has 12 columns of
# width 13, so each chart spans 6 columns and the third is centered (D:I).
CHART_WIDTH_CM = 14.5
CHART_HEIGHT_CM = 8
AXIS_NUMBER_FORMAT = "#,##0"
CURRENCY_FORMAT = '#,##0.00 "EGP"'
PERCENT_FORMAT = "0.00%"


def _character_properties(size, bold=False, color=DARK):
    """Return text properties; size is in hundredths of a point."""

    return CharacterProperties(sz=size, b=bold, solidFill=color)


def _rich_text(size, bold=False, color=DARK):
    """Return rich text formatting for tick labels and data labels."""

    properties = _character_properties(size, bold, color)
    return RichText(
        p=[
            Paragraph(
                pPr=ParagraphProperties(defRPr=properties),
                endParaRPr=properties,
            )
        ]
    )


def _chart_title(text, size, bold=True, color=DARK):
    """Return a formatted chart or axis title that does not overlap the plot."""

    properties = _character_properties(size, bold, color)
    paragraph = Paragraph(
        pPr=ParagraphProperties(defRPr=properties),
        r=[RegularTextRun(rPr=properties, t=text)],
    )
    return Title(tx=Text(rich=RichText(p=[paragraph])), overlay=False)


def _select_detail_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Return a DataFrame containing only the expected detail columns if present."""
    if df is None or df.empty:
        return pd.DataFrame()
    available = [col for col in columns if col in df.columns]
    return df[available]


def create_dashboard(workbook, results):
    """Create the executive sales dashboard as the first worksheet."""

    sheet = workbook.create_sheet("Summary", 0)
    sheet.sheet_view.showGridLines = False
    sheet.sheet_properties.tabColor = NAVY

    # Dashboard title.
    sheet.merge_cells("A1:L2")
    title = sheet["A1"]
    title.value = "SALES PERFORMANCE DASHBOARD"
    title.font = Font(
        name="Arial",
        size=22,
        bold=True,
        color=WHITE,
    )
    title.fill = PatternFill("solid", fgColor=NAVY)
    title.alignment = Alignment(
        horizontal="center",
        vertical="center",
    )

    sheet.row_dimensions[1].height = 28
    sheet.row_dimensions[2].height = 22

    sheet.merge_cells("A3:L3")
    sheet["A3"] = "BUSINESS DATA ANALYZER  |  SALES OVERVIEW"
    sheet["A3"].font = Font(
        name="Arial",
        size=10,
        italic=True,
        color="666666",
    )
    sheet["A3"].alignment = Alignment(horizontal="center")

    # KPI cards.
    cards = [
        ("A5:D5", "A6:D8", "TOTAL REVENUE", results["total_revenue"], GREEN),
        (
            "E5:H5",
            "E6:H8",
            "QUANTITY SOLD",
            results["total_quantity_sold"],
            BLUE,
        ),
        ("I5:L5", "I6:L8", "TOTAL ORDERS", results["total_orders"], PURPLE),
    ]

    for header_range, value_range, label, value, color in cards:
        sheet.merge_cells(header_range)
        sheet.merge_cells(value_range)

        header = sheet[header_range.split(":")[0]]
        header.value = label
        header.font = Font(
            name="Arial",
            size=11,
            bold=True,
            color=WHITE,
        )
        header.fill = PatternFill("solid", fgColor=color)
        header.alignment = Alignment(
            horizontal="center",
            vertical="center",
        )

        value_cell = sheet[value_range.split(":")[0]]
        value_cell.value = value
        value_cell.font = Font(
            name="Arial",
            size=21,
            bold=True,
            color=DARK,
        )
        value_cell.fill = PatternFill("solid", fgColor=LIGHT_GRAY)
        value_cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
        )

        if label == "TOTAL REVENUE":
            value_cell.number_format = CURRENCY_FORMAT
        else:
            value_cell.number_format = "#,##0"

    for row in range(6, 9):
        sheet.row_dimensions[row].height = 24

    # Helper to create charts from the detailed worksheets.
    def add_sales_chart(
        source_sheet_name,
        title,
        data_column,
        anchor,
        color,
        y_axis_title,
    ):
        source_sheet = workbook[source_sheet_name]
        if source_sheet.max_row <= 1 or source_sheet.max_column < data_column:
            return

        chart = BarChart()
        chart.type = "col"
        chart.style = 10
        chart.title = _chart_title(title, size=1300, color=NAVY)
        chart.legend = None
        chart.gapWidth = 60

        chart.height = CHART_HEIGHT_CM
        chart.width = CHART_WIDTH_CM

        # Axis titles and tick labels.
        chart.x_axis.title = _chart_title(
            source_sheet.cell(row=1, column=1).value,
            size=1000,
        )
        chart.y_axis.title = _chart_title(y_axis_title, size=1000)
        chart.x_axis.txPr = _rich_text(900)
        chart.y_axis.txPr = _rich_text(900)

        # Make sure both axes are drawn in every viewer.
        chart.x_axis.delete = False
        chart.y_axis.delete = False

        # Thousands separators only: no repeated currency on every tick.
        chart.y_axis.number_format = AXIS_NUMBER_FORMAT
        chart.y_axis.scaling.min = 0
        chart.y_axis.majorGridlines.spPr = GraphicalProperties(
            ln=LineProperties(solidFill=GRID_GRAY)
        )

        data = Reference(
            source_sheet,
            min_col=data_column,
            min_row=1,
            max_row=source_sheet.max_row,
        )
        categories = Reference(
            source_sheet,
            min_col=1,
            min_row=2,
            max_row=source_sheet.max_row,
        )

        chart.add_data(data, titles_from_data=True)
        chart.set_categories(categories)

        series = chart.series[0]
        series.graphicalProperties.solidFill = color
        series.graphicalProperties.line.solidFill = color

        # Value labels above the bars.
        labels = DataLabelList()
        labels.showVal = True
        labels.showSerName = False
        labels.showCatName = False
        labels.showLegendKey = False
        labels.showPercent = False
        labels.position = "outEnd"
        labels.numFmt = AXIS_NUMBER_FORMAT
        labels.txPr = _rich_text(900, bold=True)
        series.dLbls = labels

        sheet.add_chart(chart, anchor)

    # First row: revenue by product (left) and by region (right).
    add_sales_chart(
        "By Product",
        "Revenue by Product",
        3,
        "A11",
        GREEN,
        "Revenue (EGP)",
    )

    add_sales_chart(
        "By Region",
        "Revenue by Region",
        3,
        "G11",
        BLUE,
        "Revenue (EGP)",
    )

    # Second row: orders by payment method, centered under the first row.
    add_sales_chart(
        "By Payment Method",
        "Orders by Payment Method",
        4,
        "D28",
        PURPLE,
        "Number of Orders",
    )

    # Dashboard layout.
    for column in range(1, 13):
        sheet.column_dimensions[
            get_column_letter(column)
        ].width = 13

    sheet.freeze_panes = "A4"
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.page_setup.orientation = "landscape"


def _style_header_row(sheet, row_index: int, col_count: int) -> None:
    """Apply consistent header styling across a worksheet row."""
    for col in range(1, col_count + 1):
        cell = sheet.cell(row=row_index, column=col)
        cell.font = Font(bold=True, color=WHITE)
        cell.fill = PatternFill(fill_type="solid", fgColor=HEADER_BLUE)
        cell.alignment = Alignment(horizontal="center", vertical="center")


def _autosize_columns(sheet, min_width: int = 14) -> None:
    """Adjust column widths based on cell contents."""
    for column_cells in sheet.columns:
        max_length = max(
            len(str(cell.value or ""))
            for cell in column_cells
        )
        column_letter = get_column_letter(column_cells[0].column)
        sheet.column_dimensions[column_letter].width = max(
            max_length + 4,
            min_width,
        )


def create_financial_kpis_sheet(workbook, results):
    """Create the Financial KPIs worksheet with known-cost profit, coverage, and growth."""
    sheet = workbook.create_sheet("Financial KPIs")
    sheet.sheet_view.showGridLines = False
    sheet.sheet_properties.tabColor = GREEN

    financial_kpis = results.get("financial_kpis") or {
        "total_revenue": results.get("total_revenue", 0.0),
        "known_revenue": results.get("known_revenue", 0.0),
        "known_cost": results.get("known_cost", results.get("total_cost")),
        "known_profit": results.get("known_profit", results.get("net_profit")),
        "known_profit_margin_pct": results.get(
            "known_profit_margin_pct",
            results.get("profit_margin_pct"),
        ),
        "record_coverage_pct": results.get("record_coverage_pct", 0.0),
        "revenue_coverage_pct": results.get("revenue_coverage_pct", 0.0),
        "missing_cost_records": results.get("missing_cost_records", 0),
        "invalid_cost_records": results.get("invalid_cost_records", 0),
        "average_order_value": results.get("average_order_value"),
        "total_quantity_sold": results.get("total_quantity_sold", 0.0),
        "total_orders": results.get("total_orders", 0),
        "has_cost_column": results.get("has_cost_column", False),
        "has_cost_data": results.get("has_cost_data", False),
        "cost_warning": results.get("cost_warning"),
    }
    growth = results.get("growth_rates") or {}
    has_cost_column = bool(financial_kpis.get("has_cost_column", False))
    cost_warning = financial_kpis.get("cost_warning")

    # Section 1: Core Financial KPIs table (starts at row 1).
    sheet.cell(row=1, column=1, value="Metric")
    sheet.cell(row=1, column=2, value="Value")
    _style_header_row(sheet, row_index=1, col_count=2)

    known_margin_pct = financial_kpis.get("known_profit_margin_pct")
    if known_margin_pct is None:
        known_margin_pct = financial_kpis.get("profit_margin_pct")

    kpi_rows = [
        (
            "Total Revenue (EGP)",
            financial_kpis.get("total_revenue"),
            CURRENCY_FORMAT,
        ),
        (
            "Known Revenue (EGP)",
            financial_kpis.get("known_revenue") if has_cost_column else None,
            CURRENCY_FORMAT,
        ),
        (
            "Known Cost (EGP)",
            financial_kpis.get("known_cost", financial_kpis.get("total_cost")),
            CURRENCY_FORMAT,
        ),
        (
            "Known Profit (EGP)",
            financial_kpis.get(
                "known_profit",
                financial_kpis.get("net_profit"),
            ),
            CURRENCY_FORMAT,
        ),
        (
            "Known Profit Margin (%)",
            (known_margin_pct / 100.0) if known_margin_pct is not None else None,
            PERCENT_FORMAT,
        ),
        (
            "Record Coverage (%)",
            (
                financial_kpis["record_coverage_pct"] / 100.0
                if has_cost_column
                and financial_kpis.get("record_coverage_pct") is not None
                else None
            ),
            PERCENT_FORMAT,
        ),
        (
            "Revenue Coverage (%)",
            (
                financial_kpis["revenue_coverage_pct"] / 100.0
                if has_cost_column
                and financial_kpis.get("revenue_coverage_pct") is not None
                else None
            ),
            PERCENT_FORMAT,
        ),
        (
            "Missing Cost Records",
            int(financial_kpis.get("missing_cost_records", 0))
            if has_cost_column
            else None,
            "#,##0",
        ),
        (
            "Invalid Cost Records",
            int(financial_kpis.get("invalid_cost_records", 0))
            if has_cost_column
            else None,
            "#,##0",
        ),
        (
            "Cost Data Warning",
            cost_warning
            if cost_warning
            else (
                "None (Complete cost data)"
                if has_cost_column
                else "No cost column provided"
            ),
            None,
        ),
        (
            "Average Order Value (EGP)",
            financial_kpis.get("average_order_value"),
            CURRENCY_FORMAT,
        ),
        (
            "Overall Revenue Growth (%)",
            (
                growth["overall_revenue_growth_pct"] / 100.0
                if growth.get("overall_revenue_growth_pct") is not None
                else None
            ),
            PERCENT_FORMAT,
        ),
        (
            "Avg Period Revenue Growth (%)",
            (
                growth["average_period_revenue_growth_pct"] / 100.0
                if growth.get("average_period_revenue_growth_pct") is not None
                else None
            ),
            PERCENT_FORMAT,
        ),
        (
            "Overall Profit Growth (%)",
            (
                growth["overall_profit_growth_pct"] / 100.0
                if growth.get("overall_profit_growth_pct") is not None
                else None
            ),
            PERCENT_FORMAT,
        ),
        (
            "Avg Period Profit Growth (%)",
            (
                growth["average_period_profit_growth_pct"] / 100.0
                if growth.get("average_period_profit_growth_pct") is not None
                else None
            ),
            PERCENT_FORMAT,
        ),
    ]

    current_row = 2
    for label, value, number_format in kpi_rows:
        label_cell = sheet.cell(row=current_row, column=1, value=label)
        label_cell.alignment = Alignment(horizontal="left", vertical="center")
        label_cell.font = Font(bold=True, color=DARK)

        val_cell = sheet.cell(
            row=current_row,
            column=2,
            value="N/A" if value is None else value,
        )
        val_cell.alignment = Alignment(horizontal="center", vertical="center")
        if value is not None and number_format is not None:
            val_cell.number_format = number_format

        if label == "Cost Data Warning" and cost_warning:
            val_cell.fill = PatternFill("solid", fgColor=WARNING_BG)
            val_cell.font = Font(bold=True, color=DARK)
            val_cell.alignment = Alignment(horizontal="left", vertical="center")

        current_row += 1

    # Section 2: Period-over-Period Growth Breakdown (if available).
    period_summary = growth.get("period_summary")
    if isinstance(period_summary, pd.DataFrame) and not period_summary.empty:
        current_row += 1
        has_profit_cols = "net_profit" in period_summary.columns

        headers = ["Period", "Revenue (EGP)", "Revenue Growth (%)"]
        if has_profit_cols:
            headers.extend(
                ["Cost (EGP)", "Net Profit (EGP)", "Profit Growth (%)"]
            )

        for col_idx, header in enumerate(headers, start=1):
            sheet.cell(row=current_row, column=col_idx, value=header)
        _style_header_row(sheet, row_index=current_row, col_count=len(headers))
        current_row += 1

        for _, row_data in period_summary.iterrows():
            sheet.cell(
                row=current_row,
                column=1,
                value=str(row_data["period"]),
            ).alignment = Alignment(horizontal="center", vertical="center")

            rev_cell = sheet.cell(
                row=current_row,
                column=2,
                value=float(row_data["revenue"]),
            )
            rev_cell.number_format = CURRENCY_FORMAT
            rev_cell.alignment = Alignment(horizontal="center", vertical="center")

            rev_growth = row_data["revenue_growth_pct"]
            rev_growth_cell = sheet.cell(
                row=current_row,
                column=3,
                value=(
                    "N/A"
                    if pd.isna(rev_growth)
                    else float(rev_growth) / 100.0
                ),
            )
            if not pd.isna(rev_growth):
                rev_growth_cell.number_format = PERCENT_FORMAT
            rev_growth_cell.alignment = Alignment(
                horizontal="center",
                vertical="center",
            )

            if has_profit_cols:
                cost_cell = sheet.cell(
                    row=current_row,
                    column=4,
                    value=float(row_data["cost"]),
                )
                cost_cell.number_format = CURRENCY_FORMAT
                cost_cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                )

                profit_cell = sheet.cell(
                    row=current_row,
                    column=5,
                    value=float(row_data["net_profit"]),
                )
                profit_cell.number_format = CURRENCY_FORMAT
                profit_cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                )

                profit_growth = row_data["profit_growth_pct"]
                profit_growth_cell = sheet.cell(
                    row=current_row,
                    column=6,
                    value=(
                        "N/A"
                        if pd.isna(profit_growth)
                        else float(profit_growth) / 100.0
                    ),
                )
                if not pd.isna(profit_growth):
                    profit_growth_cell.number_format = PERCENT_FORMAT
                profit_growth_cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                )

            current_row += 1

    # Section 3: Product Profitability (known-cost basis, if cost column exists).
    by_product = results.get("by_product")
    if (
        isinstance(by_product, pd.DataFrame)
        and not by_product.empty
        and {
            "known_revenue",
            "known_cost",
            "known_profit",
            "known_profit_margin_pct",
            "record_coverage_pct",
            "revenue_coverage_pct",
        }.issubset(by_product.columns)
    ):
        current_row += 1
        profit_headers = [
            "Product",
            "Total Revenue (EGP)",
            "Known Revenue (EGP)",
            "Known Cost (EGP)",
            "Known Profit (EGP)",
            "Known Profit Margin (%)",
            "Record Coverage (%)",
            "Revenue Coverage (%)",
        ]
        for col_idx, header in enumerate(profit_headers, start=1):
            sheet.cell(row=current_row, column=col_idx, value=header)
        _style_header_row(
            sheet,
            row_index=current_row,
            col_count=len(profit_headers),
        )
        current_row += 1

        for product_name, row_data in by_product.iterrows():
            sheet.cell(
                row=current_row,
                column=1,
                value=str(product_name),
            ).alignment = Alignment(horizontal="center", vertical="center")

            for col_idx, col_key in (
                (2, "total_revenue"),
                (3, "known_revenue"),
                (4, "known_cost"),
                (5, "known_profit"),
            ):
                raw_val = row_data[col_key]
                cell = sheet.cell(
                    row=current_row,
                    column=col_idx,
                    value="N/A" if pd.isna(raw_val) else float(raw_val),
                )
                if not pd.isna(raw_val):
                    cell.number_format = CURRENCY_FORMAT
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                )

            for col_idx, col_key in (
                (6, "known_profit_margin_pct"),
                (7, "record_coverage_pct"),
                (8, "revenue_coverage_pct"),
            ):
                pct_val = row_data[col_key]
                pct_cell = sheet.cell(
                    row=current_row,
                    column=col_idx,
                    value=(
                        "N/A"
                        if pd.isna(pct_val)
                        else float(pct_val) / 100.0
                    ),
                )
                if not pd.isna(pct_val):
                    pct_cell.number_format = PERCENT_FORMAT
                pct_cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                )

            current_row += 1

    sheet.freeze_panes = "A2"
    _autosize_columns(sheet)


def export_to_excel(results, filename):
    filename = Path(filename)
    filename.parent.mkdir(parents=True, exist_ok=True)

    column_names = {
        "product": "Product",
        "region": "Region",
        "payment_method": "Payment Method",
        "total_quantity_sold": "Quantity Sold",
        "total_revenue": "Total Revenue (EGP)",
        "total_orders": "Total Orders",
    }

    by_product_df = _select_detail_columns(
        results.get("by_product"),
        ["total_quantity_sold", "total_revenue"],
    )
    by_region_df = _select_detail_columns(
        results.get("by_region"),
        ["total_quantity_sold", "total_revenue"],
    )
    by_payment_df = _select_detail_columns(
        results.get("by_payment_method"),
        ["total_quantity_sold", "total_revenue", "total_orders"],
    )

    with pd.ExcelWriter(filename, engine="openpyxl") as writer:
        by_product_df.reset_index().rename(
            columns=column_names
        ).to_excel(
            writer,
            sheet_name="By Product",
            index=False,
        )

        by_region_df.reset_index().rename(
            columns=column_names
        ).to_excel(
            writer,
            sheet_name="By Region",
            index=False,
        )

        by_payment_df.reset_index().rename(
            columns=column_names
        ).to_excel(
            writer,
            sheet_name="By Payment Method",
            index=False,
        )

        workbook = writer.book

        # Format detailed worksheets.
        table_names = {
            "By Product": "ProductTable",
            "By Region": "RegionTable",
            "By Payment Method": "PaymentMethodTable",
        }

        for sheet_name, sheet in writer.sheets.items():
            sheet.sheet_view.showGridLines = False
            sheet.sheet_properties.tabColor = BLUE

            _autosize_columns(sheet, min_width=10)

            for cell in sheet[1]:
                cell.font = Font(bold=True, color=WHITE)
                cell.fill = PatternFill(
                    fill_type="solid",
                    fgColor=HEADER_BLUE,
                )
                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                )

            sheet.freeze_panes = "A2"

            for row in sheet.iter_rows():
                for cell in row:
                    cell.alignment = Alignment(
                        horizontal="center",
                        vertical="center",
                    )

            headers = [cell.value for cell in sheet[1]]
            if "Total Revenue (EGP)" in headers:
                revenue_column = headers.index("Total Revenue (EGP)") + 1
                for row in range(2, sheet.max_row + 1):
                    sheet.cell(
                        row=row,
                        column=revenue_column,
                    ).number_format = CURRENCY_FORMAT

            # Create Excel tables with filtering on the first column only.
            if sheet.max_row > 1:
                table = Table(
                    displayName=table_names[sheet_name],
                    ref=sheet.dimensions,
                )

                table.tableStyleInfo = TableStyleInfo(
                    name="TableStyleMedium2",
                    showFirstColumn=False,
                    showLastColumn=False,
                    showRowStripes=True,
                    showColumnStripes=False,
                )

                table.autoFilter = AutoFilter(
                    ref=table.ref,
                    filterColumn=[
                        FilterColumn(
                            colId=index,
                            showButton=(index == 0),
                        )
                        for index in range(sheet.max_column)
                    ],
                )

                sheet.add_table(table)

        # Create Financial KPIs worksheet.
        create_financial_kpis_sheet(workbook, results)

        # Create Summary as the first worksheet.
        create_dashboard(workbook, results)

        # Make Summary the active sheet on opening.
        workbook.active = 0


if __name__ == "__main__":
    from analyzer.loader import load_data
    from analyzer.sales_analysis import analyze_sales

    df = load_data(DEFAULT_DATA_FILE)
    results = analyze_sales(df)

    export_to_excel(
        results,
        EXPORTS_DIR / "sales_report.xlsx",
    )
