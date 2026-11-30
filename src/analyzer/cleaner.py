"""Data cleaning and NumPy-based outlier detection utilities."""

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from analyzer.config import (
    DEFAULT_DAYFIRST,
    DEFAULT_DECIMAL_SEPARATOR,
    DEFAULT_DROP_DUPLICATES,
    DEFAULT_IQR_MULTIPLIER,
    DEFAULT_MAD_THRESHOLD,
    DEFAULT_MISSING_STRATEGY,
    DEFAULT_OUTLIER_ACTION,
    DEFAULT_OUTLIER_COLUMNS,
    DEFAULT_OUTLIER_GROUP_BY,
    DEFAULT_OUTLIER_METHOD,
    DEFAULT_OUTLIER_MIN_SAMPLE_SIZE,
    DEFAULT_OUTLIER_MODE,
    DEFAULT_ZSCORE_THRESHOLD,
)
from analyzer.validator import (
    SUPPORTED_DECIMAL_SEPARATORS,
    normalize_numeric_series,
)

logger = logging.getLogger(__name__)

SUPPORTED_MISSING_STRATEGIES = {"drop", "median", "mean"}
SUPPORTED_OUTLIER_METHODS = {"iqr", "zscore", "mad"}
SUPPORTED_OUTLIER_ACTIONS = {"flag", "cap", "remove"}
SUPPORTED_OUTLIER_MODES = {"global", "grouped"}

POSITIVE_NUMERIC_COLUMNS = ("quantity", "unit_price")
NON_NEGATIVE_NUMERIC_COLUMNS = ("unit_cost", "cost")

_MAD_SCALE_FACTOR = 0.6745


def _validate_positive_finite_number(value: object, name: str) -> float:
    """Validate that a parameter is a finite real number strictly greater than zero."""
    if (
        isinstance(value, (bool, np.bool_))
        or not isinstance(value, (int, float, np.integer, np.floating))
        or not np.isfinite(float(value))
        or float(value) <= 0.0
    ):
        raise ValueError(f"{name} must be a finite positive number.")

    return float(value)


def detect_outliers_mask(
    values: np.ndarray | pd.Series | list[float],
    method: str = DEFAULT_OUTLIER_METHOD,
    iqr_multiplier: float = DEFAULT_IQR_MULTIPLIER,
    zscore_threshold: float = DEFAULT_ZSCORE_THRESHOLD,
    mad_threshold: float = DEFAULT_MAD_THRESHOLD,
) -> tuple[np.ndarray, float | None, float | None]:
    """
    Identify outliers in a 1D numeric array using IQR, Z-Score, or MAD
    (Modified Z-Score).

    Args:
        values: 1D numeric sequence.
        method: Outlier detection method ("iqr", "zscore", or "mad").
        iqr_multiplier: Multiplier for the interquartile range (IQR method).
        zscore_threshold: Absolute Z-Score threshold (Z-Score method).
        mad_threshold: Absolute Modified Z-Score threshold (MAD method).

    Returns:
        A tuple of (boolean_outlier_mask, lower_bound, upper_bound).
    """
    if method not in SUPPORTED_OUTLIER_METHODS:
        raise ValueError(
            f"Unsupported outlier method: {method}. "
            f"Choose from {sorted(SUPPORTED_OUTLIER_METHODS)}."
        )

    iqr_multiplier = _validate_positive_finite_number(
        iqr_multiplier, "iqr_multiplier"
    )
    zscore_threshold = _validate_positive_finite_number(
        zscore_threshold, "zscore_threshold"
    )
    mad_threshold = _validate_positive_finite_number(
        mad_threshold, "mad_threshold"
    )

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

    if method == "mad":
        median = float(np.median(finite_values))
        mad = float(np.median(np.abs(finite_values - median)))

        if mad == 0.0:
            return np.zeros(arr.shape, dtype=bool), median, median

        half_width = (mad_threshold * mad) / _MAD_SCALE_FACTOR
        lower = float(median - half_width)
        upper = float(median + half_width)
        modified_z = (_MAD_SCALE_FACTOR * np.abs(arr - median)) / mad
        mask = finite_mask & (modified_z > mad_threshold)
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


