"""Detail worksheet builders: By Product, By Region, and By Payment Method."""

import pandas as pd
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.workbook.workbook import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from analyzer.excel.layout import TableBounds, autosize_columns
from analyzer.excel.security import sanitize_excel_value
from analyzer.excel.styles import (
    AXIS_NUMBER_FORMAT,
    CARD_BG,
    CHART_BLUE,
    CHART_GREEN,
    CHART_NAVY,
    CHART_TEAL,
    FONT_FAMILY,
    GRID_GRAY,
    INTEGER_FORMAT,
    PRIMARY_NAVY,
    SECONDARY_BLUE,
    TEXT_DARK,
    TEXT_MUTED,
    ZEBRA_ALT,
    chart_rich_text,
    chart_title,
    configure_print_layout,
    create_sheet_header,
    currency_format,
    currency_header,
    style_data_table,
    thin_border,
)

DETAIL_CHART_WIDTH_CM = 15.5
DETAIL_CHART_HEIGHT_CM = 7.6
PRODUCT_PROFIT_CHART_WIDTH_CM = 18.5


def _write_empty_placeholder(
    sheet: Worksheet,
    title: str,
    subtitle: str,
    sheet_name: str,
    *,
    max_col: int = 5,
) -> TableBounds:
    """Render a clean styled placeholder when an optional breakdown is empty."""
    end_letter = get_column_letter(max_col)
    row = create_sheet_header(
        sheet, title=title, subtitle=subtitle, max_col=max_col
    )
    sheet.merge_cells(f"A{row}:{end_letter}{row + 1}")
    cell = sheet.cell(
        row=row,
        column=1,
        value="No data available for this breakdown.",
    )
    cell.font = Font(name=FONT_FAMILY, size=11, italic=True, color=TEXT_MUTED)
    cell.fill = PatternFill("solid", fgColor=ZEBRA_ALT)
    cell.alignment = Alignment(horizontal="center", vertical="center")
    border = thin_border()
    for r in (row, row + 1):
        for c in range(1, max_col + 1):
            sheet.cell(row=r, column=c).border = border
    sheet.row_dimensions[row].height = 24
    sheet.row_dimensions[row + 1].height = 20

    autosize_columns(sheet, min_width=14, max_width=45)
    configure_print_layout(sheet, freeze_cell="A4", landscape=True)
    return TableBounds(
        sheet_name=sheet_name,
        header_row=row,
        start_row=row + 1,
        end_row=row,
        col_map={},
    )


def _write_mini_summary_strip(
    sheet: Worksheet,
    row: int,
    items: list[tuple[str, float | int, str]],
    *,
    max_col: int,
) -> int:
    """Render a compact 2-row summary strip aligned strictly to ``1..max_col``."""
    border = thin_border()
    count = len(items)
    base_span = max_col // count
    extra_cols = max_col % count

    col = 1
    for idx, (label, value, num_fmt) in enumerate(items):
        span = base_span + (1 if idx >= count - extra_cols else 0)
        end_col = col + span - 1
        if end_col > col:
            sheet.merge_cells(
                start_row=row,
                start_column=col,
                end_row=row,
                end_column=end_col,
            )
            sheet.merge_cells(
                start_row=row + 1,
                start_column=col,
                end_row=row + 1,
                end_column=end_col,
            )

        lbl = sheet.cell(row=row, column=col, value=label.upper())
        lbl.font = Font(name=FONT_FAMILY, size=8, bold=True, color=TEXT_MUTED)
        lbl.fill = PatternFill("solid", fgColor=ZEBRA_ALT)
        lbl.alignment = Alignment(horizontal="center", vertical="center")

        val = sheet.cell(row=row + 1, column=col, value=value)
        val.font = Font(name=FONT_FAMILY, size=11, bold=True, color=TEXT_DARK)
        val.fill = PatternFill("solid", fgColor=CARD_BG)
        val.alignment = Alignment(horizontal="center", vertical="center")
        val.number_format = num_fmt

        for r in (row, row + 1):
            for c in range(col, end_col + 1):
                sheet.cell(row=r, column=c).border = border

        col = end_col + 1

    sheet.row_dimensions[row].height = 16
    sheet.row_dimensions[row + 1].height = 20
    sheet.row_dimensions[row + 2].height = 8
    return row + 3


