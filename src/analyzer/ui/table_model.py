"""Fast Qt table model backed by a pandas DataFrame with ID and metric awareness."""

import math
import re
from datetime import date, datetime
from typing import Any

import numpy as np
import pandas as pd
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QColor, QFont

from analyzer.ui.theme import BADGE_ERROR_FG, BADGE_SUCCESS_FG

RAW_SORT_ROLE = int(Qt.ItemDataRole.UserRole) + 1

_ID_TOKEN_RE = re.compile(
    r"(?:^|[_\s\-])(id|code|zip|zipcode|postal|phone|year|no|num|sku)$",
    re.IGNORECASE,
)
_CAMEL_ID_SUFFIXES = ("Id", "ID", "Code", "Zip", "Phone", "Year", "No", "Num")
_ARABIC_ID_TERMS = ("رقم", "كود", "معرف")


def is_identifier_column_name(col_name: str) -> bool:
    """Return True if ``col_name`` represents an identifier, code, phone, or year."""
    raw = str(col_name).strip()
    if not raw:
        return False
    if _ID_TOKEN_RE.search(raw):
        return True
    if raw.endswith(_CAMEL_ID_SUFFIXES) and len(raw) > 2:
        return True
    return any(term in raw for term in _ARABIC_ID_TERMS)


