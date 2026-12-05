"""Import & Smart Column Mapping workspace page with empty state and inline guards."""

from pathlib import Path

import numpy as np
import pandas as pd
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent, QResizeEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from analyzer.config import (
    DEFAULT_DATA_FILE,
    DEFAULT_DAYFIRST,
    DEFAULT_DECIMAL_SEPARATOR,
)
from analyzer.loader import SUPPORTED_FORMATS, load_data
from analyzer.models import AnalysisConfig
from analyzer.ui.column_mapper import (
    CANONICAL_FIELDS,
    FIELD_LABELS,
    OPTIONAL_FIELDS,
    REQUIRED_FIELDS,
    build_pipeline_column_map,
    suggest_column_mapping,
)
from analyzer.ui.icons import svg_pixmap
from analyzer.ui.table_model import PandasTableModel
from analyzer.ui.theme import (
    ACCENT_BLUE,
    BADGE_ERROR_FG,
    BADGE_WARNING_FG,
    TEXT_MUTED,
    apply_card_shadow,
    polish_widget,
    set_badge_style,
)
from analyzer.ui.widgets import (
    NoScrollComboBox,
    StyledCheckBox,
    configure_white_table_viewport,
    smart_resize_table_columns,
)
from analyzer.ui.workers import list_excel_sheets
from analyzer.validator import normalize_numeric_series, validate_data

UNMAPPED_REQUIRED_TEXT = "— Select column —"
UNMAPPED_OPTIONAL_TEXT = "— Not mapped —"
NUMERIC_CANONICAL_FIELDS: tuple[str, ...] = ("quantity", "unit_price", "unit_cost")


class DropZoneFrame(QFrame):
    """Sleek drag-and-drop frame accepting .csv, .xlsx, and .xls files."""

    file_dropped = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setProperty("dragActive", False)
        self.setMinimumHeight(92)

    @staticmethod
    def _extract_valid_file(event: QDragEnterEvent | QDropEvent) -> Path | None:
        mime = event.mimeData()
        if not mime.hasUrls():
            return None
        for url in mime.urls():
            if url.isLocalFile():
                candidate = Path(url.toLocalFile())
                if candidate.suffix.lower() in SUPPORTED_FORMATS:
                    return candidate
        return None

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._extract_valid_file(event) is not None:
            event.acceptProposedAction()
            self.setProperty("dragActive", True)
            polish_widget(self)
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self.setProperty("dragActive", False)
        polish_widget(self)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self.setProperty("dragActive", False)
        polish_widget(self)
        dropped_path = self._extract_valid_file(event)
        if dropped_path is not None:
            event.acceptProposedAction()
            self.file_dropped.emit(dropped_path)
        else:
            event.ignore()


