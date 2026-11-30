"""Sales analysis orchestrating NumPy financial/statistical metrics and groupings."""

import numpy as np
import pandas as pd

from analyzer.config import DEFAULT_GROWTH_FREQ
from analyzer.metrics import (
    compute_cost_array,
    compute_descriptive_stats,
    compute_financial_kpis,
    compute_period_growth,
    compute_profit_margin_array,
    compute_revenue_array,
)


def _extract_numeric_array(
    df: pd.DataFrame,
    column: str,
) -> np.ndarray:
    """Convert a DataFrame column to a float64 NumPy array strictly."""
    try:
        numeric_series = pd.to_numeric(df[column], errors="raise")
    except (ValueError, TypeError) as error:
        raise ValueError(f"Column '{column}' must be numeric.") from error
    return numeric_series.to_numpy(dtype=np.float64)


def analyze_sales(
    df: pd.DataFrame,
    *,
    growth_freq: str = DEFAULT_GROWTH_FREQ,
) -> dict:
    """
    Analyze business sales data and return financial KPIs, growth rates,
    statistical summaries, and grouped breakdowns.

    Supports optional ``unit_cost`` or ``cost`` columns to compute total cost,
    net profit, and profit margin automatically.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    required_columns = {"quantity", "unit_price"}
    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    working_df = df.copy()

    try:
        quantity_arr = _extract_numeric_array(working_df, "quantity")
        unit_price_arr = _extract_numeric_array(working_df, "unit_price")
    except ValueError as error:
        raise ValueError("Quantity and unit_price must be numeric.") from error

    unit_cost_arr = None
    total_cost_input_arr = None
    if "unit_cost" in working_df.columns:
        unit_cost_arr = _extract_numeric_array(working_df, "unit_cost")
    elif "cost" in working_df.columns:
        total_cost_input_arr = _extract_numeric_array(working_df, "cost")

    revenue_arr = compute_revenue_array(quantity_arr, unit_price_arr)
    cost_arr = compute_cost_array(
        quantity_arr,
        unit_cost=unit_cost_arr,
        total_cost=total_cost_input_arr,
    )

    working_df["quantity"] = quantity_arr
    working_df["unit_price"] = unit_price_arr
    working_df["total_sales"] = revenue_arr

    has_cost_data = cost_arr is not None
    if has_cost_data:
        working_df["total_cost"] = cost_arr
        working_df["net_profit"] = revenue_arr - cost_arr

    total_orders = (
        int(working_df["order_id"].nunique())
        if "order_id" in working_df.columns
        else len(working_df)
    )

    financial_kpis = compute_financial_kpis(
        quantity_arr,
        unit_price_arr,
        unit_cost=unit_cost_arr,
        total_cost=total_cost_input_arr,
        order_count=total_orders,
    )

    growth_rates = compute_period_growth(
        working_df,
        date_col="order_date",
        revenue_col="total_sales",
        cost_col="total_cost" if has_cost_data else None,
        freq=growth_freq,
    )

    statistics = {
        "revenue": compute_descriptive_stats(revenue_arr),
        "quantity": compute_descriptive_stats(quantity_arr),
        "unit_price": compute_descriptive_stats(unit_price_arr),
    }
    if has_cost_data:
        statistics["cost"] = compute_descriptive_stats(cost_arr)
        statistics["net_profit"] = compute_descriptive_stats(
            working_df["net_profit"].to_numpy(dtype=np.float64)
        )

    results = {
        "total_revenue": financial_kpis["total_revenue"],
        "total_quantity_sold": financial_kpis["total_quantity_sold"],
        "total_orders": financial_kpis["total_orders"],
        "total_cost": financial_kpis["total_cost"],
        "net_profit": financial_kpis["net_profit"],
        "profit_margin_pct": financial_kpis["profit_margin_pct"],
        "average_order_value": financial_kpis["average_order_value"],
        "has_cost_data": has_cost_data,
        "financial_kpis": financial_kpis,
        "growth_rates": growth_rates,
        "statistics": statistics,
    }

    group_columns = {
        "by_product": "product",
        "by_region": "region",
        "by_payment_method": "payment_method",
    }

    for result_name, column in group_columns.items():
        if column in working_df.columns:
            agg_dict = {
                "total_quantity_sold": ("quantity", "sum"),
                "total_revenue": ("total_sales", "sum"),
            }
            if has_cost_data:
                agg_dict["total_cost"] = ("total_cost", "sum")
                agg_dict["net_profit"] = ("net_profit", "sum")

            grouped = working_df.groupby(column).agg(**agg_dict)

            if has_cost_data:
                grouped["profit_margin_pct"] = compute_profit_margin_array(
                    grouped["total_revenue"].to_numpy(dtype=np.float64),
                    grouped["net_profit"].to_numpy(dtype=np.float64),
                )

            if result_name == "by_payment_method":
                if "order_id" in working_df.columns:
                    grouped["total_orders"] = (
                        working_df.groupby(column)["order_id"].nunique()
                    )
                else:
                    grouped["total_orders"] = (
                        working_df.groupby(column).size()
                    )

            results[result_name] = grouped.sort_values(
                "total_revenue", ascending=False
            )
        else:
            results[result_name] = pd.DataFrame()

    return results
