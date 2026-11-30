"""Shared pytest fixtures."""

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def sample_sales_df():
    """Return a small clean dataset without unit_cost for testing."""
    return pd.DataFrame({
        "order_id": [1, 2, 3],
        "product": ["Laptop", "Mouse", "Keyboard"],
        "region": ["Cairo", "Aswan", "Giza"],
        "quantity": [2, 5, 3],
        "unit_price": [1000, 100, 200],
        "payment_method": ["Cash", "Card", "Wallet"],
    })


@pytest.fixture
def sample_financial_sales_df():
    """Return a clean multi-period dataset including unit_cost and order_date."""
    return pd.DataFrame({
        "order_id": [101, 102, 103, 104],
        "order_date": [
            "2026-01-01",
            "2026-01-02",
            "2026-02-01",
            "2026-02-02",
        ],
        "product": ["Laptop", "Mouse", "Laptop", "Keyboard"],
        "region": ["Cairo", "Aswan", "Giza", "Cairo"],
        "quantity": [1, 5, 2, 4],
        "unit_price": [2000, 100, 2000, 250],
        "unit_cost": [1500, 60, 1500, 150],
        "payment_method": ["Cash", "Card", "Card", "Wallet"],
    })


@pytest.fixture
def dirty_sales_df():
    """Return a dataset containing NaN, blank strings, invalid numbers, and duplicates."""
    return pd.DataFrame({
        "order_id": [1, 2, 3, 4, 5, 6, 1],
        "order_date": [
            "2026-01-01",
            "2026-01-02",
            "not-a-date",
            "2026-01-04",
            "2026-01-05",
            "2026-01-06",
            "2026-01-01",
        ],
        "product": ["Laptop", "Mouse", "Keyboard", "Monitor", "Mouse", "  ", "Laptop"],
        "region": ["Cairo", "Aswan", "Giza", "Cairo", "Aswan", "Giza", "Cairo"],
        "quantity": [2, np.nan, -3, 4, float("inf"), "bad", 2],
        "unit_price": [1000, 200, 300, 0, 200, 500, 1000],
        "unit_cost": [700, 120, 180, -10, 120, 300, 700],
        "payment_method": ["Cash", "Card", "Wallet", "Cash", "Card", "Cash", "Cash"],
    })


@pytest.fixture
def outlier_sales_df():
    """Return a dataset with a clear extreme outlier in quantity and unit_price."""
    return pd.DataFrame({
        "order_id": list(range(1, 12)),
        "order_date": [f"2026-01-{day:02d}" for day in range(1, 12)],
        "product": ["Mouse"] * 11,
        "region": ["Cairo"] * 11,
        "quantity": [2, 3, 2, 4, 3, 2, 3, 4, 3, 2, 100],
        "unit_price": [100, 101, 99, 102, 100, 99, 101, 102, 98, 100, 100],
        "unit_cost": [60, 60, 60, 60, 60, 60, 60, 60, 60, 60, 60],
        "payment_method": ["Cash"] * 11,
    })