class ImportPage(QWidget):
    """Dataset import, progressive-disclosure options, mapping guards, and preview."""

    file_loaded = Signal(object)
    readiness_changed = Signal(bool)
    configuration_invalidated = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        initial_browse_dir: Path | None = None,
    ) -> None:
        super().__init__(parent)
        self._current_file: Path | None = None
        self._full_df: pd.DataFrame | None = None
        self._source_columns: list[str] = []
        self._total_rows: int = 0
        self._suppress_signals: bool = False
        self._last_browse_dir: Path = initial_browse_dir or DEFAULT_DATA_FILE.parent

        self.field_combos: dict[str, NoScrollComboBox] = {}
        self.field_badges: dict[str, QLabel] = {}

        self._build_ui()
        self._refresh_mapping_badges()

    @property
    def current_file_path(self) -> Path | None:
        """Return the currently loaded dataset path, or None if no file is loaded."""
        return self._current_file

    @property
    def last_browse_dir(self) -> Path:
        """Return the most recently used browse directory."""
        return self._last_browse_dir

    def set_last_browse_dir(self, directory: Path) -> None:
        """Restore persisted browse directory."""
        if directory.exists():
            self._last_browse_dir = directory

    def _build_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(self)
        scroll.setObjectName("pageScrollArea")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        container = QWidget(scroll)
        container.setObjectName("pageScrollContents")
        page_layout = QVBoxLayout(container)
        page_layout.setContentsMargins(24, 18, 24, 22)
        page_layout.setSpacing(14)

        header_row = QHBoxLayout()
        header_box = QVBoxLayout()
        header_box.setSpacing(2)
        title_lbl = QLabel("Import & Map Dataset", container)
        title_lbl.setProperty("role", "pageTitle")
        subtitle_lbl = QLabel(
            "Load a CSV or Excel sales file, verify smart column mapping, "
            "and inspect a 50-row preview.",
            container,
        )
        subtitle_lbl.setProperty("role", "pageSubtitle")
        subtitle_lbl.setWordWrap(True)
        header_box.addWidget(title_lbl)
        header_box.addWidget(subtitle_lbl)
        header_row.addLayout(header_box, stretch=1)
        page_layout.addLayout(header_row)

        page_layout.addWidget(self._build_import_card(container))
        page_layout.addWidget(self._build_mapping_card(container))
        page_layout.addWidget(self._build_preview_card(container), stretch=1)

        scroll.setWidget(container)
        root_layout.addWidget(scroll)

    def _build_import_card(self, parent: QWidget) -> QFrame:
        card = QFrame(parent)
        card.setProperty("card", True)
        apply_card_shadow(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 12)
        layout.setSpacing(10)

        self.drop_zone = DropZoneFrame(card)
        self.drop_zone.file_dropped.connect(self.load_file)

        dz_row = QHBoxLayout(self.drop_zone)
        dz_row.setContentsMargins(20, 14, 20, 14)
        dz_row.setSpacing(16)

        icon_lbl = QLabel(self.drop_zone)
        icon_lbl.setPixmap(svg_pixmap("upload", color=ACCENT_BLUE, size=24))
        icon_lbl.setFixedSize(36, 36)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setStyleSheet("background-color: #EBF3FA; border-radius: 10px;")

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        dz_title = QLabel("Drop a CSV or Excel file here", self.drop_zone)
        dz_title.setProperty("role", "cardTitle")
        dz_sub = QLabel(
            "Supports .csv, .xlsx, and .xls exports — source files remain untouched",
            self.drop_zone,
        )
        dz_sub.setProperty("role", "cardSubtitle")
        dz_sub.setWordWrap(True)
        text_col.addWidget(dz_title)
        text_col.addWidget(dz_sub)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.browse_btn = QPushButton("Browse File…", self.drop_zone)
        self.browse_btn.setProperty("secondary", True)
        self.browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_btn.clicked.connect(self._on_browse_clicked)

        self.sample_btn = QPushButton("Load Sample Data", self.drop_zone)
        self.sample_btn.setProperty("ghost", True)
        self.sample_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sample_btn.clicked.connect(self.load_sample_data)

        btn_row.addWidget(self.browse_btn)
        btn_row.addWidget(self.sample_btn)

        dz_row.addWidget(icon_lbl)
        dz_row.addLayout(text_col, stretch=1)
        dz_row.addLayout(btn_row)
        layout.addWidget(self.drop_zone)

        self.load_error_label = QLabel("", card)
        set_badge_style(self.load_error_label, "error")
        self.load_error_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        self.load_error_label.setWordWrap(True)
        self.load_error_label.hide()
        layout.addWidget(self.load_error_label)

        # Progressive Disclosure: Advanced Import Options (collapsed by default)
        self.advanced_toggle_btn = QPushButton("Advanced Import Options ▸", card)
        self.advanced_toggle_btn.setObjectName("disclosureToggle")
        self.advanced_toggle_btn.setCheckable(True)
        self.advanced_toggle_btn.setChecked(False)
        self.advanced_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.advanced_toggle_btn.toggled.connect(self._on_advanced_toggled)
        layout.addWidget(self.advanced_toggle_btn)

        self.advanced_panel = QWidget(card)
        self.advanced_panel.setVisible(False)
        adv_grid = QGridLayout(self.advanced_panel)
        adv_grid.setContentsMargins(2, 4, 2, 2)
        adv_grid.setHorizontalSpacing(14)
        adv_grid.setVerticalSpacing(6)

        enc_lbl = QLabel("CSV Encoding", self.advanced_panel)
        enc_lbl.setProperty("role", "cardSubtitle")
        self.encoding_combo = NoScrollComboBox(self.advanced_panel)
        self.encoding_combo.addItem("Auto (UTF-8 / cp1256)", None)
        self.encoding_combo.addItem("UTF-8 (utf-8-sig)", "utf-8-sig")
        self.encoding_combo.addItem("Arabic Windows (cp1256)", "cp1256")
        self.encoding_combo.currentIndexChanged.connect(
            self._on_reload_option_changed
        )

        sheet_lbl = QLabel("Excel Worksheet", self.advanced_panel)
        sheet_lbl.setProperty("role", "cardSubtitle")
        self.sheet_combo = NoScrollComboBox(self.advanced_panel)
        self.sheet_combo.addItem("Default (First Sheet)", 0)
        self.sheet_combo.setEnabled(False)
        self.sheet_combo.currentIndexChanged.connect(self._on_reload_option_changed)

        dec_lbl = QLabel("Decimal Separator", self.advanced_panel)
        dec_lbl.setProperty("role", "cardSubtitle")
        self.decimal_combo = NoScrollComboBox(self.advanced_panel)
        self.decimal_combo.addItem("Dot ( 1,234.56 )", ".")
        self.decimal_combo.addItem("Comma ( 1.234,56 )", ",")
        if DEFAULT_DECIMAL_SEPARATOR == ",":
            self.decimal_combo.setCurrentIndex(1)
        self.decimal_combo.currentIndexChanged.connect(
            self._on_parsing_option_changed
        )

        self.dayfirst_checkbox = StyledCheckBox(
            "DD/MM/YYYY (Day-first)",
            self.advanced_panel,
        )
        self.dayfirst_checkbox.setChecked(DEFAULT_DAYFIRST)
        self.dayfirst_checkbox.toggled.connect(self._on_parsing_option_changed)

        adv_grid.addWidget(enc_lbl, 0, 0)
        adv_grid.addWidget(self.encoding_combo, 1, 0)
        adv_grid.addWidget(sheet_lbl, 0, 1)
        adv_grid.addWidget(self.sheet_combo, 1, 1)
        adv_grid.addWidget(dec_lbl, 0, 2)
        adv_grid.addWidget(self.decimal_combo, 1, 2)
        adv_grid.addWidget(self.dayfirst_checkbox, 1, 3)
        adv_grid.setColumnStretch(0, 1)
        adv_grid.setColumnStretch(1, 1)
        adv_grid.setColumnStretch(2, 1)

        layout.addWidget(self.advanced_panel)
        return card

    def _build_mapping_card(self, parent: QWidget) -> QFrame:
        card = QFrame(parent)
        card.setProperty("card", True)
        apply_card_shadow(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        top_row = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(1)
        card_title = QLabel("Smart Column Mapping", card)
        card_title.setProperty("role", "cardTitle")
        card_sub = QLabel(
            "Auto-maps English & Arabic headers with duplicate and numeric type checks.",
            card,
        )
        card_sub.setProperty("role", "cardSubtitle")
        card_sub.setWordWrap(True)
        titles.addWidget(card_title)
        titles.addWidget(card_sub)

        self.mapping_summary_badge = QLabel("Load a file to map columns", card)
        set_badge_style(self.mapping_summary_badge, "neutral")

        top_row.addLayout(titles, stretch=1)
        top_row.addWidget(
            self.mapping_summary_badge,
            alignment=Qt.AlignmentFlag.AlignVCenter,
        )
        layout.addLayout(top_row)

        self.mapping_guard_banner = QFrame(card)
        self.mapping_guard_banner.setProperty("banner", "warning")
        guard_layout = QHBoxLayout(self.mapping_guard_banner)
        guard_layout.setContentsMargins(12, 8, 12, 8)
        self.mapping_guard_label = QLabel("", self.mapping_guard_banner)
        self.mapping_guard_label.setWordWrap(True)
        self.mapping_guard_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        guard_layout.addWidget(self.mapping_guard_label)
        self.mapping_guard_banner.hide()
        layout.addWidget(self.mapping_guard_banner)

        req_header = QLabel("REQUIRED FIELDS", card)
        req_header.setProperty("role", "sectionLabel")
        layout.addWidget(req_header)
        layout.addLayout(
            self._create_field_grid(card, REQUIRED_FIELDS, required=True, cols=3)
        )

        opt_header = QLabel("OPTIONAL FIELDS", card)
        opt_header.setProperty("role", "sectionLabel")
        layout.addWidget(opt_header)
        layout.addLayout(
            self._create_field_grid(card, OPTIONAL_FIELDS, required=False, cols=3)
        )

        return card

    def _create_field_grid(
        self,
        parent: QWidget,
        fields: tuple[str, ...],
        *,
        required: bool,
        cols: int = 3,
    ) -> QGridLayout:
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)

        for idx, field_name in enumerate(fields):
            grid_row = idx // cols
            grid_col = idx % cols

            cell_box = QVBoxLayout()
            cell_box.setSpacing(4)

            label_row = QHBoxLayout()
            label_row.setSpacing(6)
            suffix = " *" if required else ""
            lbl = QLabel(f"{FIELD_LABELS[field_name]}{suffix}", parent)
            lbl.setStyleSheet(
                "font-size: 12px; font-weight: 600; background: transparent;"
            )

            badge = QLabel("Waiting" if required else "Optional", parent)
            set_badge_style(badge, "neutral")

            label_row.addWidget(lbl)
            label_row.addStretch()
            label_row.addWidget(badge)

            combo = NoScrollComboBox(parent)
            placeholder = (
                UNMAPPED_REQUIRED_TEXT if required else UNMAPPED_OPTIONAL_TEXT
            )
            combo.addItem(placeholder, None)
            combo.setEnabled(False)
            combo.currentIndexChanged.connect(self._on_mapping_combo_changed)

            self.field_combos[field_name] = combo
            self.field_badges[field_name] = badge

            cell_box.addLayout(label_row)
            cell_box.addWidget(combo)
            grid.addLayout(cell_box, grid_row, grid_col)

        for col_idx in range(cols):
            grid.setColumnStretch(col_idx, 1)
        return grid

    def _build_preview_card(self, parent: QWidget) -> QFrame:
        card = QFrame(parent)
        card.setProperty("card", True)
        apply_card_shadow(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 14, 18, 16)
        layout.setSpacing(10)

        top_row = QHBoxLayout()
        title = QLabel("Data Preview (First 50 Rows)", card)
        title.setProperty("role", "cardTitle")

        self.preview_count_badge = QLabel("No file loaded", card)
        set_badge_style(self.preview_count_badge, "neutral")

        top_row.addWidget(title)
        top_row.addStretch()
        top_row.addWidget(
            self.preview_count_badge,
            alignment=Qt.AlignmentFlag.AlignVCenter,
        )
        layout.addLayout(top_row)

        self.preview_stack = QStackedWidget(card)

        # Index 0: Calm empty state before a dataset is loaded
        empty_box = QFrame(self.preview_stack)
        empty_box.setObjectName("previewEmptyBox")
        empty_box.setMinimumHeight(185)
        e_layout = QVBoxLayout(empty_box)
        e_layout.setContentsMargins(24, 28, 24, 28)
        e_layout.setSpacing(8)
        e_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        empty_icon = QLabel(empty_box)
        empty_icon.setPixmap(
            svg_pixmap("file-spreadsheet", color=TEXT_MUTED, size=28)
        )
        empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_icon.setStyleSheet("background: transparent; border: none;")

        self.preview_empty_label = QLabel(
            "Load a CSV or Excel file above to preview the first 50 rows",
            empty_box,
        )
        self.preview_empty_label.setProperty("role", "cardSubtitle")
        self.preview_empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_empty_label.setWordWrap(True)
        self.preview_empty_label.setStyleSheet(
            "border: none; background: transparent;"
        )

        e_layout.addWidget(empty_icon)
        e_layout.addWidget(self.preview_empty_label)

        # Index 1: Pure #FFFFFF QTableView
        self.preview_model = PandasTableModel(parent=card)
        self.preview_table = QTableView(self.preview_stack)
        configure_white_table_viewport(self.preview_table)
        self.preview_table.setModel(self.preview_model)
        self.preview_table.setAlternatingRowColors(True)
        self.preview_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.preview_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.preview_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.preview_table.verticalHeader().setDefaultSectionSize(29)
        self.preview_table.setMinimumHeight(210)

        self.preview_stack.addWidget(empty_box)
        self.preview_stack.addWidget(self.preview_table)
        self.preview_stack.setCurrentIndex(0)

        layout.addWidget(self.preview_stack, stretch=1)
        return card

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self.preview_model.columnCount() > 0:
            smart_resize_table_columns(self.preview_table)

    def _on_advanced_toggled(self, expanded: bool) -> None:
        self.advanced_panel.setVisible(expanded)
        arrow = "▾" if expanded else "▸"
        self.advanced_toggle_btn.setText(f"Advanced Import Options {arrow}")

    def _on_browse_clicked(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Select Sales Data File",
            str(self._last_browse_dir),
            "Sales Data (*.csv *.xlsx *.xls);;All Files (*)",
        )
        if selected:
            chosen = Path(selected)
            self._last_browse_dir = chosen.parent
            self.load_file(chosen)

    def load_sample_data(self) -> bool:
        """Load the built-in sample dataset (`DEFAULT_DATA_FILE`) in one click."""
        return self.load_file(DEFAULT_DATA_FILE)

    def _selected_encoding(self) -> str | None:
        return self.encoding_combo.currentData()

    def _selected_sheet_name(self) -> str | int:
        data = self.sheet_combo.currentData()
        return 0 if data is None else data

    def _selected_decimal_separator(self) -> str:
        return str(
            self.decimal_combo.currentData() or DEFAULT_DECIMAL_SEPARATOR
        )

    def _populate_sheet_selector(self, path: Path) -> None:
        self._suppress_signals = True
        try:
            self.sheet_combo.clear()
            if path.suffix.lower() in {".xlsx", ".xls"}:
                sheets = list_excel_sheets(path)
                if sheets:
                    for name in sheets:
                        self.sheet_combo.addItem(name, name)
                    self.sheet_combo.setEnabled(True)
                else:
                    self.sheet_combo.addItem("Default (First Sheet)", 0)
                    self.sheet_combo.setEnabled(False)
            else:
                self.sheet_combo.addItem("CSV (Single Sheet)", 0)
                self.sheet_combo.setEnabled(False)
        finally:
            self._suppress_signals = False

    def _on_reload_option_changed(self) -> None:
        if self._suppress_signals or self._current_file is None:
            return
        self.configuration_invalidated.emit()
        self._reload_current_file(reset_sheets=False)

    def _on_parsing_option_changed(self) -> None:
        if self._suppress_signals:
            return
        self._refresh_mapping_badges()
        self.configuration_invalidated.emit()

    def load_file(self, file_path: str | Path) -> bool:
        """Load a CSV or Excel file, populate sheet options, auto-map, and preview."""
        path = Path(file_path)
        self.configuration_invalidated.emit()
        try:
            self._populate_sheet_selector(path)
        except Exception as exc:
            self._show_load_error(str(exc))
            return False

        self._current_file = path
        if path.parent.exists():
            self._last_browse_dir = path.parent
        return self._reload_current_file(reset_sheets=False)

    def _reload_current_file(self, *, reset_sheets: bool = False) -> bool:
        if self._current_file is None:
            return False

        if reset_sheets:
            self._populate_sheet_selector(self._current_file)

        try:
            full_df = load_data(
                self._current_file,
                encoding=self._selected_encoding(),
                sheet_name=self._selected_sheet_name(),
            )
        except Exception as exc:
            self._show_load_error(str(exc))
            return False

        self.load_error_label.hide()
        self._full_df = full_df
        self._total_rows = len(full_df)
        self._source_columns = [str(col) for col in full_df.columns]
        preview_df = full_df.head(50).copy()

        self.preview_model.set_dataframe(preview_df)
        self.preview_stack.setCurrentIndex(1)
        smart_resize_table_columns(self.preview_table)

        col_count = len(self._source_columns)
        if self._total_rows > len(preview_df):
            badge_text = (
                f"Showing {len(preview_df)} of {self._total_rows:,} rows · "
                f"{col_count} columns"
            )
        else:
            badge_text = f"{self._total_rows:,} rows · {col_count} columns"
        set_badge_style(self.preview_count_badge, "success", badge_text)

        self._populate_mapping_combos(self._source_columns)
        self.file_loaded.emit(self._current_file)
        return True

    def _show_load_error(self, message: str) -> None:
        self.load_error_label.setText(f"Unable to load file: {message}")
        self.load_error_label.show()

    def _populate_mapping_combos(self, columns: list[str]) -> None:
        suggested_col_to_canonical = suggest_column_mapping(columns)
        canonical_to_col = {
            canonical: user_col
            for user_col, canonical in suggested_col_to_canonical.items()
        }

        self._suppress_signals = True
        try:
            for field_name in CANONICAL_FIELDS:
                combo = self.field_combos[field_name]
                combo.clear()
                placeholder = (
                    UNMAPPED_REQUIRED_TEXT
                    if field_name in REQUIRED_FIELDS
                    else UNMAPPED_OPTIONAL_TEXT
                )
                combo.addItem(placeholder, None)
                for col in columns:
                    combo.addItem(col, col)
                combo.setEnabled(True)

                matched_col = canonical_to_col.get(field_name)
                if matched_col is not None:
                    idx = combo.findData(matched_col)
                    if idx >= 0:
                        combo.setCurrentIndex(idx)
        finally:
            self._suppress_signals = False

        self._refresh_mapping_badges()

    def set_field_mapping(
        self,
        canonical_field: str,
        source_column: str | None,
    ) -> None:
        """Programmatically update a canonical dropdown selection."""
        combo = self.field_combos[canonical_field]
        target_idx = combo.findData(source_column)
        if target_idx >= 0:
            combo.setCurrentIndex(target_idx)

    def get_selected_mapping(self) -> dict[str, str | None]:
        """Return ``{canonical_field: selected_source_column_or_None}``."""
        return {
            field_name: self.field_combos[field_name].currentData()
            for field_name in CANONICAL_FIELDS
        }

    def _duplicate_selected_columns(self) -> dict[str, list[str]]:
        """Map duplicated source column names to the list of canonical fields using them."""
        by_col: dict[str, list[str]] = {}
        for canonical, selected in self.get_selected_mapping().items():
            if selected:
                by_col.setdefault(selected, []).append(canonical)
        return {col: fields for col, fields in by_col.items() if len(fields) > 1}

    def _non_numeric_mapped_fields(self) -> dict[str, str]:
        """
        Detect numeric canonical fields ('quantity', 'unit_price', 'unit_cost')
        mapped to clearly non-numeric text columns (0 parseable finite values).
        """
        if self._full_df is None or self._full_df.empty:
            return {}

        dec_sep = self._selected_decimal_separator()
        mismatches: dict[str, str] = {}
        selections = self.get_selected_mapping()

        for num_field in NUMERIC_CANONICAL_FIELDS:
            src_col = selections.get(num_field)
            if not src_col or src_col not in self._full_df.columns:
                continue

            series = self._full_df[src_col]
            non_blank = series.dropna()
            if non_blank.empty:
                continue
            non_blank_strs = non_blank[
                non_blank.map(lambda v: not (isinstance(v, str) and not v.strip()))
            ]
            if non_blank_strs.empty:
                continue

            parsed = normalize_numeric_series(
                non_blank_strs.head(200),
                decimal_separator=dec_sep,
            )
            finite_count = int(np.isfinite(parsed.to_numpy(dtype=np.float64)).sum())
            if finite_count == 0:
                mismatches[num_field] = src_col

        return mismatches

    def is_ready_for_analysis(self) -> bool:
        """
        Return True when a dataset is loaded, all required fields are selected,
        and no source column is assigned to multiple canonical fields.
        """
        if self._current_file is None or not self._source_columns:
            return False
        selections = self.get_selected_mapping()
        if any(not selections.get(req) for req in REQUIRED_FIELDS):
            return False
        return len(self._duplicate_selected_columns()) == 0

    def _on_mapping_combo_changed(self) -> None:
        if self._suppress_signals:
            return
        self._refresh_mapping_badges()
        self.configuration_invalidated.emit()

    def _refresh_mapping_badges(self) -> None:
        has_file = self._current_file is not None and bool(self._source_columns)
        selections = self.get_selected_mapping()
        duplicates = self._duplicate_selected_columns()
        non_numeric = self._non_numeric_mapped_fields()

        mapped_required = 0
        for field_name in CANONICAL_FIELDS:
            badge = self.field_badges[field_name]
            selected = selections.get(field_name)
            is_required = field_name in REQUIRED_FIELDS

            if not has_file:
                set_badge_style(
                    badge,
                    "neutral",
                    "Waiting" if is_required else "Optional",
                )
                continue

            if selected and selected in duplicates:
                set_badge_style(badge, "error", "Duplicate")
            elif field_name in non_numeric:
                set_badge_style(badge, "warning", "Non-numeric")
                if is_required:
                    mapped_required += 1
            elif selected:
                set_badge_style(badge, "success", "Mapped")
                if is_required:
                    mapped_required += 1
            elif is_required:
                set_badge_style(badge, "error", "Required")
            else:
                set_badge_style(badge, "neutral", "Optional")

        guard_messages: list[str] = []
        for dup_col, fields in duplicates.items():
            labels = ", ".join(FIELD_LABELS[f] for f in fields)
            guard_messages.append(
                f"Column '{dup_col}' is mapped to multiple fields ({labels})."
            )
        for bad_field, bad_col in non_numeric.items():
            guard_messages.append(
                f"Warning: '{FIELD_LABELS[bad_field]}' expects numbers, "
                f"but column '{bad_col}' appears to contain text."
            )

        if guard_messages:
            has_blocking_dup = bool(duplicates)
            variant = "error" if has_blocking_dup else "warning"
            fg = BADGE_ERROR_FG if has_blocking_dup else BADGE_WARNING_FG
            self.mapping_guard_banner.setProperty("banner", variant)
            polish_widget(self.mapping_guard_banner)
            self.mapping_guard_label.setStyleSheet(
                f"color: {fg}; font-size: 12px; font-weight: 600; background: transparent;"
            )
            self.mapping_guard_label.setText("  •  ".join(guard_messages))
            self.mapping_guard_banner.show()
        else:
            self.mapping_guard_banner.hide()

        if not has_file:
            set_badge_style(
                self.mapping_summary_badge,
                "neutral",
                "Load a file to map columns",
            )
        elif duplicates:
            set_badge_style(
                self.mapping_summary_badge,
                "error",
                "Duplicate column selected",
            )
        elif non_numeric:
            set_badge_style(
                self.mapping_summary_badge,
                "warning",
                "Type mismatch warning",
            )
        elif mapped_required == len(REQUIRED_FIELDS):
            set_badge_style(
                self.mapping_summary_badge,
                "success",
                f"{mapped_required} / {len(REQUIRED_FIELDS)} Required Mapped",
            )
        else:
            missing_count = len(REQUIRED_FIELDS) - mapped_required
            set_badge_style(
                self.mapping_summary_badge,
                "warning",
                f"{missing_count} Required Missing",
            )

        self.readiness_changed.emit(self.is_ready_for_analysis())

    def compute_pre_analysis_quality_report(self) -> dict | None:
        """Compute live ``validate_data()`` summary on the currently mapped DataFrame."""
        if self._full_df is None or not self._source_columns:
            return None
        if self._duplicate_selected_columns():
            return None
        rename_map = build_pipeline_column_map(
            self.get_selected_mapping(),
            self._source_columns,
        )
        renamed = (
            self._full_df.rename(columns=rename_map)
            if rename_map
            else self._full_df
        )
        try:
            return validate_data(
                renamed,
                decimal_separator=self._selected_decimal_separator(),
                dayfirst=self.dayfirst_checkbox.isChecked(),
            )
        except Exception:
            return None

    def build_analysis_config(
        self,
        *,
        currency_symbol: str = "EGP",
        cleaning_overrides: dict | None = None,
    ) -> AnalysisConfig:
        """Build a stateless ``AnalysisConfig`` from Import & Quality UI controls."""
        column_map = build_pipeline_column_map(
            self.get_selected_mapping(),
            self._source_columns,
        )
        kwargs: dict = {
            "encoding": self._selected_encoding(),
            "sheet_name": self._selected_sheet_name(),
            "decimal_separator": self._selected_decimal_separator(),
            "dayfirst": self.dayfirst_checkbox.isChecked(),
            "column_map": column_map or None,
            "currency_symbol": currency_symbol,
            "generate_charts": False,
            "export_excel": False,
        }
        if cleaning_overrides:
            kwargs.update(cleaning_overrides)
        return AnalysisConfig(**kwargs)
