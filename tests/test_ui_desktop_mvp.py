"""Comprehensive headless tests for the complete 4-page PySide6 Desktop MVP."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook
from PySide6.QtCore import QEventLoop, QPoint, QPointF, QSettings, Qt, QTimer
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

from analyzer.config import CHARTS_DIR, DEFAULT_DATA_FILE, EXPORTS_DIR
from analyzer.ui.main_window import MainWindow
from analyzer.ui.pages.insights_page import build_product_abc_dataframe
from analyzer.ui.table_model import PandasTableModel, is_identifier_column_name
from analyzer.ui.theme import build_stylesheet
from analyzer.ui.widgets import NoScrollComboBox


@pytest.fixture(scope="module")
def qapp():
    """Shared headless QApplication for Desktop MVP tests."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    app.setStyleSheet(build_stylesheet())
    return app


def _snapshot_dir_state(directory: Path) -> dict[Path, int]:
    if not directory.exists():
        return {}
    return {p: p.stat().st_mtime_ns for p in directory.iterdir() if p.is_file()}


def _await_signal(signal, trigger_fn, timeout_ms: int = 10000) -> list:
    """Run ``trigger_fn`` and spin a bounded QEventLoop until ``signal`` fires."""
    loop = QEventLoop()
    received: list = []
    timed_out = False

    def _on_signal(*args) -> None:
        received.append(args)
        loop.quit()

    def _on_timeout() -> None:
        nonlocal timed_out
        timed_out = True
        loop.quit()

    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(_on_timeout)
    signal.connect(_on_signal)
    try:
        timer.start(timeout_ms)
        trigger_fn()
        if not received:
            loop.exec()
        timer.stop()
    finally:
        signal.disconnect(_on_signal)

    assert not timed_out, "Timed out waiting for Qt worker signal"
    return received


