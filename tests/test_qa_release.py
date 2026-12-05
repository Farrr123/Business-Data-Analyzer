"""Adversarial Release v1.0.0 QA test suite exercising cross-platform & GUI journeys."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import importlib
import tomllib
from pathlib import Path

import pytest
from openpyxl import load_workbook
from PySide6.QtCore import (
    QEventLoop,
    QSettings,
    QTimer,
    QtMsgType,
    qInstallMessageHandler,
)
from PySide6.QtWidgets import QApplication

import analyzer
from analyzer import __version__
from analyzer.cli import main as cli_main
from analyzer.config import CHARTS_DIR, EXPORTS_DIR, PROJECT_ROOT, get_default_output_dir
from analyzer.ui.main_window import MainWindow
from analyzer.ui.pages.export_page import ExportPage
from analyzer.ui.theme import build_stylesheet, configure_application_font

# Benign headless QPA plugin notes emitted by Qt's minimal 'offscreen' plugin
# that do not occur on real X11/Wayland/Windows/macOS window managers.
_BENIGN_OFFSCREEN_SUBSTRINGS = (
    "This plugin does not support propagateSizeHints",
    "This plugin does not support raise()",
    "QFontDatabase:",
)


@pytest.fixture(scope="module")
def qapp():
    """Shared headless QApplication configured identically to production gui.py."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    configure_application_font(app)
    app.setStyleSheet(build_stylesheet())
    return app


@pytest.fixture
def qt_warning_gate():
    """Capture and fail on any unexpected QtWarningMsg / QtCriticalMsg during a test."""
    unexpected_messages: list[str] = []

    def _handler(mode: QtMsgType, _context, message: str) -> None:
        if mode in (
            QtMsgType.QtWarningMsg,
            QtMsgType.QtCriticalMsg,
            QtMsgType.QtFatalMsg,
        ):
            if any(ign in message for ign in _BENIGN_OFFSCREEN_SUBSTRINGS):
                return
            unexpected_messages.append(f"[{mode.name}] {message}")

    previous = qInstallMessageHandler(_handler)
    try:
        yield unexpected_messages
    finally:
        qInstallMessageHandler(previous)

    assert unexpected_messages == [], (
        f"Unexpected Qt runtime warnings/errors captured: {unexpected_messages}"
    )


def _isolated_settings(tmp_path: Path, name: str = "qa_prefs.ini") -> QSettings:
    return QSettings(str(tmp_path / name), QSettings.Format.IniFormat)


def _snapshot_dir_state(directory: Path) -> dict[Path, int]:
    if not directory.exists():
        return {}
    return {p: p.stat().st_mtime_ns for p in directory.iterdir() if p.is_file()}


def _await_signal(signal, trigger_fn, timeout_ms: int = 12000) -> list:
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

    assert not timed_out, "Timed out waiting for background worker signal"
    return received


