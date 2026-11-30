import pandas as pd
import pytest

from analyzer.validator import validate_data


def test_validate_clean_dataset(sample_sales_df):
    report = validate_data(sample_sales_df)

    assert report["total_rows"] == 3
    assert report["total_columns"] == 6
    assert report["duplicate_rows"] == 0
    assert report["duplicate_order_ids"] == 0
    assert report["invalid_quantity"] == 0
    assert report["invalid_unit_price"] == 0
    assert report["invalid_dates"] == 0
    assert report["critical_issues"] == {
        "missing_required_columns": [],
        "missing_required_values": {},
        "invalid_quantity": 0,
        "invalid_unit_price": 0,
    }

    assert report["warnings"] == {
        "missing_optional_columns": [],
        "missing_optional_values": {},
        "duplicate_rows": 0,
        "duplicate_order_ids": 0,
        "invalid_dates": 0,
    }


def test_detect_data_quality_issues():
    df = pd.DataFrame({
        "order_id": [1, 2, 2, 4],
        "product": ["A", "B", "B", "D"],
        "quantity": [1, 0, 0, None],
        "unit_price": [10, -5, -5, None],
        "order_date": [
            "2026-01-01",
            "2026-01-02",
            "2026-01-02",
            "invalid-date",
        ],
    })

    report = validate_data(df)

    assert report["duplicate_rows"] == 1
    assert report["duplicate_order_ids"] == 1
    assert report["invalid_quantity"] == 2
    assert report["invalid_unit_price"] == 2
    assert report["invalid_dates"] == 1

    assert report["missing_values"]["quantity"] == 1
    assert report["missing_values"]["unit_price"] == 1


def test_validator_does_not_modify_original_data():
    df = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [1, 0],
        "unit_price": [100, -50],
    })

    original_df = df.copy(deep=True)

    validate_data(df)

    pd.testing.assert_frame_equal(df, original_df)


def test_optional_columns():
    df = pd.DataFrame({
        "product": ["Laptop", "Mouse"],
        "quantity": [2, 5],
    })

    report = validate_data(df)

    assert report["duplicate_order_ids"] == 0
    assert report["invalid_unit_price"] == 0
    assert report["invalid_dates"] == 0


def test_invalid_input_type():
    with pytest.raises(TypeError):
        validate_data([1, 2, 3])
        
def test_detect_missing_required_columns():
    df = pd.DataFrame({
        "product": ["Laptop", "Mouse"],
        "region": ["Cairo", "Aswan"],
    })

    report = validate_data(df)

    assert report["critical_issues"]["missing_required_columns"] == [
        "order_id",
        "quantity",
        "unit_price",
    ]

def test_detect_missing_required_values():
    df = pd.DataFrame({
        "order_id": [1, 2, None],
        "quantity": [2, None, 3],
        "unit_price": [100, 200, None],
    })

    report = validate_data(df)

    assert report["critical_issues"]["missing_required_values"] == {
        "order_id": 1,
        "quantity": 1,
        "unit_price": 1,
    }

def test_detect_invalid_quantity_and_unit_price():
    df = pd.DataFrame({
        "order_id": [1, 2, 3],
        "quantity": [0, -2, 3],
        "unit_price": [100, -50, 0],
    })

    report = validate_data(df)

    # 0 is corrupt quantity; -2 is separated as a potential return.
    assert report["critical_issues"]["invalid_quantity"] == 1
    assert report["potential_returns"] == 1
    assert report["warnings"]["potential_returns"] == 1
    assert report["critical_issues"]["invalid_unit_price"] == 2
    
def test_detect_warnings():
    df = pd.DataFrame({
        "order_id": [1, 1, 2],
        "product": ["Laptop", "Laptop", "Mouse"],
        "region": ["Cairo", "Cairo", "Aswan"],
        "quantity": [2, 2, 5],
        "unit_price": [1000, 1000, 100],
        "payment_method": ["Cash", "Cash", "Card"],
    })

    report = validate_data(df)

    assert report["warnings"] == {
        "missing_optional_columns": [],
        "missing_optional_values": {},
        "duplicate_rows": 1,
        "duplicate_order_ids": 1,
        "invalid_dates": 0,
    }