def _validate_outlier_parameters(
    *,
    method: str,
    mode: str,
    group_by: str | None,
    iqr_multiplier: float,
    zscore_threshold: float,
    mad_threshold: float = DEFAULT_MAD_THRESHOLD,
    min_sample_size: int,
    columns: pd.Index | None = None,
) -> None:
    """Validate outlier configuration parameters without silent fallback."""
    if method not in SUPPORTED_OUTLIER_METHODS:
        raise ValueError(
            f"Unsupported outlier_method: {method}. "
            f"Choose from {sorted(SUPPORTED_OUTLIER_METHODS)}."
        )

    if mode not in SUPPORTED_OUTLIER_MODES:
        raise ValueError(
            f"Unsupported outlier_mode: {mode}. "
            f"Choose from {sorted(SUPPORTED_OUTLIER_MODES)}."
        )

    _validate_positive_finite_number(iqr_multiplier, "iqr_multiplier")
    _validate_positive_finite_number(zscore_threshold, "zscore_threshold")
    _validate_positive_finite_number(mad_threshold, "mad_threshold")

    if (
        isinstance(min_sample_size, bool)
        or not isinstance(min_sample_size, int)
        or min_sample_size < 2
    ):
        raise ValueError("outlier_min_sample_size must be an integer >= 2.")

    if mode == "grouped":
        if not isinstance(group_by, str) or not group_by.strip():
            raise ValueError(
                "outlier_group_by must be a non-empty column name when "
                "outlier_mode is 'grouped'."
            )
        if columns is not None and group_by not in columns:
            raise ValueError(
                f"Grouping column '{group_by}' not found in DataFrame."
            )


def _evaluate_array_with_safeguards(
    arr: np.ndarray,
    *,
    method: str,
    iqr_multiplier: float,
    zscore_threshold: float,
    mad_threshold: float = DEFAULT_MAD_THRESHOLD,
    min_sample_size: int,
    enforce_min_sample_size: bool = True,
) -> tuple[np.ndarray, float | None, float | None, int, str | None]:
    """
    Apply statistical safety checks before delegating to detect_outliers_mask().

    Returns:
        (mask, lower_bound, upper_bound, valid_count, skip_reason)
    """
    finite_mask = np.isfinite(arr)
    finite_values = arr[finite_mask]
    valid_count = int(finite_values.size)

    if valid_count == 0:
        return (
            np.zeros(arr.shape, dtype=bool),
            None,
            None,
            0,
            "no_valid_values",
        )

    effective_min_sample_size = min_sample_size if enforce_min_sample_size else 2
    if valid_count < effective_min_sample_size:
        return (
            np.zeros(arr.shape, dtype=bool),
            None,
            None,
            valid_count,
            "insufficient_sample_size",
        )

    if method == "iqr":
        q1, q3 = np.percentile(finite_values, [25.0, 75.0])
        if float(q3 - q1) == 0.0:
            return (
                np.zeros(arr.shape, dtype=bool),
                float(q1),
                float(q3),
                valid_count,
                "zero_iqr",
            )
    elif method == "mad":
        median = float(np.median(finite_values))
        mad = float(np.median(np.abs(finite_values - median)))
        if mad == 0.0:
            return (
                np.zeros(arr.shape, dtype=bool),
                median,
                median,
                valid_count,
                "zero_mad",
            )
    else:
        mean = float(np.mean(finite_values))
        std = float(np.std(finite_values))
        if std == 0.0:
            return (
                np.zeros(arr.shape, dtype=bool),
                mean,
                mean,
                valid_count,
                "zero_std",
            )

    mask, lower, upper = detect_outliers_mask(
        arr,
        method=method,
        iqr_multiplier=iqr_multiplier,
        zscore_threshold=zscore_threshold,
        mad_threshold=mad_threshold,
    )
    return mask, lower, upper, valid_count, None


