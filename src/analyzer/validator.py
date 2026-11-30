"""Data quality validation and careful numeric string normalization."""

import re

import numpy as np
import pandas as pd

from analyzer.config import DEFAULT_DAYFIRST, DEFAULT_DECIMAL_SEPARATOR

REQUIRED_COLUMNS = {
    "order_id",
    "quantity",
    "unit_price",
}

OPTIONAL_COLUMNS = {
    "product",
    "region",
    "payment_method",
}

SUPPORTED_DECIMAL_SEPARATORS = {".", ","}

_CURRENCY_PREFIX_RE = re.compile(r"^(?:egp|usd|sar|\$)\s*", re.IGNORECASE)
_CURRENCY_SUFFIX_RE = re.compile(r"\s*(?:egp|usd|sar|\$)$", re.IGNORECASE)
_STRICT_US_THOUSANDS_RE = re.compile(r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
_STRICT_EU_THOUSANDS_RE = re.compile(r"^\d{1,3}(?:\.\d{3})+(?:,\d+)?$")
_EU_PLAIN_DECIMAL_RE = re.compile(r"^\d+(?:,\d+)?$")


def _normalize_numeric_string(
    raw: str,
    decimal_separator: str,
) -> str | float:
    """
    Normalize a numeric string with optional known currency symbols and strict
    thousands grouping. Rejects ambiguous formats (e.g., '1250,50' when
    decimal_separator='.') by returning np.nan.
    """
    text = raw.strip()
    if not text:
        return np.nan

    sign = ""
    if text[0] in "+-":
        sign = text[0]
        text = text[1:].strip()

    text = _CURRENCY_PREFIX_RE.sub("", text)
    text = _CURRENCY_SUFFIX_RE.sub("", text).strip()

    if not sign and text and text[0] in "+-":
        sign = text[0]
        text = text[1:].strip()

    if not text:
        return np.nan

    if decimal_separator == ".":
        if "," in text:
            if _STRICT_US_THOUSANDS_RE.fullmatch(text):
                return f"{sign}{text.replace(',', '')}"
            return np.nan
        return f"{sign}{text}"

    # decimal_separator == ","
    if _STRICT_EU_THOUSANDS_RE.fullmatch(text):
        return f"{sign}{text.replace('.', '').replace(',', '.')}"
    if _EU_PLAIN_DECIMAL_RE.fullmatch(text):
        return f"{sign}{text.replace(',', '.')}"
    if "." in text:
        return np.nan
    return f"{sign}{text}"


def normalize_numeric_series(
    series: pd.Series,
    *,
    decimal_separator: str = DEFAULT_DECIMAL_SEPARATOR,
) -> pd.Series:
    """
    Parse a Series to float64 with strict currency/thousands normalization.

    Known currency prefixes/suffixes (EGP, USD, SAR, $) are stripped.
    Commas are stripped only for strict thousands grouping when
    ``decimal_separator='.'``. Ambiguous strings like ``'1250,50'`` become NaN
    unless ``decimal_separator=','`` is explicitly requested.
    """
    if decimal_separator not in SUPPORTED_DECIMAL_SEPARATORS:
        raise ValueError(
            f"Unsupported decimal_separator: {decimal_separator}. "
            f"Choose from {sorted(SUPPORTED_DECIMAL_SEPARATORS)}."
        )

    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(
        series
    ):
        return series.astype("float64")

    normalized = series.map(
        lambda value: (
            _normalize_numeric_string(value, decimal_separator)
            if isinstance(value, str)
            else (np.nan if isinstance(value, (bool, np.bool_)) else value)
        )
    )
    return pd.to_numeric(normalized, errors="coerce").astype("float64")


def _missing_mask(series: pd.Series) -> pd.Series:
    """Identify actual missing values and empty or whitespace-only strings."""
    blank_strings = series.map(
        lambda value: isinstance(value, str) and not value.strip()
    )

    return series.isna() | blank_strings


def _count_invalid_positive_numbers(
    series: pd.Series,
    *,
    decimal_separator: str = DEFAULT_DECIMAL_SEPARATOR,
) -> int:
    """Count non-missing values that are non-numeric, non-finite, or <= 0."""
    missing = _missing_mask(series)
    numeric = normalize_numeric_series(
        series.mask(missing),
        decimal_separator=decimal_separator,
    )

    values = numeric.to_numpy()
    missing_values = missing.to_numpy(dtype=bool)

    invalid = (
        ~missing_values
        & (
            np.isnan(values)
            | ~np.isfinite(values)
            | (values <= 0)
        )
    )

    return int(invalid.sum())


def _count_quantity_issues(
    series: pd.Series,
    *,
    decimal_separator: str = DEFAULT_DECIMAL_SEPARATOR,
) -> tuple[int, int]:
    """
    Separate corrupt quantity values (non-numeric, non-finite, or == 0) from
    negative finite quantities (potential returns).

    Returns:
        (corrupt_invalid_count, potential_returns_count)
    """
    missing = _missing_mask(series)
    numeric = normalize_numeric_series(
        series.mask(missing),
        decimal_separator=decimal_separator,
    )

    values = numeric.to_numpy()
    missing_values = missing.to_numpy(dtype=bool)
    non_missing = ~missing_values

    potential_returns = non_missing & np.isfinite(values) & (values < 0.0)
    corrupt = non_missing & (~np.isfinite(values) | (values == 0.0))

    return int(corrupt.sum()), int(potential_returns.sum())


def _count_invalid_non_negative_numbers(
    series: pd.Series,
    *,
    decimal_separator: str = DEFAULT_DECIMAL_SEPARATOR,
) -> int:
    """Count non-missing values that are non-numeric, non-finite, or < 0."""
    missing = _missing_mask(series)
    numeric = normalize_numeric_series(
        series.mask(missing),
        decimal_separator=decimal_separator,
    )

    values = numeric.to_numpy()
    missing_values = missing.to_numpy(dtype=bool)

    invalid = (
        ~missing_values
        & (
            np.isnan(values)
            | ~np.isfinite(values)
            | (values < 0)
        )
    )

    return int(invalid.sum())


def validate_data(
    df: pd.DataFrame,
    *,
    decimal_separator: str = DEFAULT_DECIMAL_SEPARATOR,
    dayfirst: bool = DEFAULT_DAYFIRST,
) -> dict:
    """
    Check dataset quality without modifying the original DataFrame.

    Returns a report containing dataset dimensions and data quality issues.
    Negative quantities are reported separately as ``potential_returns``, and
    ``exact_duplicate_rows`` are distinguished from ``multi_line_order_ids``.

    Raises:
        TypeError: If the input is not a pandas DataFrame.
        ValueError: If the DataFrame contains duplicate column names or
            an unsupported decimal_separator.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    if decimal_separator not in SUPPORTED_DECIMAL_SEPARATORS:
        raise ValueError(
            f"Unsupported decimal_separator: {decimal_separator}. "
            f"Choose from {sorted(SUPPORTED_DECIMAL_SEPARATORS)}."
        )

    if df.columns.duplicated().any():
        duplicate_columns = df.columns[
            df.columns.duplicated(keep=False)
        ].unique().tolist()

        raise ValueError(
            f"Duplicate column names found: {duplicate_columns}"
        )

    missing_masks = {
        column: _missing_mask(df[column])
        for column in df.columns
    }

    exact_duplicates = int(df.duplicated().sum())

    report = {
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "missing_values": {
            column: int(mask.sum())
            for column, mask in missing_masks.items()
        },
        "duplicate_rows": exact_duplicates,
        "exact_duplicate_rows": exact_duplicates,
        "duplicate_order_ids": 0,
        "multi_line_order_ids": 0,
        "invalid_quantity": 0,
        "potential_returns": 0,
        "invalid_unit_price": 0,
        "invalid_unit_cost": 0,
        "missing_unit_cost": 0,
        "invalid_cost": 0,
        "missing_cost": 0,
        "invalid_dates": 0,
        "critical_issues": {
            "missing_required_columns": [],
            "missing_required_values": {},
            "invalid_quantity": 0,
            "invalid_unit_price": 0,
        },
        "warnings": {
            "missing_optional_columns": [],
            "missing_optional_values": {},
            "duplicate_rows": 0,
            "duplicate_order_ids": 0,
            "invalid_dates": 0,
        },
    }

    missing_required = REQUIRED_COLUMNS - set(df.columns)
    missing_optional = OPTIONAL_COLUMNS - set(df.columns)

    report["critical_issues"]["missing_required_columns"] = sorted(
        missing_required
    )

    report["warnings"]["missing_optional_columns"] = sorted(
        missing_optional
    )

    missing_required_values = {
        column: int(missing_masks[column].sum())
        for column in REQUIRED_COLUMNS
        if column in df.columns and missing_masks[column].any()
    }

    missing_optional_values = {
        column: int(missing_masks[column].sum())
        for column in OPTIONAL_COLUMNS
        if column in df.columns and missing_masks[column].any()
    }

    report["critical_issues"]["missing_required_values"] = (
        missing_required_values
    )

    report["warnings"]["missing_optional_values"] = (
        missing_optional_values
    )

    if "order_id" in df.columns:
        valid_order_ids = df.loc[
            ~missing_masks["order_id"],
            "order_id",
        ]

        report["duplicate_order_ids"] = int(
            valid_order_ids.duplicated().sum()
        )

        report["warnings"]["duplicate_order_ids"] = (
            report["duplicate_order_ids"]
        )

        # Multi-line orders: order_ids spanning multiple distinct (non-duplicate) rows.
        dedup_df = df.drop_duplicates()
        dedup_missing = _missing_mask(dedup_df["order_id"])
        dedup_valid_ids = dedup_df.loc[~dedup_missing, "order_id"]
        id_counts = dedup_valid_ids.value_counts()
        report["multi_line_order_ids"] = int((id_counts > 1).sum())

    if "quantity" in df.columns:
        corrupt_qty, potential_returns = _count_quantity_issues(
            df["quantity"],
            decimal_separator=decimal_separator,
        )
        report["invalid_quantity"] = corrupt_qty
        report["potential_returns"] = potential_returns

        report["critical_issues"]["invalid_quantity"] = corrupt_qty
        if potential_returns > 0:
            report["warnings"]["potential_returns"] = potential_returns

    if "unit_price" in df.columns:
        report["invalid_unit_price"] = _count_invalid_positive_numbers(
            df["unit_price"],
            decimal_separator=decimal_separator,
        )

        report["critical_issues"]["invalid_unit_price"] = (
            report["invalid_unit_price"]
        )

    if "unit_cost" in df.columns:
        report["missing_unit_cost"] = int(missing_masks["unit_cost"].sum())
        report["invalid_unit_cost"] = _count_invalid_non_negative_numbers(
            df["unit_cost"],
            decimal_separator=decimal_separator,
        )
        if report["missing_unit_cost"] > 0:
            report["warnings"]["missing_unit_cost"] = (
                report["missing_unit_cost"]
            )
        if report["invalid_unit_cost"] > 0:
            report["warnings"]["invalid_unit_cost"] = (
                report["invalid_unit_cost"]
            )

    if "cost" in df.columns:
        report["missing_cost"] = int(missing_masks["cost"].sum())
        report["invalid_cost"] = _count_invalid_non_negative_numbers(
            df["cost"],
            decimal_separator=decimal_separator,
        )
        if report["missing_cost"] > 0:
            report["warnings"]["missing_cost"] = report["missing_cost"]
        if report["invalid_cost"] > 0:
            report["warnings"]["invalid_cost"] = report["invalid_cost"]

    if "order_date" in df.columns:
        dates = pd.to_datetime(
            df["order_date"].mask(missing_masks["order_date"]),
            errors="coerce",
            dayfirst=dayfirst,
        )

        invalid_dates = (
            ~missing_masks["order_date"] & dates.isna()
        )

        report["invalid_dates"] = int(invalid_dates.sum())
        report["warnings"]["invalid_dates"] = (
            report["invalid_dates"]
        )

    report["warnings"]["duplicate_rows"] = (
        report["duplicate_rows"]
    )

    return report