def test_detect_infinite_values():
    df = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [2, float("inf")],
        "unit_price": [100, float("-inf")],
    })

    report = validate_data(df)

    assert report["critical_issues"]["invalid_quantity"] == 1
    assert report["critical_issues"]["invalid_unit_price"] == 1

def test_detect_blank_strings_without_double_counting():
    df = pd.DataFrame({
        "order_id": ["", " ", "A", "A"],
        "quantity": ["", " ", "2", "bad"],
        "unit_price": [" ", "", "10", "bad"],
        "product": ["", "  ", "Laptop", None],
    })

    report = validate_data(df)

    assert report["missing_values"]["order_id"] == 2
    assert report["missing_values"]["quantity"] == 2
    assert report["missing_values"]["unit_price"] == 2
    assert report["missing_values"]["product"] == 3

    assert report["critical_issues"]["missing_required_values"] == {
        "order_id": 2,
        "quantity": 2,
        "unit_price": 2,
    }

    assert report["invalid_quantity"] == 1
    assert report["invalid_unit_price"] == 1
    assert report["duplicate_order_ids"] == 1


def test_reject_duplicate_column_names():
    df = pd.DataFrame(
        [[1, 2, 100]],
        columns=["order_id", "quantity", "quantity"],
    )

    with pytest.raises(ValueError, match="Duplicate column names"):
        validate_data(df)


def test_detect_invalid_unit_cost():
    df = pd.DataFrame({
        "order_id": [1, 2, 3, 4],
        "quantity": [2, 3, 4, 5],
        "unit_price": [100, 200, 300, 400],
        "unit_cost": [0, -10, "bad", float("inf")],
    })

    report = validate_data(df)

    assert report["invalid_unit_cost"] == 3
    assert report["missing_unit_cost"] == 0
    assert report["warnings"]["invalid_unit_cost"] == 3
    assert not any(report["critical_issues"].values())


def test_detect_missing_and_invalid_cost_as_non_blocking_warnings():
    df = pd.DataFrame({
        "order_id": [1, 2, 3, 4, 5],
        "quantity": [1, 1, 1, 1, 1],
        "unit_price": [100, 100, 100, 100, 100],
        "unit_cost": [0, None, "  ", -5, "abc"],
    })

    report = validate_data(df)

    assert report["missing_unit_cost"] == 2
    assert report["invalid_unit_cost"] == 2
    assert report["warnings"]["missing_unit_cost"] == 2
    assert report["warnings"]["invalid_unit_cost"] == 2
    assert not any(report["critical_issues"].values())


def test_validate_distinguishes_exact_duplicates_and_multi_line_orders():
    df = pd.DataFrame({
        "order_id": [101, 101, 102, 102, 103],
        "product": ["Laptop", "Mouse", "Keyboard", "Keyboard", "Monitor"],
        "quantity": [1, 2, 1, 1, 1],
        "unit_price": [25000, 350, 750, 750, 6500],
    })

    report = validate_data(df)

    # Order 102 has 1 exact duplicate row; order 101 is a valid multi-line order.
    assert report["exact_duplicate_rows"] == 1
    assert report["multi_line_order_ids"] == 1


def test_validate_strict_currency_normalization_and_ambiguous_commas():
    df = pd.DataFrame({
        "order_id": [1, 2, 3, 4],
        "quantity": ["2", "3", "1", "1"],
        "unit_price": ["1,250.50 EGP", "$500", "1250,50", "1,25"],
    })

    report_us = validate_data(df, decimal_separator=".")
    # "1,250.50 EGP" and "$500" are valid; "1250,50" and "1,25" are rejected.
    assert report_us["invalid_unit_price"] == 2

    df_eu = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": ["2", "1"],
        "unit_price": ["1250,50", "1.250,50 EGP"],
    })
    report_eu = validate_data(df_eu, decimal_separator=",")
    assert report_eu["invalid_unit_price"] == 0


def test_validate_dayfirst_date_parsing():
    df = pd.DataFrame({
        "order_id": [1],
        "quantity": [1],
        "unit_price": [100],
        "order_date": ["25/01/2026"],
    })

    report = validate_data(df, dayfirst=True)
    assert report["invalid_dates"] == 0