def _add_single_series_bar_chart(
    sheet: Worksheet,
    bounds: TableBounds,
    *,
    chart_type: str,
    title_text: str,
    category_col: int,
    value_col: int,
    y_axis_title: str,
    x_axis_title: str,
    anchor: str,
    color: str,
    value_num_fmt: str = AXIS_NUMBER_FORMAT,
) -> None:
    """Add a clean single-series vertical ('col') or horizontal ('bar') chart."""
    if not bounds.has_data:
        return

    chart = BarChart()
    chart.type = chart_type
    chart.style = 10
    chart.title = chart_title(title_text, size=1300, color=PRIMARY_NAVY)
    chart.legend = None
    chart.gapWidth = 55
    chart.width = DETAIL_CHART_WIDTH_CM
    chart.height = DETAIL_CHART_HEIGHT_CM

    chart.x_axis.title = chart_title(x_axis_title, size=1000, color=TEXT_DARK)
    chart.y_axis.title = chart_title(y_axis_title, size=1000, color=TEXT_DARK)
    chart.x_axis.txPr = chart_rich_text(900)
    chart.y_axis.txPr = chart_rich_text(900)
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    if chart_type == "bar":
        chart.x_axis.scaling.orientation = "maxMin"
        chart.y_axis.crosses = "max"

    chart.y_axis.number_format = value_num_fmt
    chart.y_axis.scaling.min = 0
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(
        ln=LineProperties(solidFill=GRID_GRAY)
    )

    data_ref = Reference(
        sheet,
        min_col=value_col,
        min_row=bounds.header_row,
        max_row=bounds.end_row,
    )
    cat_ref = Reference(
        sheet,
        min_col=category_col,
        min_row=bounds.start_row,
        max_row=bounds.end_row,
    )
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cat_ref)

    series = chart.series[0]
    series.graphicalProperties.solidFill = color
    series.graphicalProperties.line.solidFill = color

    labels = DataLabelList()
    labels.showVal = True
    labels.showSerName = False
    labels.showCatName = False
    labels.showLegendKey = False
    labels.showPercent = False
    labels.position = "outEnd"
    labels.numFmt = value_num_fmt
    labels.txPr = chart_rich_text(850, bold=True)
    series.dLbls = labels

    sheet.add_chart(chart, anchor)


def _add_revenue_vs_profit_chart(
    target_sheet: Worksheet,
    source_sheet: Worksheet,
    profit_bounds: TableBounds,
    *,
    currency_symbol: str,
    anchor: str,
) -> None:
    """Add a Revenue vs. Known Profit clustered column chart referencing Financial KPIs."""
    rev_col = profit_bounds.column_index(
        currency_header("Total Revenue", currency_symbol)
    )
    profit_col = profit_bounds.column_index(
        currency_header("Known Profit", currency_symbol)
    )
    cat_col = profit_bounds.column_index("Product")

    chart = BarChart()
    chart.type = "col"
    chart.grouping = "clustered"
    chart.style = 10
    chart.title = chart_title(
        "Revenue vs. Known Profit by Product",
        size=1300,
        color=PRIMARY_NAVY,
    )
    chart.width = PRODUCT_PROFIT_CHART_WIDTH_CM
    chart.height = DETAIL_CHART_HEIGHT_CM
    chart.gapWidth = 60

    chart.x_axis.title = chart_title("Product", size=1000, color=TEXT_DARK)
    chart.y_axis.title = chart_title(
        currency_header("Amount", currency_symbol),
        size=1000,
        color=TEXT_DARK,
    )
    chart.x_axis.txPr = chart_rich_text(900)
    chart.y_axis.txPr = chart_rich_text(900)
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.y_axis.number_format = AXIS_NUMBER_FORMAT
    chart.y_axis.scaling.min = 0
    chart.y_axis.majorGridlines.spPr = GraphicalProperties(
        ln=LineProperties(solidFill=GRID_GRAY)
    )

    rev_ref = Reference(
        source_sheet,
        min_col=rev_col,
        min_row=profit_bounds.header_row,
        max_row=profit_bounds.end_row,
    )
    profit_ref = Reference(
        source_sheet,
        min_col=profit_col,
        min_row=profit_bounds.header_row,
        max_row=profit_bounds.end_row,
    )
    cat_ref = Reference(
        source_sheet,
        min_col=cat_col,
        min_row=profit_bounds.start_row,
        max_row=profit_bounds.end_row,
    )

    chart.add_data(rev_ref, titles_from_data=True)
    chart.add_data(profit_ref, titles_from_data=True)
    chart.set_categories(cat_ref)

    chart.series[0].graphicalProperties.solidFill = CHART_BLUE
    chart.series[0].graphicalProperties.line.solidFill = CHART_BLUE
    chart.series[1].graphicalProperties.solidFill = CHART_GREEN
    chart.series[1].graphicalProperties.line.solidFill = CHART_GREEN

    target_sheet.add_chart(chart, anchor)


