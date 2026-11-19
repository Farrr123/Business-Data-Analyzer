
import pandas as pd


def validate_data(df: pd.DataFrame) -> dict:
    """
    Check dataset quality without modifying the original DataFrame.

    Returns a report containing dataset dimensions and data quality issues.
    """

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    report = {
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "missing_values": df.isnull().sum().to_dict(),
        "duplicate_rows": int(df.duplicated().sum()),
        "duplicate_order_ids": 0,
        "invalid_quantity": 0,
        "invalid_unit_price": 0,
        "invalid_dates": 0,
    }

    if "order_id" in df.columns:
        report["duplicate_order_ids"] = int(
            df["order_id"].duplicated().sum()
        )

    if "quantity" in df.columns:
        quantity = pd.to_numeric(df["quantity"], errors="coerce")
        valid_check = df["quantity"].notna()

        report["invalid_quantity"] = int(
            (valid_check & (quantity.isna() | (quantity <= 0))).sum()
        )

    if "unit_price" in df.columns:
        unit_price = pd.to_numeric(df["unit_price"], errors="coerce")
        valid_check = df["unit_price"].notna()

        report["invalid_unit_price"] = int(
            (valid_check & (unit_price.isna() | (unit_price <= 0))).sum()
        )

    if "order_date" in df.columns:
        dates = pd.to_datetime(df["order_date"], errors="coerce")
        valid_check = df["order_date"].notna()

        report["invalid_dates"] = int(
            (valid_check & dates.isna()).sum()
        )

    return report
