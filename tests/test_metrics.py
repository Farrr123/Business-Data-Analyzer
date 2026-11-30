"""Tests for NumPy-based financial KPI, growth rate, and statistical calculations."""

import numpy as np
import pandas as pd
import pytest

from analyzer.metrics import (
    compute_cost_array,
    compute_descriptive_stats,
    compute_financial_kpis,
    compute_growth_rates_array,
    compute_period_growth,
    compute_profit_margin_array,
    compute_revenue_array,
)


def test_compute_revenue_and_cost_arrays():
    revenue = compute_revenue_array([2, 3], [100, 200])
    np.testing.assert_allclose(revenue, [200.0, 600.0])

    cost_from_unit = compute_cost_array([2, 3], unit_cost=[60, 150])
    np.testing.assert_allclose(cost_from_unit, [120.0, 450.0])

    cost_from_total = compute_cost_array([2, 3], total_cost=[100, 400])
    np.testing.assert_allclose(cost_from_total, [100.0, 400.0])

    assert compute_cost_array([2, 3]) is None


def test_compute_profit_margin_array_handles_zero_revenue():
    margins = compute_profit_margin_array([1000.0, 0.0, 500.0], [250.0, 0.0, -50.0])

    assert margins[0] == pytest.approx(25.0)
    assert np.isnan(margins[1])
    assert margins[2] == pytest.approx(-10.0)


def test_compute_financial_kpis_with_cost():
    kpis = compute_financial_kpis(
        quantity=[2, 5],
        unit_price=[1000, 100],
        unit_cost=[700, 60],
        order_count=2,
    )

    assert kpis["has_cost_data"] is True
    assert kpis["total_revenue"] == pytest.approx(2500.0)
    assert kpis["total_cost"] == pytest.approx(1700.0)
    assert kpis["net_profit"] == pytest.approx(800.0)
    assert kpis["profit_margin_pct"] == pytest.approx(32.0)
    assert kpis["average_order_value"] == pytest.approx(1250.0)
    assert kpis["total_quantity_sold"] == pytest.approx(7.0)
    assert kpis["total_orders"] == 2


def test_compute_financial_kpis_without_cost():
    kpis = compute_financial_kpis(
        quantity=[2, 3],
        unit_price=[100, 200],
        order_count=2,
    )

    assert kpis["has_cost_data"] is False
    assert kpis["total_revenue"] == pytest.approx(800.0)
    assert kpis["total_cost"] is None
    assert kpis["net_profit"] is None
    assert kpis["profit_margin_pct"] is None


def test_compute_financial_kpis_zero_revenue_margin_is_none():
    kpis = compute_financial_kpis(
        quantity=[0.0],
        unit_price=[100.0],
        unit_cost=[50.0],
        order_count=1,
    )

    assert kpis["total_revenue"] == 0.0
    assert kpis["known_revenue"] == 0.0
    assert kpis["known_profit_margin_pct"] is None
    assert kpis["profit_margin_pct"] is None


def test_compute_financial_kpis_partial_missing_and_invalid_costs():
    # Row 0: rev=1000, cost=800 (known) -> profit=200
    # Row 1: rev=2000, cost=NaN (missing)
    # Row 2: rev=1000, cost=-50 (invalid)
    # Row 3: rev=1000, cost="bad" (invalid)
    # Row 4: rev=1000, cost=inf (invalid)
    # Total Revenue = 6000, Known Revenue = 1000, Known Cost = 800
    # Known Profit = 200, Known Margin = 200/1000 = 20% (NOT 200/6000!)
    kpis = compute_financial_kpis(
        quantity=[1, 2, 1, 1, 1],
        unit_price=[1000, 1000, 1000, 1000, 1000],
        unit_cost=[800, np.nan, -50, "bad", float("inf")],
        order_count=5,
    )

    assert kpis["has_cost_column"] is True
    assert kpis["has_cost_data"] is True
    assert kpis["is_partial_cost_data"] is True
    assert kpis["total_revenue"] == pytest.approx(6000.0)
    assert kpis["known_revenue"] == pytest.approx(1000.0)
    assert kpis["known_cost"] == pytest.approx(800.0)
    assert kpis["known_profit"] == pytest.approx(200.0)
    assert kpis["known_profit_margin_pct"] == pytest.approx(20.0)
    assert kpis["known_cost_records"] == 1
    assert kpis["missing_cost_records"] == 1
    assert kpis["invalid_cost_records"] == 3
    assert kpis["record_coverage_pct"] == pytest.approx(20.0)
    assert kpis["revenue_coverage_pct"] == pytest.approx((1000.0 / 6000.0) * 100.0)
    assert kpis["cost_warning"] is not None
    assert "partial" in kpis["cost_warning"].lower()