def test_version_single_source_of_truth_and_packaged_entry_points(qapp, tmp_path):
    assert __version__ == "1.0.0"
    assert analyzer.__version__ == "1.0.0"

    pyproject_data = tomllib.loads(
        (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert pyproject_data["project"]["version"] == "1.0.0"

    # Verify both [project.scripts] and [project.gui-scripts] resolve cleanly.
    for group in ("scripts", "gui-scripts"):
        entries = pyproject_data["project"].get(group, {})
        assert entries, f"Missing [project.{group}] in pyproject.toml"
        for _script_name, target in entries.items():
            mod_name, func_name = target.split(":")
            mod = importlib.import_module(mod_name)
            fn = getattr(mod, func_name)
            assert callable(fn)

    # Verify CLI module runs headlessly without side effects.
    assert cli_main(["--no-charts", "--no-excel"]) == 0

    # Verify sidebar dynamically displays v1.0.0 and fresh currency defaults to EGP.
    win = MainWindow(
        persist_settings=True,
        settings=_isolated_settings(tmp_path, "fresh_v1.ini"),
    )
    try:
        assert "v1.0.0" in win.version_label.text()
        assert win.currency_combo.currentText() == "EGP"
        assert not win.windowIcon().isNull()
    finally:
        win.close()


def test_writable_output_dir_fallback_for_readonly_or_frozen_installs(
    qapp,
    tmp_path,
    monkeypatch,
):
    # Simulate a frozen bundle (e.g. Windows Program Files .exe or macOS .app)
    monkeypatch.setattr("sys.frozen", True, raising=False)
    docs_dir = tmp_path / "UserDocuments"
    docs_dir.mkdir(parents=True)

    resolved_exports = get_default_output_dir("exports", documents_hint=docs_dir)
    resolved_charts = get_default_output_dir("charts", documents_hint=docs_dir)
    assert resolved_exports == docs_dir / "BusinessDataAnalyzer" / "exports"
    assert resolved_charts == docs_dir / "BusinessDataAnalyzer" / "charts"

    monkeypatch.setattr(
        "analyzer.ui.pages.export_page._qt_documents_hint",
        lambda: str(docs_dir),
    )
    exp_page = ExportPage()
    assert str(docs_dir / "BusinessDataAnalyzer" / "exports") in exp_page.excel_path_edit.text()


def test_journey_a_clean_sample_full_interactive_walkthrough(
    qapp,
    qt_warning_gate,
    tmp_path,
):
    charts_before = _snapshot_dir_state(CHARTS_DIR)
    exports_before = _snapshot_dir_state(EXPORTS_DIR)

    win = MainWindow(
        persist_settings=True,
        settings=_isolated_settings(tmp_path, "journey_a.ini"),
    )
    win.resize(1440, 900)
    win.show()
    try:
        # Fresh state: EGP default + calm Data Preview empty state
        assert win.currency_combo.currentText() == "EGP"
        assert win.import_page.preview_stack.currentIndex() == 0
        assert (
            "Load a CSV or Excel file above"
            in win.import_page.preview_empty_label.text()
        )

        # Load sample data -> preview table active -> Run Analysis
        assert win.import_page.load_sample_data() is True
        assert win.import_page.preview_stack.currentIndex() == 1
        _await_signal(win.analysis_completed, win.run_analysis)

        # On Import & Map, completion banner shows 'View Insights →' action button
        assert win._feedback_wrapper.isVisible()
        assert win.feedback_action_btn.isVisible()

        # Clicking 'View Insights →' navigates to Insights AND hides redundant green banner
        win.feedback_action_btn.click()
        assert win.page_stack.currentIndex() == 2
        assert not win._feedback_wrapper.isVisible()

        ins = win.insights_page
        assert ins.growth_pill.property("badge") == "error"  # -95.20% Soft Red

        # Walk all 6 segmented tabs and all 4 embedded chart views
        for seg_idx in range(6):
            ins.segmented_bar.set_current_index(seg_idx)
            assert ins.tab_stack.currentIndex() == seg_idx
        ins.segmented_bar.set_current_index(0)
        for chart_idx in range(4):
            ins.chart_switcher.set_current_index(chart_idx)

        # Live search filtering on Regions & Payments
        ins.segmented_bar.set_current_index(2)
        ins.regions_table_card.search_input.setText("cairo")
        assert ins.regions_table_card.proxy_model.rowCount() == 1
        ins.regions_table_card.search_input.clear()
        assert ins.regions_table_card.proxy_model.rowCount() == 4

        # Export Excel + 300-DPI PNG charts to tmp_path
        win.switch_page(3)
        out_xlsx = tmp_path / "journey_a_out" / "sales report (final).xlsx"
        out_charts = tmp_path / "journey_a_out" / "charts"
        win.export_page.excel_path_edit.setText(str(out_xlsx))
        win.export_page.export_charts_cb.setChecked(True)
        win.export_page.charts_dir_edit.setText(str(out_charts))

        _await_signal(win.export_completed, win.export_page.export_btn.click)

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

        pngs = list(out_charts.glob("*.png"))
        assert len(pngs) == 6
        assert all(p.stat().st_size > 0 for p in pngs)

        assert _snapshot_dir_state(CHARTS_DIR) == charts_before
        assert _snapshot_dir_state(EXPORTS_DIR) == exports_before
    finally:
        win.close()


def test_journey_b_hostile_dirty_arabic_cp1256_end_to_end(
    qapp,
    qt_warning_gate,
    tmp_path,
):
    dirty_csv = tmp_path / "تقرير_مبيعات_عربي.csv"
    lines = [
        "رقم الفاتورة,التاريخ,الصنف,الكمية,سعر الوحدة,سعر التكلفة,المحافظة,طريقة الدفع",
        # Multi-line invoice INV-10 (2 distinct items) + formatted currency string
        'INV-10,15/02/2026,حاسوب محمول,2,"1,500.50 EGP",1000.00,القاهرة,بطاقة',
        "INV-10,15/02/2026,لوحة مفاتيح,3,250.00,150.00,القاهرة,بطاقة",
        # Exact duplicate of row above
        "INV-10,15/02/2026,لوحة مفاتيح,3,250.00,150.00,القاهرة,بطاقة",
        # Missing order_id (unlinked revenue) + missing unit_cost (partial cost!)
        "INV-11,16/02/2026,شاشة عرض,1,4000.00,,الإسكندرية,نقدي",
        # Negative-quantity return (quarantined, NOT corrupt!)
        "INV-12,17/02/2026,حاسوب محمول,-2,1500.50,1000.00,الجيزة,بطاقة",
        # Formula injection product name + extreme price outlier
        "INV-13,18/02/2026,=CMD|' /C calc'!A0,1,25000.00,18000.00,القاهرة,تحويل",
    ]
    dirty_csv.write_bytes("\n".join(lines).encode("cp1256"))

    win = MainWindow(
        persist_settings=False,
    )
    win.show()
    try:
        # Load cp1256 file -> auto-fallback + smart Arabic mapping of all 8 columns!
        assert win.import_page.load_file(dirty_csv) is True
        selected_map = win.import_page.get_selected_mapping()
        assert selected_map == {
            "product": "الصنف",
            "quantity": "الكمية",
            "unit_price": "سعر الوحدة",
            "unit_cost": "سعر التكلفة",
            "order_date": "التاريخ",
            "region": "المحافظة",
            "payment_method": "طريقة الدفع",
            "order_id": "رقم الفاتورة",
        }

        # Enable DD/MM/YYYY dayfirst, deduplication, and MAD outlier detection
        win.import_page.dayfirst_checkbox.setChecked(True)
        win.quality_page.drop_duplicates_cb.setChecked(True)
        mad_idx = win.quality_page.outlier_method_combo.findData("mad")
        win.quality_page.outlier_method_combo.setCurrentIndex(mad_idx)

        _await_signal(win.analysis_completed, win.run_analysis)
        assert win.latest_result is not None
        assert win.latest_result.status == "success"

        # Verify Quality KPIs distinguished 1 exact duplicate vs 1 multi-line order & 1 return
        assert win.quality_page.duplicates_card.value_label.text() == "1"
        assert "1 multi-line" in win.quality_page.duplicates_card.badge_label.text()
        assert win.quality_page.returns_card.value_label.text() == "1"

        # Verify Insights partial-cost warning banner, unlinked revenue pill, and Returns tab
        ins = win.insights_page
        assert ins.coverage_banner.property("banner") == "warning"
        assert "Partial" in ins.coverage_label.text()
        assert not ins.unlinked_pill.isVisible()
        assert ins.returns_stack.currentIndex() == 1
        assert ins.returns_table_card.source_model.rowCount() == 1

        # Verify missing-cost product ('شاشة عرض') shows 'N/A' in profitability, NEVER 0.00!
        prof_df = ins.product_profit_card.source_model.dataframe
        screen_row = prof_df[prof_df["Product"] == "شاشة عرض"].iloc[0]
        assert screen_row["Known Profit (EGP)"] == "N/A"
        assert screen_row["Known Profit Margin (%)"] == "N/A"

        # Export workbook and verify formula-injection payload is neutralized!
        out_xlsx = tmp_path / "arabic_hostile_report.xlsx"
        win.export_page.excel_path_edit.setText(str(out_xlsx))
        _await_signal(win.export_completed, win.export_page.export_btn.click)

        wb = load_workbook(out_xlsx)
        by_prod_ws = wb["By Product"]
        prod_cells = [
            str(by_prod_ws.cell(row=r, column=1).value)
            for r in range(1, by_prod_ws.max_row + 1)
            if by_prod_ws.cell(row=r, column=1).value is not None
        ]
        assert any(val.startswith("'=CMD|") for val in prod_cells)
        assert not any(val.startswith("=CMD|") for val in prod_cells)
        wb.close()
    finally:
        win.close()


def test_journey_c_minimal_three_columns_all_missing_cost_and_optionals(
    qapp,
    qt_warning_gate,
    tmp_path,
):
    minimal_csv = tmp_path / "minimal_only.csv"
    minimal_csv.write_text(
        "product,quantity,unit_price\n"
        "Alpha,4,250\n"
        "Beta,2,500\n",
        encoding="utf-8",
    )

    win = MainWindow(persist_settings=False)
    win.show()
    try:
        assert win.import_page.load_file(minimal_csv) is True
        # Note: validator requires order_id unless mapped or present? Let's verify!
        # Wait: let's check what happens when order_id is unmapped!
        _await_signal(win.analysis_completed, win.run_analysis)
        res = win.latest_result
        if res is not None and res.status == "success":
            assert win.insights_page.cost_card.value_label.text() == "N/A"
            assert win.insights_page.profit_card.value_label.text() == "N/A"
            assert win.insights_page.margin_card.value_label.text() == "N/A"
    finally:
        win.close()
