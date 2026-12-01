"""Executive Summary dashboard builder driven dynamically by TableBounds."""

import math
from datetime import UTC, datetime

import pandas as pd
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.workbook.workbook import Workbook

from analyzer.excel.layout import TableBounds
from analyzer.excel.security import sanitize_excel_value
from analyzer.excel.styles import (
    AXIS_NUMBER_FORMAT,
    CARD_BG,
    CHART_BLUE,
    CHART_GREEN,
    CHART_NAVY,
    FONT_FAMILY,
    GRID_GRAY,
    INTEGER_FORMAT,
    PRIMARY_NAVY,
    TEXT_DARK,
    TEXT_MUTED,
    ZEBRA_ALT,
    ZEBRA_WHITE,
    chart_rich_text,
    chart_title,
    configure_print_layout,
    create_sheet_header,
    currency_format,
    currency_header,
    style_kpi_card,
    style_section_header,
    thin_border,
)

DASHBOARD_CHART_WIDTH_CM = 15.2
DASHBOARD_CHART_HEIGHT_CM = 8.0


def _nice_axis_scale(max_val: float) -> tuple[float, float] | None:
    """Compute a clean (axis_max, major_unit) with ~18% top headroom for data labels."""
    if not math.isfinite(max_val) or max_val <= 0:
        return None
    target_max = max_val * 1.18
    raw_step = target_max / 5.0
    magnitude = 10.0 ** math.floor(math.log10(raw_step))
    residual = raw_step / magnitude
    if residual <= 1.0:
        nice_mult = 1.0
    elif residual <= 2.0:
        nice_mult = 2.0
    elif residual <= 2.5:
        nice_mult = 2.5
    elif residual <= 3.0:
        nice_mult = 3.0
    elif residual <= 5.0:
        nice_mult = 5.0
    else:
        nice_mult = 10.0
    step = nice_mult * magnitude
    if max_val >= 3 and max_val == math.floor(max_val) and step < 1.0:
        step = 1.0
    axis_max = math.ceil(target_max / step) * step
    return axis_max, step


def _build_executive_insights(
    results: dict,
    currency_symbol: str,
) -> list[str]:
    """Derive 3-4 deterministic, factual insights strictly from analysis results."""
    insights: list[str] = []
    total_revenue = float(results.get("total_revenue", 0.0))

    by_product = results.get("by_product")
    if isinstance(by_product, pd.DataFrame) and not by_product.empty:
        top_rev_prod = str(by_product["total_revenue"].idxmax())
        top_rev_val = float(by_product.loc[top_rev_prod, "total_revenue"])
        rev_share = (
            (top_rev_val / total_revenue) * 100.0
            if total_revenue != 0.0
            else 0.0
        )
        insights.append(
            f"Top Revenue Product: {top_rev_prod} — "
            f"{top_rev_val:,.2f} {currency_symbol} ({rev_share:.1f}% of total revenue)."
        )

        top_qty_prod = str(by_product["total_quantity_sold"].idxmax())
        top_qty_val = float(by_product.loc[top_qty_prod, "total_quantity_sold"])
        insights.append(
            f"Highest Volume Product: {top_qty_prod} — "
            f"{top_qty_val:,.0f} units sold."
        )

    by_region = results.get("by_region")
    if isinstance(by_region, pd.DataFrame) and not by_region.empty:
        top_reg = str(by_region["total_revenue"].idxmax())
        top_reg_val = float(by_region.loc[top_reg, "total_revenue"])
        reg_share = (
            (top_reg_val / total_revenue) * 100.0
            if total_revenue != 0.0
            else 0.0
        )
        insights.append(
            f"Top Region: {top_reg} — "
            f"{top_reg_val:,.2f} {currency_symbol} ({reg_share:.1f}% of total revenue)."
        )

    kpis = results.get("financial_kpis") or {}
    known_margin = results.get(
        "known_profit_margin_pct",
        kpis.get("known_profit_margin_pct", results.get("profit_margin_pct")),
    )
    known_profit = results.get(
        "known_profit",
        kpis.get("known_profit", results.get("net_profit")),
    )
    is_partial = bool(
        results.get("is_partial_cost_data", kpis.get("is_partial_cost_data", False))
    )
    rev_cov = float(
        results.get("revenue_coverage_pct", kpis.get("revenue_coverage_pct", 0.0))
    )

    if known_margin is not None and known_profit is not None:
        if is_partial:
            insights.append(
                f"Known Profit Margin: {known_margin:.2f}% "
                f"(Known Profit: {known_profit:,.2f} {currency_symbol}; "
                f"partial cost coverage: {rev_cov:.1f}% of revenue — "
                "does not represent total business profit)."
            )
        else:
            insights.append(
                f"Known Profit Margin: {known_margin:.2f}% "
                f"(Known Profit: {known_profit:,.2f} {currency_symbol}, "
                "100.0% cost coverage)."
            )
    else:
        insights.append(
            "Profitability: N/A (valid cost data unavailable for margin calculation)."
        )

    return insights[:4]