def test_compute_financial_kpis_all_costs_missing_returns_none():
    kpis = compute_financial_kpis(
        quantity=[2, 3],
        unit_price=[500, 200],
        unit_cost=[np.nan, None],
        order_count=2,
    )

    assert kpis["has_cost_column"] is True
    assert kpis["has_cost_data"] is False
    assert kpis["is_partial_cost_data"] is True
    assert kpis["total_revenue"] == pytest.approx(1600.0)
    assert kpis["known_revenue"] == pytest.approx(0.0)
    assert kpis["known_cost"] is None
    assert kpis["known_profit"] is None
    assert kpis["known_profit_margin_pct"] is None
    assert kpis["record_coverage_pct"] == pytest.approx(0.0)
    assert kpis["revenue_coverage_pct"] == pytest.approx(0.0)
    assert kpis["missing_cost_records"] == 2
    assert kpis["invalid_cost_records"] == 0
    assert kpis["cost_warning"] is not None


def test_compute_financial_kpis_legitimate_zero_cost():
    kpis = compute_financial_kpis(
        quantity=[2, 1],
        unit_price=[100, 300],
        unit_cost=[0, 150],
        order_count=2,
    )

    assert kpis["is_partial_cost_data"] is False
    assert kpis["valid_zero_cost_records"] == 1
    assert kpis["known_cost_records"] == 2
    assert kpis["known_revenue"] == pytest.approx(500.0)
    assert kpis["known_cost"] == pytest.approx(150.0)
    assert kpis["known_profit"] == pytest.approx(350.0)
    assert kpis["known_profit_margin_pct"] == pytest.approx(70.0)
    assert kpis["record_coverage_pct"] == pytest.approx(100.0)
    assert kpis["revenue_coverage_pct"] == pytest.approx(100.0)
    assert kpis["cost_warning"] is None


def test_compute_growth_rates_array():
    growth = compute_growth_rates_array([100.0, 150.0, 120.0])

    assert np.isnan(growth[0])
    assert growth[1] == pytest.approx(50.0)
    assert growth[2] == pytest.approx(-20.0)


def test_compute_growth_rates_array_handles_zero_and_single():
    growth_zero = compute_growth_rates_array([0.0, 100.0, 200.0])
    assert np.isnan(growth_zero[0])
    assert np.isnan(growth_zero[1])
    assert growth_zero[2] == pytest.approx(100.0)

    single = compute_growth_rates_array([500.0])
    assert single.size == 1 and np.isnan(single[0])

    empty = compute_growth_rates_array([])
    assert empty.size == 0


def test_compute_period_growth_monthly(sample_financial_sales_df):
    df = sample_financial_sales_df.copy()
    df["total_sales"] = df["quantity"] * df["unit_price"]
    df["total_cost"] = df["quantity"] * df["unit_cost"]

    # Jan: rev=2000+500=2500, cost=1500+300=1800, profit=700
    # Feb: rev=4000+1000=5000, cost=3000+600=3600, profit=1400
    # Growth Jan -> Feb: revenue +100%, profit +100%
    growth = compute_period_growth(df, freq="ME")

    assert growth["periods_count"] == 2
    assert growth["overall_revenue_growth_pct"] == pytest.approx(100.0)
    assert growth["average_period_revenue_growth_pct"] == pytest.approx(100.0)
    assert growth["overall_profit_growth_pct"] == pytest.approx(100.0)
    assert growth["average_period_profit_growth_pct"] == pytest.approx(100.0)
    assert list(growth["period_summary"]["period"]) == ["2026-01", "2026-02"]


