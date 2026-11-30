"""NumPy-based financial KPI, growth rate, and statistical calculations."""

import numpy as np
import pandas as pd

from analyzer.config import (
    DEFAULT_FILL_MISSING_PERIODS,
    DEFAULT_GROWTH_FREQ,
)

_FREQ_ALIASES = {
    "D": "D",
    "W": "W",
    "M": "M",
    "ME": "M",
    "MS": "M",
    "Q": "Q",
    "QE": "Q",
    "Y": "Y",
    "YE": "Y",
}


def compute_revenue_array(
    quantity: np.ndarray | pd.Series | list[float],
    unit_price: np.ndarray | pd.Series | list[float],
) -> np.ndarray:
    """Compute element-wise revenue = quantity * unit_price via NumPy."""
    qty_arr = np.asarray(quantity, dtype=np.float64)
    price_arr = np.asarray(unit_price, dtype=np.float64)
    return qty_arr * price_arr


def compute_cost_array(
    quantity: np.ndarray | pd.Series | list[float],
    unit_cost: np.ndarray | pd.Series | list[float] | None = None,
    total_cost: np.ndarray | pd.Series | list[float] | None = None,
) -> np.ndarray | None:
    """
    Compute element-wise cost via NumPy from unit_cost or total_cost.

    Returns None when neither cost input is provided.
    """
    if unit_cost is not None:
        qty_arr = np.asarray(quantity, dtype=np.float64)
        unit_cost_arr = np.asarray(unit_cost, dtype=np.float64)
        return qty_arr * unit_cost_arr

    if total_cost is not None:
        return np.asarray(total_cost, dtype=np.float64)

    return None


def compute_profit_margin_array(
    revenue: np.ndarray | pd.Series | list[float],
    net_profit: np.ndarray | pd.Series | list[float],
) -> np.ndarray:
    """
    Compute element-wise profit margin percentage safely via NumPy.

    Returns NaN where revenue is 0 or non-finite.
    """
    rev_arr = np.asarray(revenue, dtype=np.float64)
    profit_arr = np.asarray(net_profit, dtype=np.float64)

    with np.errstate(divide="ignore", invalid="ignore"):
        valid = (rev_arr != 0.0) & np.isfinite(rev_arr) & np.isfinite(profit_arr)
        return np.where(valid, (profit_arr / rev_arr) * 100.0, np.nan)


def compute_growth_rates_array(
    values: np.ndarray | pd.Series | list[float],
) -> np.ndarray:
    """
    Compute period-over-period percentage growth rates via NumPy.

    Formula: ((current - previous) / abs(previous)) * 100.0
    Index 0 is always NaN; positions where previous == 0 or non-finite are NaN.
    """
    arr = np.asarray(values, dtype=np.float64)
    if arr.ndim != 1:
        raise ValueError("values must be a 1D array.")

    growth = np.full(arr.shape, np.nan, dtype=np.float64)
    if arr.size < 2:
        return growth

    prev = arr[:-1]
    curr = arr[1:]

    with np.errstate(divide="ignore", invalid="ignore"):
        valid = (prev != 0.0) & np.isfinite(prev) & np.isfinite(curr)
        growth[1:] = np.where(valid, ((curr - prev) / np.abs(prev)) * 100.0, np.nan)

    return growth


def compute_descriptive_stats(
    values: np.ndarray | pd.Series | list[float],
) -> dict:
    """Compute descriptive statistics using NumPy while ignoring NaN/inf."""
    arr = np.asarray(values, dtype=np.float64)
    finite = arr[np.isfinite(arr)]

    if finite.size == 0:
        return {
            "count": 0,
            "mean": None,
            "median": None,
            "std": None,
            "min": None,
            "max": None,
            "q1": None,
            "q3": None,
            "iqr": None,
        }

    q1, q3 = np.percentile(finite, [25.0, 75.0])
    return {
        "count": int(finite.size),
        "mean": float(np.mean(finite)),
        "median": float(np.median(finite)),
        "std": float(np.std(finite)),
        "min": float(np.min(finite)),
        "max": float(np.max(finite)),
        "q1": float(q1),
        "q3": float(q3),
        "iqr": float(q3 - q1),
    }


