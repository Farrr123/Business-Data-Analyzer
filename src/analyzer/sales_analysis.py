"""Sales analysis orchestrating NumPy financial/statistical metrics and groupings."""

import numpy as np
import pandas as pd

from analyzer.config import DEFAULT_FILL_MISSING_PERIODS, DEFAULT_GROWTH_FREQ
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


def _validate_positive_finite_column(arr: np.ndarray, column: str) -> None:
    """Reject NaN, infinite, zero, or negative values in required sales columns."""
    if arr.size == 0:
        return
    if not np.isfinite(arr).all() or (arr <= 0.0).any():
        raise ValueError(
            f"Column '{column}' must contain only finite positive values."
        )


def analyze_sales(
    df: pd.DataFrame,
    *,
    growth_freq: str = DEFAULT_GROWTH_FREQ,
    fill_missing_periods: bool = DEFAULT_FILL_MISSING_PERIODS,
) -> dict:
    """
    Analyze business sales data and return financial KPIs, growth rates,
    statistical summaries, and grouped breakdowns.

    Supports optional ``unit_cost`` or ``cost`` columns (mutually exclusive).
    Missing or invalid cost values are never treated as zero and never block
    sales analysis; profit and margin are computed strictly on records with
    valid known costs.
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

    _validate_positive_finite_column(quantity_arr, "quantity")
    _validate_positive_finite_column(unit_price_arr, "unit_price")

    if "unit_cost" in working_df.columns and "cost" in working_df.columns:
        raise ValueError(
            "Ambiguous cost columns: DataFrame contains both 'unit_cost' and "
            "'cost'. Provide only one cost column."
        )

    revenue_arr = compute_revenue_array(quantity_arr, unit_price_arr)
    valid_rev_mask = np.isfinite(revenue_arr)

    cost_col_name: str | None = None
    unit_cost_raw: pd.Series | None = None
    total_cost_raw: pd.Series | None = None
    if "unit_cost" in working_df.columns:
        cost_col_name = "unit_cost"
        unit_cost_raw = working_df["unit_cost"]
    elif "cost" in working_df.columns:
        cost_col_name = "cost"
        total_cost_raw = working_df["cost"]

    has_cost_column = cost_col_name is not None
    invalid_cost_override = None
    if cost_col_name is not None:
        stored_masks = df.attrs.get("invalid_cost_masks", {})
        if cost_col_name in stored_masks:
            invalid_cost_override = stored_masks[cost_col_name]

    working_df["quantity"] = quantity_arr
    working_df["unit_price"] = unit_price_arr
    working_df["total_sales"] = revenue_arr

    cost_arr: np.ndarray | None = None
    known_mask = np.zeros(len(working_df), dtype=bool)
    missing_cost_mask = np.zeros(len(working_df), dtype=bool)
    invalid_cost_mask = np.zeros(len(working_df), dtype=bool)

    if has_cost_column:
        raw_series = (
            unit_cost_raw if unit_cost_raw is not None else total_cost_raw
        )
        if raw_series is None:
            raise RuntimeError(
                "Expected 'unit_cost' or 'cost' column to be present."
            )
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

    # Count unique valid order IDs and compute order-linked revenue so rows
    # with missing order_id never inflate Average Order Value (AOV).
    missing_order_id_records = 0
    order_linked_revenue: float | None = None
    if "order_id" in working_df.columns:
        blank_order_id = working_df["order_id"].map(
            lambda value: isinstance(value, str) and not value.strip()
        )
        valid_order_mask = (
            ~(working_df["order_id"].isna() | blank_order_id)
        ).to_numpy(dtype=bool)
        missing_order_id_records = int((~valid_order_mask).sum())
        total_orders = int(
            working_df.loc[valid_order_mask, "order_id"].nunique()
        )
        order_linked_revenue = (
            float(np.sum(revenue_arr[valid_order_mask & valid_rev_mask]))
            if valid_order_mask.any()
            else 0.0
        )
    else:
        total_orders = len(working_df)

    financial_kpis = compute_financial_kpis(
        quantity_arr,
        unit_price_arr,
        unit_cost=unit_cost_raw,
        total_cost=total_cost_raw,
        order_count=total_orders,
        order_linked_revenue=order_linked_revenue,
        invalid_cost_mask=invalid_cost_override,
    )

    has_cost_data = financial_kpis["has_cost_data"]

    growth_rates = compute_period_growth(
        working_df,
        date_col="order_date",
        revenue_col="total_sales",
        cost_col="total_cost" if has_cost_column else None,
        freq=growth_freq,
        fill_missing_periods=fill_missing_periods,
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
        "missing_order_id_records": missing_order_id_records,
        "unlinked_revenue": financial_kpis["unlinked_revenue"],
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
            agg_dict: dict[str, pd.NamedAgg] = {
                "total_quantity_sold": pd.NamedAgg(
                    column="quantity", aggfunc="sum"
                ),
                "total_revenue": pd.NamedAgg(
                    column="total_sales", aggfunc="sum"
                ),
            }
            if has_cost_column:
                agg_dict["total_records"] = pd.NamedAgg(
                    column="total_sales", aggfunc="size"
                )
                agg_dict["known_cost_records"] = pd.NamedAgg(
                    column="_known_cost_flag", aggfunc="sum"
                )
                agg_dict["missing_cost_records"] = pd.NamedAgg(
                    column="_missing_cost_flag", aggfunc="sum"
                )
                agg_dict["invalid_cost_records"] = pd.NamedAgg(
                    column="_invalid_cost_flag", aggfunc="sum"
                )
                agg_dict["known_revenue"] = pd.NamedAgg(
                    column="_known_revenue", aggfunc="sum"
                )
                agg_dict["_known_cost_sum"] = pd.NamedAgg(
                    column="_known_cost", aggfunc="sum"
                )

            grouped = working_df.groupby(column).agg(**agg_dict)

            if has_cost_column:
                known_recs = grouped["known_cost_records"].to_numpy(
                    dtype=np.int64
                )
                total_recs = grouped["total_records"].to_numpy(dtype=np.int64)
                tot_rev = grouped["total_revenue"].to_numpy(dtype=np.float64)
                kn_rev = grouped["known_revenue"].to_numpy(dtype=np.float64)
                kn_cost_sum = grouped["_known_cost_sum"].to_numpy(
                    dtype=np.float64
                )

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
