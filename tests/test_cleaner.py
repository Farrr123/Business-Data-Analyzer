"""Tests for data cleaning and NumPy outlier detection."""

import numpy as np
import pandas as pd
import pytest

from analyzer.cleaner import (
    clean_data,
    detect_column_outliers,
    detect_outliers_mask,
)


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
    assert report["invalid_values_handled"]["quantity"] == 2  # inf, "bad"
    assert report["potential_returns_count"] == 1  # -3 quarantined
    assert list(report["potential_returns_df"]["order_id"]) == [3]
    assert report["potential_returns_warning"] is not None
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
    # Invalid/missing unit_cost must be preserved as NaN, never silently imputed.
    assert np.isnan(cleaned_med.loc[2, "unit_cost"])
    assert report_med["imputed_values"] == {
        "quantity": 1,
        "unit_price": 1,
    }

    cleaned_mean, report_mean = clean_data(df, missing_strategy="mean")
    assert cleaned_mean.loc[2, "quantity"] == pytest.approx(4.0)
    assert cleaned_mean.loc[1, "unit_price"] == pytest.approx(200.0)
    assert np.isnan(cleaned_mean.loc[2, "unit_cost"])
    assert "unit_cost" not in report_mean["imputed_values"]


def test_clean_data_preserves_sales_rows_with_missing_or_invalid_cost():
    df = pd.DataFrame({
        "order_id": [1, 2, 3, 4, 5, 6],
        "product": ["A", "B", "C", "D", "E", "F"],
        "quantity": [2, 3, 1, 4, 2, 5],
        "unit_price": [100, 200, 300, 400, 500, 600],
        "unit_cost": [60, np.nan, 0, -10, "bad", float("inf")],
    })

    cleaned, report = clean_data(df, missing_strategy="drop")

    # All 6 valid sales records must survive; missing/invalid costs stay NaN.
    assert len(cleaned) == 6
    assert report["rows_removed"] == 0
    assert cleaned.loc[0, "unit_cost"] == pytest.approx(60.0)
    assert np.isnan(cleaned.loc[1, "unit_cost"])
    assert cleaned.loc[2, "unit_cost"] == pytest.approx(0.0)
    assert np.isnan(cleaned.loc[3, "unit_cost"])
    assert np.isnan(cleaned.loc[4, "unit_cost"])
    assert np.isnan(cleaned.loc[5, "unit_cost"])
    assert report["missing_cost_values"] == {"unit_cost": 1}
    assert report["invalid_values_handled"] == {"unit_cost": 3}
    assert report["valid_zero_cost_values"] == {"unit_cost": 1}
    assert cleaned.attrs["invalid_cost_masks"]["unit_cost"] == [
        False,
        False,
        False,
        True,
        True,
        True,
    ]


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
    with pytest.raises(ValueError, match="outlier_mode"):
        clean_data(valid_df, outlier_mode="invalid")
    with pytest.raises(ValueError, match="outlier_min_sample_size"):
        clean_data(valid_df, outlier_min_sample_size=1)
    with pytest.raises(ValueError, match="outlier_group_by"):
        clean_data(valid_df, outlier_mode="grouped", outlier_group_by=None)
    with pytest.raises(ValueError, match="not found in DataFrame"):
        clean_data(
            valid_df,
            outlier_mode="grouped",
            outlier_group_by="nonexistent_col",
        )


def test_global_detection_backward_compatibility_and_report_metadata(outlier_sales_df):
    cleaned, report = clean_data(outlier_sales_df)

    assert report["outlier_mode"] == "global"
    assert report["outlier_group_by"] is None
    assert report["outlier_min_sample_size"] == 8
    assert report["total_outlier_rows"] == 1
    assert report["outlier_row_indices"] == [10]
    assert report["outliers_detected"]["quantity"]["count"] == 1
    assert report["outliers_detected"]["quantity"]["outlier_indices"] == [10]
    assert report["outliers_detected"]["quantity"]["skipped"] is False
    assert report["outliers_detected"]["quantity"]["skip_reason"] is None
    assert report["outliers_detected"]["unit_cost"]["skipped"] is True
    assert report["outliers_detected"]["unit_cost"]["skip_reason"] == "zero_iqr"
    assert report["outlier_skip_reasons"]["zero_iqr"] == 1
    assert bool(cleaned.loc[10, "is_outlier"]) is True


