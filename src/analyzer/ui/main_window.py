"""Main executive desktop window wiring Import, Quality, Insights, Export, and QSettings."""

from pathlib import Path

from PySide6.QtCore import QByteArray, QSettings, Qt, QThread, Signal
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from analyzer import __version__
from analyzer.models import PipelineResult
from analyzer.ui.icons import create_app_icon, nav_icon_size, svg_icon, svg_pixmap
from analyzer.ui.pages.export_page import CURRENCIES, ExportPage
from analyzer.ui.pages.import_page import ImportPage
from analyzer.ui.pages.insights_page import InsightsPage
from analyzer.ui.pages.quality_page import QualityPage
from analyzer.ui.theme import (
    BADGE_ERROR_FG,
    BADGE_SUCCESS_FG,
    BADGE_WARNING_FG,
    TEXT_SECONDARY,
    LoadingOverlay,
    polish_widget,
    set_badge_style,
)
from analyzer.ui.widgets import NoScrollComboBox
from analyzer.ui.workers import (
    ExportOutcome,
    ExportWorker,
    PipelineWorker,
    WorkerRunnerThread,
)

# Escaped '&&' prevents Qt mnemonic underscore rendering ('Import _Map').
NAV_SPEC: tuple[tuple[str, str], ...] = (
    ("Import && Map", "upload"),
    ("Quality && Clean", "shield-check"),
    ("Insights", "pie-chart"),
    ("Export", "download"),
)

SETTINGS_ORG = "BusinessDataAnalyzer"
SETTINGS_APP = "DesktopMVP"


