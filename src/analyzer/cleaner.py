"""Data cleaning and NumPy-based outlier detection utilities."""

from pathlib import Path

import numpy as np
import pandas as pd

from analyzer.config import (
    DEFAULT_DROP_DUPLICATES,
    DEFAULT_IQR_MULTIPLIER,
    DEFAULT_MISSING_STRATEGY,
    DEFAULT_OUTLIER_ACTION,
    DEFAULT_OUTLIER_COLUMNS,
    DEFAULT_OUTLIER_METHOD,
    DEFAULT_ZSCORE_THRESHOLD,
)

SUPPORTED_MISSING_STRATEGIES = {"drop", "median", "mean"}
SUPPORTED_OUTLIER_METHODS = {"iqr", "zscore"}
SUPPORTED_OUTLIER_ACTIONS = {"flag", "cap", "remove"}

POSITIVE_NUMERIC_COLUMNS = ("quantity", "unit_price")
NON_NEGATIVE_NUMERIC_COLUMNS = ("unit_cost", "cost")


def detect_outliers_mask(
    values: np.ndarray | pd.Series | list[float],
    method: str = DEFAULT_OUTLIER_METHOD,
    iqr_multiplier: float = DEFAULT_IQR_MULTIPLIER,
    zscore_threshold: float = DEFAULT_ZSCORE_THRESHOLD,
) -> tuple[np.ndarray, float | None, float | None]:
    """
    Identify outliers in a 1D numeric array using IQR or Z-Score.

    Args:
        values: 1D numeric sequence.
        method: Outlier detection method ("iqr" or "zscore").
        iqr_multiplier: Multiplier for the interquartile range (IQR method).
        zscore_threshold: Absolute Z-Score threshold (Z-Score method).

    Returns:
        A tuple of (boolean_outlier_mask, lower_bound, upper_bound).
    """
    if method not in SUPPORTED_OUTLIER_METHODS:
        raise ValueError(
            f"Unsupported outlier method: {method}. "
            f"Choose from {sorted(SUPPORTED_OUTLIER_METHODS)}."
        )

    if iqr_multiplier <= 0:
        raise ValueError("iqr_multiplier must be positive.")

    if zscore_threshold <= 0:
        raise ValueError("zscore_threshold must be positive.")

    arr = np.asarray(values, dtype=np.float64)
    if arr.ndim != 1:
        raise ValueError("values must be a 1D array.")

    finite_mask = np.isfinite(arr)
    finite_values = arr[finite_mask]

    if finite_values.size < 2:
        return np.zeros(arr.shape, dtype=bool), None, None

    if method == "iqr":
        q1, q3 = np.percentile(finite_values, [25.0, 75.0])
        iqr = float(q3 - q1)
        lower = float(q1 - iqr_multiplier * iqr)
        upper = float(q3 + iqr_multiplier * iqr)

        if iqr == 0.0:
            return np.zeros(arr.shape, dtype=bool), lower, upper

        mask = finite_mask & ((arr < lower) | (arr > upper))
        return mask, lower, upper

    # Z-Score method
    mean = float(np.mean(finite_values))
    std = float(np.std(finite_values))

    if std == 0.0:
        return np.zeros(arr.shape, dtype=bool), mean, mean

    lower = float(mean - zscore_threshold * std)
    upper = float(mean + zscore_threshold * std)
    z_scores = np.abs((arr - mean) / std)
    mask = finite_mask & (z_scores > zscore_threshold)
    return mask, lower, upper


def _replace_blank_strings_with_nan(series: pd.Series) -> pd.Series:
    """Replace empty or whitespace-only strings with NaN."""
    if not (pd.api.types.is_string_dtype(series) or series.dtype == object):
        return series

    blank_mask = series.map(
        lambda value: isinstance(value, str) and not value.strip()
    )
    if blank_mask.any():
        return series.mask(blank_mask, np.nan)
    return series


