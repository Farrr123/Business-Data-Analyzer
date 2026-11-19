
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
