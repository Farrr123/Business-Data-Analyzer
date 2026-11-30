"""Sales analysis orchestrating NumPy financial/statistical metrics and groupings."""

import numpy as np
import pandas as pd

from analyzer.config import DEFAULT_GROWTH_FREQ
from analyzer.metrics import (
    classify_cost_values,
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

    Supports optional ``unit_cost`` or ``cost`` columns. Missing or invalid
    cost values are never treated as zero and never block sales analysis;
    profit and margin are computed strictly on records with valid known costs.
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

    revenue_arr = compute_revenue_array(quantity_arr, unit_price_arr)
    valid_rev_mask = np.isfinite(revenue_arr)

    cost_col_name: str | None = None
    unit_cost_raw = None
    total_cost_raw = None
    if "unit_cost" in working_df.columns:
        cost_col_name = "unit_cost"
        unit_cost_raw = working_df["unit_cost"]
    elif "cost" in working_df.columns:
        cost_col_name = "cost"
        total_cost_raw = working_df["cost"]

    has_cost_column = cost_col_name is not None
    invalid_cost_override = None
    if has_cost_column:
        stored_masks = df.attrs.get("invalid_cost_masks", {})
        if cost_col_name in stored_masks:
            invalid_cost_override = stored_masks[cost_col_name]

    working_df["quantity"] = quantity_arr
    working_df["unit_price"] = unit_price_arr
    working_df["total_sales"] = revenue_arr

    cost_arr = None
    known_mask = np.zeros(len(working_df), dtype=bool)
    missing_cost_mask = np.zeros(len(working_df), dtype=bool)
    invalid_cost_mask = np.zeros(len(working_df), dtype=bool)

    if has_cost_column:
        raw_series = unit_cost_raw if unit_cost_raw is not None else total_cost_raw
        (
            cleaned_raw_cost,
            missing_cost_mask,
            invalid_cost_mask,
            valid_cost_mask,
            _,
        ) = classify_cost_values(raw_series)

        if invalid_cost_override is not None:
            inv_override = np.asarray(invalid_cost_override, dtype=bool)
            if inv_override.shape == missing_cost_mask.shape:
                invalid_cost_mask = invalid_cost_mask | (
                    missing_cost_mask & inv_override
                )
                missing_cost_mask = missing_cost_mask & ~invalid_cost_mask

        if unit_cost_raw is not None:
            cost_arr = np.where(
                valid_cost_mask & np.isfinite(quantity_arr),
                quantity_arr * cleaned_raw_cost,
                np.nan,
            )
        else:
            cost_arr = np.where(valid_cost_mask, cleaned_raw_cost, np.nan)

        known_mask = valid_rev_mask & valid_cost_mask & np.isfinite(cost_arr)
        working_df["total_cost"] = cost_arr
        working_df["net_profit"] = np.where(
            known_mask,
            revenue_arr - cost_arr,
            np.nan,
        )
        working_df["_known_cost_flag"] = known_mask.astype(int)
        working_df["_missing_cost_flag"] = missing_cost_mask.astype(int)
        working_df["_invalid_cost_flag"] = invalid_cost_mask.astype(int)
        working_df["_known_revenue"] = np.where(known_mask, revenue_arr, 0.0)
        working_df["_known_cost"] = np.where(known_mask, cost_arr, 0.0)

    total_orders = (
        int(working_df["order_id"].nunique())
        if "order_id" in working_df.columns
        else len(working_df)
    )

    financial_kpis = compute_financial_kpis(
        quantity_arr,
        unit_price_arr,
        unit_cost=unit_cost_raw,
        total_cost=total_cost_raw,
        order_count=total_orders,
        invalid_cost_mask=invalid_cost_override,
    )

    has_cost_data = financial_kpis["has_cost_data"]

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
    if has_cost_data and cost_arr is not None:
        statistics["cost"] = compute_descriptive_stats(cost_arr[known_mask])
        statistics["net_profit"] = compute_descriptive_stats(
            working_df["net_profit"].to_numpy(dtype=np.float64)[known_mask]
        )

    results = {
        "total_revenue": financial_kpis["total_revenue"],
        "known_revenue": financial_kpis["known_revenue"],
        "total_quantity_sold": financial_kpis["total_quantity_sold"],
        "total_orders": financial_kpis["total_orders"],
        "total_cost": financial_kpis["total_cost"],
        "known_cost": financial_kpis["known_cost"],
        "net_profit": financial_kpis["net_profit"],
        "known_profit": financial_kpis["known_profit"],
        "profit_margin_pct": financial_kpis["profit_margin_pct"],
        "known_profit_margin_pct": financial_kpis["known_profit_margin_pct"],
        "record_coverage_pct": financial_kpis["record_coverage_pct"],
        "revenue_coverage_pct": financial_kpis["revenue_coverage_pct"],
        "known_cost_records": financial_kpis["known_cost_records"],
        "missing_cost_records": financial_kpis["missing_cost_records"],
        "invalid_cost_records": financial_kpis["invalid_cost_records"],
        "average_order_value": financial_kpis["average_order_value"],
        "has_cost_column": has_cost_column,
        "has_cost_data": has_cost_data,
        "is_partial_cost_data": financial_kpis["is_partial_cost_data"],
        "cost_warning": financial_kpis["cost_warning"],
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
            if has_cost_column:
                agg_dict["total_records"] = ("total_sales", "size")
                agg_dict["known_cost_records"] = ("_known_cost_flag", "sum")
                agg_dict["missing_cost_records"] = ("_missing_cost_flag", "sum")
                agg_dict["invalid_cost_records"] = ("_invalid_cost_flag", "sum")
                agg_dict["known_revenue"] = ("_known_revenue", "sum")
                agg_dict["_known_cost_sum"] = ("_known_cost", "sum")

            grouped = working_df.groupby(column).agg(**agg_dict)

            if has_cost_column:
                known_recs = grouped["known_cost_records"].to_numpy(dtype=np.int64)
                total_recs = grouped["total_records"].to_numpy(dtype=np.int64)
                tot_rev = grouped["total_revenue"].to_numpy(dtype=np.float64)
                kn_rev = grouped["known_revenue"].to_numpy(dtype=np.float64)
                kn_cost_sum = grouped["_known_cost_sum"].to_numpy(dtype=np.float64)

                has_known = known_recs > 0
                kn_cost = np.where(has_known, kn_cost_sum, np.nan)
                kn_profit = np.where(has_known, kn_rev - kn_cost_sum, np.nan)
                kn_margin = np.where(
                    has_known,
                    compute_profit_margin_array(kn_rev, kn_profit),
                    np.nan,
                )

                with np.errstate(divide="ignore", invalid="ignore"):
                    rec_cov = np.where(
                        total_recs > 0,
                        (known_recs / total_recs) * 100.0,
                        0.0,
                    )
                    rev_cov = np.where(
                        tot_rev != 0.0,
                        (kn_rev / tot_rev) * 100.0,
                        0.0,
                    )

                grouped = grouped.drop(columns=["_known_cost_sum"])
                grouped["known_cost"] = kn_cost
                grouped["known_profit"] = kn_profit
                grouped["known_profit_margin_pct"] = kn_margin
                grouped["total_cost"] = kn_cost
                grouped["net_profit"] = kn_profit
                grouped["profit_margin_pct"] = kn_margin
                grouped["record_coverage_pct"] = rec_cov
                grouped["revenue_coverage_pct"] = rev_cov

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
