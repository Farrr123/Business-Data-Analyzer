
import pandas as pd
import pytest

from analyzer.loader import load_data
from analyzer.sales_analysis import analyze_sales


def test_analyze_real_sales_data():
    df = load_data("data/raw/sales_data.csv")
    results = analyze_sales(df)

    assert results["total_revenue"] == 229350
    assert results["total_quantity_sold"] == 67
    assert results["total_orders"] == 20


def test_product_analysis():
    df = load_data("data/raw/sales_data.csv")
    results = analyze_sales(df)

    assert results["by_product"].loc[
        "Laptop", "total_revenue"
    ] == 150000

    assert results["by_product"].loc[
        "Mouse", "total_quantity_sold"
    ] == 29


def test_payment_method_analysis():
    df = load_data("data/raw/sales_data.csv")
    results = analyze_sales(df)

    assert results["by_payment_method"].loc[
        "Cash", "total_revenue"
    ] == 123850

    assert results["by_payment_method"].loc[
        "Card", "total_orders"
    ] == 8


def test_missing_required_columns():
    df = pd.DataFrame({"product": ["Laptop"]})

    with pytest.raises(ValueError):
        analyze_sales(df)


def test_analysis_does_not_modify_original_data():
    df = pd.DataFrame({
        "quantity": [2, 3],
        "unit_price": [100, 200],
    })

    original_df = df.copy(deep=True)

    analyze_sales(df)

    pd.testing.assert_frame_equal(df, original_df)


def test_reject_non_dataframe_input():
    with pytest.raises(TypeError, match="Input must be a pandas DataFrame"):
        analyze_sales(["not", "a", "dataframe"])


def test_real_sales_data_financial_kpis_and_growth():
    df = load_data("data/raw/sales_data.csv")
    results = analyze_sales(df)

    # Laptop: 6*19500=117000, Mouse: 29*200=5800, Keyboard: 14*450=6300,
    # Monitor: 7*4800=33600, Headphones: 11*750=8250 -> total_cost = 170950
    assert results["has_cost_data"] is True
    assert results["total_cost"] == pytest.approx(170950.0)
    assert results["net_profit"] == pytest.approx(229350.0 - 170950.0)
    assert results["profit_margin_pct"] == pytest.approx(
        ((229350.0 - 170950.0) / 229350.0) * 100.0
    )
    assert results["average_order_value"] == pytest.approx(229350.0 / 20.0)
    assert results["growth_rates"]["periods_count"] == 20
    assert results["statistics"]["revenue"]["count"] == 20
    assert results["by_product"].loc["Laptop", "net_profit"] == pytest.approx(33000.0)


def test_unit_cost_is_optional(sample_sales_df):
    results = analyze_sales(sample_sales_df)

    assert results["has_cost_data"] is False
    assert results["total_cost"] is None
    assert results["net_profit"] is None
    assert results["profit_margin_pct"] is None
    assert "total_cost" not in results["by_product"].columns


def test_total_cost_column_supported():
    df = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [2, 3],
        "unit_price": [100, 200],
        "cost": [120, 400],
    })

    results = analyze_sales(df)
    assert results["has_cost_data"] is True
    assert results["total_revenue"] == pytest.approx(800.0)
    assert results["total_cost"] == pytest.approx(520.0)
    assert results["net_profit"] == pytest.approx(280.0)
    assert results["profit_margin_pct"] == pytest.approx(35.0)
