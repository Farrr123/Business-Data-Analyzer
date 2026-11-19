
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
