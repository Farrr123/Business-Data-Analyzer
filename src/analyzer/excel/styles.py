"""Unified Excel Design System: colors, typography, number formats, and helpers."""

from typing import Any

from openpyxl.chart.text import RichText, Text
from openpyxl.chart.title import Title
from openpyxl.drawing.text import (
    CharacterProperties,
    Paragraph,
    ParagraphProperties,
    RegularTextRun,
)
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.filters import AutoFilter, FilterColumn
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.worksheet import Worksheet

from analyzer.excel.layout import TableBounds
from analyzer.excel.security import sanitize_excel_value

# Unified Visual Identity Palette
PRIMARY_NAVY = "1B2A4A"
SECONDARY_BLUE = "2E6B9E"
POSITIVE_TEXT = "1E8449"
POSITIVE_BG = "E8F8F0"
NEGATIVE_TEXT = "B03A2E"
NEGATIVE_BG = "FDEDEC"
WARNING_TEXT = "7D6608"
WARNING_BG = "FEF9E7"
ZEBRA_WHITE = "FFFFFF"
ZEBRA_ALT = "F4F7FA"
BORDER_LIGHT = "D9E2EC"
CARD_BG = "F8FAFC"
TEXT_DARK = "1F2933"
TEXT_MUTED = "52606D"
WHITE = "FFFFFF"
GRID_GRAY = "D9E2EC"

# Chart accent colors
CHART_GREEN = "1E8449"
CHART_BLUE = "2E6B9E"
CHART_NAVY = "1B2A4A"
CHART_TEAL = "2C7A7B"

FONT_FAMILY = "Arial"
INTEGER_FORMAT = "#,##0"
PERCENT_FORMAT = "0.00%"
AXIS_NUMBER_FORMAT = "#,##0"


def currency_format(currency_symbol: str = "EGP") -> str:
    """Return an Excel currency number format parameterized by currency symbol."""
    safe_symbol = currency_symbol.replace('"', "").strip() or "EGP"
    return f'#,##0.00 "{safe_symbol}"'


def currency_header(label: str, currency_symbol: str = "EGP") -> str:
    """Format a column or metric label with the configured currency symbol."""
    safe_symbol = currency_symbol.strip() or "EGP"
    return f"{label} ({safe_symbol})"


def thin_border(color: str = BORDER_LIGHT) -> Border:
    """Return a clean light grid border for cards and data table cells."""
    side = Side(style="thin", color=color)
    return Border(left=side, right=side, top=side, bottom=side)


def chart_character_properties(
    size: int,
    *,
    bold: bool = False,
    color: str = TEXT_DARK,
) -> CharacterProperties:
    """Return chart text properties (size is in hundredths of a point)."""
    return CharacterProperties(sz=size, b=bold, solidFill=color)


def chart_rich_text(
    size: int,
    *,
    bold: bool = False,
    color: str = TEXT_DARK,
) -> RichText:
    """Return rich text formatting for chart axis ticks and data labels."""
    properties = chart_character_properties(size, bold=bold, color=color)
    return RichText(
        p=[
            Paragraph(
                pPr=ParagraphProperties(defRPr=properties),
                endParaRPr=properties,
            )
        ]
    )


def chart_title(
    text: str,
    size: int,
    *,
    bold: bool = True,
    color: str = PRIMARY_NAVY,
) -> Title:
    """Return a non-overlapping formatted chart or axis title."""
    properties = chart_character_properties(size, bold=bold, color=color)
    paragraph = Paragraph(
        pPr=ParagraphProperties(defRPr=properties),
        r=[RegularTextRun(rPr=properties, t=text)],
    )
    return Title(tx=Text(rich=RichText(p=[paragraph])), overlay=False)


def create_sheet_header(
    sheet: Worksheet,
    title: str,
    subtitle: str,
    max_col: int,
) -> int:
    """
    Create a unified Dark Navy sheet title banner (rows 1-2) and subtitle (row 3).

    Returns the next available content row (row 5).
    """
    end_letter = get_column_letter(max_col)
    sheet.merge_cells(f"A1:{end_letter}2")
    title_cell = sheet["A1"]
    title_cell.value = title
    title_cell.font = Font(
        name=FONT_FAMILY,
        size=18,
        bold=True,
        color=WHITE,
    )
    title_cell.fill = PatternFill("solid", fgColor=PRIMARY_NAVY)
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    sheet.row_dimensions[1].height = 26
    sheet.row_dimensions[2].height = 20

    sheet.merge_cells(f"A3:{end_letter}3")
    sub_cell = sheet["A3"]
    sub_cell.value = subtitle
    sub_cell.font = Font(
        name=FONT_FAMILY,
        size=10,
        italic=True,
        color=TEXT_MUTED,
    )
    sub_cell.alignment = Alignment(horizontal="center", vertical="center")
    sheet.row_dimensions[3].height = 18
    sheet.row_dimensions[4].height = 10

    return 5