def _build_multi_group_df():
    """Build interleaved multi-group data with distinct distributions and custom index."""
    # Group "Budget": unit_price ~100 (9 normal + 1 outlier at 500)
    budget_prices = [95, 98, 100, 102, 105, 97, 101, 103, 99, 500]
    # Group "Premium": unit_price ~25,000 (9 normal + 1 outlier at 60,000)
    premium_prices = [
        24500, 24800, 25000, 25200, 25500, 24700, 25100, 25300, 24900, 60000
    ]

    rows = []
    # Interleave rows so group members are non-contiguous.
    for i in range(10):
        rows.append({
            "order_id": 100 + 2 * i,
            "segment": "Budget",
            "quantity": 2,
            "unit_price": budget_prices[i],
        })
        rows.append({
            "order_id": 101 + 2 * i,
            "segment": "Premium",
            "quantity": 2,
            "unit_price": premium_prices[i],
        })

    custom_index = [1000 + i * 3 for i in range(len(rows))]
    return pd.DataFrame(rows, index=custom_index)


def test_grouped_detection_different_distributions_and_row_alignment():
    df = _build_multi_group_df()
    original = df.copy(deep=True)

    mask, col_report = detect_column_outliers(
        df,
        "unit_price",
        mode="grouped",
        group_by="segment",
        method="iqr",
        min_sample_size=8,
    )

    # Original DataFrame must remain untouched.
    pd.testing.assert_frame_equal(df, original)

    # Only index 1054 (Budget=500, pos 18) and index 1057 (Premium=60000, pos 19)
    # should be flagged — normal 25,000 Premium rows must NOT be false positives.
    assert int(mask.sum()) == 2
    assert bool(mask[18]) is True
    assert bool(mask[19]) is True
    assert not mask[:18].any()

    assert col_report["mode"] == "grouped"
    assert col_report["group_by"] == "segment"
    assert col_report["groups_analyzed"] == 2
    assert col_report["groups_skipped"] == 0
    assert col_report["skip_reasons"] == {}
    assert col_report["outlier_indices"] == [1054, 1057]
    assert col_report["groups"]["Budget"]["count"] == 1
    assert col_report["groups"]["Budget"]["outlier_indices"] == [1054]
    assert col_report["groups"]["Premium"]["count"] == 1
    assert col_report["groups"]["Premium"]["outlier_indices"] == [1057]
    assert (
        col_report["groups"]["Budget"]["upper_bound"]
        < col_report["groups"]["Premium"]["lower_bound"]
    )


def test_grouped_flag_cap_and_remove_use_group_boundaries():
    df = _build_multi_group_df()
    original = df.copy(deep=True)

    # 1. Flag mode
    flagged, flag_report = clean_data(
        df,
        outlier_mode="grouped",
        outlier_group_by="segment",
        outlier_columns=("unit_price",),
        outlier_action="flag",
    )
    pd.testing.assert_frame_equal(df, original)
    assert len(flagged) == 20
    assert flag_report["outlier_mode"] == "grouped"
    assert flag_report["outlier_group_by"] == "segment"
    assert flag_report["outlier_min_sample_size"] == 8
    assert flag_report["outlier_groups_analyzed"] == 2
    assert flag_report["outlier_groups_skipped"] == 0
    assert flag_report["total_outlier_rows"] == 2
    assert flag_report["outlier_row_indices"] == [1054, 1057]
    assert flagged["is_outlier"].tolist() == [False] * 18 + [True, True]

    # 2. Cap mode — each group outlier must be capped to ITS OWN group's upper bound
    capped, cap_report = clean_data(
        df,
        outlier_mode="grouped",
        outlier_group_by="segment",
        outlier_columns=("unit_price",),
        outlier_action="cap",
    )
    budget_upper = cap_report["outliers_detected"]["unit_price"]["groups"]["Budget"]["upper_bound"]
    premium_upper = cap_report["outliers_detected"]["unit_price"]["groups"]["Premium"]["upper_bound"]
    assert budget_upper < 200
    assert 25500 < premium_upper < 30000
    assert capped.loc[18, "unit_price"] == pytest.approx(budget_upper)
    assert capped.loc[19, "unit_price"] == pytest.approx(premium_upper)
    # Non-outlier rows in both groups remain unchanged.
    assert capped.loc[0, "unit_price"] == pytest.approx(95.0)
    assert capped.loc[1, "unit_price"] == pytest.approx(24500.0)

    # 3. Remove mode
    removed, remove_report = clean_data(
        df,
        outlier_mode="grouped",
        outlier_group_by="segment",
        outlier_columns=("unit_price",),
        outlier_action="remove",
    )
    assert len(removed) == 18
    assert remove_report["total_outlier_rows"] == 2
    assert set(removed["order_id"]) == set(df["order_id"]) - {118, 119}


