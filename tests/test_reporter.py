"""Unit tests for all public console reporting functions in reporter.py."""

import pandas as pd

from analyzer.cleaner import clean_data
from analyzer.reporter import (
    print_analysis_summary,
    print_cleaning_report,
    print_product_profitability_table,
    print_quality_report,
)
from analyzer.sales_analysis import analyze_sales
from analyzer.validator import validate_data


def test_terminal_summary_complete_cost_formatting(
    sample_financial_sales_df,
    capsys,
):
    results = analyze_sales(sample_financial_sales_df, growth_freq="ME")
    print_analysis_summary(results)

    out = capsys.readouterr().out
    assert "Total Revenue: 7,500.00" in out
    assert "Known Revenue: 7,500.00" in out
    assert "Known Cost: 5,400.00" in out
    assert "Known Profit: 2,100.00" in out
    assert "Known Profit Margin: 28.00%" in out
    assert "Record Coverage: 100.00%" in out
    assert "Revenue Coverage: 100.00%" in out
    assert "Missing Cost Records: 0" in out
    assert "Invalid Cost Records: 0" in out
    assert "Average Order Value: 1,875.00" in out
    assert "Overall Revenue Growth: 100.00%" in out
    assert "WARNING:" not in out
    assert "Product Profitability (Known-Cost Basis)" in out
    assert "Laptop" in out


def test_terminal_summary_shows_partial_cost_warning_and_product_table(capsys):
    df = pd.DataFrame({
        "order_id": [1, 2, 3],
        "product": ["Laptop", "Laptop", "Keyboard"],
        "quantity": [1, 1, 1],
        "unit_price": [1000, 1000, 500],
        "unit_cost": [800, None, -20],
    })

    results = analyze_sales(df)
    print_analysis_summary(results)

    out = capsys.readouterr().out
    assert "Total Revenue: 2,500.00" in out
    assert "Known Revenue: 1,000.00" in out
    assert "Known Cost: 800.00" in out
    assert "Known Profit: 200.00" in out
    assert "Known Profit Margin: 20.00%" in out
    assert "Record Coverage: 33.33%" in out
    assert "Revenue Coverage: 40.00%" in out
    assert "Missing Cost Records: 1" in out
    assert "Invalid Cost Records: 1" in out
    assert "WARNING: Financial results are partial" in out
    assert "Product Profitability (Known-Cost Basis)" in out
    assert "Keyboard" in out
    assert "N/A" in out


def test_terminal_summary_all_missing_costs_shows_na_never_zero(capsys):
    df = pd.DataFrame({
        "order_id": [1, 2],
        "product": ["Laptop", "Mouse"],
        "quantity": [1, 2],
        "unit_price": [1000, 100],
        "unit_cost": [None, None],
    })

    results = analyze_sales(df)
    print_analysis_summary(results)

    out = capsys.readouterr().out
    assert "Known Cost: N/A" in out
    assert "Known Profit: N/A" in out
    assert "Known Profit Margin: N/A" in out
    assert "Known Profit: 0.00" not in out
    assert "WARNING: All cost values are missing or invalid" in out


def test_reporter_unlinked_revenue_potential_returns_and_quality_report(capsys):
    raw_df = pd.DataFrame({
        "order_id": [1, 2, 3, None],
        "product": ["Laptop", "Mouse", "Keyboard", "Monitor"],
        "quantity": [2, -1, 1, 1],
        "unit_price": [1000, 100, 500, 2000],
        "unit_cost": [700, 60, None, 1500],
    })

    quality_report = validate_data(raw_df)
    print_quality_report(quality_report)
    q_out = capsys.readouterr().out
    assert "Data Quality Report" in q_out
    assert "Critical Data Quality Issues:" in q_out
    assert "Data Quality Warnings:" in q_out
    assert "Potential returns" in q_out

    _, cleaning_report = clean_data(raw_df, missing_strategy="drop")
    print_cleaning_report(cleaning_report)
    c_out = capsys.readouterr().out
    assert "Data Cleaning Report" in c_out
    assert "Potential returns quarantined: 1" in c_out
    assert "Missing cost values preserved (NaN)" in c_out

    # Direct analysis with a missing order_id verifies unlinked_revenue output.
    unlinked_df = pd.DataFrame({
        "order_id": [1, None],
        "product": ["Laptop", "Monitor"],
        "quantity": [1, 1],
        "unit_price": [1000, 2000],
    })
    results = analyze_sales(unlinked_df)
    print_analysis_summary(results)
    a_out = capsys.readouterr().out
    assert "Missing Order ID Records: 1" in a_out
    assert "Unlinked Revenue: 2,000.00" in a_out


def test_reporter_handles_empty_optional_breakdowns_gracefully(capsys):
    minimal_df = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [2, 3],
        "unit_price": [100, 200],
    })

    results = analyze_sales(minimal_df)
    print_analysis_summary(results)
    out = capsys.readouterr().out
    assert "Total Revenue: 800.00" in out
    assert "Product Profitability" not in out

    # Direct call to print_product_profitability_table on empty DataFrame is a no-op.
    print_product_profitability_table(pd.DataFrame())
    assert capsys.readouterr().out == ""