def _classify_abc(prev_cumulative_share: float) -> str:
    """Assign Pareto ABC class using cumulative share prior to the current item."""
    if prev_cumulative_share < 0.80 - 1e-9:
        return "A"
    if prev_cumulative_share < 0.95 - 1e-9:
        return "B"
    return "C"


def build_by_product_sheet(
    workbook: Workbook,
    results: dict,
    *,
    currency_symbol: str = "EGP",
    product_profit_bounds: TableBounds | None = None,
) -> TableBounds:
    """Build 'By Product' sheet with Revenue Share %, ABC Class, and contextual chart."""
    sheet_name = "By Product"
    sheet = workbook.create_sheet(sheet_name)
    sheet.sheet_properties.tabColor = SECONDARY_BLUE

    df = results.get("by_product")
    subtitle = (
        "Product Revenue, Volume & ABC Classification "
        "(A: top 80% cumulative revenue, B: next 15%, C: remaining 5%)"
    )
    if not isinstance(df, pd.DataFrame) or df.empty:
        return _write_empty_placeholder(
            sheet,
            title="SALES PERFORMANCE BY PRODUCT",
            subtitle=subtitle,
            sheet_name=sheet_name,
        )

    sorted_df = df.sort_values("total_revenue", ascending=False)
    total_revenue = float(sorted_df["total_revenue"].sum())
    total_qty = float(sorted_df["total_quantity_sold"].sum())
    curr_fmt = currency_format(currency_symbol)

    rev_header = currency_header("Total Revenue", currency_symbol)
    headers = [
        "Product",
        "Quantity Sold",
        rev_header,
        "Revenue Share %",
        "ABC Class",
    ]
    table_cols = len(headers)

    row = create_sheet_header(
        sheet,
        title="SALES PERFORMANCE BY PRODUCT",
        subtitle=subtitle,
        max_col=table_cols,
    )
    row = _write_mini_summary_strip(
        sheet,
        row,
        [
            ("Products", len(sorted_df), INTEGER_FORMAT),
            ("Total Quantity", total_qty, INTEGER_FORMAT),
            ("Total Revenue", total_revenue, curr_fmt),
        ],
        max_col=table_cols,
    )
    header_row = row
    col_map = {h: idx for idx, h in enumerate(headers, start=1)}
    for col_idx, header in enumerate(headers, start=1):
        sheet.cell(row=header_row, column=col_idx, value=header)
    row += 1
    start_row = row

    cumulative_share = 0.0
    for product_name, row_data in sorted_df.iterrows():
        rev = float(row_data["total_revenue"])
        qty = float(row_data["total_quantity_sold"])
        share = (rev / total_revenue) if total_revenue != 0.0 else 0.0
        abc_class = _classify_abc(cumulative_share)
        cumulative_share += share

        sheet.cell(
            row=row,
            column=1,
            value=sanitize_excel_value(str(product_name)),
        )
        sheet.cell(row=row, column=2, value=qty)
        sheet.cell(row=row, column=3, value=rev)
        sheet.cell(row=row, column=4, value=share)
        sheet.cell(row=row, column=5, value=abc_class)
        row += 1

    bounds = TableBounds(
        sheet_name=sheet_name,
        header_row=header_row,
        start_row=start_row,
        end_row=row - 1,
        col_map=col_map,
    )
    style_data_table(
        sheet,
        bounds,
        table_name="ProductTable",
        currency_symbol=currency_symbol,
        currency_cols={3},
        percent_cols={4},
        int_cols={2},
        left_align_cols={1},
    )

    # Non-duplicate contextual chart: Revenue vs. Known Profit if valid cost data exists,
    # otherwise Revenue Share % bar chart.
    chart_anchor = f"A{bounds.end_row + 2}"
    has_valid_product_profit = (
        product_profit_bounds is not None
        and product_profit_bounds.has_data
        and "known_profit" in sorted_df.columns
        and bool(sorted_df["known_profit"].notna().any())
        and "Financial KPIs" in workbook.sheetnames
    )
    if has_valid_product_profit and product_profit_bounds is not None:
        _add_revenue_vs_profit_chart(
            sheet,
            workbook["Financial KPIs"],
            product_profit_bounds,
            currency_symbol=currency_symbol,
            anchor=chart_anchor,
        )
    else:
        _add_single_series_bar_chart(
            sheet,
            bounds,
            chart_type="col",
            title_text="Revenue Share by Product (%)",
            category_col=1,
            value_col=4,
            x_axis_title="Product",
            y_axis_title="Revenue Share (%)",
            anchor=chart_anchor,
            color=CHART_TEAL,
            value_num_fmt="0.0%",
        )

    autosize_columns(sheet, min_width=13, max_width=45)
    configure_print_layout(sheet, freeze_cell=f"A{header_row + 1}", landscape=True)
    return bounds


