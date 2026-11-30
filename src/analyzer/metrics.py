"""NumPy-based financial KPI, growth rate, and statistical calculations."""

import numpy as np
import pandas as pd

from analyzer.config import DEFAULT_GROWTH_FREQ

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
    average_order_value = (
        float(total_revenue / total_orders) if total_orders > 0 else 0.0
    )

    has_cost_column = unit_cost is not None or total_cost is not None

    if not has_cost_column:
        return {
            "total_revenue": total_revenue,
            "known_revenue": 0.0,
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


def compute_period_growth(
    df: pd.DataFrame,
    *,
    date_col: str = "order_date",
    revenue_col: str = "total_sales",
    cost_col: str | None = "total_cost",
    freq: str = DEFAULT_GROWTH_FREQ,
) -> dict:
    """
    Aggregate revenue (and optional cost/profit) by time period and compute
    period-over-period growth rates using NumPy.
    """
    period_code = _FREQ_ALIASES.get(freq.upper())
    if period_code is None:
        raise ValueError(
            f"Unsupported growth frequency: {freq}. "
            f"Supported: {sorted(_FREQ_ALIASES.keys())}."
        )

    empty_result = {
        "frequency": freq,
        "periods_count": 0,
        "overall_revenue_growth_pct": None,
        "average_period_revenue_growth_pct": None,
        "overall_profit_growth_pct": None,
        "average_period_profit_growth_pct": None,
        "period_summary": pd.DataFrame(),
    }

    if date_col not in df.columns or revenue_col not in df.columns or df.empty:
        return empty_result

    working = df.copy()
    working[date_col] = pd.to_datetime(working[date_col], errors="coerce")
    working = working.dropna(subset=[date_col])

    if working.empty:
        return empty_result

    working["_period"] = working[date_col].dt.to_period(period_code)
    has_cost = cost_col is not None and cost_col in working.columns

    agg_spec = {"revenue": (revenue_col, "sum")}
    if has_cost:
        agg_spec["cost"] = (cost_col, "sum")

    grouped = (
        working.groupby("_period", sort=True)
        .agg(**agg_spec)
        .reset_index()
    )

    revenues = grouped["revenue"].to_numpy(dtype=np.float64)
    revenue_growth = compute_growth_rates_array(revenues)

    summary = pd.DataFrame({
        "period": grouped["_period"].astype(str),
        "revenue": revenues,
        "revenue_growth_pct": revenue_growth,
    })

    overall_profit_growth: float | None = None
    avg_profit_growth: float | None = None

    if has_cost:
        costs = grouped["cost"].to_numpy(dtype=np.float64)
        profits = revenues - costs
        profit_growth = compute_growth_rates_array(profits)

        summary["cost"] = costs
        summary["net_profit"] = profits
        summary["profit_growth_pct"] = profit_growth

        overall_profit_growth = _safe_overall_growth(profits)
        avg_profit_growth = _safe_nanmean(profit_growth)

    return {
        "frequency": freq,
        "periods_count": len(summary),
        "overall_revenue_growth_pct": _safe_overall_growth(revenues),
        "average_period_revenue_growth_pct": _safe_nanmean(revenue_growth),
        "overall_profit_growth_pct": overall_profit_growth,
        "average_period_profit_growth_pct": avg_profit_growth,
        "period_summary": summary,
    }