def clean_data(
    df: pd.DataFrame,
    *,
    missing_strategy: str = DEFAULT_MISSING_STRATEGY,
    outlier_method: str = DEFAULT_OUTLIER_METHOD,
    outlier_action: str = DEFAULT_OUTLIER_ACTION,
    iqr_multiplier: float = DEFAULT_IQR_MULTIPLIER,
    zscore_threshold: float = DEFAULT_ZSCORE_THRESHOLD,
    outlier_columns: tuple[str, ...] | list[str] = DEFAULT_OUTLIER_COLUMNS,
    drop_duplicates: bool = DEFAULT_DROP_DUPLICATES,
    save_path: str | Path | None = None,
) -> tuple[pd.DataFrame, dict]:
    """
    Clean raw business sales data without modifying the original DataFrame.

    Handles blank strings, missing values (NaN), invalid numeric/date entries,
    optional duplicate removal, and IQR/Z-Score outlier handling.

    Returns:
        A tuple of (cleaned_df, cleaning_report).
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if df.columns.duplicated().any():
        duplicate_columns = df.columns[
            df.columns.duplicated(keep=False)
        ].unique().tolist()
        raise ValueError(
            f"Duplicate column names found: {duplicate_columns}"
        )

    if missing_strategy not in SUPPORTED_MISSING_STRATEGIES:
        raise ValueError(
            f"Unsupported missing_strategy: {missing_strategy}. "
            f"Choose from {sorted(SUPPORTED_MISSING_STRATEGIES)}."
        )

    if outlier_method not in SUPPORTED_OUTLIER_METHODS:
        raise ValueError(
            f"Unsupported outlier_method: {outlier_method}. "
            f"Choose from {sorted(SUPPORTED_OUTLIER_METHODS)}."
        )

    if outlier_action not in SUPPORTED_OUTLIER_ACTIONS:
        raise ValueError(
            f"Unsupported outlier_action: {outlier_action}. "
            f"Choose from {sorted(SUPPORTED_OUTLIER_ACTIONS)}."
        )

    if iqr_multiplier <= 0:
        raise ValueError("iqr_multiplier must be positive.")

    if zscore_threshold <= 0:
        raise ValueError("zscore_threshold must be positive.")

    working_df = df.copy(deep=True)
    initial_rows = len(working_df)

    invalid_values_handled: dict[str, int] = {}
    imputed_values: dict[str, int] = {}
    duplicates_removed = 0

    # 1. Normalize blank/whitespace-only strings to NaN.
    for column in working_df.columns:
        working_df[column] = _replace_blank_strings_with_nan(
            working_df[column]
        )

    # 2. Coerce numeric columns and mark invalid values as NaN.
    numeric_rules = [
        (column, True) for column in POSITIVE_NUMERIC_COLUMNS
    ] + [
        (column, False) for column in NON_NEGATIVE_NUMERIC_COLUMNS
    ]

    present_numeric_cols: list[str] = []
    for column, strictly_positive in numeric_rules:
        if column not in working_df.columns:
            continue

        present_numeric_cols.append(column)
        original_missing = working_df[column].isna().to_numpy(dtype=bool)
        numeric_series = pd.to_numeric(
            working_df[column],
            errors="coerce",
        ).astype("float64")
        values = numeric_series.to_numpy(copy=True)

        bad_numeric = ~np.isfinite(values) | (
            (values <= 0.0) if strictly_positive else (values < 0.0)
        )
        invalid_non_missing = ~original_missing & bad_numeric

        invalid_count = int(invalid_non_missing.sum())
        if invalid_count > 0:
            invalid_values_handled[column] = invalid_count

        values[bad_numeric] = np.nan
        working_df[column] = values

    # 3. Parse order_date safely if present.
    if "order_date" in working_df.columns:
        original_missing_dates = working_df["order_date"].isna()
        parsed_dates = pd.to_datetime(
            working_df["order_date"],
            errors="coerce",
        )
        invalid_date_count = int(
            (~original_missing_dates & parsed_dates.isna()).sum()
        )
        if invalid_date_count > 0:
            invalid_values_handled["order_date"] = invalid_date_count
        working_df["order_date"] = parsed_dates

    # 4. Handle missing/invalid values according to strategy.
    id_columns = [c for c in ("order_id",) if c in working_df.columns]

    if missing_strategy == "drop":
        drop_subset = id_columns + present_numeric_cols
        if drop_subset:
            working_df = working_df.dropna(subset=drop_subset)
    else:
        if id_columns:
            working_df = working_df.dropna(subset=id_columns)

        for column in present_numeric_cols:
            arr = working_df[column].to_numpy(dtype=np.float64, copy=True)
            nan_mask = np.isnan(arr)
            if not nan_mask.any():
                continue

            valid_values = arr[~nan_mask]
            if valid_values.size == 0:
                working_df = working_df.dropna(subset=[column])
                continue

            fill_value = (
                float(np.nanmedian(valid_values))
                if missing_strategy == "median"
                else float(np.nanmean(valid_values))
            )
            arr[nan_mask] = fill_value
            working_df[column] = arr
            imputed_values[column] = int(nan_mask.sum())

    # 5. Optionally remove exact duplicate rows.
    if drop_duplicates:
        before_dedup = len(working_df)
        working_df = working_df.drop_duplicates()
        duplicates_removed = before_dedup - len(working_df)

    # 6. Detect and handle outliers using NumPy.
    outliers_detected: dict[str, dict] = {}
    combined_outlier_mask = np.zeros(len(working_df), dtype=bool)
    non_negative_set = set(POSITIVE_NUMERIC_COLUMNS) | set(
        NON_NEGATIVE_NUMERIC_COLUMNS
    )

    for column in outlier_columns:
        if column not in working_df.columns or working_df.empty:
            continue

        arr = pd.to_numeric(
            working_df[column],
            errors="coerce",
        ).to_numpy(dtype=np.float64, copy=True)

        col_mask, lower, upper = detect_outliers_mask(
            arr,
            method=outlier_method,
            iqr_multiplier=iqr_multiplier,
            zscore_threshold=zscore_threshold,
        )

        outliers_detected[column] = {
            "count": int(col_mask.sum()),
            "lower_bound": lower,
            "upper_bound": upper,
        }
        combined_outlier_mask |= col_mask

        if outlier_action == "cap" and col_mask.any():
            clip_lower = (
                max(lower, 0.0)
                if column in non_negative_set and lower is not None
                else lower
            )
            working_df[column] = np.clip(arr, clip_lower, upper)

    total_outlier_rows = int(combined_outlier_mask.sum())

    if outlier_action == "flag":
        working_df["is_outlier"] = combined_outlier_mask
    elif outlier_action == "remove" and total_outlier_rows > 0:
        working_df = working_df.loc[~combined_outlier_mask]

    working_df = working_df.reset_index(drop=True)

    if save_path is not None:
        output_path = Path(save_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        working_df.to_csv(output_path, index=False)

    final_rows = len(working_df)
    report = {
        "initial_rows": initial_rows,
        "final_rows": final_rows,
        "rows_removed": initial_rows - final_rows,
        "missing_strategy": missing_strategy,
        "imputed_values": imputed_values,
        "invalid_values_handled": invalid_values_handled,
        "duplicates_removed": duplicates_removed,
        "outlier_method": outlier_method,
        "outlier_action": outlier_action,
        "outliers_detected": outliers_detected,
        "total_outlier_rows": total_outlier_rows,
    }

    return working_df, report
