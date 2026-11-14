"""Shared pytest fixtures."""

import pandas as pd
import pytest


@pytest.fixture
def sample_sales_df():
    """Return a small clean dataset for testing."""
    return pd.DataFrame({
        "order_id": [1, 2, 3],
        "product": ["Laptop", "Mouse", "Keyboard"],
        "region": ["Cairo", "Aswan", "Giza"],
        "quantity": [2, 5, 3],
        "unit_price": [1000, 100, 200],
        "payment_method": ["Cash", "Card", "Wallet"],
    })