class MainWindow(QMainWindow):
    """Primary 4-workspace desktop window for Business Data Analyzer."""

    analysis_completed = Signal(object)
    analysis_failed = Signal(str)
    export_completed = Signal(object)
    export_failed = Signal(str)

    def __init__(
        self,
        *,
        persist_settings: bool = True,
        settings: QSettings | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Business Data Analyzer")
        self.setWindowIcon(create_app_icon())
        self.resize(1320, 860)
        self.setMinimumSize(1020, 640)

        self._persist_settings = persist_settings
        self._injected_settings = settings
        self._suppress_currency_sync = False
        self._banner_context: str = ""
        self.latest_result: PipelineResult | None = None

        self._worker_thread: QThread | None = None
        self._worker: PipelineWorker | ExportWorker | None = None
        self._pending_completion: tuple[str, object] | None = None
        self.nav_buttons: list[QPushButton] = []

        self._build_ui()
        if self._persist_settings:
            self._restore_preferences()
        self._refresh_nav_icons()
        self.statusBar().showMessage("Ready — import a CSV or Excel dataset to begin.")

    def _get_settings(self) -> QSettings | None:
        if not self._persist_settings:
            return None
        if self._injected_settings is not None:
            return self._injected_settings
        return QSettings(SETTINGS_ORG, SETTINGS_APP)

    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("centralCanvas")
        root_row = QHBoxLayout(central)
        root_row.setContentsMargins(0, 0, 0, 0)
        root_row.setSpacing(0)

        sidebar = self._build_sidebar(central)
        root_row.addWidget(sidebar)

        self._workspace_wrapper = QWidget(central)
        self._workspace_wrapper.setObjectName("workspaceWrapper")
        wrapper_layout = QVBoxLayout(self._workspace_wrapper)
        wrapper_layout.setContentsMargins(0, 0, 0, 0)
        wrapper_layout.setSpacing(0)

        self._workspace_content = QWidget(self._workspace_wrapper)
        self._workspace_content.setObjectName("workspaceContent")
        content_layout = QVBoxLayout(self._workspace_content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        content_layout.addWidget(self._build_toolbar(self._workspace_content))
        content_layout.addWidget(self._build_feedback_banner(self._workspace_content))

        self.page_stack = QStackedWidget(self._workspace_content)

        self.import_page = ImportPage(self.page_stack)
        self.quality_page = QualityPage(self.page_stack)
        self.insights_page = InsightsPage(self.page_stack)
        self.export_page = ExportPage(self.page_stack)

        self.page_stack.addWidget(self.import_page)
        self.page_stack.addWidget(self.quality_page)
        self.page_stack.addWidget(self.insights_page)
        self.page_stack.addWidget(self.export_page)

        self.import_page.file_loaded.connect(self._on_file_loaded)
        self.import_page.readiness_changed.connect(self._on_readiness_changed)
        self.import_page.configuration_invalidated.connect(
            self._on_configuration_invalidated
        )

        self.quality_page.run_requested.connect(self.run_analysis)
        self.quality_page.policy_changed.connect(
            self._on_configuration_invalidated
        )

        self.export_page.currency_changed.connect(
            self._on_export_currency_changed
        )
        self.export_page.export_requested.connect(self.run_export)

        content_layout.addWidget(self.page_stack, stretch=1)
        wrapper_layout.addWidget(self._workspace_content)

        self.loading_overlay = LoadingOverlay(
            self._workspace_wrapper,
            blur_target=self._workspace_content,
        )

        root_row.addWidget(self._workspace_wrapper, stretch=1)
        self.setCentralWidget(central)

    def _build_sidebar(self, parent: QWidget) -> QFrame:
        sidebar = QFrame(parent)
        sidebar.setObjectName("frostedSidebar")
        sidebar.setFixedWidth(220)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 22, 16, 18)
        layout.setSpacing(6)

        app_title = QLabel("Business Data Analyzer", sidebar)
        app_title.setObjectName("sidebarAppTitle")
        app_title.setWordWrap(True)

        caption = QLabel("SALES & FINANCIAL SUITE", sidebar)
        caption.setObjectName("sidebarCaption")

        layout.addWidget(app_title)
        layout.addWidget(caption)
        layout.addSpacing(16)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        for idx, (label, _icon_name) in enumerate(NAV_SPEC):
            btn = QPushButton(label, sidebar)
            btn.setProperty("navItem", True)
            btn.setCheckable(True)
            btn.setIconSize(nav_icon_size(16))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if idx == 0:
                btn.setChecked(True)
            self.nav_group.addButton(btn, idx)
            self.nav_buttons.append(btn)
            layout.addWidget(btn)

        self.nav_group.idClicked.connect(self.switch_page)
        layout.addStretch()

        self.version_label = QLabel(
            f"v{__version__} · Local & Private", sidebar
        )
        self.version_label.setProperty("role", "cardSubtitle")
        layout.addWidget(self.version_label)
        return sidebar

    def _refresh_nav_icons(self) -> None:
        """Tint active sidebar icon crisp white and inactive icons dark slate."""
        for idx, btn in enumerate(self.nav_buttons):
            _, icon_name = NAV_SPEC[idx]
            color = "#FFFFFF" if btn.isChecked() else TEXT_SECONDARY
            btn.setIcon(svg_icon(icon_name, color=color, size=16))

    def _build_toolbar(self, parent: QWidget) -> QFrame:
        toolbar = QFrame(parent)
        toolbar.setObjectName("topToolbar")

        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(24, 11, 24, 11)
        layout.setSpacing(12)

        self.filename_pill = QLabel("No file loaded", toolbar)
        set_badge_style(self.filename_pill, "neutral")

        layout.addWidget(self.filename_pill)
        layout.addStretch()

        curr_lbl = QLabel("Currency", toolbar)
        curr_lbl.setProperty("role", "cardSubtitle")

        self.currency_combo = NoScrollComboBox(toolbar)
        for code in CURRENCIES:
            self.currency_combo.addItem(code, code)
        self.currency_combo.currentIndexChanged.connect(
            self._on_toolbar_currency_changed
        )

        self.run_analysis_btn = QPushButton("Run Analysis", toolbar)
        self.run_analysis_btn.setObjectName("primaryCta")
        self.run_analysis_btn.setIcon(svg_icon("play", color="#FFFFFF", size=13))
        self.run_analysis_btn.setIconSize(nav_icon_size(13))
        self.run_analysis_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_analysis_btn.setEnabled(False)
        self.run_analysis_btn.clicked.connect(self.run_analysis)

        layout.addWidget(curr_lbl)
        layout.addWidget(self.currency_combo)
        layout.addSpacing(4)
        layout.addWidget(self.run_analysis_btn)
        return toolbar

    def _build_feedback_banner(self, parent: QWidget) -> QWidget:
        wrapper = QWidget(parent)
        wrapper_layout = QVBoxLayout(wrapper)
        wrapper_layout.setContentsMargins(24, 10, 24, 0)
        wrapper_layout.setSpacing(0)

        self.feedback_banner = QFrame(wrapper)
        self.feedback_banner.setObjectName("feedbackBanner")
        self.feedback_banner.setProperty("bannerType", "success")

        banner_row = QHBoxLayout(self.feedback_banner)
        banner_row.setContentsMargins(14, 7, 10, 7)
        banner_row.setSpacing(10)

        self.feedback_icon = QLabel(self.feedback_banner)
        self.feedback_icon.setFixedSize(16, 16)

        self.feedback_label = QLabel("", self.feedback_banner)
        self.feedback_label.setWordWrap(True)
        self.feedback_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )

        self.feedback_action_btn = QPushButton(
            "View Insights →",
            self.feedback_banner,
        )
        self.feedback_action_btn.setObjectName("bannerActionBtn")
        self.feedback_action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.feedback_action_btn.clicked.connect(lambda: self.switch_page(2))
        self.feedback_action_btn.hide()

        self.feedback_close_btn = QPushButton(self.feedback_banner)
        self.feedback_close_btn.setObjectName("bannerCloseBtn")
        self.feedback_close_btn.setFixedSize(24, 24)
        self.feedback_close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.feedback_close_btn.setToolTip("Dismiss alert")
        self.feedback_close_btn.clicked.connect(self.dismiss_banner)

        banner_row.addWidget(self.feedback_icon)
        banner_row.addWidget(self.feedback_label, stretch=1)
        banner_row.addWidget(self.feedback_action_btn)
        banner_row.addWidget(self.feedback_close_btn)

        wrapper.hide()
        self._feedback_wrapper = wrapper
        wrapper_layout.addWidget(self.feedback_banner)
        return wrapper

    def dismiss_banner(self) -> None:
        """Hide the contextual top feedback banner."""
        self._banner_context = ""
        self._feedback_wrapper.hide()

    def _show_banner(
        self,
        variant: str,
        message: str,
        *,
        context: str = "",
        show_insights_action: bool = False,
    ) -> None:
        fg_map = {
            "success": (BADGE_SUCCESS_FG, "check-circle"),
            "warning": (BADGE_WARNING_FG, "alert-triangle"),
            "error": (BADGE_ERROR_FG, "alert-triangle"),
        }
        fg_color, icon_name = fg_map.get(
            variant, (BADGE_SUCCESS_FG, "check-circle")
        )
        self._banner_context = context
        self.feedback_banner.setProperty("bannerType", variant)
        polish_widget(self.feedback_banner)
        self.feedback_icon.setPixmap(
            svg_pixmap(icon_name, color=fg_color, size=15)
        )
        self.feedback_close_btn.setIcon(svg_icon("x", color=fg_color, size=14))
        self.feedback_close_btn.setIconSize(nav_icon_size(14))
        self.feedback_label.setStyleSheet(
            f"color: {fg_color}; font-size: 12px; font-weight: 600; background: transparent;"
        )
        self.feedback_label.setText(message)
        self.feedback_action_btn.setVisible(show_insights_action)
        self._feedback_wrapper.show()

    def switch_page(self, index: int) -> None:
        """Switch the active workspace view and sync sidebar selection and banner."""
        if 0 <= index < self.page_stack.count():
            self.page_stack.setCurrentIndex(index)
            if 0 <= index < len(self.nav_buttons):
                self.nav_buttons[index].setChecked(True)
            self._refresh_nav_icons()

            # Avoid redundant double-green banner stacking when viewing Insights.
            if index == 2 and self._banner_context == "analysis_success":
                self._feedback_wrapper.hide()

    def _on_toolbar_currency_changed(self) -> None:
        if self._suppress_currency_sync:
            return
        code = self.currency_combo.currentText() or "EGP"
        self.export_page.set_currency_quietly(code)
        self.insights_page.set_currency(code)
        settings = self._get_settings()
        if settings is not None:
            settings.setValue("currency", code)

    def _on_export_currency_changed(self, code: str) -> None:
        self._suppress_currency_sync = True
        try:
            idx = self.currency_combo.findData(code)
            if idx >= 0:
                self.currency_combo.setCurrentIndex(idx)
        finally:
            self._suppress_currency_sync = False
        self.insights_page.set_currency(code)
        settings = self._get_settings()
        if settings is not None:
            settings.setValue("currency", code)

    def _invalidate_stale_results(self) -> None:
        """Clear stale PipelineResult across all workspaces immediately."""
        self.latest_result = None
        self.insights_page.clear_results()
        self.export_page.set_analysis_available(False)
        pre_report = self.import_page.compute_pre_analysis_quality_report()
        self.quality_page.clear_post_run_results(pre_report)

    def _on_configuration_invalidated(self) -> None:
        self._invalidate_stale_results()
        self.dismiss_banner()

    def _on_file_loaded(self, path_obj: object) -> None:
        if isinstance(path_obj, Path):
            set_badge_style(self.filename_pill, "success", path_obj.name)
            self.filename_pill.setToolTip(str(path_obj))
            self.export_page.set_default_source_file(path_obj)
            pre_report = self.import_page.compute_pre_analysis_quality_report()
            self.quality_page.update_pre_analysis_quality(pre_report)
            self.dismiss_banner()
            self.statusBar().showMessage(f"Loaded '{path_obj.name}'.")

    def _on_readiness_changed(self, is_ready: bool) -> None:
        is_busy = (
            self._worker_thread is not None and self._worker_thread.isRunning()
        )
        can_run = is_ready and not is_busy
        self.run_analysis_btn.setEnabled(can_run)
        self.quality_page.set_run_enabled(can_run)
        if is_ready and self.latest_result is None:
            pre_report = self.import_page.compute_pre_analysis_quality_report()
            self.quality_page.update_pre_analysis_quality(pre_report)

    def run_analysis(self) -> None:
        """Execute ``run_pipeline`` asynchronously via ``PipelineWorker`` on a QThread."""
        if self._worker_thread is not None and self._worker_thread.isRunning():
            return

        source = self.import_page.current_file_path
        if source is None or not self.import_page.is_ready_for_analysis():
            return

        currency = self.currency_combo.currentText() or "EGP"
        cleaning_overrides = self.quality_page.get_cleaning_overrides()
        config = self.import_page.build_analysis_config(
            currency_symbol=currency,
            cleaning_overrides=cleaning_overrides,
        )

        self.run_analysis_btn.setEnabled(False)
        self.quality_page.set_run_enabled(False)
        self.export_page.set_analysis_available(False)
        self.dismiss_banner()
        self.loading_overlay.start(
            "Starting analysis…", 5, title="Running Analysis…"
        )
        self.statusBar().showMessage("Running analysis pipeline…")

        worker = PipelineWorker(source, config)
        thread = WorkerRunnerThread(worker, self)

        worker.progress.connect(
            self._on_worker_progress, Qt.ConnectionType.QueuedConnection
        )
        worker.finished.connect(
            self._on_analysis_finished, Qt.ConnectionType.QueuedConnection
        )
        worker.error.connect(
            self._on_analysis_error, Qt.ConnectionType.QueuedConnection
        )
        thread.finished.connect(
            self._on_thread_finished, Qt.ConnectionType.QueuedConnection
        )

        self._worker = worker
        self._worker_thread = thread
        thread.start()

    def run_export(
        self,
        excel_path_obj: object,
        currency: str,
        export_charts: bool,
        charts_dir_obj: object,
    ) -> None:
        """Execute Excel + optional PNG export asynchronously on a QThread."""
        if self._worker_thread is not None and self._worker_thread.isRunning():
            return
        if (
            self.latest_result is None
            or self.latest_result.status != "success"
            or not isinstance(excel_path_obj, Path)
        ):
            return

        charts_dir = (
            charts_dir_obj if isinstance(charts_dir_obj, Path) else None
        )

        self.run_analysis_btn.setEnabled(False)
        self.quality_page.set_run_enabled(False)
        self.export_page.export_btn.setEnabled(False)
        self.loading_overlay.start(
            "Preparing Excel export…", 15, title="Exporting Report…"
        )
        self.statusBar().showMessage("Exporting formatted Excel report…")

        worker = ExportWorker(
            self.latest_result,
            excel_path_obj,
            currency_symbol=currency,
            export_charts=export_charts,
            charts_dir=charts_dir,
        )
        thread = WorkerRunnerThread(worker, self)

        worker.progress.connect(
            self._on_worker_progress, Qt.ConnectionType.QueuedConnection
        )
        worker.finished.connect(
            self._on_export_finished, Qt.ConnectionType.QueuedConnection
        )
        worker.error.connect(
            self._on_export_error, Qt.ConnectionType.QueuedConnection
        )
        thread.finished.connect(
            self._on_thread_finished, Qt.ConnectionType.QueuedConnection
        )

        self._worker = worker
        self._worker_thread = thread
        thread.start()

    def _on_worker_progress(self, stage_text: str, percent: int) -> None:
        self.loading_overlay.update_progress(stage_text, percent)
        self.statusBar().showMessage(f"{stage_text} ({percent}%)")

    def _on_analysis_finished(self, result_obj: object) -> None:
        self.loading_overlay.stop()
        if not isinstance(result_obj, PipelineResult):
            return

        currency = self.currency_combo.currentText() or "EGP"

        if result_obj.status == "success" and result_obj.analysis_results is not None:
            self.latest_result = result_obj
            self.quality_page.update_from_result(result_obj)
            self.insights_page.update_from_result(result_obj, currency=currency)
            self.export_page.set_analysis_available(True)

            rows = (
                len(result_obj.cleaned_df)
                if result_obj.cleaned_df is not None
                else 0
            )
            total_rev = float(
                result_obj.analysis_results.get("total_revenue", 0.0)
            )
            warn_count = len(result_obj.warnings)
            warn_note = f" · {warn_count} notice(s)" if warn_count else ""
            msg = (
                f"Analysis complete — {rows:,} valid rows · "
                f"Total Revenue: {total_rev:,.2f} {currency}{warn_note}"
            )
            current_idx = self.page_stack.currentIndex()
            if current_idx != 2:
                self._show_banner(
                    "success",
                    msg,
                    context="analysis_success",
                    show_insights_action=(current_idx in (0, 1)),
                )
            else:
                self.dismiss_banner()
            self.statusBar().showMessage(msg)
        else:
            self._invalidate_stale_results()
            self.quality_page.update_from_result(result_obj)
            if result_obj.status == "stopped_missing_columns":
                missing = result_obj.quality_report["critical_issues"][
                    "missing_required_columns"
                ]
                msg = (
                    "Analysis stopped — missing required columns: "
                    f"{', '.join(missing)}"
                )
                self._show_banner("error", msg, context="analysis_stopped")
            else:
                msg = (
                    "Analysis stopped — no valid sales rows remained after "
                    "cleaning (check numeric column mappings)."
                )
                self._show_banner("error", msg, context="analysis_stopped")
            self.statusBar().showMessage(msg)

        self._pending_completion = ("analysis_completed", result_obj)

    def _on_analysis_error(self, error_message: str) -> None:
        self.loading_overlay.stop()
        self._invalidate_stale_results()
        msg = f"Analysis failed: {error_message}"
        self._show_banner("error", msg, context="analysis_error")
        self.statusBar().showMessage(msg)
        self._pending_completion = ("analysis_failed", error_message)

    def _on_export_finished(self, outcome_obj: object) -> None:
        self.loading_overlay.stop()
        if isinstance(outcome_obj, ExportOutcome):
            self.export_page.set_export_completed(outcome_obj)
            msg = f"Exported report to '{outcome_obj.excel_path.name}'."
            self._show_banner("success", msg, context="export_success")
            self.statusBar().showMessage(msg)
            settings = self._get_settings()
            if settings is not None:
                settings.setValue(
                    "last_export_dir", str(outcome_obj.excel_path.parent)
                )
            self._pending_completion = ("export_completed", outcome_obj)

    def _on_export_error(self, error_message: str) -> None:
        self.loading_overlay.stop()
        self.export_page.set_export_failed(error_message)
        msg = f"Export failed: {error_message}"
        self._show_banner("error", msg, context="export_error")
        self.statusBar().showMessage(msg)
        self._pending_completion = ("export_failed", error_message)

    def _on_thread_finished(self) -> None:
        thread = self._worker_thread
        if thread is not None:
            thread.wait(3000)
        self._worker_thread = None
        self._worker = None
        if thread is not None:
            thread.deleteLater()

        ready = self.import_page.is_ready_for_analysis()
        self.run_analysis_btn.setEnabled(ready)
        self.quality_page.set_run_enabled(ready)
        self.export_page.export_btn.setEnabled(
            self.latest_result is not None
            and self.latest_result.status == "success"
        )

        pending = self._pending_completion
        self._pending_completion = None
        if pending is not None:
            sig_name, payload = pending
            if sig_name == "analysis_completed":
                self.analysis_completed.emit(payload)
            elif sig_name == "analysis_failed":
                self.analysis_failed.emit(str(payload))
            elif sig_name == "export_completed":
                self.export_completed.emit(payload)
            elif sig_name == "export_failed":
                self.export_failed.emit(str(payload))

    def _restore_preferences(self) -> None:
        """Restore lightweight session preferences safely via QSettings."""
        settings = self._get_settings()
        if settings is None:
            return
        try:
            saved_currency = settings.value("currency", "EGP")
            if isinstance(saved_currency, str) and saved_currency in CURRENCIES:
                self._suppress_currency_sync = True
                try:
                    idx = self.currency_combo.findData(saved_currency)
                    if idx >= 0:
                        self.currency_combo.setCurrentIndex(idx)
                finally:
                    self._suppress_currency_sync = False
                self.export_page.set_currency_quietly(saved_currency)
                self.insights_page.set_currency(saved_currency)

            browse_dir = settings.value("last_browse_dir")
            if isinstance(browse_dir, str) and browse_dir:
                self.import_page.set_last_browse_dir(Path(browse_dir))

            export_dir = settings.value("last_export_dir")
            if isinstance(export_dir, str) and export_dir:
                self.export_page.set_last_export_dir(Path(export_dir))

            cleaning_prefs: dict = {}
            for key in (
                "missing_strategy",
                "outlier_method",
                "outlier_action",
                "outlier_mode",
                "growth_freq",
            ):
                val = settings.value(f"cleaning/{key}")
                if isinstance(val, str) and val:
                    cleaning_prefs[key] = val
            if cleaning_prefs:
                self.quality_page.apply_saved_defaults(cleaning_prefs)

            geometry = settings.value("window_geometry")
            if isinstance(geometry, QByteArray) and not geometry.isEmpty():
                self.restoreGeometry(geometry)
        except Exception:
            pass

    def _save_preferences(self) -> None:
        """Persist lightweight session preferences via QSettings."""
        settings = self._get_settings()
        if settings is None:
            return
        try:
            settings.setValue(
                "currency", self.currency_combo.currentText() or "EGP"
            )
            settings.setValue(
                "last_browse_dir", str(self.import_page.last_browse_dir)
            )
            settings.setValue(
                "last_export_dir", str(self.export_page.last_export_dir)
            )
            overrides = self.quality_page.get_cleaning_overrides()
            for key in (
                "missing_strategy",
                "outlier_method",
                "outlier_action",
                "outlier_mode",
                "growth_freq",
            ):
                if key in overrides and overrides[key] is not None:
                    settings.setValue(f"cleaning/{key}", str(overrides[key]))
            settings.setValue("window_geometry", self.saveGeometry())
            settings.sync()
        except Exception:
            pass

    def _shutdown_active_worker(self) -> None:
        """Disconnect signals and join any active worker thread cleanly."""
        thread = self._worker_thread
        worker = self._worker
        self._pending_completion = None
        if worker is not None:
            for sig in (worker.progress, worker.finished, worker.error):
                try:
                    sig.disconnect()
                except (RuntimeError, TypeError):
                    pass
        if thread is not None:
            try:
                thread.finished.disconnect()
            except (RuntimeError, TypeError):
                pass
            if thread.isRunning():
                thread.quit()
                thread.wait(5000)
        self.loading_overlay.stop()
        self._worker_thread = None
        self._worker = None

    def closeEvent(self, event: QCloseEvent) -> None:
        """Persist settings and shut down any active background worker cleanly."""
        self._save_preferences()
        self._shutdown_active_worker()
        super().closeEvent(event)