def test_grouped_safeguards_insufficient_zero_iqr_no_valid_and_missing_group():
    # Build groups testing every safeguard in a single DataFrame:
    # - SmallGroup: 7 valid values (< 8) -> insufficient_sample_size
    # - NanPaddedSmall: 10 rows, 4 NaN/inf -> 6 valid (< 8) -> insufficient_sample_size
    # - ZeroIQRGroup: 9 values with Q1 == Q3 == 50 -> zero_iqr
    # - AllInvalidGroup: 9 rows all NaN/inf -> no_valid_values
    # - Missing group values (None / blank) -> missing_group_value (skipped, never grouped)
    rows = []
    oid = 1
    for val in [10, 11, 12, 13, 14, 15, 500]:  # 7 valid
        rows.append({"order_id": oid, "grp": "SmallGroup", "quantity": 1, "unit_price": 100, "unit_cost": val})
        oid += 1
    for val in [10, 11, 12, 13, 14, 15, np.nan, np.nan, float("inf"), float("-inf")]:  # 6 valid
        rows.append({"order_id": oid, "grp": "NanPaddedSmall", "quantity": 1, "unit_price": 100, "unit_cost": val})
        oid += 1
    for val in [50, 50, 50, 50, 50, 50, 50, 50, 999]:  # 9 valid, Q1=Q3=50 -> zero_iqr
        rows.append({"order_id": oid, "grp": "ZeroIQRGroup", "quantity": 1, "unit_price": 100, "unit_cost": val})
        oid += 1
    for val in [np.nan, np.nan, np.nan, np.nan, float("inf"), float("-inf"), np.nan, np.nan, np.nan]:
        rows.append({"order_id": oid, "grp": "AllInvalidGroup", "quantity": 1, "unit_price": 100, "unit_cost": val})
        oid += 1
    for grp_val, cost_val in [(None, 10), (np.nan, 10000), ("   ", 20)]:
        rows.append({"order_id": oid, "grp": grp_val, "quantity": 1, "unit_price": 100, "unit_cost": cost_val})
        oid += 1

    df = pd.DataFrame(rows)
    cleaned, report = clean_data(
        df,
        outlier_mode="grouped",
        outlier_group_by="grp",
        outlier_method="iqr",
        outlier_action="flag",
        outlier_columns=("unit_cost",),
        outlier_min_sample_size=8,
    )

    col_rep = report["outliers_detected"]["unit_cost"]
    assert col_rep["count"] == 0
    assert col_rep["groups_analyzed"] == 0
    assert col_rep["groups_skipped"] == 5
    assert col_rep["missing_group_rows"] == 3
    assert col_rep["skip_reasons"] == {
        "insufficient_sample_size": 2,
        "zero_iqr": 1,
        "no_valid_values": 1,
        "missing_group_value": 1,
    }
    assert col_rep["groups"]["SmallGroup"]["skip_reason"] == "insufficient_sample_size"
    assert col_rep["groups"]["NanPaddedSmall"]["valid_count"] == 6
    assert col_rep["groups"]["NanPaddedSmall"]["skip_reason"] == "insufficient_sample_size"
    assert col_rep["groups"]["ZeroIQRGroup"]["skip_reason"] == "zero_iqr"
    assert col_rep["groups"]["ZeroIQRGroup"]["lower_bound"] == pytest.approx(50.0)
    assert col_rep["groups"]["AllInvalidGroup"]["skip_reason"] == "no_valid_values"
    assert col_rep["groups"]["AllInvalidGroup"]["valid_count"] == 0
    assert not cleaned["is_outlier"].any()
    assert report["outlier_groups_skipped"] == 5
    assert report["outlier_skip_reasons"] == col_rep["skip_reasons"]


