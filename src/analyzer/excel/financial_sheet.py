"""Financial KPIs worksheet builder with KPI cards, banners, tables, and conditional formatting."""

import math

import pandas as pd
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.workbook.workbook import Workbook
from openpyxl.worksheet.pagebreak import Break

from analyzer.excel.layout import TableBounds, autosize_columns
from analyzer.excel.security import sanitize_excel_value
from analyzer.excel.styles import (
    CHART_BLUE,
    CHART_GREEN,
    CHART_NAVY,
    CHART_TEAL,
    FONT_FAMILY,
    INTEGER_FORMAT,
    NEGATIVE_BG,
    NEGATIVE_TEXT,
    PERCENT_FORMAT,
    POSITIVE_BG,
    POSITIVE_TEXT,
    PRIMARY_NAVY,
    SECONDARY_BLUE,
    TEXT_DARK,
    TEXT_MUTED,
    WARNING_BG,
    WARNING_TEXT,
    ZEBRA_ALT,
    ZEBRA_WHITE,
    configure_print_layout,
    create_sheet_header,
    currency_format,
    currency_header,
    style_data_table,
    style_kpi_card,
    style_section_header,
    thin_border,
)


def _add_growth_conditional_formatting(
    sheet,
    bounds: TableBounds,
    col_indices: list[int],
) -> None:
    """Apply ISNUMBER()-guarded positive/negative rules so 'N/A' cells are never styled."""
    if not bounds.has_data:
        return

    pos_fill = PatternFill("solid", fgColor=POSITIVE_BG)
    pos_font = Font(name=FONT_FAMILY, size=10, bold=True, color=POSITIVE_TEXT)
    neg_fill = PatternFill("solid", fgColor=NEGATIVE_BG)
    neg_font = Font(name=FONT_FAMILY, size=10, bold=True, color=NEGATIVE_TEXT)

    for col_idx in col_indices:
        col_letter = get_column_letter(col_idx)
        cell_range = f"{col_letter}{bounds.start_row}:{col_letter}{bounds.end_row}"
        top_cell = f"{col_letter}{bounds.start_row}"

        sheet.conditional_formatting.add(
            cell_range,
            FormulaRule(
                formula=[f"AND(ISNUMBER({top_cell}),{top_cell}>0)"],
                fill=pos_fill,
                font=pos_font,
            ),
        )
        sheet.conditional_formatting.add(
            cell_range,
            FormulaRule(
                formula=[f"AND(ISNUMBER({top_cell}),{top_cell}<0)"],
                fill=neg_fill,
                font=neg_font,
            ),
        )


