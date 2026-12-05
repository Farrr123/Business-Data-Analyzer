"""Reusable executive UI widgets: NoScrollComboBox, StyledCheckBox, SegmentedControl, and tables."""

from collections.abc import Sequence

import pandas as pd
from PySide6.QtCore import (
    QModelIndex,
    QPoint,
    QRectF,
    QSize,
    QSortFilterProxyModel,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QEnterEvent,
    QFont,
    QPainter,
    QPaintEvent,
    QPen,
    QResizeEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from analyzer.ui.icons import svg_icon, svg_pixmap
from analyzer.ui.table_model import RAW_SORT_ROLE, PandasTableModel
from analyzer.ui.theme import (
    ACCENT_BLUE,
    BADGE_INFO_BG,
    BADGE_INFO_FG,
    BADGE_SUCCESS_BG,
    BADGE_SUCCESS_FG,
    BADGE_WARNING_BG,
    BADGE_WARNING_FG,
    CARD_BG,
    PRIMARY_NAVY,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    apply_card_shadow,
    resolve_ui_font_family,
    set_badge_style,
)


class NoScrollComboBox(QComboBox):
    """
    QComboBox that ignores accidental mouse-wheel scrolling when closed and
    always paints a crisp monochrome downward chevron indicator on all OSes.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event: QWheelEvent) -> None:
        popup = self.view()
        if popup is not None and popup.isVisible():
            super().wheelEvent(event)
        else:
            event.ignore()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        chevron_color = TEXT_SECONDARY if self.isEnabled() else "#94A3B8"
        pix = svg_pixmap("chevron-down", color=chevron_color, size=14)
        x = max(4, self.width() - 22)
        y = (self.height() - 14) // 2
        painter.drawPixmap(x, y, pix)
        painter.end()


class StyledCheckBox(QCheckBox):
    """
    Cross-platform Apple-grade checkbox painting a crisp rounded square indicator
    (Steel Blue '#2E6B9E' with a sharp white SVG checkmark when checked, crisp
    '#94A3B8' rounded border when unchecked) across Linux, Windows, and macOS.
    """

    _BOX_SIZE = 17
    _SPACING = 9

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._hovered = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(
            QSizePolicy.Policy.Maximum,
            QSizePolicy.Policy.Preferred,
        )

    def sizeHint(self) -> QSize:
        fm = self.fontMetrics()
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        width = self._BOX_SIZE + (self._SPACING + text_w + 4 if text_w else 2)
        height = max(self._BOX_SIZE + 6, fm.height() + 6)
        return QSize(width, height)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def hitButton(self, pos: QPoint) -> bool:
        return self.rect().contains(pos)

    def enterEvent(self, event: QEnterEvent) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        enabled = self.isEnabled()
        box_y = (self.height() - self._BOX_SIZE) / 2.0
        box_rect = QRectF(
            1.0,
            box_y,
            float(self._BOX_SIZE),
            float(self._BOX_SIZE),
        )

        if self.isChecked():
            fill_hex = (
                (PRIMARY_NAVY if self._hovered else ACCENT_BLUE)
                if enabled
                else "#94A3B8"
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(fill_hex))
            painter.drawRoundedRect(box_rect, 5.0, 5.0)

            check_pix = svg_pixmap(
                "check",
                color="#FFFFFF",
                size=12,
                stroke_width=2.8,
            )
            cx = round(box_rect.x() + (self._BOX_SIZE - 12) / 2.0)
            cy = round(box_rect.y() + (self._BOX_SIZE - 12) / 2.0)
            painter.drawPixmap(cx, cy, check_pix)
        else:
            bg_hex = CARD_BG if enabled else "#F3F5F8"
            border_hex = (
                (ACCENT_BLUE if (self._hovered or self.hasFocus()) else "#94A3B8")
                if enabled
                else "#CBD5E1"
            )
            pen = QPen(QColor(border_hex))
            pen.setWidthF(1.5)
            painter.setPen(pen)
            painter.setBrush(QColor(bg_hex))
            painter.drawRoundedRect(box_rect.adjusted(0.5, 0.5, -0.5, -0.5), 4.5, 4.5)

        if self.text():
            painter.setFont(self.font())
            painter.setPen(QColor(TEXT_PRIMARY if enabled else TEXT_MUTED))
            text_x = self._BOX_SIZE + self._SPACING + 1
            text_rect = QRectF(
                float(text_x),
                0.0,
                float(max(0, self.width() - text_x)),
                float(self.height()),
            )
            painter.drawText(
                text_rect,
                int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                self.text(),
            )

        painter.end()


class NoScrollSpinBox(QSpinBox):
    """QSpinBox that ignores accidental wheel scrolling unless explicitly focused."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class NoScrollDoubleSpinBox(QDoubleSpinBox):
    """QDoubleSpinBox that ignores accidental wheel scrolling unless focused."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class SegmentedControl(QFrame):
    """macOS-inspired rounded segmented pill switcher."""

    segment_changed = Signal(int, str)

    def __init__(
        self,
        labels: Sequence[str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("segmentedTrack")
        self.setSizePolicy(
            QSizePolicy.Policy.Maximum,
            QSizePolicy.Policy.Maximum,
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.buttons: list[QPushButton] = []
        self._labels = list(labels)

        for idx, text in enumerate(self._labels):
            safe_text = text.replace("&", "&&")
            btn = QPushButton(safe_text, self)
            btn.setProperty("segment", True)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if idx == 0:
                btn.setChecked(True)
            self._group.addButton(btn, idx)
            self.buttons.append(btn)
            layout.addWidget(btn)

        self._group.idClicked.connect(self._on_clicked)

    def _on_clicked(self, index: int) -> None:
        if 0 <= index < len(self._labels):
            self.segment_changed.emit(index, self._labels[index])

    def set_current_index(self, index: int) -> None:
        """Programmatically select a segment and emit ``segment_changed``."""
        if 0 <= index < len(self.buttons):
            self.buttons[index].setChecked(True)
            self.segment_changed.emit(index, self._labels[index])

    def current_index(self) -> int:
        """Return the currently selected 0-based segment index."""
        checked_id = self._group.checkedId()
        return max(0, checked_id)


class KpiCard(QFrame):
    """Floating white executive KPI card with label, value, and semantic pill badge."""

    def __init__(
        self,
        label: str,
        value: str = "—",
        badge_text: str = "",
        badge_variant: str = "neutral",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("card", True)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 15, 18, 15)
        layout.setSpacing(6)

        self.title_label = QLabel(label.upper(), self)
        self.title_label.setProperty("role", "kpiLabel")
        self.title_label.setWordWrap(True)

        self.value_label = QLabel(value, self)
        self.value_label.setProperty("role", "kpiValue")
        self.value_label.setWordWrap(True)

        self.badge_label = QLabel(badge_text, self)
        set_badge_style(self.badge_label, badge_variant, badge_text)
        self.badge_label.setVisible(bool(badge_text))

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(self.badge_label, alignment=Qt.AlignmentFlag.AlignLeft)

    def update_card(
        self,
        value: str,
        *,
        badge_text: str | None = None,
        badge_variant: str = "neutral",
    ) -> None:
        """Update KPI metric display and optional semantic pill badge."""
        self.value_label.setText(value)
        if badge_text is not None:
            set_badge_style(self.badge_label, badge_variant, badge_text)
            self.badge_label.setVisible(bool(badge_text))


_ABC_PALETTE: dict[str, tuple[str, str]] = {
    "A": (BADGE_SUCCESS_BG, BADGE_SUCCESS_FG),
    "B": (BADGE_INFO_BG, BADGE_INFO_FG),
    "C": (BADGE_WARNING_BG, BADGE_WARNING_FG),
}


class AbcBadgeDelegate(QStyledItemDelegate):
    """Render soft rounded pill badges for Pareto ABC classes ('A', 'B', 'C')."""

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex,
    ) -> None:
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "").strip()
        colors = _ABC_PALETTE.get(text)
        if colors is None:
            super().paint(painter, option, index)
            return

        bg_hex, fg_hex = colors
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = option.rect
        pill_w = min(38, max(26, rect.width() - 14))
        pill_h = min(21, max(17, rect.height() - 7))
        pill_rect = QRectF(
            rect.center().x() - pill_w / 2.0,
            rect.center().y() - pill_h / 2.0,
            float(pill_w),
            float(pill_h),
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(bg_hex))
        painter.drawRoundedRect(pill_rect, 9.0, 9.0)

        font = QFont(resolve_ui_font_family(), 9)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(fg_hex))
        painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()


class MultiColumnFilterProxyModel(QSortFilterProxyModel):
    """Case-insensitive multi-column substring filter with numeric sort awareness."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._needle: str = ""
        self.setSortRole(RAW_SORT_ROLE)
        self.setDynamicSortFilter(True)

    def set_search_query(self, query: str) -> None:
        """Update the case-insensitive search query across all columns."""
        normalized = query.strip().lower()
        if normalized != self._needle:
            if hasattr(self, "beginFilterChange") and hasattr(
                self, "endFilterChange"
            ):
                self.beginFilterChange()
                self._needle = normalized
                self.endFilterChange()
            else:
                self._needle = normalized
                self.invalidateFilter()

    def filterAcceptsRow(
        self,
        source_row: int,
        source_parent: QModelIndex,
    ) -> bool:
        if not self._needle:
            return True
        model = self.sourceModel()
        if model is None:
            return True
        col_count = model.columnCount(source_parent)
        for col in range(col_count):
            idx = model.index(source_row, col, source_parent)
            cell_text = str(model.data(idx, Qt.ItemDataRole.DisplayRole) or "")
            if self._needle in cell_text.lower():
                return True
        return False

    def lessThan(self, left: QModelIndex, right: QModelIndex) -> bool:
        left_val = self.sourceModel().data(left, RAW_SORT_ROLE)
        right_val = self.sourceModel().data(right, RAW_SORT_ROLE)

        if left_val is None and right_val is None:
            return False
        if left_val is None:
            return False
        if right_val is None:
            return True

        if isinstance(left_val, (int, float)) and isinstance(
            right_val, (int, float)
        ):
            return float(left_val) < float(right_val)

        return str(left_val).lower() < str(right_val).lower()


def configure_white_table_viewport(table: QTableView) -> None:
    """Ensure QTableView viewport renders pure #FFFFFF without gray filler strips."""
    vp = table.viewport()
    vp.setAutoFillBackground(True)
    vp.setStyleSheet(f"background-color: {CARD_BG}; border: none;")


def smart_resize_table_columns(
    table: QTableView,
    *,
    min_width: int = 72,
    max_width: int = 270,
) -> None:
    """
    Size QTableView columns cleanly to content with proportional viewport fill
    so no column clips headers or leaves an awkward gray strip on the right.
    """
    configure_white_table_viewport(table)
    header = table.horizontalHeader()
    header.setStretchLastSection(False)
    header.setMinimumSectionSize(min_width)
    header.setMaximumSectionSize(max_width + 60)

    model = table.model()
    if model is None or model.columnCount() == 0:
        return

    table.resizeColumnsToContents()
    col_count = model.columnCount()
    widths: list[int] = []
    for col in range(col_count):
        header.setSectionResizeMode(col, QHeaderView.ResizeMode.Interactive)
        raw_w = table.columnWidth(col) + 14
        clamped = max(min_width, min(max_width, raw_w))
        table.setColumnWidth(col, clamped)
        widths.append(clamped)

    viewport_w = table.viewport().width()
    total_w = sum(widths)
    if 0 < total_w < viewport_w - 4:
        remaining = viewport_w - 4 - total_w
        # Distribute extra breathing room proportionally to initial column widths.
        allocated = 0
        for col, base_w in enumerate(widths):
            if col == col_count - 1:
                share = remaining - allocated
            else:
                share = round(remaining * (base_w / total_w))
                allocated += share
            table.setColumnWidth(col, min(max_width + 60, base_w + max(0, share)))


class SearchableTableCard(QFrame):
    """Floating card wrapping an instant search bar, count badge, and sortable table."""

    def __init__(
        self,
        title: str,
        *,
        subtitle: str = "",
        min_table_height: int = 240,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("card", True)
        apply_card_shadow(self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.title_label = QLabel(title, self)
        self.title_label.setProperty("role", "cardTitle")
        title_col.addWidget(self.title_label)

        if subtitle:
            self.subtitle_label = QLabel(subtitle, self)
            self.subtitle_label.setProperty("role", "cardSubtitle")
            self.subtitle_label.setWordWrap(True)
            title_col.addWidget(self.subtitle_label)

        self.count_badge = QLabel("0 rows", self)
        set_badge_style(self.count_badge, "neutral")

        self.search_input = QLineEdit(self)
        self.search_input.setPlaceholderText("Filter rows…")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFixedWidth(220)
        self.search_input.addAction(
            svg_icon("search", color=TEXT_MUTED, size=14),
            QLineEdit.ActionPosition.LeadingPosition,
        )

        top_row.addLayout(title_col, stretch=1)
        top_row.addWidget(
            self.count_badge,
            alignment=Qt.AlignmentFlag.AlignVCenter,
        )
        top_row.addWidget(
            self.search_input,
            alignment=Qt.AlignmentFlag.AlignVCenter,
        )
        layout.addLayout(top_row)

        self.source_model = PandasTableModel(parent=self)
        self.proxy_model = MultiColumnFilterProxyModel(parent=self)
        self.proxy_model.setSourceModel(self.source_model)
        self.search_input.textChanged.connect(self._on_search_changed)

        self.table = QTableView(self)
        configure_white_table_viewport(self.table)
        self.table.setModel(self.proxy_model)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(30)
        self.table.setMinimumHeight(min_table_height)

        layout.addWidget(self.table, stretch=1)
        self._abc_delegate = AbcBadgeDelegate(self.table)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self.source_model.columnCount() > 0:
            smart_resize_table_columns(self.table)

    def _on_search_changed(self, text: str) -> None:
        self.proxy_model.set_search_query(text)
        self._update_count_badge()

    def _update_count_badge(self) -> None:
        total = self.source_model.rowCount()
        shown = self.proxy_model.rowCount()
        if shown != total:
            set_badge_style(self.count_badge, "info", f"{shown} of {total} rows")
        else:
            set_badge_style(
                self.count_badge,
                "success" if total > 0 else "neutral",
                f"{total} rows",
            )

    def set_dataframe(
        self,
        df: pd.DataFrame | None,
        *,
        percent_columns: set[str] | None = None,
        signed_color_columns: set[str] | None = None,
        abc_column_name: str | None = None,
    ) -> None:
        """Populate the table card, reset any stale sort/delegates, and size columns."""
        self.table.setSortingEnabled(False)
        for col in range(max(self.source_model.columnCount(), 12)):
            self.table.setItemDelegateForColumn(col, None)

        self.source_model.set_dataframe(
            df,
            percent_columns=percent_columns,
            signed_color_columns=signed_color_columns,
        )
        self.table.setSortingEnabled(True)
        self.proxy_model.sort(-1)

        if abc_column_name and df is not None and abc_column_name in df.columns:
            abc_col_idx = list(df.columns).index(abc_column_name)
            self.table.setItemDelegateForColumn(abc_col_idx, self._abc_delegate)

        self._update_count_badge()
        smart_resize_table_columns(self.table)
