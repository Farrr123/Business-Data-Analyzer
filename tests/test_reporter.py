"""Tests for terminal financial reporting and partial-cost warnings."""

import pandas as pd

from analyzer.reporter import print_analysis_summary
from analyzer.sales_analysis import analyze_sales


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


def test_terminal_summary_all_missing_costs_shows_na(capsys):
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
    assert "WARNING: All cost values are missing or invalid" in out