def build_financial_kpis_sheet(
    workbook: Workbook,
    results: dict,
    *,
    currency_symbol: str = "EGP",
) -> TableBounds | None:
    """
    Build the 'Financial KPIs' sheet using a hybrid layout:
    - 5 top KPI cards
    - Full-width wrapped Cost Data Status / Warning banner
    - Section 1: Financial Overview metrics
    - Section 2: Period-over-Period Growth (Excel Table + ISNUMBER conditional formatting)
    - Section 3: Product Profitability (Excel Table)

    Returns TableBounds for ProductProfitabilityTable if created, else None.
    """
    sheet = workbook.create_sheet("Financial KPIs")
    sheet.sheet_properties.tabColor = POSITIVE_TEXT

    max_banner_cols = 10  # A:J for 5 two-column KPI cards
    curr_fmt = currency_format(currency_symbol)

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
        "unlinked_revenue": results.get("unlinked_revenue", 0.0),
        "has_cost_column": results.get("has_cost_column", False),
        "has_cost_data": results.get("has_cost_data", False),
        "cost_warning": results.get("cost_warning"),
    }
    growth = results.get("growth_rates") or {}
    has_cost_column = bool(financial_kpis.get("has_cost_column", False))
    cost_warning = financial_kpis.get("cost_warning")

    known_cost = financial_kpis.get("known_cost", financial_kpis.get("total_cost"))
    known_profit = financial_kpis.get(
        "known_profit", financial_kpis.get("net_profit")
    )
    known_margin_pct = financial_kpis.get("known_profit_margin_pct")
    if known_margin_pct is None:
        known_margin_pct = financial_kpis.get("profit_margin_pct")

    row = create_sheet_header(
        sheet,
        title="FINANCIAL KPIs & PROFITABILITY",
        subtitle=f"Known-Cost Financial Analysis  |  Currency: {currency_symbol}",
        max_col=max_banner_cols,
    )

    # Top row: 5 clean KPI cards across A:J (2 columns per card).
    cards = [
        (1, 2, "TOTAL REVENUE", financial_kpis.get("total_revenue"), CHART_GREEN, curr_fmt),
        (3, 4, "KNOWN COST", known_cost, CHART_NAVY, curr_fmt),
        (5, 6, "KNOWN PROFIT", known_profit, CHART_BLUE, curr_fmt),
        (
            7,
            8,
            "KNOWN PROFIT MARGIN",
            (known_margin_pct / 100.0) if known_margin_pct is not None else None,
            CHART_TEAL,
            PERCENT_FORMAT,
        ),
        (
            9,
            10,
            "AVG ORDER VALUE",
            financial_kpis.get("average_order_value"),
            SECONDARY_BLUE,
            curr_fmt,
        ),
    ]
    for s_col, e_col, label, val, color, num_fmt in cards:
        style_kpi_card(
            sheet,
            start_col=s_col,
            end_col=e_col,
            top_row=row,
            label=label,
            value=val,
            accent_color=color,
            number_format=num_fmt,
            value_font_size=14,
        )

    row += 4

    # Full-width wrapped Status / Warning Banner across A:J.
    if cost_warning:
        banner_text = str(cost_warning)
        banner_fg = WARNING_TEXT
        banner_bg = WARNING_BG
    elif has_cost_column:
        rec_cov = financial_kpis.get("record_coverage_pct", 100.0)
        rev_cov = financial_kpis.get("revenue_coverage_pct", 100.0)
        banner_text = (
            f"Complete Cost Coverage: {rec_cov:.2f}% of records and "
            f"{rev_cov:.2f}% of revenue have valid known costs "
            "(0 missing, 0 invalid)."
        )
        banner_fg = POSITIVE_TEXT
        banner_bg = POSITIVE_BG
    else:
        banner_text = (
            "No cost column provided — cost, profit, and margin metrics are N/A."
        )
        banner_fg = TEXT_MUTED
        banner_bg = ZEBRA_ALT

    end_letter = get_column_letter(max_banner_cols)
    sheet.merge_cells(f"A{row}:{end_letter}{row}")
    banner_cell = sheet.cell(
        row=row,
        column=1,
        value=sanitize_excel_value(banner_text),
    )
    banner_cell.font = Font(
        name=FONT_FAMILY,
        size=10,
        bold=True,
        color=banner_fg,
    )
    banner_cell.fill = PatternFill("solid", fgColor=banner_bg)
    banner_cell.alignment = Alignment(
        horizontal="left",
        vertical="center",
        wrap_text=True,
        indent=1,
    )
    banner_border = thin_border(banner_fg if cost_warning else "D9E2EC")
    for c in range(1, max_banner_cols + 1):
        sheet.cell(row=row, column=c).border = banner_border

    wrapped_lines = max(1, math.ceil(len(banner_text) / 105))
    sheet.row_dimensions[row].height = max(26, wrapped_lines * 18 + 8)
    row += 2

    # Section 1: Structured Financial Overview table.
    style_section_header(sheet, row, "SECTION 1 — FINANCIAL OVERVIEW", max_col=2)
    row += 1

    sheet.cell(row=row, column=1, value="Metric")
    sheet.cell(row=row, column=2, value="Value")
    for c in (1, 2):
        hcell = sheet.cell(row=row, column=c)
        hcell.font = Font(name=FONT_FAMILY, size=10, bold=True, color="FFFFFF")
        hcell.fill = PatternFill("solid", fgColor=PRIMARY_NAVY)
        hcell.alignment = Alignment(horizontal="center", vertical="center")
        hcell.border = thin_border()
    sheet.row_dimensions[row].height = 22
    row += 1

    geom_growth = growth.get("geometric_mean_period_growth_pct")
    kpi_rows = [
        (
            currency_header("Total Revenue", currency_symbol),
            financial_kpis.get("total_revenue"),
            curr_fmt,
        ),
        (
            currency_header("Known Revenue", currency_symbol),
            financial_kpis.get("known_revenue") if has_cost_column else None,
            curr_fmt,
        ),
        (
            currency_header("Known Cost", currency_symbol),
            known_cost,
            curr_fmt,
        ),
        (
            currency_header("Known Profit", currency_symbol),
            known_profit,
            curr_fmt,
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
            INTEGER_FORMAT,
        ),
        (
            "Invalid Cost Records",
            int(financial_kpis.get("invalid_cost_records", 0))
            if has_cost_column
            else None,
            INTEGER_FORMAT,
        ),
        (
            currency_header("Average Order Value", currency_symbol),
            financial_kpis.get("average_order_value"),
            curr_fmt,
        ),
        (
            currency_header("Unlinked Revenue", currency_symbol),
            financial_kpis.get("unlinked_revenue", 0.0),
            curr_fmt,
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
            "Geometric Mean Period Growth (%)",
            (geom_growth / 100.0) if geom_growth is not None else None,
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

    border = thin_border()
    for idx, (label, value, num_fmt) in enumerate(kpi_rows):
        row_fill = PatternFill(
            "solid", fgColor=ZEBRA_WHITE if idx % 2 == 0 else ZEBRA_ALT
        )
        lbl_cell = sheet.cell(row=row, column=1, value=label)
        lbl_cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=TEXT_DARK)
        lbl_cell.fill = row_fill
        lbl_cell.alignment = Alignment(horizontal="left", vertical="center")
        lbl_cell.border = border

        val_cell = sheet.cell(
            row=row,
            column=2,
            value="N/A" if value is None else value,
        )
        val_cell.font = Font(
            name=FONT_FAMILY,
            size=10,
            color=TEXT_MUTED if value is None else TEXT_DARK,
        )
        val_cell.fill = row_fill
        val_cell.alignment = Alignment(horizontal="center", vertical="center")
        val_cell.border = border
        if value is not None and num_fmt is not None:
            val_cell.number_format = num_fmt

        sheet.row_dimensions[row].height = 20
        row += 1

    # Section 2: Period-over-Period Growth (independent Excel Table + ISNUMBER CF).
    has_period_section = False
    period_summary = growth.get("period_summary")
    if isinstance(period_summary, pd.DataFrame) and not period_summary.empty:
        has_period_section = True
        row += 1
        has_profit_cols = (
            "known_profit" in period_summary.columns
            or "net_profit" in period_summary.columns
        )
        headers = [
            "Period",
            currency_header("Revenue", currency_symbol),
            "Revenue Growth (%)",
        ]
        if has_profit_cols:
            headers.extend([
                currency_header("Known Cost", currency_symbol),
                currency_header("Known Profit", currency_symbol),
                "Profit Growth (%)",
            ])

        style_section_header(
            sheet,
            row,
            "SECTION 2 — PERIOD-OVER-PERIOD GROWTH",
            max_col=len(headers),
        )
        row += 1

        header_row = row
        col_map = {h: idx for idx, h in enumerate(headers, start=1)}
        for col_idx, header in enumerate(headers, start=1):
            sheet.cell(row=header_row, column=col_idx, value=header)
        row += 1
        start_row = row

        for _, row_data in period_summary.iterrows():
            sheet.cell(
                row=row,
                column=1,
                value=sanitize_excel_value(str(row_data["period"])),
            )
            rev_val = row_data["revenue"]
            sheet.cell(
                row=row,
                column=2,
                value="N/A" if pd.isna(rev_val) else float(rev_val),
            )
            rev_growth = row_data["revenue_growth_pct"]
            sheet.cell(
                row=row,
                column=3,
                value=(
                    "N/A"
                    if pd.isna(rev_growth)
                    else float(rev_growth) / 100.0
                ),
            )

            if has_profit_cols:
                cost_key = (
                    "known_cost"
                    if "known_cost" in period_summary.columns
                    else "cost"
                )
                profit_key = (
                    "known_profit"
                    if "known_profit" in period_summary.columns
                    else "net_profit"
                )
                c_val = row_data[cost_key]
                p_val = row_data[profit_key]
                pg_val = row_data["profit_growth_pct"]

                sheet.cell(
                    row=row,
                    column=4,
                    value="N/A" if pd.isna(c_val) else float(c_val),
                )
                sheet.cell(
                    row=row,
                    column=5,
                    value="N/A" if pd.isna(p_val) else float(p_val),
                )
                sheet.cell(
                    row=row,
                    column=6,
                    value="N/A" if pd.isna(pg_val) else float(pg_val) / 100.0,
                )

            row += 1

        period_bounds = TableBounds(
            sheet_name="Financial KPIs",
            header_row=header_row,
            start_row=start_row,
            end_row=row - 1,
            col_map=col_map,
        )
        style_data_table(
            sheet,
            period_bounds,
            table_name="PeriodGrowthTable",
            currency_symbol=currency_symbol,
            currency_cols={2, 4, 5} if has_profit_cols else {2},
            percent_cols={3, 6} if has_profit_cols else {3},
            left_align_cols={1},
        )
        _add_growth_conditional_formatting(
            sheet,
            period_bounds,
            col_indices=[3, 6] if has_profit_cols else [3],
        )

    # Section 3: Product Profitability (independent Excel Table).
    product_profit_bounds: TableBounds | None = None
    by_product = results.get("by_product")
    required_profit_cols = {
        "known_revenue",
        "known_cost",
        "known_profit",
        "known_profit_margin_pct",
        "record_coverage_pct",
        "revenue_coverage_pct",
    }
    if (
        isinstance(by_product, pd.DataFrame)
        and not by_product.empty
        and required_profit_cols.issubset(by_product.columns)
    ):
        row += 1
        if has_period_section:
            sheet.row_breaks.append(Break(id=row - 1))
        profit_headers = [
            "Product",
            currency_header("Total Revenue", currency_symbol),
            currency_header("Known Revenue", currency_symbol),
            currency_header("Known Cost", currency_symbol),
            currency_header("Known Profit", currency_symbol),
            "Known Profit Margin (%)",
            "Record Coverage (%)",
            "Revenue Coverage (%)",
        ]
        style_section_header(
            sheet,
            row,
            "SECTION 3 — PRODUCT PROFITABILITY (KNOWN-COST BASIS)",
            max_col=len(profit_headers),
        )
        row += 1

        header_row = row
        col_map = {h: idx for idx, h in enumerate(profit_headers, start=1)}
        for col_idx, header in enumerate(profit_headers, start=1):
            sheet.cell(row=header_row, column=col_idx, value=header)
        row += 1
        start_row = row

        for product_name, row_data in by_product.iterrows():
            sheet.cell(
                row=row,
                column=1,
                value=sanitize_excel_value(str(product_name)),
            )
            for col_idx, col_key in (
                (2, "total_revenue"),
                (3, "known_revenue"),
                (4, "known_cost"),
                (5, "known_profit"),
            ):
                raw_val = row_data[col_key]
                sheet.cell(
                    row=row,
                    column=col_idx,
                    value="N/A" if pd.isna(raw_val) else float(raw_val),
                )
            for col_idx, col_key in (
                (6, "known_profit_margin_pct"),
                (7, "record_coverage_pct"),
                (8, "revenue_coverage_pct"),
            ):
                pct_val = row_data[col_key]
                sheet.cell(
                    row=row,
                    column=col_idx,
                    value="N/A" if pd.isna(pct_val) else float(pct_val) / 100.0,
                )
            row += 1

        product_profit_bounds = TableBounds(
            sheet_name="Financial KPIs",
            header_row=header_row,
            start_row=start_row,
            end_row=row - 1,
            col_map=col_map,
        )
        style_data_table(
            sheet,
            product_profit_bounds,
            table_name="ProductProfitabilityTable",
            currency_symbol=currency_symbol,
            currency_cols={2, 3, 4, 5},
            percent_cols={6, 7, 8},
            left_align_cols={1},
        )

    autosize_columns(sheet, min_width=13, max_width=45)
    configure_print_layout(sheet, freeze_cell="A4", landscape=True)
    return product_profit_bounds