def build_summary_dashboard(
    workbook: Workbook,
    results: dict,
    detail_bounds: dict[str, TableBounds],
    *,
    currency_symbol: str = "EGP",
    metadata: dict | None = None,
    cleaning_report: dict | None = None,
) -> None:
    """Create the executive 'Summary' dashboard worksheet at index 0."""
    sheet = workbook.create_sheet("Summary", 0)
    sheet.sheet_properties.tabColor = PRIMARY_NAVY
    curr_fmt = currency_format(currency_symbol)
    rev_header = currency_header("Total Revenue", currency_symbol)

    row = create_sheet_header(
        sheet,
        title="SALES PERFORMANCE DASHBOARD",
        subtitle=f"BUSINESS DATA ANALYZER  |  EXECUTIVE SALES OVERVIEW ({currency_symbol})",
        max_col=12,
    )

    # 3 Core KPI cards across A:L (4 columns each).
    style_kpi_card(
        sheet,
        start_col=1,
        end_col=4,
        top_row=row,
        label="TOTAL REVENUE",
        value=results.get("total_revenue", 0.0),
        accent_color=CHART_GREEN,
        number_format=curr_fmt,
        value_font_size=20,
    )
    style_kpi_card(
        sheet,
        start_col=5,
        end_col=8,
        top_row=row,
        label="QUANTITY SOLD",
        value=results.get("total_quantity_sold", 0),
        accent_color=CHART_BLUE,
        number_format=INTEGER_FORMAT,
        value_font_size=20,
    )
    style_kpi_card(
        sheet,
        start_col=9,
        end_col=12,
        top_row=row,
        label="TOTAL ORDERS",
        value=results.get("total_orders", 0),
        accent_color=CHART_NAVY,
        number_format=INTEGER_FORMAT,
        value_font_size=20,
    )
    row += 4

    # Deterministic Executive Insights box.
    insights = _build_executive_insights(results, currency_symbol)
    style_section_header(sheet, row, "EXECUTIVE INSIGHTS", max_col=12)
    row += 1

    border = thin_border()
    for idx, text in enumerate(insights):
        sheet.merge_cells(f"A{row}:L{row}")
        cell = sheet.cell(
            row=row,
            column=1,
            value=sanitize_excel_value(f"•  {text}"),
        )
        cell.font = Font(name=FONT_FAMILY, size=10, color=TEXT_DARK)
        cell.fill = PatternFill(
            "solid", fgColor=ZEBRA_WHITE if idx % 2 == 0 else ZEBRA_ALT
        )
        cell.alignment = Alignment(
            horizontal="left",
            vertical="center",
            wrap_text=True,
            indent=1,
        )
        for c in range(1, 13):
            sheet.cell(row=row, column=c).border = border
        sheet.row_dimensions[row].height = 20
        row += 1

    chart_top_row = row + 1

    def add_dashboard_chart(
        sheet_key: str,
        title_text: str,
        column_name: str,
        anchor: str,
        color: str,
        y_axis_title: str,
    ) -> None:
        bounds = detail_bounds.get(sheet_key)
        if bounds is None or not bounds.has_data:
            return
        if column_name not in bounds.col_map:
            return

        source_sheet = workbook[bounds.sheet_name]
        data_col = bounds.column_index(column_name)

        chart = BarChart()
        chart.type = "col"
        chart.style = 10
        chart.title = chart_title(title_text, size=1300, color=PRIMARY_NAVY)
        chart.legend = None
        chart.gapWidth = 60
        chart.height = DASHBOARD_CHART_HEIGHT_CM
        chart.width = DASHBOARD_CHART_WIDTH_CM

        x_header = str(source_sheet.cell(row=bounds.header_row, column=1).value or "")
        chart.x_axis.title = chart_title(x_header, size=1000, color=TEXT_DARK)
        chart.y_axis.title = chart_title(y_axis_title, size=1000, color=TEXT_DARK)
        chart.x_axis.txPr = chart_rich_text(900)
        chart.y_axis.txPr = chart_rich_text(900)
        chart.x_axis.delete = False
        chart.y_axis.delete = False

        chart.y_axis.number_format = AXIS_NUMBER_FORMAT
        chart.y_axis.scaling.min = 0
        numeric_vals = [
            float(v)
            for r in range(bounds.start_row, bounds.end_row + 1)
            if isinstance(
                (v := source_sheet.cell(row=r, column=data_col).value),
                (int, float),
            )
            and not isinstance(v, bool)
        ]
        if numeric_vals:
            scale = _nice_axis_scale(max(numeric_vals))
            if scale is not None:
                chart.y_axis.scaling.max, chart.y_axis.majorUnit = scale
        chart.y_axis.majorGridlines.spPr = GraphicalProperties(
            ln=LineProperties(solidFill=GRID_GRAY)
        )

        data_ref = Reference(
            source_sheet,
            min_col=data_col,
            min_row=bounds.header_row,
            max_row=bounds.end_row,
        )
        cat_ref = Reference(
            source_sheet,
            min_col=1,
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
        labels.numFmt = AXIS_NUMBER_FORMAT
        labels.txPr = chart_rich_text(850, bold=True)
        series.dLbls = labels

        sheet.add_chart(chart, anchor)

    # First chart row: Revenue by Product (left) & Revenue by Region (right).
    add_dashboard_chart(
        "By Product",
        "Revenue by Product",
        rev_header,
        f"A{chart_top_row}",
        CHART_GREEN,
        currency_header("Revenue", currency_symbol),
    )
    add_dashboard_chart(
        "By Region",
        "Revenue by Region",
        rev_header,
        f"G{chart_top_row}",
        CHART_BLUE,
        currency_header("Revenue", currency_symbol),
    )

    # Second chart row: Orders by Payment Method centered underneath.
    second_chart_row = chart_top_row + 17
    add_dashboard_chart(
        "By Payment Method",
        "Orders by Payment Method",
        "Total Orders",
        f"D{second_chart_row}",
        CHART_NAVY,
        "Number of Orders",
    )

    # Compact Report Metadata & Data Quality footer block below charts.
    footer_row = second_chart_row + 17
    style_section_header(
        sheet, footer_row, "REPORT METADATA & DATA QUALITY", max_col=12
    )
    footer_row += 1

    source_name = (
        str(metadata.get("source"))
        if metadata and metadata.get("source")
        else "N/A"
    )
    generated_at = datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")
    kpis = results.get("financial_kpis") or {}
    has_cost_col = bool(
        results.get("has_cost_column", kpis.get("has_cost_column", False))
    )
    rec_cov = float(
        results.get("record_coverage_pct", kpis.get("record_coverage_pct", 0.0))
    )
    cost_status = (
        f"{rec_cov:.1f}% record coverage"
        if has_cost_col
        else "No cost column"
    )

    footer_items: list[tuple[str, str]] = [
        ("Source", sanitize_excel_value(source_name)),
        ("Generated", generated_at),
        ("Cost Coverage", cost_status),
    ]
    if cleaning_report is not None:
        footer_items.extend([
            (
                "Rows (Valid / Removed)",
                f"{cleaning_report.get('final_rows', 0)} / "
                f"{cleaning_report.get('rows_removed', 0)}",
            ),
            (
                "Outliers Flagged/Detected",
                str(cleaning_report.get("total_outlier_rows", 0)),
            ),
            (
                "Potential Returns Quarantined",
                str(cleaning_report.get("potential_returns_count", 0)),
            ),
        ])

    for i in range(0, len(footer_items), 3):
        chunk = footer_items[i : i + 3]
        max_lines = 1
        for j, (lbl, val) in enumerate(chunk):
            c_start = j * 4 + 1
            sheet.merge_cells(
                start_row=footer_row,
                start_column=c_start,
                end_row=footer_row,
                end_column=c_start + 1,
            )
            sheet.merge_cells(
                start_row=footer_row,
                start_column=c_start + 2,
                end_row=footer_row,
                end_column=c_start + 3,
            )
            lcell = sheet.cell(row=footer_row, column=c_start, value=lbl)
            lcell.font = Font(
                name=FONT_FAMILY, size=9, bold=True, color=TEXT_MUTED
            )
            lcell.fill = PatternFill("solid", fgColor=ZEBRA_ALT)
            lcell.alignment = Alignment(horizontal="left", vertical="center")

            vcell = sheet.cell(row=footer_row, column=c_start + 2, value=val)
            vcell.font = Font(name=FONT_FAMILY, size=9, color=TEXT_DARK)
            vcell.fill = PatternFill("solid", fgColor=CARD_BG)
            vcell.alignment = Alignment(
                horizontal="left", vertical="center", wrap_text=True
            )
            val_lines = max(1, math.ceil(len(str(val)) / 26))
            if val_lines > max_lines:
                max_lines = val_lines

            for c in range(c_start, c_start + 4):
                sheet.cell(row=footer_row, column=c).border = border
        sheet.row_dimensions[footer_row].height = max(20, max_lines * 14 + 6)
        footer_row += 1

    # Fixed 12-column dashboard grid (width 14 each => 6 cols per chart, <= 45).
    for col_idx in range(1, 13):
        sheet.column_dimensions[get_column_letter(col_idx)].width = 14

    configure_print_layout(
        sheet, freeze_cell="A4", landscape=True, fit_to_height=1
    )