class PandasTableModel(QAbstractTableModel):
    """Read-only QAbstractTableModel for crisp numeric, ID, and missing-value display."""

    def __init__(
        self,
        df: pd.DataFrame | None = None,
        *,
        percent_columns: set[str] | None = None,
        signed_color_columns: set[str] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._df: pd.DataFrame = pd.DataFrame()
        self._numeric_cols: set[int] = set()
        self._id_cols: set[int] = set()
        self._pct_cols: set[int] = set()
        self._signed_cols: set[int] = set()

        self._muted_color = QColor("#94A3B8")
        self._positive_color = QColor(BADGE_SUCCESS_FG)
        self._negative_color = QColor(BADGE_ERROR_FG)

        self.set_dataframe(
            df,
            percent_columns=percent_columns,
            signed_color_columns=signed_color_columns,
        )

    def _rebuild_column_metadata(
        self,
        percent_columns: set[str] | None,
        signed_color_columns: set[str] | None,
    ) -> None:
        self._numeric_cols = set()
        self._id_cols = set()
        self._pct_cols = set()
        self._signed_cols = set()

        pct_names = percent_columns or set()
        signed_names = signed_color_columns or set()

        for idx, col in enumerate(self._df.columns):
            col_str = str(col)
            dtype = self._df.dtypes.iloc[idx]
            if is_identifier_column_name(col_str):
                self._id_cols.add(idx)
            elif pd.api.types.is_numeric_dtype(
                dtype
            ) and not pd.api.types.is_bool_dtype(dtype):
                self._numeric_cols.add(idx)

            if col_str in pct_names:
                self._pct_cols.add(idx)
            if col_str in signed_names:
                self._signed_cols.add(idx)

    def set_dataframe(
        self,
        df: pd.DataFrame | None,
        *,
        percent_columns: set[str] | None = None,
        signed_color_columns: set[str] | None = None,
    ) -> None:
        """Replace the underlying DataFrame and notify attached views."""
        self.beginResetModel()
        self._df = df.copy() if df is not None else pd.DataFrame()
        self._rebuild_column_metadata(percent_columns, signed_color_columns)
        self.endResetModel()

    @property
    def dataframe(self) -> pd.DataFrame:
        """Return a copy of the currently displayed DataFrame."""
        return self._df.copy()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008
        if parent.isValid():
            return 0
        return len(self._df)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008
        if parent.isValid():
            return 0
        return len(self._df.columns)

    @staticmethod
    def _is_missing(value: Any) -> bool:
        """Safely test scalar cell values for NaN / NaT / None."""
        if value is None:
            return True
        if isinstance(value, (float, np.floating)):
            return math.isnan(float(value))
        try:
            result = pd.isna(value)
            return bool(result) if isinstance(result, (bool, np.bool_)) else False
        except (TypeError, ValueError):
            return False

    @classmethod
    def format_cell_value(
        cls,
        value: Any,
        *,
        is_identifier: bool = False,
        is_percent: bool = False,
        is_signed: bool = False,
    ) -> str:
        """Format a scalar DataFrame cell cleanly for executive table display."""
        if cls._is_missing(value):
            return "—"
        if isinstance(value, str) and value.strip() == "N/A":
            return "N/A"
        if isinstance(value, (bool, np.bool_)):
            return "True" if bool(value) else "False"

        if is_identifier:
            if isinstance(value, (int, np.integer)):
                return str(int(value))
            if isinstance(value, (float, np.floating)):
                fval = float(value)
                if math.isfinite(fval) and fval.is_integer():
                    return str(int(fval))
                return str(value)
            return str(value)

        if isinstance(value, (int, np.integer)):
            ival = int(value)
            if is_percent:
                sign = "+" if is_signed and ival > 0 else ""
                return f"{sign}{ival:.2f}%"
            return f"{ival:,}"

        if isinstance(value, (float, np.floating)):
            fval = float(value)
            if not math.isfinite(fval):
                return str(value)
            if is_percent:
                sign = "+" if is_signed and fval > 0 else ""
                return f"{sign}{fval:,.2f}%"
            return f"{fval:,.2f}"

        if isinstance(value, pd.Timestamp):
            if value.hour == 0 and value.minute == 0 and value.second == 0:
                return value.strftime("%Y-%m-%d")
            return value.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(value, datetime):
            if value.hour == 0 and value.minute == 0 and value.second == 0:
                return value.strftime("%Y-%m-%d")
            return value.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(value, date):
            return value.strftime("%Y-%m-%d")
        return str(value)

    def data(
        self,
        index: QModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if not index.isValid():
            return None

        row = index.row()
        col = index.column()
        if row < 0 or row >= len(self._df) or col < 0 or col >= len(self._df.columns):
            return None

        raw_value = self._df.iat[row, col]
        is_id = col in self._id_cols
        is_pct = col in self._pct_cols
        is_signed = col in self._signed_cols

        if role == Qt.ItemDataRole.DisplayRole:
            return self.format_cell_value(
                raw_value,
                is_identifier=is_id,
                is_percent=is_pct,
                is_signed=is_signed,
            )

        if role == RAW_SORT_ROLE:
            if self._is_missing(raw_value) or (
                isinstance(raw_value, str) and raw_value.strip() == "N/A"
            ):
                return None
            if isinstance(
                raw_value, (int, float, np.integer, np.floating)
            ) and not isinstance(raw_value, (bool, np.bool_)):
                return float(raw_value)
            return str(raw_value)

        if role == Qt.ItemDataRole.TextAlignmentRole:
            if is_id:
                return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            is_numeric_val = isinstance(
                raw_value, (int, float, np.integer, np.floating)
            ) and not isinstance(raw_value, (bool, np.bool_))
            if col in self._numeric_cols or is_numeric_val or is_pct:
                return int(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        if role == Qt.ItemDataRole.ForegroundRole:
            if self._is_missing(raw_value) or (
                isinstance(raw_value, str) and raw_value.strip() == "N/A"
            ):
                return self._muted_color
            if is_signed and isinstance(
                raw_value, (int, float, np.integer, np.floating)
            ):
                fval = float(raw_value)
                if math.isfinite(fval):
                    if fval > 0.0:
                        return self._positive_color
                    if fval < 0.0:
                        return self._negative_color

        if role == Qt.ItemDataRole.FontRole and is_signed:
            if isinstance(raw_value, (int, float, np.integer, np.floating)) and math.isfinite(
                float(raw_value)
            ):
                bold_font = QFont()
                bold_font.setBold(True)
                return bold_font

        return None

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            if 0 <= section < len(self._df.columns):
                return str(self._df.columns[section])
            return None
        if 0 <= section < len(self._df):
            return str(section + 1)
        return None