def test_no_scroll_combobox_ignores_wheel_when_closed(qapp):
    combo = NoScrollComboBox()
    combo.addItems(["quantity", "unit_price", "category"])
    combo.setCurrentIndex(0)

    wheel_event = QWheelEvent(
        QPointF(10.0, 10.0),
        QPointF(10.0, 10.0),
        QPoint(0, -120),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(combo, wheel_event)
    assert combo.currentIndex() == 0
    assert combo.currentText() == "quantity"
    assert not wheel_event.isAccepted()


def test_identifier_columns_never_render_commas_or_decimals_in_table_model(qapp):
    assert is_identifier_column_name("order_id") is True
    assert is_identifier_column_name("InvoiceID") is True
    assert is_identifier_column_name("zip_code") is True
    assert is_identifier_column_name("year") is True
    assert is_identifier_column_name("رقم الطلب") is True
    assert is_identifier_column_name("paid") is False
    assert is_identifier_column_name("valid") is False

    df = pd.DataFrame({
        "order_id": [1001.0, 20450.0, None],
        "year": [2026, 2025, 2024],
        "revenue": [25000.0, 1250.5, None],
    })
    model = PandasTableModel(df)
    assert model.data(model.index(0, 0), Qt.ItemDataRole.DisplayRole) == "1001"
    assert model.data(model.index(1, 0), Qt.ItemDataRole.DisplayRole) == "20450"
    assert model.data(model.index(2, 0), Qt.ItemDataRole.DisplayRole) == "—"
    assert model.data(model.index(0, 1), Qt.ItemDataRole.DisplayRole) == "2026"
    assert (
        model.data(model.index(0, 2), Qt.ItemDataRole.DisplayRole) == "25,000.00"
    )


def test_sidebar_escaped_ampersands_and_non_numeric_mapping_guard(qapp):
    window = MainWindow(persist_settings=False)
    try:
        nav_texts = [btn.text() for btn in window.nav_buttons]
        assert nav_texts[0] == "Import && Map"
        assert nav_texts[1] == "Quality && Clean"
        assert all(not btn.icon().isNull() for btn in window.nav_buttons)

        assert window.import_page.load_sample_data() is True
        assert window.run_analysis_btn.isEnabled()

        # Mapping numeric required 'quantity' to unmapped text column 'category' warns inline.
        window.import_page.set_field_mapping("quantity", "category")
        assert window.import_page.field_badges["quantity"].text() == "Non-numeric"
        assert not window.import_page.mapping_guard_banner.isHidden()

        # Duplicate source column mapping blocks Run Analysis.
        window.import_page.set_field_mapping("quantity", "product")
        assert window.import_page.field_badges["quantity"].text() == "Duplicate"
        assert window.import_page.is_ready_for_analysis() is False
        assert not window.run_analysis_btn.isEnabled()

        # Restoring 'quantity' clears guard and re-enables Run Analysis.
        window.import_page.set_field_mapping("quantity", "quantity")
        assert window.import_page.mapping_guard_banner.isHidden()
        assert window.run_analysis_btn.isEnabled()
    finally:
        window.close()


def test_stale_result_invalidation_on_failed_run_and_dismissible_banner(
    qapp,
    tmp_path,
):
    window = MainWindow(persist_settings=False)
    try:
        assert window.import_page.load_sample_data() is True
        _await_signal(window.analysis_completed, window.run_analysis)

        assert window.latest_result is not None
        assert window.insights_page.mode_stack.currentIndex() == 1
        assert window.export_page.export_btn.isEnabled()
        assert not window.feedback_banner.isHidden()

        # Dismiss alert banner via close button.
        window.feedback_close_btn.click()
        assert not window.feedback_banner.isVisible()

        # Now run a dataset whose rows all get dropped during cleaning -> stops!
        empty_after_clean_csv = tmp_path / "all_bad_rows.csv"
        empty_after_clean_csv.write_text(
            "order_id,product,quantity,unit_price\n"
            "1,Laptop,0,1000\n"
            "2,Mouse,,-50\n",
            encoding="utf-8",
        )
        assert window.import_page.load_file(empty_after_clean_csv) is True
        # Loading a new file must already invalidate stale results immediately.
        assert window.latest_result is None
        assert window.insights_page.mode_stack.currentIndex() == 0
        assert not window.export_page.export_btn.isEnabled()

        # Running the invalid dataset leaves status stopped and keeps insights cleared.
        _await_signal(window.analysis_completed, window.run_analysis)
        assert window.latest_result is None
        assert window.insights_page.mode_stack.currentIndex() == 0
        assert not window.export_page.export_btn.isEnabled()
        assert "stopped" in window.feedback_label.text().lower()
    finally:
        window.close()


def test_full_end_to_end_4_page_desktop_mvp_flow(qapp, tmp_path):
    charts_before = _snapshot_dir_state(CHARTS_DIR)
    exports_before = _snapshot_dir_state(EXPORTS_DIR)

    window = MainWindow(persist_settings=False)
    try:
        # 1. Import & Map
        assert window.import_page.load_file(DEFAULT_DATA_FILE) is True
        assert window.import_page.is_ready_for_analysis() is True

        # 2. Quality & Clean pre-analysis KPIs & policy controls
        window.switch_page(1)
        assert window.quality_page.rows_card.value_label.text() == "20"
        assert window.quality_page.thresholds_panel.isHidden()
        window.quality_page.thresholds_toggle_btn.click()
        assert not window.quality_page.thresholds_panel.isHidden()

        mad_idx = window.quality_page.outlier_method_combo.findData("mad")
        window.quality_page.outlier_method_combo.setCurrentIndex(mad_idx)

        # Trigger analysis from QualityPage's 'Apply & Run Analysis' button
        _await_signal(
            window.analysis_completed,
            window.quality_page.apply_run_btn.click,
        )
        assert window.latest_result is not None
        assert window.latest_result.status == "success"
        assert "MAD" in window.quality_page.log_body_label.text()

        # 3. Executive Insights & Breakdowns
        window.switch_page(2)
        ins = window.insights_page
        assert ins.mode_stack.currentIndex() == 1
        assert ins.rev_card.value_label.text() == "229,350.00 EGP"
        assert ins.cost_card.value_label.text() == "170,950.00 EGP"
        assert ins.profit_card.value_label.text() == "58,400.00 EGP"
        assert ins.margin_card.value_label.text() == "25.46%"

        # Switch charts on Overview tab cleanly
        for chart_idx in (1, 2, 3, 0):
            ins.chart_switcher.set_current_index(chart_idx)

        # Switch SegmentedControl to Products (ABC) and test instant search filter
        ins.segmented_bar.set_current_index(1)
        assert ins.tab_stack.currentIndex() == 1
        assert ins.products_table_card.proxy_model.rowCount() == 5
        ins.products_table_card.search_input.setText("laptop")
        assert ins.products_table_card.proxy_model.rowCount() == 1
        ins.products_table_card.search_input.clear()
        assert ins.products_table_card.proxy_model.rowCount() == 5

        # Verify dominant >80% product ABC rule produces 'A'
        dom_df = pd.DataFrame(
            {"total_quantity_sold": [1, 1], "total_revenue": [900.0, 100.0]},
            index=["HeroSKU", "TailSKU"],
        )
        abc_out = build_product_abc_dataframe(dom_df, "EGP")
        assert list(abc_out["ABC Class"]) == ["A", "B"]

        # 4. Export Center -> export Excel + PNG charts into tmp_path
        window.switch_page(3)
        exp = window.export_page
        assert exp.export_btn.isEnabled()

        out_xlsx = tmp_path / "exported" / "mvp_sales_report.xlsx"
        out_charts = tmp_path / "exported" / "charts"
        exp.excel_path_edit.setText(str(out_xlsx))
        exp.export_charts_cb.setChecked(True)
        exp.charts_dir_edit.setText(str(out_charts))

        _await_signal(window.export_completed, exp.export_btn.click)

        assert out_xlsx.is_file()
        wb = load_workbook(out_xlsx)
        assert wb.sheetnames == [
            "Summary",
            "By Product",
            "By Region",
            "By Payment Method",
            "Financial KPIs",
        ]
        wb.close()

        png_files = list(out_charts.glob("*.png"))
        assert len(png_files) == 6
        assert not exp.open_report_btn.isHidden()
        assert not exp.open_folder_btn.isHidden()

        # Global reports/ directories must remain completely untouched!
        assert _snapshot_dir_state(CHARTS_DIR) == charts_before
        assert _snapshot_dir_state(EXPORTS_DIR) == exports_before
    finally:
        window.close()


def test_insights_never_renders_zero_for_missing_costs_and_qsettings_persists(
    qapp,
    tmp_path,
):
    # Verify N/A (never 0.00) when no unit_cost column exists
    no_cost_csv = tmp_path / "no_cost.csv"
    no_cost_csv.write_text(
        "order_id,product,quantity,unit_price\n"
        "101,Laptop,2,1000\n"
        "102,Mouse,5,100\n",
        encoding="utf-8",
    )
    win = MainWindow(persist_settings=False)
    try:
        assert win.import_page.load_file(no_cost_csv) is True
        _await_signal(win.analysis_completed, win.run_analysis)
        assert win.insights_page.rev_card.value_label.text() == "2,500.00 EGP"
        assert win.insights_page.cost_card.value_label.text() == "N/A"
        assert win.insights_page.profit_card.value_label.text() == "N/A"
        assert win.insights_page.margin_card.value_label.text() == "N/A"
    finally:
        win.close()

    # Verify isolated QSettings persistence round-trip via injected INI file
    ini_path = tmp_path / "isolated_prefs.ini"
    fresh_settings = QSettings(str(ini_path), QSettings.Format.IniFormat)
    win0 = MainWindow(persist_settings=True, settings=fresh_settings)
    try:
        assert win0.currency_combo.currentText() == "EGP"
    finally:
        win0.close()

    # Re-open cleanly to modify and persist custom settings
    s1 = QSettings(str(ini_path), QSettings.Format.IniFormat)
    win1 = MainWindow(persist_settings=True, settings=s1)
    try:
        usd_idx = win1.currency_combo.findData("USD")
        win1.currency_combo.setCurrentIndex(usd_idx)
        mad_idx = win1.quality_page.outlier_method_combo.findData("mad")
        win1.quality_page.outlier_method_combo.setCurrentIndex(mad_idx)
    finally:
        win1.close()

    s2 = QSettings(str(ini_path), QSettings.Format.IniFormat)
    win2 = MainWindow(persist_settings=True, settings=s2)
    try:
        assert win2.currency_combo.currentText() == "USD"
        assert win2.export_page.currency_combo.currentText() == "USD"
        assert win2.quality_page.outlier_method_combo.currentData() == "mad"
    finally:
        win2.close()