def test_grouped_zscore_zero_std_and_valid_detection():
    # Group A: constant values -> zero_std
    # Group B: 11 normal + 1 extreme outlier -> detected via Z-Score
    rows = []
    oid = 1
    for _ in range(10):
        rows.append({"order_id": oid, "tier": "Constant", "quantity": 1, "unit_price": 100.0})
        oid += 1
    for price in [10, 10, 11, 9, 10, 11, 9, 10, 10, 10, 10, 100]:
        rows.append({"order_id": oid, "tier": "Variable", "quantity": 1, "unit_price": float(price)})
        oid += 1

    df = pd.DataFrame(rows)
    cleaned, report = clean_data(
        df,
        outlier_mode="grouped",
        outlier_group_by="tier",
        outlier_method="zscore",
        outlier_action="flag",
        outlier_columns=("unit_price",),
        zscore_threshold=3.0,
        outlier_min_sample_size=8,
    )

    col_rep = report["outliers_detected"]["unit_price"]
    assert col_rep["groups_analyzed"] == 1
    assert col_rep["groups_skipped"] == 1
    assert col_rep["skip_reasons"] == {"zero_std": 1}
    assert col_rep["groups"]["Constant"]["skipped"] is True
    assert col_rep["groups"]["Constant"]["skip_reason"] == "zero_std"
    assert col_rep["groups"]["Constant"]["lower_bound"] == pytest.approx(100.0)
    assert col_rep["groups"]["Constant"]["upper_bound"] == pytest.approx(100.0)
    assert col_rep["groups"]["Variable"]["skipped"] is False
    assert col_rep["groups"]["Variable"]["count"] == 1
    assert col_rep["groups"]["Variable"]["outlier_indices"] == [21]
    assert bool(cleaned.loc[21, "is_outlier"]) is True
    assert int(cleaned["is_outlier"].sum()) == 1


def test_grouped_does_not_fallback_to_global_when_group_column_missing():
    df = pd.DataFrame({
        "order_id": list(range(1, 12)),
        "quantity": [2, 3, 2, 4, 3, 2, 3, 4, 3, 2, 100],
        "unit_price": [100] * 11,
    })

    with pytest.raises(ValueError, match="Grouping column 'product' not found"):
        detect_column_outliers(
            df,
            "quantity",
            mode="grouped",
            group_by="product",
        )

    with pytest.raises(ValueError, match="Grouping column 'product' not found"):
        clean_data(
            df,
            outlier_mode="grouped",
            outlier_group_by="product",
        )


def test_global_mode_detects_outlier_in_small_7_value_sample():
    df = pd.DataFrame({
        "order_id": list(range(1, 8)),
        "quantity": [10, 11, 12, 13, 14, 15, 100],
        "unit_price": [50] * 7,
    })

    cleaned, report = clean_data(
        df,
        outlier_mode="global",
        outlier_method="iqr",
        outlier_action="flag",
        outlier_columns=("quantity",),
        outlier_min_sample_size=8,
    )

    col_report = report["outliers_detected"]["quantity"]
    assert col_report["skipped"] is False
    assert col_report["skip_reason"] is None
    assert col_report["count"] == 1
    assert col_report["outlier_indices"] == [6]
    assert report["outlier_min_sample_size"] == 8
    assert report["total_outlier_rows"] == 1
    assert bool(cleaned.loc[6, "is_outlier"]) is True
    assert not cleaned.loc[:5, "is_outlier"].any()


def test_duplicate_dataframe_index_preserves_invalid_cost_masks_after_remove():
    # Intentionally duplicate index labels including the removed outlier sharing label 0
    # with surviving rows (pos 0: valid cost 50, pos 1: invalid cost -10, pos 8: outlier + -20).
    df = pd.DataFrame(
        {
            "order_id": list(range(1, 10)),
            "quantity": [10, 11, 12, 13, 14, 15, 12, 13, 500],
            "unit_price": [100] * 9,
            "unit_cost": [50, -10, 60, 55, "bad", 65, 0, None, -20],
        },
        index=[0, 0, 1, 1, 2, 2, 3, 3, 0],
    )

    cleaned, report = clean_data(
        df,
        outlier_mode="global",
        outlier_method="iqr",
        outlier_action="remove",
        outlier_columns=("quantity",),
    )

    assert len(cleaned) == 8
    assert report["total_outlier_rows"] == 1
    masks = cleaned.attrs["invalid_cost_masks"]["unit_cost"]
    assert len(masks) == len(cleaned)
    # Surviving positions: 0(valid), 1(-10->True), 2(valid), 3(valid),
    # 4("bad"->True), 5(valid), 6(0->False), 7(None->False)
    assert masks == [False, True, False, False, True, False, False, False]


