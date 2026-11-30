"""Dynamic layout tracking (TableBounds) and Linux/LibreOffice-safe autosizing."""

import math
from dataclasses import dataclass, field
from typing import Any

from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet


@dataclass(slots=True)
class TableBounds:
    """Tracks dynamic coordinates and header-to-column mapping for a worksheet table."""

    sheet_name: str
    header_row: int
    start_row: int
    end_row: int
    col_map: dict[str, int] = field(default_factory=dict)

    @property
    def has_data(self) -> bool:
        """Return True if the table contains at least one data row."""
        return self.end_row >= self.start_row and bool(self.col_map)

    @property
    def max_col(self) -> int:
        """Return the rightmost 1-based column index of the table."""
        return max(self.col_map.values()) if self.col_map else 0

    @property
    def ref(self) -> str:
        """Return the A1-style range reference covering headers through the last row."""
        if self.max_col == 0:
            return f"A{self.header_row}:A{self.header_row}"
        end_col = get_column_letter(self.max_col)
        return f"A{self.header_row}:{end_col}{self.end_row}"

    def column_index(self, name: str) -> int:
        """Return the 1-based column index for a header name."""
        if name not in self.col_map:
            raise KeyError(
                f"Column '{name}' not found in table on sheet '{self.sheet_name}'."
            )
        return self.col_map[name]


def _estimate_display_length(value: Any, number_format: str | None) -> int:
    """Estimate rendered character width taking Excel number formats into account."""
    if value is None:
        return 0

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        fmt = number_format or ""
        if "%" in fmt:
            return len(f"{value * 100.0:.2f}%")
        if '"' in fmt:
            parts = fmt.split('"')
            symbol = parts[1] if len(parts) >= 2 else ""
            return len(f"{value:,.2f} {symbol}".strip())
        if "#,##0.00" in fmt:
            return len(f"{value:,.2f}")
        if "#,##0" in fmt:
            return len(f"{value:,.0f}")
        return len(str(value))

    text = str(value)
    return max((len(line) for line in text.splitlines()), default=0)


def _merged_span_width(sheet: Worksheet) -> dict[tuple[int, int], int]:
    """Map top-left (row, col) of merged ranges to their column span count."""
    spans: dict[tuple[int, int], int] = {}
    for merged_range in sheet.merged_cells.ranges:
        span_cols = merged_range.max_col - merged_range.min_col + 1
        spans[(merged_range.min_row, merged_range.min_col)] = span_cols
    return spans


def autosize_columns(
    sheet: Worksheet,
    *,
    min_width: int = 12,
    max_width: int = 45,
) -> None:
    """
    Compute Linux/LibreOffice-safe column widths with a strict upper cap.

    - Measures formatted numeric display width + 15% font padding so
      Liberation Sans / Arial metrics avoid '###' clipping.
    - Skips multi-column merged banners when sizing individual columns so
      titles and full-width warning banners never distort narrow columns.
    - Caps widths at ``max_width`` (default 45) and wraps oversized cell text
      with computed row heights.
    """
    merged_spans = _merged_span_width(sheet)

    for col_idx in range(1, sheet.max_column + 1):
        col_letter = get_column_letter(col_idx)
        max_display_len = 0

        for row_idx in range(1, sheet.max_row + 1):
            cell = sheet.cell(row=row_idx, column=col_idx)
            if isinstance(cell, MergedCell):
                continue

            span = merged_spans.get((row_idx, col_idx), 1)
            if span > 1:
                continue

            display_len = _estimate_display_length(
                cell.value,
                cell.number_format,
            )
            if display_len > max_display_len:
                max_display_len = display_len

            # Enable wrap and grow row height when a single-column text exceeds cap.
            if (
                isinstance(cell.value, str)
                and display_len > max_width - 4
            ):
                current_align = cell.alignment
                cell.alignment = Alignment(
                    horizontal=current_align.horizontal or "left",
                    vertical=current_align.vertical or "center",
                    wrap_text=True,
                )
                wrapped_lines = max(
                    1,
                    math.ceil(len(cell.value) / max(max_width - 4, 10)),
                )
                needed_height = wrapped_lines * 16 + 8
                existing_height = sheet.row_dimensions[row_idx].height or 20
                if needed_height > existing_height:
                    sheet.row_dimensions[row_idx].height = needed_height

        padded_width = math.ceil(max_display_len * 1.15) + 4
        clamped_width = max(min_width, min(padded_width, max_width))
        sheet.column_dimensions[col_letter].width = clamped_width
