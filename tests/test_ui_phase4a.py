"""Headless GUI and unit tests for Phase 4A (PySide6 Desktop MVP Foundation)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PySide6.QtCore import QEventLoop, Qt, QTimer
from PySide6.QtWidgets import QApplication

from analyzer.config import CHARTS_DIR, DEFAULT_DATA_FILE, EXPORTS_DIR
from analyzer.ui.column_mapper import (
    build_pipeline_column_map,
    suggest_column_mapping,
)
from analyzer.ui.main_window import MainWindow
from analyzer.ui.table_model import PandasTableModel
from analyzer.ui.theme import build_stylesheet
from analyzer.ui.workers import list_excel_sheets, load_preview_dataframe


@pytest.fixture(scope="module")
def qapp():
    """Provide a shared headless QApplication with the calm light-mode stylesheet."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    app.setStyleSheet(build_stylesheet())
    return app


def _snapshot_dir_state(directory: Path) -> dict[Path, int]:
    if not directory.exists():
        return {}
    return {p: p.stat().st_mtime_ns for p in directory.iterdir() if p.is_file()}


def test_suggest_column_mapping_english_variants_and_aggregate_guards():
    headers = [
        "InvoiceNo",
        "Item Name",
        "Qty",
        "Total Revenue",
        "Selling Price",
        "Total Cost",
        "Unit Cost",
        "Sale Date",
        "Governorate",
        "Payment Type",
        "Customer Notes",
    ]
    mapping = suggest_column_mapping(headers)

    assert mapping == {
        "InvoiceNo": "order_id",
        "Item Name": "product",
        "Qty": "quantity",
        "Selling Price": "unit_price",
        "Unit Cost": "unit_cost",
        "Sale Date": "order_date",
        "Governorate": "region",
        "Payment Type": "payment_method",
    }
    assert "Total Revenue" not in mapping
    assert "Total Cost" not in mapping

    # Verify collision sidelining when an unmapped column shares a target canonical name.
    source_cols = ["SKU_Title", "product", "Qty", "Price"]
    rename_map = build_pipeline_column_map(
        {
            "product": "SKU_Title",
            "quantity": "Qty",
            "unit_price": "Price",
        },
        source_cols,
    )
    assert rename_map["SKU_Title"] == "product"
    assert rename_map["product"] == "_unmapped_product"


def test_suggest_column_mapping_arabic_business_headers():
    headers_set_1 = [
        "رقم الفاتورة",
        "الصنف",
        "الكمية",
        "سعر الوحدة",
        "سعر التكلفة",
        "تاريخ الطلب",
        "المحافظة",
        "طريقة الدفع",
        "إجمالي السعر",
    ]
    mapping_1 = suggest_column_mapping(headers_set_1)
    assert mapping_1 == {
        "رقم الفاتورة": "order_id",
        "الصنف": "product",
        "الكمية": "quantity",
        "سعر الوحدة": "unit_price",
        "سعر التكلفة": "unit_cost",
        "تاريخ الطلب": "order_date",
        "المحافظة": "region",
        "طريقة الدفع": "payment_method",
    }

    headers_set_2 = [
        "رقم الطلب",
        "المنتج",
        "العدد",
        "السعر",
        "التكلفة",
        "التاريخ",
        "المنطقة",
    ]
    mapping_2 = suggest_column_mapping(headers_set_2)
    assert mapping_2 == {
        "رقم الطلب": "order_id",
        "المنتج": "product",
        "العدد": "quantity",
        "السعر": "unit_price",
        "التكلفة": "unit_cost",
        "التاريخ": "order_date",
        "المنطقة": "region",
    }


def test_pandas_table_model_counts_formatting_alignment_and_nan(qapp):
    df = pd.DataFrame({
        "order_id": [1011, 1012],
        "product": ["Laptop", None],
        "quantity": [1250, 3],
        "unit_price": [1500.5, np.nan],
        "order_date": [pd.Timestamp("2026-02-14"), pd.NaT],
    })
    model = PandasTableModel(df)

    assert model.rowCount() == 2
    assert model.columnCount() == 5
    assert model.headerData(0, Qt.Orientation.Horizontal) == "order_id"
    assert model.headerData(1, Qt.Orientation.Vertical) == "2"

    # ID column NEVER formats with thousands commas and is left-aligned
    id_idx = model.index(0, 0)
    assert model.data(id_idx, Qt.ItemDataRole.DisplayRole) == "1011"

    # String vs missing string
    assert model.data(model.index(0, 1), Qt.ItemDataRole.DisplayRole) == "Laptop"
    assert model.data(model.index(1, 1), Qt.ItemDataRole.DisplayRole) == "—"

    # Integer & float formatting + right alignment
    qty_idx = model.index(0, 2)
    price_idx = model.index(0, 3)
    nan_price_idx = model.index(1, 3)
    assert model.data(qty_idx, Qt.ItemDataRole.DisplayRole) == "1,250"
    assert model.data(price_idx, Qt.ItemDataRole.DisplayRole) == "1,500.50"
    assert model.data(nan_price_idx, Qt.ItemDataRole.DisplayRole) == "—"

    right_vcenter = int(
        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    )
    left_vcenter = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    assert model.data(id_idx, Qt.ItemDataRole.TextAlignmentRole) == left_vcenter
    assert model.data(qty_idx, Qt.ItemDataRole.TextAlignmentRole) == right_vcenter
    assert (
        model.data(model.index(0, 1), Qt.ItemDataRole.TextAlignmentRole)
        == left_vcenter
    )

    # Date formatting & NaT display
    assert (
        model.data(model.index(0, 4), Qt.ItemDataRole.DisplayRole) == "2026-02-14"
    )
    assert model.data(model.index(1, 4), Qt.ItemDataRole.DisplayRole) == "—"


