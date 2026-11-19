import pandas as pd


def analyze_sales(df: pd.DataFrame) -> dict:
    """
    Analyze sales data and return organized business insights.
    """

    required_columns = {"quantity", "unit_price"}
    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    working_df = df.copy()

    try:
        working_df["quantity"] = pd.to_numeric(
            working_df["quantity"], errors="raise"
        )
        working_df["unit_price"] = pd.to_numeric(
            working_df["unit_price"], errors="raise"
        )
    except (ValueError, TypeError) as error:
        raise ValueError("Quantity and unit_price must be numeric.") from error

    working_df["total_sales"] = (
        working_df["quantity"] * working_df["unit_price"]
    )

    results = {
        "total_revenue": working_df["total_sales"].sum(),
        "total_quantity_sold": working_df["quantity"].sum(),
        "total_orders": (
            working_df["order_id"].nunique()
            if "order_id" in working_df.columns
            else len(working_df)
        ),
    }

    group_columns = {
        "by_product": "product",
        "by_region": "region",
        "by_payment_method": "payment_method",
    }

    for result_name, column in group_columns.items():
        if column in working_df.columns:
            grouped = working_df.groupby(column).agg(
                total_quantity_sold=("quantity", "sum"),
                total_revenue=("total_sales", "sum"),
            )

            if result_name == "by_payment_method":
                if "order_id" in working_df.columns:
                    grouped["total_orders"] = (
                        working_df.groupby(column)["order_id"].nunique()
                    )
                else:
                    grouped["total_orders"] = (
                        working_df.groupby(column).size()
                    )

            results[result_name] = grouped.sort_values(
                "total_revenue", ascending=False
            )
        else:
            results[result_name] = pd.DataFrame()

    return results
