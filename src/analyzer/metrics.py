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


def compute_financial_kpis(
    quantity: np.ndarray | pd.Series | list[float],
    unit_price: np.ndarray | pd.Series | list[float],
    *,
    unit_cost: np.ndarray | pd.Series | list[float] | None = None,
    total_cost: np.ndarray | pd.Series | list[float] | None = None,
    order_count: int | None = None,
) -> dict:
    """Compute core business financial KPIs using vectorized NumPy operations."""
    qty_arr = np.asarray(quantity, dtype=np.float64)
    revenue_arr = compute_revenue_array(qty_arr, unit_price)
    cost_arr = compute_cost_array(
        qty_arr,
        unit_cost=unit_cost,
        total_cost=total_cost,
    )

    total_revenue = float(np.nansum(revenue_arr)) if revenue_arr.size else 0.0
    total_quantity_sold = float(np.nansum(qty_arr)) if qty_arr.size else 0.0
    total_orders = int(order_count) if order_count is not None else int(qty_arr.size)
    average_order_value = (
        float(total_revenue / total_orders) if total_orders > 0 else 0.0
    )

    if cost_arr is not None:
        total_cost_value = float(np.nansum(cost_arr)) if cost_arr.size else 0.0
        net_profit = float(total_revenue - total_cost_value)
        profit_margin_pct = (
            float((net_profit / total_revenue) * 100.0)
            if total_revenue != 0.0
            else None
        )
        has_cost_data = True
    else:
        total_cost_value = None
        net_profit = None
        profit_margin_pct = None
        has_cost_data = False

    return {
        "total_revenue": total_revenue,
        "total_quantity_sold": total_quantity_sold,
        "total_orders": total_orders,
        "average_order_value": average_order_value,
        "has_cost_data": has_cost_data,
        "total_cost": total_cost_value,
        "net_profit": net_profit,
        "profit_margin_pct": profit_margin_pct,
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
        "periods_count": int(len(summary)),
        "overall_revenue_growth_pct": _safe_overall_growth(revenues),
        "average_period_revenue_growth_pct": _safe_nanmean(revenue_growth),
        "overall_profit_growth_pct": overall_profit_growth,
        "average_period_profit_growth_pct": avg_profit_growth,
        "period_summary": summary,
    }
