"""Tests for the stateless reusable analysis pipeline."""

import io
from pathlib import Path

import pandas as pd
import pytest

from analyzer.config import CHARTS_DIR, EXPORTS_DIR
from analyzer.models import AnalysisConfig
from analyzer.pipeline import run_pipeline


def test_pipeline_end_to_end_unmocked_to_tmp_path_leaves_global_dirs_untouched(
    sample_financial_sales_df,
    tmp_path,
):
    csv_path = tmp_path / "input.csv"
    sample_financial_sales_df.to_csv(csv_path, index=False)

    out_dir = tmp_path / "run_outputs"
    charts_before = (
        {p.name: p.stat().st_mtime_ns for p in CHARTS_DIR.glob("*.png")}
        if CHARTS_DIR.exists()
        else {}
    )
    excel_file = EXPORTS_DIR / "sales_report.xlsx"
    excel_mtime_before = (
        excel_file.stat().st_mtime_ns if excel_file.exists() else None
    )

    progress_events: list[tuple[str, int]] = []
    config = AnalysisConfig(
        growth_freq="ME",
        generate_charts=True,
        export_excel=True,
    )

    result = run_pipeline(
        csv_path,
        config=config,
        output_dir=out_dir,
        on_progress=lambda stage, pct: progress_events.append((stage, pct)),
    )

    assert result.status == "success"
    assert result.cleaned_df is not None and len(result.cleaned_df) == 4
    assert result.analysis_results is not None
    assert result.analysis_results["total_revenue"] == pytest.approx(7500.0)
    assert result.analysis_results["known_profit"] == pytest.approx(2100.0)

    # Outputs written ONLY under tmp_path/run_outputs.
    assert result.excel_path == out_dir / "sales_report.xlsx"
    assert result.excel_path.is_file()
    assert len(result.chart_paths) == 6
    assert all(p.is_file() and p.parent == out_dir / "charts" for p in result.chart_paths)

    # Global directories were NOT modified.
    charts_after = (
        {p.name: p.stat().st_mtime_ns for p in CHARTS_DIR.glob("*.png")}
        if CHARTS_DIR.exists()
        else {}
    )
    assert charts_after == charts_before
    excel_mtime_after = (
        excel_file.stat().st_mtime_ns if excel_file.exists() else None
    )
    assert excel_mtime_after == excel_mtime_before

    # Progress events are monotonically increasing and finish at 100.
    stages = [stage for stage, _ in progress_events]
    percents = [pct for _, pct in progress_events]
    assert stages[0] == "load"
    assert stages[-1] == "complete"
    assert percents[-1] == 100
    assert percents == sorted(percents)


def test_pipeline_no_writes_when_charts_and_excel_disabled(
    sample_financial_sales_df,
    tmp_path,
):
    csv_path = tmp_path / "input.csv"
    sample_financial_sales_df.to_csv(csv_path, index=False)

    out_dir = tmp_path / "should_not_exist"
    result = run_pipeline(
        csv_path,
        config=AnalysisConfig(generate_charts=False, export_excel=False),
        output_dir=out_dir,
    )

    assert result.status == "success"
    assert result.chart_paths == []
    assert result.excel_path is None
    assert not out_dir.exists()


def test_pipeline_accepts_bytesio_csv_and_excel_streams():
    csv_bytes = (
        "order_id,product,region,payment_method,quantity,unit_price,unit_cost\n"
        "1,Laptop,Cairo,Cash,2,1000,700\n"
        "2,Mouse,Giza,Card,5,100,60\n"
    ).encode("utf-8-sig")

    csv_result = run_pipeline(
        io.BytesIO(csv_bytes),
        file_format=".csv",
    )
    assert csv_result.status == "success"
    assert csv_result.analysis_results is not None
    assert csv_result.analysis_results["total_revenue"] == pytest.approx(2500.0)
    assert csv_result.analysis_results["known_profit"] == pytest.approx(800.0)
    assert csv_result.metadata["source"] == "<stream>"

    excel_buf = io.BytesIO()
    df = pd.DataFrame({
        "order_id": [10, 11],
        "product": ["Monitor", "Keyboard"],
        "quantity": [1, 2],
        "unit_price": [500, 200],
    })
    df.to_excel(excel_buf, index=False, engine="openpyxl")
    excel_buf.seek(0)

    excel_result = run_pipeline(
        excel_buf,
        file_format="xlsx",
    )
    assert excel_result.status == "success"
    assert excel_result.analysis_results is not None
    assert excel_result.analysis_results["total_revenue"] == pytest.approx(900.0)


def test_pipeline_column_map_renames_before_validation(tmp_path):
    csv_path = tmp_path / "custom_headers.csv"
    csv_path.write_text(
        "InvoiceNo,Item,Qty,Price,Cost\n"
        "INV-1,Laptop,2,1000,700\n"
        "INV-2,Mouse,4,100,60\n",
        encoding="utf-8",
    )

    config = AnalysisConfig(
        column_map={
            "InvoiceNo": "order_id",
            "Item": "product",
            "Qty": "quantity",
            "Price": "unit_price",
            "Cost": "unit_cost",
        }
    )

    result = run_pipeline(csv_path, config=config)

    assert result.status == "success"
    assert result.analysis_results is not None
    assert result.analysis_results["total_revenue"] == pytest.approx(2400.0)
    assert result.analysis_results["known_profit"] == pytest.approx(760.0)
    assert result.metadata["config"]["column_map"]["InvoiceNo"] == "order_id"


def test_pipeline_stops_on_missing_columns_and_empty_after_cleaning():
    missing_cols_csv = io.BytesIO(b"quantity,unit_price\n2,100\n")
    res_missing = run_pipeline(missing_cols_csv, file_format=".csv")
    assert res_missing.status == "stopped_missing_columns"
    assert res_missing.analysis_results is None
    assert res_missing.cleaning_report is None

    empty_after_clean_csv = io.BytesIO(
        b"order_id,quantity,unit_price\n1,-2,100\n2,0,200\n"
    )
    res_empty = run_pipeline(empty_after_clean_csv, file_format=".csv")
    assert res_empty.status == "stopped_empty_after_cleaning"
    assert res_empty.analysis_results is None
    assert res_empty.cleaned_df is not None and res_empty.cleaned_df.empty
    assert any("Quarantined" in msg for msg in res_empty.warnings)


def test_pipeline_explicit_excel_path_only_writes_excel(
    sample_financial_sales_df,
    tmp_path,
):
    csv_path = tmp_path / "input.csv"
    sample_financial_sales_df.to_csv(csv_path, index=False)

    excel_target = tmp_path / "custom" / "report.xlsx"
    result = run_pipeline(
        csv_path,
        excel_output_path=excel_target,
    )

    assert result.status == "success"
    assert result.excel_path == excel_target
    assert Path(excel_target).is_file()
    assert result.chart_paths == []