def build_by_region_sheet(
    workbook: Workbook,
    results: dict,
    *,
    currency_symbol: str = "EGP",
) -> TableBounds:
    """Build 'By Region' sheet with Revenue Share % and sorted horizontal bar chart."""
    sheet_name = "By Region"
    sheet = workbook.create_sheet(sheet_name)
    sheet.sheet_properties.tabColor = SECONDARY_BLUE

    df = results.get("by_region")
    subtitle = "Regional Revenue Distribution & Volume Breakdown"
    if not isinstance(df, pd.DataFrame) or df.empty:
        return _write_empty_placeholder(
            sheet,
            title="SALES PERFORMANCE BY REGION",
            subtitle=subtitle,
            sheet_name=sheet_name,
            max_col=4,
        )

    sorted_df = df.sort_values("total_revenue", ascending=False)
    total_revenue = float(sorted_df["total_revenue"].sum())
    total_qty = float(sorted_df["total_quantity_sold"].sum())
    curr_fmt = currency_format(currency_symbol)

    rev_header = currency_header("Total Revenue", currency_symbol)
    headers = ["Region", "Quantity Sold", rev_header, "Revenue Share %"]
    table_cols = len(headers)

    row = create_sheet_header(
        sheet,
        title="SALES PERFORMANCE BY REGION",
        subtitle=subtitle,
        max_col=table_cols,
    )
    row = _write_mini_summary_strip(
        sheet,
        row,
        [
            ("Regions", len(sorted_df), INTEGER_FORMAT),
            ("Total Quantity", total_qty, INTEGER_FORMAT),
            ("Total Revenue", total_revenue, curr_fmt),
        ],
        max_col=table_cols,
    )
    header_row = row
    col_map = {h: idx for idx, h in enumerate(headers, start=1)}
    for col_idx, header in enumerate(headers, start=1):
        sheet.cell(row=header_row, column=col_idx, value=header)
    row += 1
    start_row = row

    for region_name, row_data in sorted_df.iterrows():
        rev = float(row_data["total_revenue"])
        qty = float(row_data["total_quantity_sold"])
        share = (rev / total_revenue) if total_revenue != 0.0 else 0.0

        sheet.cell(
            row=row,
            column=1,
            value=sanitize_excel_value(str(region_name)),
        )
        sheet.cell(row=row, column=2, value=qty)
        sheet.cell(row=row, column=3, value=rev)
        sheet.cell(row=row, column=4, value=share)
        row += 1

    bounds = TableBounds(
        sheet_name=sheet_name,
        header_row=header_row,
        start_row=start_row,
        end_row=row - 1,
        col_map=col_map,
    )
    style_data_table(
        sheet,
        bounds,
        table_name="RegionTable",
        currency_symbol=currency_symbol,
        currency_cols={3},
        percent_cols={4},
        int_cols={2},
        left_align_cols={1},
    )

    _add_single_series_bar_chart(
        sheet,
        bounds,
        chart_type="bar",
        title_text="Revenue by Region",
        category_col=1,
        value_col=3,
        x_axis_title="Region",
        y_axis_title=currency_header("Revenue", currency_symbol),
        anchor=f"A{bounds.end_row + 2}",
        color=CHART_BLUE,
    )

    autosize_columns(sheet, min_width=13, max_width=45)
    configure_print_layout(sheet, freeze_cell=f"A{header_row + 1}", landscape=True)
    return bounds