def test_compute_period_growth_missing_date_column():
    df = pd.DataFrame({"total_sales": [100.0, 200.0]})
    growth = compute_period_growth(df, freq="D")

    assert growth["periods_count"] == 0
    assert growth["overall_revenue_growth_pct"] is None
    assert growth["period_summary"].empty


def test_compute_descriptive_stats():
    stats = compute_descriptive_stats([10.0, 20.0, 30.0, 40.0, np.nan, float("inf")])

    assert stats["count"] == 4
    assert stats["mean"] == pytest.approx(25.0)
    assert stats["median"] == pytest.approx(25.0)
    assert stats["min"] == pytest.approx(10.0)
    assert stats["max"] == pytest.approx(40.0)
    assert stats["q1"] == pytest.approx(17.5)
    assert stats["q3"] == pytest.approx(32.5)
    assert stats["iqr"] == pytest.approx(15.0)

    empty_stats = compute_descriptive_stats([np.nan, float("inf")])
    assert empty_stats["count"] == 0
    assert empty_stats["mean"] is None


def test_compute_period_growth_partial_and_all_missing_costs_comparability():
    # 2026-01: 2 rows, both complete -> rev=2000, cost=1400, profit=600 (complete)
    # 2026-02: 2 rows, 1 missing cost -> rev=3000, known_rev=1000, known_cost=700, known_profit=300 (partial!)
    # 2026-03: 1 row, complete -> rev=4000, cost=2800, profit=1200 (complete)
    # 2026-04: 1 row, missing cost -> rev=5000, known_cost=NaN, known_profit=NaN (partial!)
    df = pd.DataFrame({
        "order_date": [
            "2026-01-05",
            "2026-01-15",
            "2026-02-05",
            "2026-02-15",
            "2026-03-10",
            "2026-04-10",
        ],
        "total_sales": [1000.0, 1000.0, 1000.0, 2000.0, 4000.0, 5000.0],
        "total_cost": [700.0, 700.0, 700.0, np.nan, 2800.0, np.nan],
    })

    growth = compute_period_growth(df, freq="ME")
    ps = growth["period_summary"]

    assert growth["has_partial_cost_periods"] is True
    assert growth["period_cost_warning"] is not None

    # Revenue growth is completely independent of missing costs.
    assert ps.loc[1, "revenue_growth_pct"] == pytest.approx(50.0)
    assert ps.loc[2, "revenue_growth_pct"] == pytest.approx((1000.0 / 3000.0) * 100.0)
    assert ps.loc[3, "revenue_growth_pct"] == pytest.approx(25.0)

    # 2026-02: known_profit=300 (NOT 3000-700=2300!), partial flag True, profit_growth NaN
    assert ps.loc[1, "known_revenue"] == pytest.approx(1000.0)
    assert ps.loc[1, "known_cost"] == pytest.approx(700.0)
    assert ps.loc[1, "known_profit"] == pytest.approx(300.0)
    assert ps.loc[1, "record_coverage_pct"] == pytest.approx(50.0)
    assert ps.loc[1, "revenue_coverage_pct"] == pytest.approx((1000.0 / 3000.0) * 100.0)
    assert bool(ps.loc[1, "is_partial_cost_period"]) is True
    assert np.isnan(ps.loc[1, "profit_growth_pct"])

    # 2026-03 follows partial 2026-02 -> non-comparable -> profit_growth NaN
    assert bool(ps.loc[2, "is_partial_cost_period"]) is False
    assert np.isnan(ps.loc[2, "profit_growth_pct"])

    # 2026-04 has all missing cost -> known_cost & known_profit NaN (never 0!)
    assert np.isnan(ps.loc[3, "known_cost"])
    assert np.isnan(ps.loc[3, "known_profit"])
    assert np.isnan(ps.loc[3, "profit_growth_pct"])
    assert growth["overall_profit_growth_pct"] is None