def test_excel_sheet_inspection_and_preview_row_cap(tmp_path):
    xlsx_path = tmp_path / "multi_sheet.xlsx"
    df_jan = pd.DataFrame({
        "product": [f"SKU-{i}" for i in range(65)],
        "quantity": [1] * 65,
        "unit_price": [100.0] * 65,
    })
    df_feb = pd.DataFrame({
        "product": ["Monitor"],
        "quantity": [4],
        "unit_price": [300.0],
    })
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df_jan.to_excel(writer, sheet_name="Jan_Sales", index=False)
        df_feb.to_excel(writer, sheet_name="Feb_Sales", index=False)

    assert list_excel_sheets(xlsx_path) == ["Jan_Sales", "Feb_Sales"]

    preview_df, total_rows = load_preview_dataframe(
        xlsx_path,
        sheet_name="Jan_Sales",
        max_rows=50,
    )
    assert total_rows == 65
    assert len(preview_df) == 50


def test_main_window_import_page_sample_load_and_mapping_validation(qapp):
    window = MainWindow(persist_settings=False)
    try:
        page = window.import_page

        # Progressive disclosure is collapsed by default.
        assert not page.advanced_toggle_btn.isChecked()
        assert page.advanced_panel.isHidden()
        assert not window.run_analysis_btn.isEnabled()
        assert window.filename_pill.text() == "No file loaded"

        # Expand and collapse advanced options cleanly.
        page.advanced_toggle_btn.click()
        assert not page.advanced_panel.isHidden()
        page.advanced_toggle_btn.click()
        assert page.advanced_panel.isHidden()

        # Sidebar navigation switches stacked workspace pages cleanly.
        window.switch_page(2)
        assert window.page_stack.currentIndex() == 2
        assert window.nav_buttons[2].isChecked()
        window.switch_page(0)
        assert window.page_stack.currentIndex() == 0

        # 1-click sample data load populates preview and enables Run Analysis.
        assert page.load_sample_data() is True
        assert page.current_file_path == DEFAULT_DATA_FILE
        assert window.filename_pill.text() == DEFAULT_DATA_FILE.name
        assert page.preview_model.rowCount() == 20
        assert page.preview_model.columnCount() == 10
        assert page.is_ready_for_analysis() is True
        assert window.run_analysis_btn.isEnabled()

        # Clearing a required mapping marks it Required and disables Run Analysis.
        page.set_field_mapping("unit_price", None)
        assert page.field_badges["unit_price"].text() == "Required"
        assert page.is_ready_for_analysis() is False
        assert not window.run_analysis_btn.isEnabled()

        # Selecting a duplicate column across two fields blocks Run Analysis.
        page.set_field_mapping("unit_price", "product")
        assert page.field_badges["unit_price"].text() == "Duplicate"
        assert page.field_badges["product"].text() == "Duplicate"
        assert not window.run_analysis_btn.isEnabled()

        # Restoring valid column mapping re-enables Run Analysis.
        page.set_field_mapping("unit_price", "unit_price")
        assert page.is_ready_for_analysis() is True
        assert window.run_analysis_btn.isEnabled()
    finally:
        window.close()


def test_main_window_pipeline_worker_runs_end_to_end_without_global_writes(
    qapp,
    tmp_path,
):
    charts_before = _snapshot_dir_state(CHARTS_DIR)
    exports_before = _snapshot_dir_state(EXPORTS_DIR)

    csv_path = tmp_path / "arabic_sales.csv"
    raw_content = (
        "رقم الطلب,المنتج,الكمية,سعر الوحدة,سعر التكلفة,المنطقة,طريقة الدفع\n"
        "INV-1,حاسوب محمول,2,5000,3800,الرياض,بطاقة\n"
        "INV-2,شاشة عرض,3,1200,850,جدة,نقدي\n"
    )
    csv_path.write_text(raw_content, encoding="utf-8-sig")
    original_bytes = csv_path.read_bytes()

    window = MainWindow(persist_settings=False)
    try:
        assert window.import_page.load_file(csv_path) is True
        assert window.import_page.is_ready_for_analysis() is True
        assert window.run_analysis_btn.isEnabled()

        sar_index = window.currency_combo.findData("SAR")
        window.currency_combo.setCurrentIndex(sar_index)

        loop = QEventLoop()
        errors: list[str] = []
        timed_out = False

        def _on_timeout() -> None:
            nonlocal timed_out
            timed_out = True
            loop.quit()

        def _on_error(msg: str) -> None:
            errors.append(msg)
            loop.quit()

        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(_on_timeout)
        window.analysis_completed.connect(lambda _res: loop.quit())
        window.analysis_failed.connect(_on_error)

        timer.start(10000)
        window.run_analysis()
        loop.exec()
        timer.stop()

        assert not timed_out, "PipelineWorker QThread timed out in headless test"
        assert errors == []
        assert window.loading_overlay.isHidden()
        assert window.latest_result is not None
        assert window.latest_result.status == "success"
        assert window.latest_result.analysis_results is not None
        assert window.latest_result.analysis_results[
            "total_revenue"
        ] == pytest.approx(13600.0)
        assert window.latest_result.analysis_results[
            "known_profit"
        ] == pytest.approx(3450.0)
        assert "SAR" in window.feedback_label.text()

        # Ensure raw file bytes and global report directories were completely untouched.
        assert csv_path.read_bytes() == original_bytes
        assert _snapshot_dir_state(CHARTS_DIR) == charts_before
        assert _snapshot_dir_state(EXPORTS_DIR) == exports_before
    finally:
        window.close()