def classify_cost_values(
    values: np.ndarray | pd.Series | list,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Classify raw cost entries into missing, invalid, valid, and valid-zero masks.

    - Missing: None, NaN, pd.NA, or blank/whitespace-only string.
    - Invalid: non-missing entries that are non-numeric, non-finite (+/-inf), or < 0.
    - Valid: finite numeric entries >= 0.0 (valid zero 0.0 is preserved).

    Missing and invalid entries are returned as np.nan (never 0.0).
    """
    series = pd.Series(values)
    blank_mask = series.map(
        lambda value: isinstance(value, str) and not value.strip()
    )
    missing_mask = (series.isna() | blank_mask).to_numpy(dtype=bool)

    numeric = pd.to_numeric(
        series.mask(missing_mask),
        errors="coerce",
    ).astype("float64")
    arr = numeric.to_numpy(copy=True)

    bad_numeric = ~np.isfinite(arr) | (arr < 0.0)
    invalid_mask = ~missing_mask & bad_numeric
    valid_mask = ~missing_mask & ~invalid_mask
    valid_zero_mask = valid_mask & (arr == 0.0)

    arr[~valid_mask] = np.nan
    return arr, missing_mask, invalid_mask, valid_mask, valid_zero_mask


def compute_financial_kpis(
    quantity: np.ndarray | pd.Series | list[float],
    unit_price: np.ndarray | pd.Series | list[float],
    *,
    unit_cost: np.ndarray | pd.Series | list | None = None,
    total_cost: np.ndarray | pd.Series | list | None = None,
    order_count: int | None = None,
    order_linked_revenue: float | None = None,
    invalid_cost_mask: np.ndarray | list[bool] | None = None,
) -> dict:
    """
    Compute core business financial KPIs using vectorized NumPy operations.

    When cost data is provided, cost, profit, and profit margin are calculated
    strictly on records with valid known costs (>= 0 and finite). Missing or
    invalid costs are never treated as zero, and Known Profit Margin is always
    computed as Known Profit / Known Revenue (never Known Profit / Total Revenue).
    """
    qty_arr = np.asarray(quantity, dtype=np.float64)
    revenue_arr = compute_revenue_array(qty_arr, unit_price)

    valid_rev_mask = np.isfinite(revenue_arr)
    total_records = int(qty_arr.size)
    total_revenue = (
        float(np.sum(revenue_arr[valid_rev_mask]))
        if valid_rev_mask.any()
        else 0.0
    )
    total_quantity_sold = float(np.nansum(qty_arr)) if qty_arr.size else 0.0
    total_orders = (
        int(order_count) if order_count is not None else total_records
    )
    aov_numerator = (
        float(order_linked_revenue)
        if order_linked_revenue is not None
        else total_revenue
    )
    unlinked_revenue = (
        float(total_revenue - aov_numerator)
        if order_linked_revenue is not None
        else 0.0
    )
    if total_orders > 0:
        average_order_value: float | None = float(aov_numerator / total_orders)
    elif total_records == 0:
        average_order_value = 0.0
    else:
        average_order_value = None

    has_cost_column = unit_cost is not None or total_cost is not None

    if not has_cost_column:
        return {
            "total_revenue": total_revenue,
            "known_revenue": 0.0,
            "unlinked_revenue": unlinked_revenue,
            "total_quantity_sold": total_quantity_sold,
            "total_orders": total_orders,
            "total_records": total_records,
            "average_order_value": average_order_value,
            "has_cost_column": False,
            "has_cost_data": False,
            "is_partial_cost_data": False,
            "known_cost_records": 0,
            "missing_cost_records": 0,
            "invalid_cost_records": 0,
            "valid_zero_cost_records": 0,
            "record_coverage_pct": 0.0,
            "revenue_coverage_pct": 0.0,
            "known_cost": None,
            "known_profit": None,
            "known_profit_margin_pct": None,
            "total_cost": None,
            "net_profit": None,
            "profit_margin_pct": None,
            "cost_warning": None,
        }

    raw_cost_input = unit_cost if unit_cost is not None else total_cost
    if raw_cost_input is None:
        raise RuntimeError("Expected unit_cost or total_cost to be provided.")
    (
        cleaned_raw_cost,
        missing_mask,
        invalid_mask,
        valid_cost_mask,
        valid_zero_mask,
    ) = classify_cost_values(raw_cost_input)

    if invalid_cost_mask is not None:
        inv_override = np.asarray(invalid_cost_mask, dtype=bool)
        if inv_override.shape == missing_mask.shape:
            invalid_mask = invalid_mask | (missing_mask & inv_override)
            missing_mask = missing_mask & ~invalid_mask

    if unit_cost is not None:
        cost_arr = np.where(
            valid_cost_mask & np.isfinite(qty_arr),
            qty_arr * cleaned_raw_cost,
            np.nan,
        )
    else:
        cost_arr = np.where(valid_cost_mask, cleaned_raw_cost, np.nan)

    known_mask = valid_rev_mask & valid_cost_mask & np.isfinite(cost_arr)
    known_cost_records = int(known_mask.sum())
    missing_cost_records = int(missing_mask.sum())
    invalid_cost_records = int(invalid_mask.sum())
    valid_zero_cost_records = int((known_mask & valid_zero_mask).sum())

    known_revenue = (
        float(np.sum(revenue_arr[known_mask]))
        if known_cost_records > 0
        else 0.0
    )
    record_coverage_pct = (
        float((known_cost_records / total_records) * 100.0)
        if total_records > 0
        else 0.0
    )
    revenue_coverage_pct = (
        float((known_revenue / total_revenue) * 100.0)
        if total_revenue != 0.0
        else 0.0
    )

    if known_cost_records == 0:
        has_cost_data = False
        known_cost = None
        known_profit = None
        known_profit_margin_pct = None
        is_partial_cost_data = total_records > 0
        cost_warning = (
            "WARNING: All cost values are missing or invalid "
            f"({missing_cost_records} missing, {invalid_cost_records} invalid "
            f"out of {total_records} records). Profit and profit margin are "
            "N/A and do not represent total business profit."
            if total_records > 0
            else None
        )
    else:
        has_cost_data = True
        known_cost = float(np.sum(cost_arr[known_mask]))
        known_profit = float(known_revenue - known_cost)
        known_profit_margin_pct = (
            float((known_profit / known_revenue) * 100.0)
            if known_revenue != 0.0
            else None
        )
        is_partial_cost_data = known_cost_records < total_records
        if is_partial_cost_data:
            cost_warning = (
                "WARNING: Financial results are partial — calculated only on "
                f"records with valid known costs ({known_cost_records}/"
                f"{total_records} records, {record_coverage_pct:.2f}% record "
                f"coverage, {revenue_coverage_pct:.2f}% revenue coverage; "
                f"{missing_cost_records} missing, {invalid_cost_records} "
                "invalid) and do not represent total business profit."
            )
        else:
            cost_warning = None

    return {
        "total_revenue": total_revenue,
        "known_revenue": known_revenue,
        "unlinked_revenue": unlinked_revenue,
        "total_quantity_sold": total_quantity_sold,
        "total_orders": total_orders,
        "total_records": total_records,
        "average_order_value": average_order_value,
        "has_cost_column": True,
        "has_cost_data": has_cost_data,
        "is_partial_cost_data": is_partial_cost_data,
        "known_cost_records": known_cost_records,
        "missing_cost_records": missing_cost_records,
        "invalid_cost_records": invalid_cost_records,
        "valid_zero_cost_records": valid_zero_cost_records,
        "record_coverage_pct": record_coverage_pct,
        "revenue_coverage_pct": revenue_coverage_pct,
        "known_cost": known_cost,
        "known_profit": known_profit,
        "known_profit_margin_pct": known_profit_margin_pct,
        "total_cost": known_cost,
        "net_profit": known_profit,
        "profit_margin_pct": known_profit_margin_pct,
        "cost_warning": cost_warning,
    }


def _safe_overall_growth(series_values: np.ndarray) -> float | None:
    """Compute percentage growth from first to last period safely."""
    if series_values.size < 2:
        return None

    first = float(series_values[0])
    last = float(series_values[-1])
    if first == 0.0 or not (np.isfinite(first) and np.isfinite(last)):
        return None

    return float(((last - first) / abs(first)) * 100.0)


def _safe_nanmean(values: np.ndarray) -> float | None:
    """Return float mean of finite values, or None if none exist."""
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return None
    return float(np.mean(finite))


def _safe_geometric_mean_period_growth(series_values: np.ndarray) -> float | None:
    """
    Compute geometric mean per-period compound growth rate (%) across periods.

    Defined only when periods_count >= 2, first > 0, and last > 0.
    """
    if series_values.size < 2:
        return None

    first = float(series_values[0])
    last = float(series_values[-1])
    if (
        first <= 0.0
        or last <= 0.0
        or not (np.isfinite(first) and np.isfinite(last))
    ):
        return None

    intervals = series_values.size - 1
    return float((((last / first) ** (1.0 / intervals)) - 1.0) * 100.0)


def _resolve_period_code(
    freq: str,
    dates: pd.Series | None = None,
) -> str:
    """Resolve explicit frequency or 'auto' into a pandas period code."""
    freq_upper = freq.upper()
    if freq_upper == "AUTO":
        if dates is None or dates.empty:
            return "M"
        span_days = int((dates.max() - dates.min()).days)
        if span_days <= 14:
            return "D"
        if span_days <= 90:
            return "W"
        if span_days <= 730:
            return "M"
        return "Q"

    period_code = _FREQ_ALIASES.get(freq_upper)
    if period_code is None:
        supported = sorted([*_FREQ_ALIASES.keys(), "AUTO"])
        raise ValueError(
            f"Unsupported growth frequency: {freq}. Supported: {supported}."
        )
    return period_code


def compute_period_growth(
    df: pd.DataFrame,
    *,
    date_col: str = "order_date",
    revenue_col: str = "total_sales",
    cost_col: str | None = "total_cost",
    freq: str = DEFAULT_GROWTH_FREQ,
    fill_missing_periods: bool = DEFAULT_FILL_MISSING_PERIODS,
) -> dict:
    """
    Aggregate revenue (and optional known cost/profit) by time period and
    compute period-over-period and geometric mean per-period growth rates
    using NumPy.

    Missing or invalid costs are never treated as zero during period grouping.
    Profit growth is computed strictly between comparable consecutive periods
    that both have complete known-cost coverage.
    """
    freq_upper = freq.upper()
    if freq_upper != "AUTO" and freq_upper not in _FREQ_ALIASES:
        supported = sorted([*_FREQ_ALIASES.keys(), "AUTO"])
        raise ValueError(
            f"Unsupported growth frequency: {freq}. Supported: {supported}."
        )

    empty_result = {
        "frequency": freq,
        "resolved_frequency": (
            None if freq_upper == "AUTO" else _FREQ_ALIASES[freq_upper]
        ),
        "periods_count": 0,
        "overall_revenue_growth_pct": None,
        "average_period_revenue_growth_pct": None,
        "geometric_mean_period_growth_pct": None,
        "overall_profit_growth_pct": None,
        "average_period_profit_growth_pct": None,
        "has_partial_cost_periods": False,
        "period_cost_warning": None,
        "excluded_invalid_date_rows": 0,
        "excluded_revenue": 0.0,
        "period_summary": pd.DataFrame(),
    }

    if date_col not in df.columns or revenue_col not in df.columns or df.empty:
        return empty_result

    working = df.copy()
    working[date_col] = pd.to_datetime(working[date_col], errors="coerce")

    invalid_date_mask = working[date_col].isna()
    excluded_invalid_date_rows = int(invalid_date_mask.sum())
    if excluded_invalid_date_rows > 0:
        excluded_rev_vals = pd.to_numeric(
            working.loc[invalid_date_mask, revenue_col],
            errors="coerce",
        ).to_numpy(dtype=np.float64)
        finite_excluded = excluded_rev_vals[np.isfinite(excluded_rev_vals)]
        excluded_revenue = (
            float(np.sum(finite_excluded)) if finite_excluded.size else 0.0
        )
    else:
        excluded_revenue = 0.0

    working = working.dropna(subset=[date_col])

    if working.empty:
        return {
            **empty_result,
            "excluded_invalid_date_rows": excluded_invalid_date_rows,
            "excluded_revenue": excluded_revenue,
        }

    period_code = _resolve_period_code(freq, working[date_col])
    working["_period"] = working[date_col].dt.to_period(period_code)

    has_cost = cost_col is not None and cost_col in working.columns
    rev_values = pd.to_numeric(
        working[revenue_col], errors="coerce"
    ).to_numpy(dtype=np.float64)
    working["_rev_num"] = np.where(np.isfinite(rev_values), rev_values, 0.0)

    agg_spec: dict[str, pd.NamedAgg] = {
        "revenue": pd.NamedAgg(column="_rev_num", aggfunc="sum"),
        "total_records": pd.NamedAgg(column="_rev_num", aggfunc="size"),
    }

    if cost_col is not None and cost_col in working.columns:
        cleaned_cost, _, _, valid_cost_mask, _ = classify_cost_values(
            working[cost_col]
        )
        known_mask = np.isfinite(rev_values) & valid_cost_mask
        working["_known_cost_flag"] = known_mask.astype(np.int64)
        working["_known_revenue"] = np.where(known_mask, rev_values, 0.0)
        working["_known_cost"] = np.where(known_mask, cleaned_cost, 0.0)

        agg_spec["known_cost_records"] = pd.NamedAgg(
            column="_known_cost_flag", aggfunc="sum"
        )
        agg_spec["known_revenue"] = pd.NamedAgg(
            column="_known_revenue", aggfunc="sum"
        )
        agg_spec["_known_cost_sum"] = pd.NamedAgg(
            column="_known_cost", aggfunc="sum"
        )

    grouped = working.groupby("_period", sort=True).agg(**agg_spec)

    if fill_missing_periods and len(grouped) >= 2:
        full_periods = pd.period_range(
            grouped.index.min(),
            grouped.index.max(),
            freq=period_code,
        )
        grouped = grouped.reindex(full_periods)
        grouped.index.name = "_period"
        grouped["revenue"] = grouped["revenue"].fillna(0.0)
        grouped["total_records"] = (
            grouped["total_records"].fillna(0).astype(np.int64)
        )
        if has_cost:
            grouped["known_cost_records"] = (
                grouped["known_cost_records"].fillna(0).astype(np.int64)
            )
            grouped["known_revenue"] = grouped["known_revenue"].fillna(0.0)
            grouped["_known_cost_sum"] = grouped["_known_cost_sum"].fillna(0.0)

    grouped = grouped.reset_index()

    revenues = grouped["revenue"].to_numpy(dtype=np.float64)
    total_records = grouped["total_records"].to_numpy(dtype=np.int64)
    revenue_growth = compute_growth_rates_array(revenues)

    summary = pd.DataFrame({
        "period": grouped["_period"].astype(str),
        "revenue": revenues,
        "revenue_growth_pct": revenue_growth,
        "total_records": total_records,
    })

    overall_profit_growth: float | None = None
    avg_profit_growth: float | None = None
    has_partial_cost_periods = False
    period_cost_warning: str | None = None

    if has_cost:
        known_cost_records = grouped["known_cost_records"].to_numpy(
            dtype=np.int64
        )
        known_revenue = grouped["known_revenue"].to_numpy(dtype=np.float64)
        known_cost_sum = grouped["_known_cost_sum"].to_numpy(dtype=np.float64)

        has_known = known_cost_records > 0
        known_cost = np.where(has_known, known_cost_sum, np.nan)
        known_profit = np.where(
            has_known, known_revenue - known_cost_sum, np.nan
        )

        with np.errstate(divide="ignore", invalid="ignore"):
            record_coverage_pct = np.where(
                total_records > 0,
                (known_cost_records / total_records) * 100.0,
                0.0,
            )
            revenue_coverage_pct = np.where(
                revenues != 0.0,
                (known_revenue / revenues) * 100.0,
                0.0,
            )

        is_partial_cost_period = (total_records > 0) & (
            known_cost_records < total_records
        )
        comparable = (
            (~is_partial_cost_period)
            & (known_cost_records > 0)
            & np.isfinite(known_profit)
        )

        profit_growth = np.full(len(grouped), np.nan, dtype=np.float64)
        if len(grouped) >= 2:
            prev_p = known_profit[:-1]
            curr_p = known_profit[1:]
            pair_comparable = comparable[:-1] & comparable[1:] & (prev_p != 0.0)
            with np.errstate(divide="ignore", invalid="ignore"):
                profit_growth[1:] = np.where(
                    pair_comparable,
                    ((curr_p - prev_p) / np.abs(prev_p)) * 100.0,
                    np.nan,
                )

            if (
                bool(comparable[0])
                and bool(comparable[-1])
                and float(known_profit[0]) != 0.0
            ):
                overall_profit_growth = float(
                    (
                        (float(known_profit[-1]) - float(known_profit[0]))
                        / abs(float(known_profit[0]))
                    )
                    * 100.0
                )

        avg_profit_growth = _safe_nanmean(profit_growth)
        has_partial_cost_periods = bool(is_partial_cost_period.any())
        if has_partial_cost_periods:
            partial_count = int(is_partial_cost_period.sum())
            period_cost_warning = (
                f"WARNING: {partial_count} period(s) have partial or missing "
                "cost data. Period profit reflects known-cost records only, "
                "and profit growth is omitted for non-comparable periods."
            )

        summary["known_revenue"] = known_revenue
        summary["known_cost"] = known_cost
        summary["known_profit"] = known_profit
        summary["known_cost_records"] = known_cost_records
        summary["record_coverage_pct"] = record_coverage_pct
        summary["revenue_coverage_pct"] = revenue_coverage_pct
        summary["is_partial_cost_period"] = is_partial_cost_period
        summary["cost"] = known_cost
        summary["net_profit"] = known_profit
        summary["profit_growth_pct"] = profit_growth

    return {
        "frequency": freq,
        "resolved_frequency": period_code,
        "periods_count": len(summary),
        "overall_revenue_growth_pct": _safe_overall_growth(revenues),
        "average_period_revenue_growth_pct": _safe_nanmean(revenue_growth),
        "geometric_mean_period_growth_pct": _safe_geometric_mean_period_growth(
            revenues
        ),
        "overall_profit_growth_pct": overall_profit_growth,
        "average_period_profit_growth_pct": avg_profit_growth,
        "has_partial_cost_periods": has_partial_cost_periods,
        "period_cost_warning": period_cost_warning,
        "excluded_invalid_date_rows": excluded_invalid_date_rows,
        "excluded_revenue": excluded_revenue,
        "period_summary": summary,
    }
