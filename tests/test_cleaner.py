"""Tests for data cleaning and NumPy outlier detection."""

import numpy as np
import pandas as pd
import pytest

from analyzer.cleaner import clean_data, detect_outliers_mask


def test_detect_outliers_iqr():
    values = np.array([10, 12, 11, 13, 12, 11, 10, 12, 200], dtype=float)
    mask, lower, upper = detect_outliers_mask(values, method="iqr")

    assert mask.sum() == 1
    assert bool(mask[-1]) is True
    assert lower is not None and upper is not None
    assert upper < 200


def test_detect_outliers_zscore():
    values = np.array([10, 10, 11, 9, 10, 11, 9, 10, 10, 10, 10, 100], dtype=float)
    mask, lower, upper = detect_outliers_mask(
        values,
        method="zscore",
        zscore_threshold=3.0,
    )

    assert mask.sum() == 1
    assert bool(mask[-1]) is True
    assert lower is not None and upper is not None


def test_detect_outliers_constant_and_short_arrays():
    const_mask, lower, upper = detect_outliers_mask(np.array([5.0, 5.0, 5.0]), method="zscore")
    assert not const_mask.any()
    assert lower == 5.0 and upper == 5.0

    short_mask, s_lower, s_upper = detect_outliers_mask(np.array([42.0]), method="iqr")
    assert not short_mask.any()
    assert s_lower is None and s_upper is None


def test_clean_data_does_not_mutate_original(dirty_sales_df):
    original = dirty_sales_df.copy(deep=True)
    clean_data(dirty_sales_df)
    pd.testing.assert_frame_equal(dirty_sales_df, original)


def test_clean_data_drop_strategy_handles_nan_and_invalids(dirty_sales_df):
    cleaned, report = clean_data(
        dirty_sales_df,
        missing_strategy="drop",
        outlier_method="iqr",
        outlier_action="flag",
        drop_duplicates=True,
    )

    # Only order_id=1 survives (and its duplicate row is removed).
    assert len(cleaned) == 1
    assert cleaned.loc[0, "order_id"] == 1
    assert report["initial_rows"] == 7
    assert report["final_rows"] == 1
    assert report["rows_removed"] == 6
    assert report["duplicates_removed"] == 1
    assert report["invalid_values_handled"]["quantity"] == 3  # -3, inf, "bad"
    assert report["invalid_values_handled"]["unit_price"] == 1  # 0
    assert report["invalid_values_handled"]["unit_cost"] == 1  # -10
    assert report["invalid_values_handled"]["order_date"] == 1  # "not-a-date"
    assert "is_outlier" in cleaned.columns


def test_clean_data_median_and_mean_imputation():
    df = pd.DataFrame({
        "order_id": [1, 2, 3, 4],
        "quantity": [2, 4, np.nan, 6],
        "unit_price": [100, np.nan, 200, 300],
        "unit_cost": [50, 100, -5, 150],
    })

    cleaned_med, report_med = clean_data(df, missing_strategy="median")
    assert len(cleaned_med) == 4
    assert cleaned_med.loc[2, "quantity"] == pytest.approx(4.0)
    assert cleaned_med.loc[1, "unit_price"] == pytest.approx(200.0)
    assert cleaned_med.loc[2, "unit_cost"] == pytest.approx(100.0)
    assert report_med["imputed_values"] == {
        "quantity": 1,
        "unit_price": 1,
        "unit_cost": 1,
    }

    cleaned_mean, report_mean = clean_data(df, missing_strategy="mean")
    assert cleaned_mean.loc[2, "quantity"] == pytest.approx(4.0)
    assert cleaned_mean.loc[1, "unit_price"] == pytest.approx(200.0)
    assert cleaned_mean.loc[2, "unit_cost"] == pytest.approx(100.0)
    assert report_mean["imputed_values"]["unit_cost"] == 1


def test_clean_data_allows_zero_unit_cost():
    df = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [2, 3],
        "unit_price": [100, 200],
        "unit_cost": [0, 50],
    })

    cleaned, report = clean_data(df, missing_strategy="drop")
    assert len(cleaned) == 2
    assert cleaned.loc[0, "unit_cost"] == 0.0
    assert "unit_cost" not in report["invalid_values_handled"]


def test_clean_data_outlier_flag_cap_and_remove_iqr(outlier_sales_df):
    flagged, flag_report = clean_data(
        outlier_sales_df,
        outlier_method="iqr",
        outlier_action="flag",
    )
    assert len(flagged) == 11
    assert flag_report["total_outlier_rows"] == 1
    assert flag_report["outliers_detected"]["quantity"]["count"] == 1
    assert bool(flagged.loc[10, "is_outlier"]) is True

    capped, cap_report = clean_data(
        outlier_sales_df,
        outlier_method="iqr",
        outlier_action="cap",
    )
    assert len(capped) == 11
    assert "is_outlier" not in capped.columns
    upper = cap_report["outliers_detected"]["quantity"]["upper_bound"]
    assert capped.loc[10, "quantity"] == pytest.approx(upper)
    assert capped["quantity"].max() < 100

    removed, remove_report = clean_data(
        outlier_sales_df,
        outlier_method="iqr",
        outlier_action="remove",
    )
    assert len(removed) == 10
    assert remove_report["total_outlier_rows"] == 1
    assert removed["quantity"].max() == 4.0


def test_clean_data_outlier_zscore_remove(outlier_sales_df):
    removed, report = clean_data(
        outlier_sales_df,
        outlier_method="zscore",
        outlier_action="remove",
        zscore_threshold=2.5,
    )

    assert len(removed) == 10
    assert report["outlier_method"] == "zscore"
    assert report["total_outlier_rows"] == 1


def test_clean_data_saves_cleaned_csv(sample_financial_sales_df, tmp_path):
    output_file = tmp_path / "processed" / "cleaned.csv"
    cleaned, _ = clean_data(sample_financial_sales_df, save_path=output_file)

    assert output_file.exists()
    reloaded = pd.read_csv(output_file)
    assert len(reloaded) == len(cleaned)


def test_clean_data_invalid_inputs_raise():
    with pytest.raises(TypeError):
        clean_data([1, 2, 3])

    dup_cols = pd.DataFrame([[1, 2]], columns=["quantity", "quantity"])
    with pytest.raises(ValueError, match="Duplicate column names"):
        clean_data(dup_cols)

    valid_df = pd.DataFrame({"order_id": [1], "quantity": [2], "unit_price": [10]})
    with pytest.raises(ValueError, match="missing_strategy"):
        clean_data(valid_df, missing_strategy="invalid")
    with pytest.raises(ValueError, match="outlier_method"):
        clean_data(valid_df, outlier_method="invalid")
    with pytest.raises(ValueError, match="outlier_action"):
        clean_data(valid_df, outlier_action="invalid")
