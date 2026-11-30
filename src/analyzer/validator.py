import numpy as np
import pandas as pd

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


def _missing_mask(series: pd.Series) -> pd.Series:
    """Identify actual missing values and empty or whitespace-only strings."""
    blank_strings = series.map(
        lambda value: isinstance(value, str) and not value.strip()
    )

    return series.isna() | blank_strings


def _count_invalid_positive_numbers(series: pd.Series) -> int:
    """Count non-missing values that are non-numeric, non-finite, or <= 0."""
    missing = _missing_mask(series)

    numeric = pd.to_numeric(
        series.mask(missing),
        errors="coerce",
    ).astype("float64")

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


def _count_invalid_non_negative_numbers(series: pd.Series) -> int:
    """Count non-missing values that are non-numeric, non-finite, or < 0."""
    missing = _missing_mask(series)

    numeric = pd.to_numeric(
        series.mask(missing),
        errors="coerce",
    ).astype("float64")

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


def validate_data(df: pd.DataFrame) -> dict:
    """
    Check dataset quality without modifying the original DataFrame.

    Returns a report containing dataset dimensions and data quality issues.

    Raises:
        TypeError: If the input is not a pandas DataFrame.
        ValueError: If the DataFrame contains duplicate column names.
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

    missing_masks = {
        column: _missing_mask(df[column])
        for column in df.columns
    }

    report = {
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "missing_values": {
            column: int(mask.sum())
            for column, mask in missing_masks.items()
        },
        "duplicate_rows": int(df.duplicated().sum()),
        "duplicate_order_ids": 0,
        "invalid_quantity": 0,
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

    if "quantity" in df.columns:
        report["invalid_quantity"] = (
            _count_invalid_positive_numbers(df["quantity"])
        )

        report["critical_issues"]["invalid_quantity"] = (
            report["invalid_quantity"]
        )

    if "unit_price" in df.columns:
        report["invalid_unit_price"] = (
            _count_invalid_positive_numbers(df["unit_price"])
        )

        report["critical_issues"]["invalid_unit_price"] = (
            report["invalid_unit_price"]
        )

    if "unit_cost" in df.columns:
        report["missing_unit_cost"] = int(missing_masks["unit_cost"].sum())
        report["invalid_unit_cost"] = (
            _count_invalid_non_negative_numbers(df["unit_cost"])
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
        report["invalid_cost"] = (
            _count_invalid_non_negative_numbers(df["cost"])
        )
        if report["missing_cost"] > 0:
            report["warnings"]["missing_cost"] = report["missing_cost"]
        if report["invalid_cost"] > 0:
            report["warnings"]["invalid_cost"] = report["invalid_cost"]

    if "order_date" in df.columns:
        dates = pd.to_datetime(
            df["order_date"].mask(missing_masks["order_date"]),
            errors="coerce",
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