def style_section_header(
    sheet: Worksheet,
    row: int,
    title: str,
    max_col: int,
) -> None:
    """Render a full-width Steel Blue section bar across columns 1..max_col."""
    end_letter = get_column_letter(max_col)
    if max_col > 1:
        sheet.merge_cells(f"A{row}:{end_letter}{row}")
    cell = sheet.cell(row=row, column=1, value=title)
    cell.font = Font(name=FONT_FAMILY, size=11, bold=True, color=WHITE)
    cell.fill = PatternFill("solid", fgColor=SECONDARY_BLUE)
    cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    sheet.row_dimensions[row].height = 22


def style_kpi_card(
    sheet: Worksheet,
    start_col: int,
    end_col: int,
    top_row: int,
    label: str,
    value: Any,
    accent_color: str,
    *,
    number_format: str | None = None,
    value_font_size: int = 16,
) -> None:
    """Create a merged KPI card (1 header row + 2 value rows) with clean borders."""
    start_letter = get_column_letter(start_col)
    end_letter = get_column_letter(end_col)

    header_range = f"{start_letter}{top_row}:{end_letter}{top_row}"
    value_range = f"{start_letter}{top_row + 1}:{end_letter}{top_row + 2}"
    sheet.merge_cells(header_range)
    sheet.merge_cells(value_range)

    header_cell = sheet.cell(row=top_row, column=start_col, value=label)
    header_cell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=WHITE)
    header_cell.fill = PatternFill("solid", fgColor=accent_color)
    header_cell.alignment = Alignment(horizontal="center", vertical="center")

    display_value = "N/A" if value is None else sanitize_excel_value(value)
    value_cell = sheet.cell(
        row=top_row + 1,
        column=start_col,
        value=display_value,
    )
    value_cell.font = Font(
        name=FONT_FAMILY,
        size=value_font_size,
        bold=True,
        color=TEXT_MUTED if display_value == "N/A" else TEXT_DARK,
    )
    value_cell.fill = PatternFill("solid", fgColor=CARD_BG)
    value_cell.alignment = Alignment(horizontal="center", vertical="center")
    if value is not None and number_format is not None:
        value_cell.number_format = number_format

    border = thin_border()
    for r in range(top_row, top_row + 3):
        for c in range(start_col, end_col + 1):
            sheet.cell(row=r, column=c).border = border

    sheet.row_dimensions[top_row].height = 22
    sheet.row_dimensions[top_row + 1].height = 22
    sheet.row_dimensions[top_row + 2].height = 20


def style_data_table(
    sheet: Worksheet,
    bounds: TableBounds,
    table_name: str,
    *,
    currency_symbol: str = "EGP",
    currency_cols: set[int] | None = None,
    percent_cols: set[int] | None = None,
    int_cols: set[int] | None = None,
    left_align_cols: set[int] | None = None,
    add_excel_table: bool = True,
) -> None:
    """
    Style a table header + zebra-striped data rows and optionally attach an
    OOXML Excel Table (using Table.autoFilter only, never sheet.auto_filter).
    """
    curr_cols = currency_cols or set()
    pct_cols = percent_cols or set()
    integer_cols = int_cols or set()
    left_cols = left_align_cols or {1}
    curr_fmt = currency_format(currency_symbol)
    border = thin_border()

    max_col = bounds.max_col
    for col in range(1, max_col + 1):
        hcell = sheet.cell(row=bounds.header_row, column=col)
        hcell.font = Font(name=FONT_FAMILY, size=10, bold=True, color=WHITE)
        hcell.fill = PatternFill("solid", fgColor=PRIMARY_NAVY)
        hcell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )
        hcell.border = border
    sheet.row_dimensions[bounds.header_row].height = 24

    for idx, row in enumerate(range(bounds.start_row, bounds.end_row + 1)):
        fill_color = ZEBRA_WHITE if idx % 2 == 0 else ZEBRA_ALT
        row_fill = PatternFill("solid", fgColor=fill_color)
        for col in range(1, max_col + 1):
            cell = sheet.cell(row=row, column=col)
            cell.font = Font(name=FONT_FAMILY, size=10, color=TEXT_DARK)
            cell.fill = row_fill
            cell.border = border
            cell.alignment = Alignment(
                horizontal="left" if col in left_cols else "center",
                vertical="center",
            )
            if isinstance(cell.value, (int, float)) and not isinstance(
                cell.value, bool
            ):
                if col in curr_cols:
                    cell.number_format = curr_fmt
                elif col in pct_cols:
                    cell.number_format = PERCENT_FORMAT
                elif col in integer_cols:
                    cell.number_format = INTEGER_FORMAT
        sheet.row_dimensions[row].height = 20

    if add_excel_table and bounds.has_data:
        table = Table(displayName=table_name, ref=bounds.ref)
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
                FilterColumn(colId=index, showButton=(index == 0))
                for index in range(max_col)
            ],
        )
        sheet.add_table(table)


def configure_print_layout(
    sheet: Worksheet,
    *,
    freeze_cell: str = "A4",
    landscape: bool = True,
    fit_to_height: int = 0,
) -> None:
    """Apply consistent gridline hiding, pane freeze, and fit-to-page setup."""
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = freeze_cell
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = fit_to_height
    sheet.page_setup.orientation = "landscape" if landscape else "portrait"