def build_by_payment_method_sheet(
    workbook: Workbook,
    results: dict,
    *,
    currency_symbol: str = "EGP",
) -> TableBounds:
    """Build 'By Payment Method' sheet with Revenue Share % and Revenue bar chart."""
    sheet_name = "By Payment Method"
    sheet = workbook.create_sheet(sheet_name)
    sheet.sheet_properties.tabColor = SECONDARY_BLUE

    df = results.get("by_payment_method")
    subtitle = "Payment Channel Revenue, Order Count & Share Breakdown"
    if not isinstance(df, pd.DataFrame) or df.empty:
        return _write_empty_placeholder(
            sheet,
            title="SALES BY PAYMENT METHOD",
            subtitle=subtitle,
            sheet_name=sheet_name,
        )

    sorted_df = df.sort_values("total_revenue", ascending=False)
    total_revenue = float(sorted_df["total_revenue"].sum())
    total_orders = (
        int(sorted_df["total_orders"].sum())
        if "total_orders" in sorted_df.columns
        else int(results.get("total_orders", 0))
    )
    curr_fmt = currency_format(currency_symbol)

    rev_header = currency_header("Total Revenue", currency_symbol)
    headers = [
        "Payment Method",
        "Quantity Sold",
        rev_header,
        "Total Orders",
        "Revenue Share %",
    ]
    table_cols = len(headers)

    row = create_sheet_header(
        sheet,
        title="SALES BY PAYMENT METHOD",
        subtitle=subtitle,
        max_col=table_cols,
    )
    row = _write_mini_summary_strip(
        sheet,
        row,
        [
            ("Methods", len(sorted_df), INTEGER_FORMAT),
            ("Total Orders", total_orders, INTEGER_FORMAT),
            ("Total Revenue", total_revenue, curr_fmt),
        ],
        max_col=table_cols,
    )
    header_row = row
    col_map = {h: idx for idx, h in enumerate(headers, start=1)}
    for col_idx, header in enumerate(headers, start=1):
        sheet.cell(row=header_row, column=col_idx, value=header)
    row += 1
    start_row = row

    for method_name, row_data in sorted_df.iterrows():
        rev = float(row_data["total_revenue"])
        qty = float(row_data["total_quantity_sold"])
        orders = (
            int(row_data["total_orders"])
            if "total_orders" in sorted_df.columns
            else 0
        )
        share = (rev / total_revenue) if total_revenue != 0.0 else 0.0

        sheet.cell(
            row=row,
            column=1,
            value=sanitize_excel_value(str(method_name)),
        )
        sheet.cell(row=row, column=2, value=qty)
        sheet.cell(row=row, column=3, value=rev)
        sheet.cell(row=row, column=4, value=orders)
        sheet.cell(row=row, column=5, value=share)
        row += 1

    bounds = TableBounds(
        sheet_name=sheet_name,
        header_row=header_row,
        start_row=start_row,
        end_row=row - 1,
        col_map=col_map,
    )
    style_data_table(
        sheet,
        bounds,
        table_name="PaymentMethodTable",
        currency_symbol=currency_symbol,
        currency_cols={3},
        percent_cols={5},
        int_cols={2, 4},
        left_align_cols={1},
    )

    # Revenue by Payment Method chart (complements Dashboard's Orders chart).
    _add_single_series_bar_chart(
        sheet,
        bounds,
        chart_type="col",
        title_text="Revenue by Payment Method",
        category_col=1,
        value_col=3,
        x_axis_title="Payment Method",
        y_axis_title=currency_header("Revenue", currency_symbol),
        anchor=f"A{bounds.end_row + 2}",
        color=CHART_NAVY,
    )

    autosize_columns(sheet, min_width=13, max_width=45)
    # Keep header column letters clean for reference.
    _ = get_column_letter(bounds.max_col)
    configure_print_layout(sheet, freeze_cell=f"A{header_row + 1}", landscape=True)
    return bounds