@pytest.mark.parametrize(
    "bad_value",
    [float("nan"), float("inf"), float("-inf"), 0, 0.0, -1, -1.5, True, False, "1.5", None],
)
def test_outlier_numeric_parameters_reject_invalid_values(bad_value):
    values = np.array([10.0, 11.0, 12.0, 13.0, 100.0])
    df = pd.DataFrame({
        "order_id": [1, 2, 3, 4, 5],
        "quantity": [10, 11, 12, 13, 100],
        "unit_price": [50] * 5,
    })

    with pytest.raises(ValueError, match="iqr_multiplier"):
        detect_outliers_mask(values, iqr_multiplier=bad_value)

    with pytest.raises(ValueError, match="zscore_threshold"):
        detect_outliers_mask(values, method="zscore", zscore_threshold=bad_value)

    with pytest.raises(ValueError, match="iqr_multiplier"):
        clean_data(df, iqr_multiplier=bad_value)

    with pytest.raises(ValueError, match="zscore_threshold"):
        clean_data(df, outlier_method="zscore", zscore_threshold=bad_value)


def test_duplicate_dataframe_index_with_missing_strategy_drop():
    # Duplicate index labels:
    # pos 0 (idx 0): valid sales, invalid cost (-10 -> True) -> survives
    # pos 1 (idx 0): missing quantity (NaN), valid cost -> dropped
    # pos 2 (idx 1): invalid quantity (0), invalid cost (-20) -> dropped
    # pos 3 (idx 1): valid sales, valid cost (120 -> False) -> survives
    # pos 4 (idx 2): valid sales, missing cost (None -> False) -> survives
    df = pd.DataFrame(
        {
            "order_id": [1, 2, 3, 4, 5],
            "quantity": [2, np.nan, 0, 3, 4],
            "unit_price": [100, 100, 100, 200, 150],
            "unit_cost": [-10, 50, -20, 120, None],
        },
        index=[0, 0, 1, 1, 2],
    )

    cleaned, report = clean_data(df, missing_strategy="drop")

    assert report["rows_removed"] == 2
    assert len(cleaned) == 3
    assert cleaned["order_id"].tolist() == [1, 4, 5]
    masks = cleaned.attrs["invalid_cost_masks"]["unit_cost"]
    assert len(masks) == len(cleaned)
    assert masks == [True, False, False]


def test_duplicate_dataframe_index_with_drop_duplicates_true():
    # Duplicate index labels [0, 0, 0, 1, 1] with an exact duplicate row at pos 1
    # sharing index label 0 with surviving pos 0 (invalid cost) and pos 2 (valid cost).
    df = pd.DataFrame(
        {
            "order_id": [1, 1, 2, 3, 4],
            "quantity": [2, 2, 3, 4, 5],
            "unit_price": [100, 100, 200, 150, 250],
            "unit_cost": [-15, -15, 120, None, "bad"],
        },
        index=[0, 0, 0, 1, 1],
    )

    cleaned, report = clean_data(df, drop_duplicates=True)

    assert report["duplicates_removed"] == 1
    assert len(cleaned) == 4
    assert cleaned["order_id"].tolist() == [1, 2, 3, 4]
    masks = cleaned.attrs["invalid_cost_masks"]["unit_cost"]
    assert len(masks) == len(cleaned)
    assert masks == [True, False, False, True]


def test_clean_data_quarantines_negative_quantities_without_altering_sales():
    from analyzer.sales_analysis import analyze_sales

    df = pd.DataFrame({
        "order_id": [1, 2, 3],
        "product": ["Laptop", "Laptop", "Mouse"],
        "quantity": [2, -1, 5],
        "unit_price": [1000, 1000, 100],
        "unit_cost": [700, 700, 60],
    })

    cleaned, report = clean_data(df, missing_strategy="drop")

    assert len(cleaned) == 2
    assert cleaned["order_id"].tolist() == [1, 3]
    assert report["potential_returns_count"] == 1
    assert len(report["potential_returns_df"]) == 1
    assert report["potential_returns_df"].loc[0, "order_id"] == 2
    assert report["potential_returns_df"].loc[0, "quantity"] == -1
    assert report["potential_returns_warning"] is not None
    assert "quantity" not in report["invalid_values_handled"]

    # Sales analysis excludes quarantined returns from revenue and profit.
    results = analyze_sales(cleaned)
    assert results["total_revenue"] == pytest.approx(2500.0)
    assert results["known_cost"] == pytest.approx(1700.0)
    assert results["known_profit"] == pytest.approx(800.0)


