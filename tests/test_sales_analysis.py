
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


def test_partial_and_invalid_cost_product_level_and_clean_pipeline():
    from analyzer.cleaner import clean_data

    df = pd.DataFrame({
        "order_id": [1, 2, 3, 4],
        "product": ["Laptop", "Laptop", "Mouse", "Keyboard"],
        "region": ["Cairo", "Cairo", "Giza", "Aswan"],
        "payment_method": ["Cash", "Card", "Cash", "Wallet"],
        "quantity": [1, 1, 2, 1],
        "unit_price": [1000, 1000, 100, 500],
        "unit_cost": [800, None, 0, -50],
    })

    cleaned, _ = clean_data(df, missing_strategy="drop")
    assert len(cleaned) == 4  # All valid sales rows survive

    results = analyze_sales(cleaned)

    # Known rows: Laptop #1 (rev=1000, cost=800) and Mouse (rev=200, cost=0)
    assert results["total_revenue"] == pytest.approx(2700.0)
    assert results["known_revenue"] == pytest.approx(1200.0)
    assert results["known_cost"] == pytest.approx(800.0)
    assert results["known_profit"] == pytest.approx(400.0)
    assert results["known_profit_margin_pct"] == pytest.approx(
        (400.0 / 1200.0) * 100.0
    )
    assert results["record_coverage_pct"] == pytest.approx(50.0)
    assert results["revenue_coverage_pct"] == pytest.approx(
        (1200.0 / 2700.0) * 100.0
    )
    assert results["missing_cost_records"] == 1
    assert results["invalid_cost_records"] == 1
    assert results["is_partial_cost_data"] is True
    assert results["cost_warning"] is not None

    by_product = results["by_product"]
    # Laptop: 1 known (rev=1000, cost=800) + 1 missing (rev=1000)
    assert by_product.loc["Laptop", "total_revenue"] == pytest.approx(2000.0)
    assert by_product.loc["Laptop", "known_revenue"] == pytest.approx(1000.0)
    assert by_product.loc["Laptop", "known_cost"] == pytest.approx(800.0)
    assert by_product.loc["Laptop", "known_profit"] == pytest.approx(200.0)
    assert by_product.loc["Laptop", "known_profit_margin_pct"] == pytest.approx(20.0)
    assert by_product.loc["Laptop", "record_coverage_pct"] == pytest.approx(50.0)
    assert by_product.loc["Laptop", "revenue_coverage_pct"] == pytest.approx(50.0)

    # Mouse: legitimate 0 cost -> 100% margin, 100% coverage
    assert by_product.loc["Mouse", "known_cost"] == pytest.approx(0.0)
    assert by_product.loc["Mouse", "known_profit"] == pytest.approx(200.0)
    assert by_product.loc["Mouse", "known_profit_margin_pct"] == pytest.approx(100.0)

    # Keyboard: invalid cost (-50) -> no known costs -> NaN (N/A), 0% coverage
    assert pd.isna(by_product.loc["Keyboard", "known_cost"])
    assert pd.isna(by_product.loc["Keyboard", "known_profit"])
    assert pd.isna(by_product.loc["Keyboard", "known_profit_margin_pct"])
    assert by_product.loc["Keyboard", "record_coverage_pct"] == pytest.approx(0.0)
    assert by_product.loc["Keyboard", "revenue_coverage_pct"] == pytest.approx(0.0)


def test_all_missing_costs_analysis_continues_with_na():
    df = pd.DataFrame({
        "order_id": [1, 2],
        "product": ["Laptop", "Mouse"],
        "quantity": [1, 2],
        "unit_price": [1000, 100],
        "unit_cost": [None, None],
    })

    results = analyze_sales(df)

    assert results["total_revenue"] == pytest.approx(1200.0)
    assert results["known_revenue"] == pytest.approx(0.0)
    assert results["known_cost"] is None
    assert results["known_profit"] is None
    assert results["known_profit_margin_pct"] is None
    assert results["missing_cost_records"] == 2
    assert results["cost_warning"] is not None
    assert pd.isna(results["by_product"].loc["Laptop", "known_profit"])
    assert pd.isna(results["by_product"].loc["Laptop", "known_profit_margin_pct"])


def test_analyze_sales_rejects_negative_zero_non_finite_and_ambiguous_cost():
    with pytest.raises(ValueError, match="quantity"):
        analyze_sales(pd.DataFrame({"quantity": [-2], "unit_price": [100]}))

    with pytest.raises(ValueError, match="unit_price"):
        analyze_sales(pd.DataFrame({"quantity": [2], "unit_price": [float("inf")]}))

    with pytest.raises(ValueError, match="Ambiguous cost columns"):
        analyze_sales(
            pd.DataFrame({
                "quantity": [2],
                "unit_price": [100],
                "unit_cost": [50],
                "cost": [100],
            })
        )


def test_analyze_sales_multi_line_orders_and_nan_order_id_aov():
    # Multi-line order 101 (2 items -> total 1200) + single-line order 102 (800)
    # + row with missing order_id (revenue 5000).
    # Total revenue = 7000, unique valid orders = 2,
    # AOV must be (1200 + 800) / 2 = 1000.0 (NOT inflated by the NaN order_id row!).
    df = pd.DataFrame({
        "order_id": [101, 101, 102, None],
        "product": ["Laptop", "Mouse", "Monitor", "Keyboard"],
        "quantity": [1, 2, 1, 5],
        "unit_price": [1000, 100, 800, 1000],
    })

    results = analyze_sales(df)

    assert results["total_revenue"] == pytest.approx(7000.0)
    assert results["total_orders"] == 2
    assert results["missing_order_id_records"] == 1
    assert results["unlinked_revenue"] == pytest.approx(5000.0)
    assert results["financial_kpis"]["unlinked_revenue"] == pytest.approx(5000.0)
    assert results["average_order_value"] == pytest.approx(1000.0)
