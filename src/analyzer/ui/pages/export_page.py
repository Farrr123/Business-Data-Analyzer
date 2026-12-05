"""Phase 4C One-Click Report Export Center with cross-platform writable paths."""

from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from analyzer.config import get_default_output_dir
from analyzer.ui.icons import nav_icon_size, svg_icon, svg_pixmap
from analyzer.ui.theme import (
    BADGE_SUCCESS_FG,
    TEXT_PRIMARY,
    apply_card_shadow,
    set_badge_style,
)
from analyzer.ui.widgets import NoScrollComboBox, StyledCheckBox
from analyzer.ui.workers import ExportOutcome

CURRENCIES: tuple[str, ...] = ("EGP", "SAR", "USD", "EUR", "AED")

WORKBOOK_SHEETS_INFO: tuple[tuple[str, str], ...] = (
    ("Summary", "Executive KPI cards, deterministic insights, and 3 native charts"),
    ("By Product", "Pareto ABC classification, revenue share %, and profit chart"),
    ("By Region", "Descending regional revenue distribution and volume chart"),
    ("By Payment Method", "Order count, volume, and channel share breakdown"),
    ("Financial KPIs", "Known-cost margins, ISNUMBER period growth, and SKU margins"),
)


def _qt_documents_hint() -> str:
    return QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.DocumentsLocation
    )