def test_clean_data_strict_currency_and_european_decimal_handling():
    df = pd.DataFrame({
        "order_id": [1, 2, 3, 4],
        "order_date": ["25/01/2026", "26/01/2026", "27/01/2026", "28/01/2026"],
        "quantity": ["2", "1", "1", "1"],
        "unit_price": ["1,250.50 EGP", "$500", "500 SAR", "1250,50"],
        "unit_cost": ["USD 800", "300 EGP", "200", "1250,50"],
    })

    cleaned_us, report_us = clean_data(
        df,
        missing_strategy="drop",
        decimal_separator=".",
        dayfirst=True,
    )
    # Row 4 ("1250,50" unit_price) is ambiguous under "." and dropped.
    assert len(cleaned_us) == 3
    assert cleaned_us["unit_price"].tolist() == pytest.approx([1250.5, 500.0, 500.0])
    assert cleaned_us["unit_cost"].tolist() == pytest.approx([800.0, 300.0, 200.0])
    assert report_us["invalid_values_handled"]["unit_price"] == 1
    assert cleaned_us["order_date"].dt.month.tolist() == [1, 1, 1]
    assert cleaned_us["order_date"].dt.day.tolist() == [25, 26, 27]

    df_eu = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": ["1", "2"],
        "unit_price": ["1250,50", "1.250,50 EGP"],
    })
    cleaned_eu, _ = clean_data(df_eu, decimal_separator=",")
    assert len(cleaned_eu) == 2
    assert cleaned_eu["unit_price"].tolist() == pytest.approx([1250.5, 1250.5])


def test_clean_data_per_product_imputation_and_global_fallback_warning():
    df = pd.DataFrame({
        "order_id": [1, 2, 3, 4, 5],
        "product": ["Laptop", "Laptop", "Mouse", "Mouse", "NewSKU"],
        "quantity": [1, 1, 2, 2, 1],
        "unit_price": [25000.0, np.nan, 350.0, np.nan, np.nan],
    })

    cleaned, report = clean_data(df, missing_strategy="median")

    # Laptop gets 25000, Mouse gets 350, NewSKU falls back to global median (25000+350)/2=12675.
    assert cleaned.loc[1, "unit_price"] == pytest.approx(25000.0)
    assert cleaned.loc[3, "unit_price"] == pytest.approx(350.0)
    assert cleaned.loc[4, "unit_price"] == pytest.approx(12675.0)
    assert len(report["imputation_warnings"]) == 1
    assert "global median fallback" in report["imputation_warnings"][0]


def test_outlier_mad_detection_and_zero_mad_safeguard():
    # Group "Variable": MAD > 0 with extreme outlier at 500
    # Group "Flat": >50% identical values -> MAD == 0 -> skipped with zero_mad
    rows = []
    oid = 1
    for price in [100, 102, 98, 101, 99, 103, 97, 100, 500]:
        rows.append({"order_id": oid, "grp": "Variable", "quantity": 1, "unit_price": float(price)})
        oid += 1
    for price in [50, 50, 50, 50, 50, 50, 50, 51, 999]:
        rows.append({"order_id": oid, "grp": "Flat", "quantity": 1, "unit_price": float(price)})
        oid += 1

    df = pd.DataFrame(rows)
    cleaned, report = clean_data(
        df,
        outlier_mode="grouped",
        outlier_group_by="grp",
        outlier_method="mad",
        outlier_action="flag",
        outlier_columns=("unit_price",),
        outlier_min_sample_size=8,
    )

    col_rep = report["outliers_detected"]["unit_price"]
    assert col_rep["groups"]["Variable"]["skipped"] is False
    assert col_rep["groups"]["Variable"]["count"] == 1
    assert col_rep["groups"]["Variable"]["outlier_indices"] == [8]
    assert col_rep["groups"]["Flat"]["skipped"] is True
    assert col_rep["groups"]["Flat"]["skip_reason"] == "zero_mad"
    assert col_rep["skip_reasons"] == {"zero_mad": 1}
    assert bool(cleaned.loc[8, "is_outlier"]) is True
    assert int(cleaned["is_outlier"].sum()) == 1

    with pytest.raises(ValueError, match="mad_threshold"):
        detect_outliers_mask([1, 2, 3, 4], method="mad", mad_threshold=float("nan"))