def _detect_column_outliers_with_bounds(
    df: pd.DataFrame,
    column: str,
    *,
    mode: str = DEFAULT_OUTLIER_MODE,
    group_by: str | None = DEFAULT_OUTLIER_GROUP_BY,
    method: str = DEFAULT_OUTLIER_METHOD,
    iqr_multiplier: float = DEFAULT_IQR_MULTIPLIER,
    zscore_threshold: float = DEFAULT_ZSCORE_THRESHOLD,
    mad_threshold: float = DEFAULT_MAD_THRESHOLD,
    min_sample_size: int = DEFAULT_OUTLIER_MIN_SAMPLE_SIZE,
) -> tuple[np.ndarray, dict, np.ndarray, np.ndarray]:
    """
    Detect outliers for one DataFrame column in global or grouped mode.

    Returns:
        (outlier_mask, column_report, lower_bounds_per_row, upper_bounds_per_row)
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if column not in df.columns:
        raise ValueError(f"Column '{column}' not found in DataFrame.")

    _validate_outlier_parameters(
        method=method,
        mode=mode,
        group_by=group_by,
        iqr_multiplier=iqr_multiplier,
        zscore_threshold=zscore_threshold,
        mad_threshold=mad_threshold,
        min_sample_size=min_sample_size,
        columns=df.columns,
    )

    n_rows = len(df)
    combined_mask = np.zeros(n_rows, dtype=bool)
    lower_bounds = np.full(n_rows, np.nan, dtype=np.float64)
    upper_bounds = np.full(n_rows, np.nan, dtype=np.float64)

    values = pd.to_numeric(
        df[column],
        errors="coerce",
    ).to_numpy(dtype=np.float64, copy=True)

    if mode == "global":
        if n_rows == 0:
            report = {
                "mode": "global",
                "group_by": None,
                "min_sample_size": min_sample_size,
                "count": 0,
                "valid_count": 0,
                "lower_bound": None,
                "upper_bound": None,
                "skipped": True,
                "skip_reason": "no_valid_values",
                "groups_analyzed": 0,
                "groups_skipped": 1,
                "skip_reasons": {"no_valid_values": 1},
                "outlier_indices": [],
            }
            return combined_mask, report, lower_bounds, upper_bounds

        mask, lower, upper, valid_count, skip_reason = (
            _evaluate_array_with_safeguards(
                values,
                method=method,
                iqr_multiplier=iqr_multiplier,
                zscore_threshold=zscore_threshold,
                mad_threshold=mad_threshold,
                min_sample_size=min_sample_size,
                enforce_min_sample_size=False,
            )
        )
        combined_mask = mask
        if lower is not None:
            lower_bounds[:] = lower
        if upper is not None:
            upper_bounds[:] = upper

        skipped = skip_reason is not None
        report = {
            "mode": "global",
            "group_by": None,
            "min_sample_size": min_sample_size,
            "count": int(combined_mask.sum()),
            "valid_count": valid_count,
            "lower_bound": lower,
            "upper_bound": upper,
            "skipped": skipped,
            "skip_reason": skip_reason,
            "groups_analyzed": 0 if skipped else 1,
            "groups_skipped": 1 if skipped else 0,
            "skip_reasons": {skip_reason: 1} if skipped else {},
            "outlier_indices": df.index[combined_mask].tolist(),
        }
        return combined_mask, report, lower_bounds, upper_bounds

    # Grouped mode: analyze each distinct non-missing group independently.
    if group_by is None:
        raise ValueError(
            "outlier_group_by must be a non-empty column name when "
            "outlier_mode is 'grouped'."
        )
    group_series = _replace_blank_strings_with_nan(df[group_by])
    missing_group_mask = group_series.isna().to_numpy(dtype=bool)
    missing_group_rows = int(missing_group_mask.sum())

    groups_report: dict = {}
    skip_reasons: dict[str, int] = {}
    groups_analyzed = 0
    groups_skipped = 0

    group_indices_map = group_series.groupby(
        group_series,
        sort=False,
        dropna=True,
    ).indices

    for raw_group_key, pos_indices in group_indices_map.items():
        group_key = (
            raw_group_key.item()
            if isinstance(raw_group_key, np.generic)
            else raw_group_key
        )
        group_arr = values[pos_indices]
        group_mask, lower, upper, valid_count, skip_reason = (
            _evaluate_array_with_safeguards(
                group_arr,
                method=method,
                iqr_multiplier=iqr_multiplier,
                zscore_threshold=zscore_threshold,
                mad_threshold=mad_threshold,
                min_sample_size=min_sample_size,
            )
        )

        skipped = skip_reason is not None
        if skipped:
            groups_skipped += 1
            skip_reasons[skip_reason] = skip_reasons.get(skip_reason, 0) + 1
            group_outlier_indices: list = []
        else:
            groups_analyzed += 1
            combined_mask[pos_indices] = group_mask
            if lower is not None:
                lower_bounds[pos_indices] = lower
            if upper is not None:
                upper_bounds[pos_indices] = upper
            group_outlier_positions = pos_indices[group_mask]
            group_outlier_indices = df.index[group_outlier_positions].tolist()

        groups_report[group_key] = {
            "count": int(group_mask.sum()),
            "valid_count": valid_count,
            "total_rows": len(pos_indices),
            "lower_bound": lower,
            "upper_bound": upper,
            "skipped": skipped,
            "skip_reason": skip_reason,
            "outlier_indices": group_outlier_indices,
        }

    if missing_group_rows > 0:
        groups_skipped += 1
        skip_reasons["missing_group_value"] = (
            skip_reasons.get("missing_group_value", 0) + 1
        )

    report = {
        "mode": "grouped",
        "group_by": group_by,
        "min_sample_size": min_sample_size,
        "count": int(combined_mask.sum()),
        "lower_bound": None,
        "upper_bound": None,
        "groups_analyzed": groups_analyzed,
        "groups_skipped": groups_skipped,
        "skip_reasons": skip_reasons,
        "missing_group_rows": missing_group_rows,
        "groups": groups_report,
        "outlier_indices": df.index[combined_mask].tolist(),
    }
    return combined_mask, report, lower_bounds, upper_bounds


def detect_column_outliers(
    df: pd.DataFrame,
    column: str,
    *,
    mode: str = DEFAULT_OUTLIER_MODE,
    group_by: str | None = DEFAULT_OUTLIER_GROUP_BY,
    method: str = DEFAULT_OUTLIER_METHOD,
    iqr_multiplier: float = DEFAULT_IQR_MULTIPLIER,
    zscore_threshold: float = DEFAULT_ZSCORE_THRESHOLD,
    mad_threshold: float = DEFAULT_MAD_THRESHOLD,
    min_sample_size: int = DEFAULT_OUTLIER_MIN_SAMPLE_SIZE,
) -> tuple[np.ndarray, dict]:
    """
    Detect outliers for a single DataFrame column in global or grouped mode.

    Args:
        df: Input DataFrame (not modified).
        column: Name of the numeric column to analyze.
        mode: "global" (entire column) or "grouped" (per group_by value).
        group_by: Column name used to group rows when mode == "grouped".
        method: Outlier detection method ("iqr", "zscore", or "mad").
        iqr_multiplier: Multiplier for IQR bounds.
        zscore_threshold: Absolute Z-Score threshold.
        mad_threshold: Absolute Modified Z-Score threshold (MAD method).
        min_sample_size: Minimum valid finite observations required (grouped mode).

    Returns:
        A tuple of (boolean_outlier_mask, column_outlier_report).
    """
    mask, report, _, _ = _detect_column_outliers_with_bounds(
        df,
        column,
        mode=mode,
        group_by=group_by,
        method=method,
        iqr_multiplier=iqr_multiplier,
        zscore_threshold=zscore_threshold,
        mad_threshold=mad_threshold,
        min_sample_size=min_sample_size,
    )
    return mask, report


def _impute_unit_price_per_product(
    working_df: pd.DataFrame,
    *,
    strategy: str,
    imputation_warnings: list[str],
) -> tuple[np.ndarray, int]:
    """
    Impute missing unit_price within each product group first, falling back to
    global median/mean with a recorded warning when per-product stats are absent.
    """
    arr = working_df["unit_price"].to_numpy(dtype=np.float64, copy=True)
    nan_mask = np.isnan(arr)
    if not nan_mask.any():
        return arr, 0

    valid_global = arr[~nan_mask]
    if valid_global.size == 0:
        return arr, 0

    agg_fn = np.nanmedian if strategy == "median" else np.nanmean
    global_fill = float(agg_fn(valid_global))
    imputed_count = 0
    global_fallback_count = 0

    if "product" in working_df.columns:
        products = working_df["product"]
        group_stats: dict = {}
        for prod_val, pos_idx in products.groupby(
            products, sort=False, dropna=True
        ).indices.items():
            prod_vals = arr[pos_idx]
            prod_valid = prod_vals[~np.isnan(prod_vals)]
            if prod_valid.size > 0:
                group_stats[prod_val] = float(agg_fn(prod_valid))

        prod_array = products.to_numpy()
        for pos in np.flatnonzero(nan_mask):
            prod_val = prod_array[pos]
            if not pd.isna(prod_val) and prod_val in group_stats:
                arr[pos] = group_stats[prod_val]
            else:
                arr[pos] = global_fill
                global_fallback_count += 1
            imputed_count += 1
    else:
        arr[nan_mask] = global_fill
        imputed_count = int(nan_mask.sum())
        global_fallback_count = imputed_count

    if global_fallback_count > 0:
        warning_msg = (
            f"Imputed {global_fallback_count} missing 'unit_price' value(s) "
            f"using global {strategy} fallback because per-product prices "
            "were unavailable."
        )
        imputation_warnings.append(warning_msg)
        logger.warning(warning_msg)

    return arr, imputed_count


def clean_data(
    df: pd.DataFrame,
    *,
    missing_strategy: str = DEFAULT_MISSING_STRATEGY,
    outlier_method: str = DEFAULT_OUTLIER_METHOD,
    outlier_action: str = DEFAULT_OUTLIER_ACTION,
    outlier_mode: str = DEFAULT_OUTLIER_MODE,
    outlier_group_by: str | None = DEFAULT_OUTLIER_GROUP_BY,
    outlier_min_sample_size: int = DEFAULT_OUTLIER_MIN_SAMPLE_SIZE,
    iqr_multiplier: float = DEFAULT_IQR_MULTIPLIER,
    zscore_threshold: float = DEFAULT_ZSCORE_THRESHOLD,
    mad_threshold: float = DEFAULT_MAD_THRESHOLD,
    outlier_columns: tuple[str, ...] | list[str] = DEFAULT_OUTLIER_COLUMNS,
    drop_duplicates: bool = DEFAULT_DROP_DUPLICATES,
    decimal_separator: str = DEFAULT_DECIMAL_SEPARATOR,
    dayfirst: bool = DEFAULT_DAYFIRST,
    save_path: str | Path | None = None,
) -> tuple[pd.DataFrame, dict]:
    """
    Clean raw business sales data without modifying the original DataFrame.

    Handles blank strings, strict currency/thousands normalization, missing
    values (NaN), negative-quantity quarantine (potential returns), optional
    duplicate removal, and global or grouped IQR/Z-Score/MAD outlier detection.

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

    if outlier_action not in SUPPORTED_OUTLIER_ACTIONS:
        raise ValueError(
            f"Unsupported outlier_action: {outlier_action}. "
            f"Choose from {sorted(SUPPORTED_OUTLIER_ACTIONS)}."
        )

    if decimal_separator not in SUPPORTED_DECIMAL_SEPARATORS:
        raise ValueError(
            f"Unsupported decimal_separator: {decimal_separator}. "
            f"Choose from {sorted(SUPPORTED_DECIMAL_SEPARATORS)}."
        )

    _validate_outlier_parameters(
        method=outlier_method,
        mode=outlier_mode,
        group_by=outlier_group_by,
        iqr_multiplier=iqr_multiplier,
        zscore_threshold=zscore_threshold,
        mad_threshold=mad_threshold,
        min_sample_size=outlier_min_sample_size,
        columns=df.columns,
    )

    working_df = df.copy(deep=True)
    initial_rows = len(working_df)

    invalid_values_handled: dict[str, int] = {}
    imputed_values: dict[str, int] = {}
    imputation_warnings: list[str] = []
    missing_cost_values: dict[str, int] = {}
    valid_zero_cost_values: dict[str, int] = {}
    duplicates_removed = 0

    # 1. Normalize blank/whitespace-only strings to NaN.
    for column in working_df.columns:
        working_df[column] = _replace_blank_strings_with_nan(
            working_df[column]
        )

    # 2. Coerce numeric columns with strict currency/thousands normalization.
    # Negative finite quantities are quarantined as potential returns rather
    # than discarded as corrupt errors or mixed into sales revenue/profit.
    numeric_rules = [
        (column, True) for column in POSITIVE_NUMERIC_COLUMNS
    ] + [
        (column, False) for column in NON_NEGATIVE_NUMERIC_COLUMNS
    ]

    present_required_numeric_cols: list[str] = []
    present_cost_cols: list[str] = []
    invalid_cost_masks: dict[str, np.ndarray] = {}
    row_positions = np.arange(initial_rows, dtype=np.intp)
    negative_qty_mask = np.zeros(initial_rows, dtype=bool)

    for column, strictly_positive in numeric_rules:
        if column not in working_df.columns:
            continue

        if strictly_positive:
            present_required_numeric_cols.append(column)
        else:
            present_cost_cols.append(column)

        original_missing = working_df[column].isna().to_numpy(dtype=bool)
        numeric_series = normalize_numeric_series(
            working_df[column],
            decimal_separator=decimal_separator,
        )
        values = numeric_series.to_numpy(copy=True)

        if column == "quantity":
            negative_qty_mask = (
                ~original_missing & np.isfinite(values) & (values < 0.0)
            )
            bad_numeric = ~np.isfinite(values) | (values == 0.0)
            invalid_non_missing = ~original_missing & bad_numeric
        else:
            bad_numeric = ~np.isfinite(values) | (
                (values <= 0.0) if strictly_positive else (values < 0.0)
            )
            invalid_non_missing = ~original_missing & bad_numeric

        invalid_count = int(invalid_non_missing.sum())
        if invalid_count > 0:
            invalid_values_handled[column] = invalid_count

        if not strictly_positive:
            missing_count = int(original_missing.sum())
            if missing_count > 0:
                missing_cost_values[column] = missing_count

            zero_count = int((~bad_numeric & (values == 0.0)).sum())
            if zero_count > 0:
                valid_zero_cost_values[column] = zero_count

            invalid_cost_masks[column] = invalid_non_missing.copy()

        values[bad_numeric] = np.nan
        working_df[column] = values

    # 3. Parse order_date safely if present.
    if "order_date" in working_df.columns:
        original_missing_dates = working_df["order_date"].isna()
        parsed_dates = pd.to_datetime(
            working_df["order_date"],
            errors="coerce",
            dayfirst=dayfirst,
        )
        invalid_date_count = int(
            (~original_missing_dates & parsed_dates.isna()).sum()
        )
        if invalid_date_count > 0:
            invalid_values_handled["order_date"] = invalid_date_count
        working_df["order_date"] = parsed_dates

    # Quarantine negative-quantity rows (potential returns) before sales cleaning.
    potential_returns_count = int(negative_qty_mask.sum())
    if potential_returns_count > 0:
        potential_returns_df = (
            df.iloc[negative_qty_mask].copy().reset_index(drop=True)
        )
        keep_non_returns = ~negative_qty_mask
        working_df = working_df.iloc[keep_non_returns]
        row_positions = row_positions[keep_non_returns]
        potential_returns_warning: str | None = (
            f"WARNING: Quarantined {potential_returns_count} record(s) with "
            "negative quantity as potential returns; excluded from sales "
            "revenue and profit calculations."
        )
        logger.warning(potential_returns_warning)
    else:
        potential_returns_df = df.iloc[0:0].copy().reset_index(drop=True)
        potential_returns_warning = None

    # 4. Handle missing/invalid values in required sales columns only.
    # Optional cost columns (unit_cost, cost) are preserved as NaN and are
    # never dropped or silently imputed.
    id_columns = [c for c in ("order_id",) if c in working_df.columns]

    if missing_strategy == "drop":
        drop_subset = id_columns + present_required_numeric_cols
        if drop_subset:
            keep_mask = (
                working_df[drop_subset].notna().all(axis=1).to_numpy(dtype=bool)
            )
            working_df = working_df.iloc[keep_mask]
            row_positions = row_positions[keep_mask]
    else:
        if id_columns:
            keep_mask = (
                working_df[id_columns].notna().all(axis=1).to_numpy(dtype=bool)
            )
            working_df = working_df.iloc[keep_mask]
            row_positions = row_positions[keep_mask]

        for column in present_required_numeric_cols:
            arr = working_df[column].to_numpy(dtype=np.float64, copy=True)
            nan_mask = np.isnan(arr)
            if not nan_mask.any():
                continue

            valid_values = arr[~nan_mask]
            if valid_values.size == 0:
                keep_mask = ~nan_mask
                working_df = working_df.iloc[keep_mask]
                row_positions = row_positions[keep_mask]
                continue

            if column == "unit_price":
                filled_arr, imputed_cnt = _impute_unit_price_per_product(
                    working_df,
                    strategy=missing_strategy,
                    imputation_warnings=imputation_warnings,
                )
                working_df[column] = filled_arr
                imputed_values[column] = imputed_cnt
            else:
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
        keep_mask = ~working_df.duplicated().to_numpy(dtype=bool)
        working_df = working_df.iloc[keep_mask]
        row_positions = row_positions[keep_mask]
        duplicates_removed = before_dedup - len(working_df)

    # 6. Detect and handle outliers using global or grouped layer.
    outliers_detected: dict[str, dict] = {}
    combined_outlier_mask = np.zeros(len(working_df), dtype=bool)
    non_negative_set = set(POSITIVE_NUMERIC_COLUMNS) | set(
        NON_NEGATIVE_NUMERIC_COLUMNS
    )

    total_groups_analyzed = 0
    total_groups_skipped = 0
    aggregated_skip_reasons: dict[str, int] = {}

    for column in outlier_columns:
        if column not in working_df.columns or working_df.empty:
            continue

        col_mask, col_report, lower_bounds_arr, upper_bounds_arr = (
            _detect_column_outliers_with_bounds(
                working_df,
                column,
                mode=outlier_mode,
                group_by=outlier_group_by,
                method=outlier_method,
                iqr_multiplier=iqr_multiplier,
                zscore_threshold=zscore_threshold,
                mad_threshold=mad_threshold,
                min_sample_size=outlier_min_sample_size,
            )
        )

        outliers_detected[column] = col_report
        combined_outlier_mask |= col_mask

        total_groups_analyzed += col_report["groups_analyzed"]
        total_groups_skipped += col_report["groups_skipped"]
        for reason, count in col_report["skip_reasons"].items():
            aggregated_skip_reasons[reason] = (
                aggregated_skip_reasons.get(reason, 0) + count
            )

        if outlier_action == "cap" and col_mask.any():
            arr = pd.to_numeric(
                working_df[column],
                errors="coerce",
            ).to_numpy(dtype=np.float64, copy=True)
            clip_lower = (
                np.maximum(lower_bounds_arr[col_mask], 0.0)
                if column in non_negative_set
                else lower_bounds_arr[col_mask]
            )
            clip_upper = upper_bounds_arr[col_mask]
            arr[col_mask] = np.clip(arr[col_mask], clip_lower, clip_upper)
            working_df[column] = arr

    total_outlier_rows = int(combined_outlier_mask.sum())
    outlier_row_indices = working_df.index[combined_outlier_mask].tolist()

    if outlier_action == "flag":
        working_df["is_outlier"] = combined_outlier_mask
    elif outlier_action == "remove" and total_outlier_rows > 0:
        keep_mask = ~combined_outlier_mask
        working_df = working_df.iloc[keep_mask]
        row_positions = row_positions[keep_mask]

    # Preserve per-row invalid-cost masks aligned to surviving rows using
    # positional indices so duplicate DataFrame index labels stay exact.
    surviving_invalid_cost_masks: dict[str, list[bool]] = {}
    for column, inv_mask in invalid_cost_masks.items():
        surviving_invalid_cost_masks[column] = inv_mask[row_positions].tolist()

    working_df = working_df.reset_index(drop=True)
    if surviving_invalid_cost_masks:
        working_df.attrs["invalid_cost_masks"] = surviving_invalid_cost_masks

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
        "imputation_warnings": imputation_warnings,
        "invalid_values_handled": invalid_values_handled,
        "potential_returns_count": potential_returns_count,
        "potential_returns_df": potential_returns_df,
        "potential_returns_warning": potential_returns_warning,
        "missing_cost_values": missing_cost_values,
        "valid_zero_cost_values": valid_zero_cost_values,
        "duplicates_removed": duplicates_removed,
        "outlier_method": outlier_method,
        "outlier_action": outlier_action,
        "outlier_mode": outlier_mode,
        "outlier_group_by": outlier_group_by if outlier_mode == "grouped" else None,
        "outlier_min_sample_size": outlier_min_sample_size,
        "outlier_groups_analyzed": total_groups_analyzed,
        "outlier_groups_skipped": total_groups_skipped,
        "outlier_skip_reasons": aggregated_skip_reasons,
        "outlier_row_indices": outlier_row_indices,
        "outliers_detected": outliers_detected,
        "total_outlier_rows": total_outlier_rows,
    }

    return working_df, report
