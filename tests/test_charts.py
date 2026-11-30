"""Unit tests for thread-safe Matplotlib chart generation."""

import threading

import pandas as pd

from analyzer.charts import (
    plot_orders_by_payment_method,
    plot_quantity_by_product,
    plot_quantity_by_region,
    plot_revenue_by_payment_method,
    plot_revenue_by_product,
    plot_revenue_by_region,
)
from analyzer.sales_analysis import analyze_sales

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def test_all_six_charts_generate_valid_pngs_in_custom_output_dir(
    sample_sales_df,
    tmp_path,
):
    results = analyze_sales(sample_sales_df)
    plotters = [
        plot_revenue_by_product,
        plot_quantity_by_product,
        plot_revenue_by_region,
        plot_quantity_by_region,
        plot_revenue_by_payment_method,
        plot_orders_by_payment_method,
    ]

    saved_paths = [plotter(results, output_dir=tmp_path) for plotter in plotters]

    assert len(saved_paths) == 6
    for path in saved_paths:
        assert path is not None
        assert path.is_file()
        assert path.parent == tmp_path
        data = path.read_bytes()
        assert len(data) > 100
        assert data.startswith(PNG_SIGNATURE)


def test_charts_handle_empty_or_missing_breakdowns_gracefully(tmp_path):
    empty_results = {
        "by_product": pd.DataFrame(),
        "by_region": pd.DataFrame(),
        "by_payment_method": pd.DataFrame(),
    }

    assert plot_revenue_by_product(empty_results, output_dir=tmp_path) is None
    assert plot_quantity_by_product(empty_results, output_dir=tmp_path) is None
    assert plot_revenue_by_region(empty_results, output_dir=tmp_path) is None
    assert plot_quantity_by_region(empty_results, output_dir=tmp_path) is None
    assert (
        plot_revenue_by_payment_method(empty_results, output_dir=tmp_path)
        is None
    )
    assert (
        plot_orders_by_payment_method(empty_results, output_dir=tmp_path)
        is None
    )
    assert list(tmp_path.iterdir()) == []


def test_chart_generation_is_thread_safe(sample_sales_df, tmp_path):
    results = analyze_sales(sample_sales_df)
    errors: list[Exception] = []
    outputs: list = []

    def worker(idx: int) -> None:
        try:
            out_dir = tmp_path / f"thread_{idx}"
            saved = plot_revenue_by_product(results, output_dir=out_dir)
            outputs.append(saved)
        except Exception as exc:  # pragma: no cover - error capture
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    assert len(outputs) == 4
    assert all(p is not None and p.is_file() for p in outputs)