class ExportPage(QWidget):
    """Executive Excel workbook & high-resolution chart export workspace."""

    export_requested = Signal(object, str, bool, object)
    currency_changed = Signal(str)

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        initial_export_dir: Path | None = None,
    ) -> None:
        super().__init__(parent)
        self._suppress_signals = False
        self._analysis_ready = False
        self._last_saved_excel: Path | None = None
        docs_hint = _qt_documents_hint()
        self._last_export_dir: Path = initial_export_dir or get_default_output_dir(
            "exports",
            documents_hint=docs_hint,
        )
        self._default_charts_dir: Path = get_default_output_dir(
            "charts",
            documents_hint=docs_hint,
        )
        self._source_stem: str = "sales"

        self._build_ui()

    @property
    def last_export_dir(self) -> Path:
        """Return the most recently chosen export directory."""
        return self._last_export_dir

    def set_last_export_dir(self, directory: Path) -> None:
        """Restore persisted export directory and update default destination."""
        self._last_export_dir = directory
        self.excel_path_edit.setText(
            str(self._last_export_dir / f"{self._source_stem}_report.xlsx")
        )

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
        page_layout.setContentsMargins(24, 18, 24, 24)
        page_layout.setSpacing(16)

        header_box = QVBoxLayout()
        header_box.setSpacing(2)
        title_lbl = QLabel("Export Center", container)
        title_lbl.setProperty("role", "pageTitle")
        sub_lbl = QLabel(
            "Generate a formula-injection-protected Excel workbook and optional "
            "300-DPI PNG charts without freezing the workspace.",
            container,
        )
        sub_lbl.setProperty("role", "pageSubtitle")
        sub_lbl.setWordWrap(True)
        header_box.addWidget(title_lbl)
        header_box.addWidget(sub_lbl)
        page_layout.addLayout(header_box)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(18)
        cards_row.addWidget(self._build_config_card(container), stretch=3)
        cards_row.addWidget(self._build_status_card(container), stretch=2)
        page_layout.addLayout(cards_row)
        page_layout.addStretch()

        scroll.setWidget(container)
        root_layout.addWidget(scroll)

    def _build_config_card(self, parent: QWidget) -> QFrame:
        card = QFrame(parent)
        card.setProperty("card", True)
        apply_card_shadow(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 20, 22, 22)
        layout.setSpacing(14)

        title = QLabel("Export Configuration", card)
        title.setProperty("role", "cardTitle")
        sub = QLabel(
            "Choose currency formatting, destination workbook path, and optional chart output.",
            card,
        )
        sub.setProperty("role", "cardSubtitle")
        sub.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(sub)

        curr_box = QVBoxLayout()
        curr_box.setSpacing(4)
        curr_lbl = QLabel("Report Currency Symbol", card)
        curr_lbl.setStyleSheet(
            "font-size: 12px; font-weight: 600; background: transparent;"
        )
        self.currency_combo = NoScrollComboBox(card)
        self.currency_combo.setMaximumWidth(200)
        for code in CURRENCIES:
            self.currency_combo.addItem(code, code)
        self.currency_combo.currentIndexChanged.connect(
            self._on_currency_combo_changed
        )
        curr_box.addWidget(curr_lbl)
        curr_box.addWidget(self.currency_combo)
        layout.addLayout(curr_box)

        xlsx_box = QVBoxLayout()
        xlsx_box.setSpacing(4)
        xlsx_lbl = QLabel("Output Excel Workbook (.xlsx)", card)
        xlsx_lbl.setStyleSheet(
            "font-size: 12px; font-weight: 600; background: transparent;"
        )
        xlsx_row = QHBoxLayout()
        xlsx_row.setSpacing(8)
        self.excel_path_edit = QLineEdit(
            str(self._last_export_dir / "sales_report.xlsx"),
            card,
        )
        self.browse_excel_btn = QPushButton("Browse…", card)
        self.browse_excel_btn.setProperty("secondary", True)
        self.browse_excel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_excel_btn.clicked.connect(self._on_browse_excel)
        xlsx_row.addWidget(self.excel_path_edit, stretch=1)
        xlsx_row.addWidget(self.browse_excel_btn)
        xlsx_box.addWidget(xlsx_lbl)
        xlsx_box.addLayout(xlsx_row)
        layout.addLayout(xlsx_box)

        charts_box = QVBoxLayout()
        charts_box.setSpacing(6)
        self.export_charts_cb = StyledCheckBox(
            "Also export high-resolution PNG charts (300 DPI)",
            card,
        )
        self.export_charts_cb.setChecked(False)
        self.export_charts_cb.toggled.connect(self._on_charts_toggled)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(8)
        self.charts_dir_edit = QLineEdit(str(self._default_charts_dir), card)
        self.charts_dir_edit.setEnabled(False)
        self.browse_charts_btn = QPushButton("Choose Folder…", card)
        self.browse_charts_btn.setProperty("secondary", True)
        self.browse_charts_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_charts_btn.setEnabled(False)
        self.browse_charts_btn.clicked.connect(self._on_browse_charts_dir)
        charts_row.addWidget(self.charts_dir_edit, stretch=1)
        charts_row.addWidget(self.browse_charts_btn)

        charts_box.addWidget(self.export_charts_cb)
        charts_box.addLayout(charts_row)
        layout.addLayout(charts_box)

        layout.addSpacing(6)

        btn_row = QHBoxLayout()
        self.export_btn = QPushButton("Export Excel Report", card)
        self.export_btn.setObjectName("primaryCta")
        self.export_btn.setIcon(svg_icon("download", color="#FFFFFF", size=14))
        self.export_btn.setIconSize(nav_icon_size(14))
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.setEnabled(False)
        self.export_btn.clicked.connect(self._on_export_clicked)
        btn_row.addWidget(self.export_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        layout.addStretch()
        return card

    def _build_status_card(self, parent: QWidget) -> QFrame:
        card = QFrame(parent)
        card.setProperty("card", True)
        apply_card_shadow(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 20, 22, 22)
        layout.setSpacing(12)

        top_row = QHBoxLayout()
        title = QLabel("Workbook Architecture", card)
        title.setProperty("role", "cardTitle")
        sec_badge = QLabel(
            "Formula-Injection Protected · LibreOffice & Excel Ready",
            card,
        )
        set_badge_style(sec_badge, "info")
        top_row.addWidget(title)
        top_row.addStretch()
        layout.addLayout(top_row)
        layout.addWidget(sec_badge, alignment=Qt.AlignmentFlag.AlignLeft)

        sheets_list = QVBoxLayout()
        sheets_list.setSpacing(7)
        for idx, (sheet_name, desc) in enumerate(WORKBOOK_SHEETS_INFO, start=1):
            row = QHBoxLayout()
            row.setSpacing(8)
            check_lbl = QLabel(card)
            check_lbl.setPixmap(
                svg_pixmap("check-circle", color=BADGE_SUCCESS_FG, size=15)
            )
            check_lbl.setFixedSize(16, 16)

            txt = QLabel(f"<b>{idx}. {sheet_name}</b> — {desc}", card)
            txt.setWordWrap(True)
            txt.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Minimum,
            )
            txt.setStyleSheet(
                f"color: {TEXT_PRIMARY}; font-size: 12px; background: transparent;"
            )
            row.addWidget(check_lbl, alignment=Qt.AlignmentFlag.AlignTop)
            row.addWidget(txt, stretch=1)
            sheets_list.addLayout(row)
        layout.addLayout(sheets_list)

        status_box = QFrame(card)
        status_box.setProperty("subcard", True)
        s_layout = QVBoxLayout(status_box)
        s_layout.setContentsMargins(14, 12, 14, 12)
        s_layout.setSpacing(8)

        self.export_status_badge = QLabel("Run analysis first", status_box)
        set_badge_style(self.export_status_badge, "neutral")

        self.export_path_label = QLabel(
            "Complete an analysis run to unlock one-click workbook export.",
            status_box,
        )
        self.export_path_label.setProperty("role", "cardSubtitle")
        self.export_path_label.setWordWrap(True)
        self.export_path_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )

        actions_row = QHBoxLayout()
        actions_row.setSpacing(8)
        self.open_report_btn = QPushButton("Open Report", status_box)
        self.open_report_btn.setProperty("secondary", True)
        self.open_report_btn.setIcon(
            svg_icon("external-link", color=TEXT_PRIMARY, size=13)
        )
        self.open_report_btn.setIconSize(nav_icon_size(13))
        self.open_report_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_report_btn.clicked.connect(self._on_open_report)
        self.open_report_btn.hide()

        self.open_folder_btn = QPushButton("Open Containing Folder", status_box)
        self.open_folder_btn.setProperty("secondary", True)
        self.open_folder_btn.setIcon(
            svg_icon("folder-open", color=TEXT_PRIMARY, size=13)
        )
        self.open_folder_btn.setIconSize(nav_icon_size(13))
        self.open_folder_btn.clicked.connect(self._on_open_folder)
        self.open_folder_btn.hide()

        actions_row.addWidget(self.open_report_btn)
        actions_row.addWidget(self.open_folder_btn)
        actions_row.addStretch()

        s_layout.addWidget(
            self.export_status_badge, alignment=Qt.AlignmentFlag.AlignLeft
        )
        s_layout.addWidget(self.export_path_label)
        s_layout.addLayout(actions_row)

        layout.addWidget(status_box)
        layout.addStretch()
        return card

    def set_default_source_file(self, source_path: Path) -> None:
        """Update the default output filename stem from the loaded dataset."""
        self._source_stem = source_path.stem or "sales"
        default_xlsx = self._last_export_dir / f"{self._source_stem}_report.xlsx"
        self.excel_path_edit.setText(str(default_xlsx))

    def set_currency_quietly(self, code: str) -> None:
        """Sync currency selection from MainWindow toolbar without feedback loop."""
        self._suppress_signals = True
        try:
            idx = self.currency_combo.findData(code)
            if idx >= 0:
                self.currency_combo.setCurrentIndex(idx)
        finally:
            self._suppress_signals = False

    def _on_currency_combo_changed(self) -> None:
        if self._suppress_signals:
            return
        code = str(self.currency_combo.currentData() or "EGP")
        self.currency_changed.emit(code)

    def _on_charts_toggled(self, checked: bool) -> None:
        self.charts_dir_edit.setEnabled(checked)
        self.browse_charts_btn.setEnabled(checked)

    def _on_browse_excel(self) -> None:
        current = Path(self.excel_path_edit.text().strip() or "sales_report.xlsx")
        selected, _ = QFileDialog.getSaveFileName(
            self,
            "Save Excel Report",
            str(current),
            "Excel Workbook (*.xlsx)",
        )
        if selected:
            out = Path(selected)
            if out.suffix.lower() != ".xlsx":
                out = out.with_suffix(".xlsx")
            self._last_export_dir = out.parent
            self.excel_path_edit.setText(str(out))

    def _on_browse_charts_dir(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self,
            "Select Charts Output Directory",
            self.charts_dir_edit.text().strip() or str(self._default_charts_dir),
        )
        if selected:
            self.charts_dir_edit.setText(selected)

    def set_analysis_available(self, available: bool) -> None:
        """Enable or invalidate export readiness based on active PipelineResult."""
        self._analysis_ready = available
        self.export_btn.setEnabled(available)
        if not available:
            self._last_saved_excel = None
            self.open_report_btn.hide()
            self.open_folder_btn.hide()
            set_badge_style(
                self.export_status_badge, "neutral", "Run analysis first"
            )
            self.export_path_label.setText(
                "Complete an analysis run to unlock one-click workbook export."
            )
        else:
            if self._last_saved_excel is None:
                set_badge_style(
                    self.export_status_badge, "info", "Ready to export"
                )
                self.export_path_label.setText(
                    "Analysis results are active. Click 'Export Excel Report' to save."
                )

    def _on_export_clicked(self) -> None:
        if not self._analysis_ready:
            return
        raw_xlsx = self.excel_path_edit.text().strip()
        if not raw_xlsx:
            return
        xlsx_path = Path(raw_xlsx)
        if xlsx_path.suffix.lower() != ".xlsx":
            xlsx_path = xlsx_path.with_suffix(".xlsx")
            self.excel_path_edit.setText(str(xlsx_path))

        self._last_export_dir = xlsx_path.parent
        currency = str(self.currency_combo.currentData() or "EGP")
        export_charts = self.export_charts_cb.isChecked()
        charts_dir = (
            Path(self.charts_dir_edit.text().strip())
            if export_charts and self.charts_dir_edit.text().strip()
            else None
        )
        self.export_requested.emit(xlsx_path, currency, export_charts, charts_dir)

    def set_export_completed(self, outcome: ExportOutcome) -> None:
        """Update status badge, path display, and quick-action buttons after export."""
        self._last_saved_excel = outcome.excel_path
        set_badge_style(
            self.export_status_badge, "success", "Workbook exported"
        )
        chart_note = (
            f" (+ {len(outcome.chart_paths)} PNG charts)"
            if outcome.chart_paths
            else ""
        )
        self.export_path_label.setText(
            f"Saved to: {outcome.excel_path}{chart_note}"
        )
        self.open_report_btn.show()
        self.open_folder_btn.show()

    def set_export_failed(self, error_msg: str) -> None:
        """Display export error feedback."""
        set_badge_style(self.export_status_badge, "error", "Export failed")
        self.export_path_label.setText(f"Error: {error_msg}")

    def _on_open_report(self) -> None:
        if self._last_saved_excel is not None and self._last_saved_excel.is_file():
            resolved = Path(self._last_saved_excel).resolve()
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(resolved)))

    def _on_open_folder(self) -> None:
        if self._last_saved_excel is not None:
            resolved_dir = Path(self._last_saved_excel).resolve().parent
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(resolved_dir)))