def test_compute_period_growth_fills_missing_period_gaps_and_cagr():
    # Jan=1000, Feb missing (filled with rev=0.0, cost=NaN, profit=NaN), Mar=4000
    df = pd.DataFrame({
        "order_date": ["2026-01-10", "2026-03-10"],
        "total_sales": [1000.0, 4000.0],
        "total_cost": [600.0, 2400.0],
    })

    growth = compute_period_growth(df, freq="ME", fill_missing_periods=True)
    ps = growth["period_summary"]

    assert list(ps["period"]) == ["2026-01", "2026-02", "2026-03"]
    assert ps.loc[1, "revenue"] == pytest.approx(0.0)
    assert ps.loc[1, "total_records"] == 0
    assert np.isnan(ps.loc[1, "known_cost"])
    assert np.isnan(ps.loc[1, "known_profit"])
    assert np.isnan(ps.loc[1, "profit_growth_pct"])
    assert np.isnan(ps.loc[2, "profit_growth_pct"])
    # Geometric mean per-period growth over 2 intervals from 1000 to 4000:
    # (4000/1000)**(1/2) - 1 = 100%
    assert growth["geometric_mean_period_growth_pct"] == pytest.approx(100.0)
    assert growth["overall_revenue_growth_pct"] == pytest.approx(300.0)

    # Without gap-filling: only 2 periods (Jan & Mar)
    growth_no_fill = compute_period_growth(
        df, freq="ME", fill_missing_periods=False
    )
    assert list(growth_no_fill["period_summary"]["period"]) == ["2026-01", "2026-03"]


def test_compute_period_growth_freq_auto_and_geometric_growth_edge_cases():
    # 30-day span -> auto resolves to "W"
    df_weekly = pd.DataFrame({
        "order_date": ["2026-01-01", "2026-01-31"],
        "total_sales": [100.0, 200.0],
    })
    g_auto = compute_period_growth(df_weekly, freq="auto")
    assert g_auto["frequency"] == "auto"
    assert g_auto["resolved_frequency"] == "W"

    # Single period -> geometric mean growth is None
    df_single = pd.DataFrame({
        "order_date": ["2026-01-01"],
        "total_sales": [500.0],
    })
    g_single = compute_period_growth(df_single, freq="D")
    assert g_single["geometric_mean_period_growth_pct"] is None

    # Zero ending revenue -> geometric mean growth is None
    df_zero_end = pd.DataFrame({
        "order_date": ["2026-01-01", "2026-01-02"],
        "total_sales": [100.0, 0.0],
    })
    g_zero_end = compute_period_growth(df_zero_end, freq="D")
    assert g_zero_end["geometric_mean_period_growth_pct"] is None


def test_compute_period_growth_reconciles_invalid_dates_and_unlinked_revenue():
    df_partial_dates = pd.DataFrame({
        "order_date": ["2026-01-01", "invalid-date", None, "2026-01-02"],
        "total_sales": [1000.0, 2500.0, 500.0, 2000.0],
    })
    growth = compute_period_growth(df_partial_dates, freq="D")
    assert growth["excluded_invalid_date_rows"] == 2
    assert growth["excluded_revenue"] == pytest.approx(3000.0)
    assert (
        growth["period_summary"]["revenue"].sum() + growth["excluded_revenue"]
        == pytest.approx(6000.0)
    )

    df_all_invalid = pd.DataFrame({
        "order_date": ["bad-date", None],
        "total_sales": [400.0, 600.0],
    })
    growth_empty = compute_period_growth(df_all_invalid, freq="D")
    assert growth_empty["periods_count"] == 0
    assert growth_empty["excluded_invalid_date_rows"] == 2
    assert growth_empty["excluded_revenue"] == pytest.approx(1000.0)

    # Verify unlinked_revenue in compute_financial_kpis
    kpis = compute_financial_kpis(
        quantity=[1, 2],
        unit_price=[1000.0, 500.0],
        order_count=1,
        order_linked_revenue=1000.0,
    )
    assert kpis["total_revenue"] == pytest.approx(2000.0)
    assert kpis["unlinked_revenue"] == pytest.approx(1000.0)
    assert kpis["average_order_value"] == pytest.approx(1000.0)

    kpis_linked = compute_financial_kpis(
        quantity=[1, 2],
        unit_price=[1000.0, 500.0],
        order_count=2,
    )
    assert kpis_linked["unlinked_revenue"] == pytest.approx(0.0)
