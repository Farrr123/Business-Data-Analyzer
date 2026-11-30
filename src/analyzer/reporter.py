"""Console reporting utilities for quality, cleaning, and financial summaries."""

import pandas as pd


def _format_currency(value: float | None) -> str:
    """Format a currency float or return 'N/A' when missing."""
    if value is None or pd.isna(value):
        return "N/A"
    return f"{float(value):,.2f}"


def _format_percent(value: float | None) -> str:
    """Format a percentage float or return 'N/A' when missing."""
    if value is None or pd.isna(value):
        return "N/A"
    return f"{float(value):.2f}%"


def print_quality_report(quality_report: dict) -> None:
    """Print the data quality validation report in a readable format."""
    print("\n===== Data Quality Report =====")
    print(f"Total rows: {quality_report['total_rows']}")
    print(f"Total columns: {quality_report['total_columns']}")

    critical_issues = quality_report["critical_issues"]
    if any(critical_issues.values()):
        print("\nCritical Data Quality Issues:")
        for issue, details in critical_issues.items():
            if details:
                readable_issue = issue.replace("_", " ").capitalize()
                print(f"- {readable_issue}: {details}")

    warnings = quality_report["warnings"]
    if any(warnings.values()):
        print("\nData Quality Warnings:")
        for issue, details in warnings.items():
            if details:
                readable_issue = issue.replace("_", " ").capitalize()
                print(f"- {readable_issue}: {details}")


def print_cleaning_report(cleaning_report: dict) -> None:
    """Print a concise summary of cleaning and outlier detection actions."""
    print("\n===== Data Cleaning Report =====")
    print(f"Initial rows: {cleaning_report['initial_rows']}")
    print(f"Final rows: {cleaning_report['final_rows']}")
    print(f"Rows removed: {cleaning_report['rows_removed']}")
    print(f"Missing strategy: {cleaning_report['missing_strategy']}")
    print(
        f"Outlier handling: {cleaning_report['outlier_method'].upper()} "
        f"({cleaning_report['outlier_action']})"
    )

    if cleaning_report.get("invalid_values_handled"):
        print(
            f"Invalid values handled: "
            f"{cleaning_report['invalid_values_handled']}"
        )

    if cleaning_report.get("missing_cost_values"):
        print(
            f"Missing cost values preserved (NaN): "
            f"{cleaning_report['missing_cost_values']}"
        )

    if cleaning_report.get("imputed_values"):
        print(f"Imputed values: {cleaning_report['imputed_values']}")

    if cleaning_report.get("duplicates_removed"):
        print(f"Duplicates removed: {cleaning_report['duplicates_removed']}")

    if cleaning_report.get("potential_returns_count"):
        print(
            f"Potential returns quarantined: "
            f"{cleaning_report['potential_returns_count']}"
        )
    if cleaning_report.get("potential_returns_warning"):
        print(cleaning_report["potential_returns_warning"])

    print(f"Outlier rows detected: {cleaning_report['total_outlier_rows']}")


def print_product_profitability_table(by_product: pd.DataFrame) -> None:
    """Print product-level profitability metrics calculated on known-cost records."""
    if (
        not isinstance(by_product, pd.DataFrame)
        or by_product.empty
        or "known_revenue" not in by_product.columns
    ):
        return

    print("\n===== Product Profitability (Known-Cost Basis) =====")
    header = (
        f"{'Product':<16} {'Total Rev':>12} {'Known Rev':>12} "
        f"{'Known Cost':>12} {'Known Profit':>13} {'Margin':>9} "
        f"{'Rec Cov':>9} {'Rev Cov':>9}"
    )
    print(header)
    print("-" * len(header))

    for product_name, row in by_product.iterrows():
        print(
            f"{product_name!s:<16} "
            f"{_format_currency(row['total_revenue']):>12} "
            f"{_format_currency(row['known_revenue']):>12} "
            f"{_format_currency(row['known_cost']):>12} "
            f"{_format_currency(row['known_profit']):>13} "
            f"{_format_percent(row['known_profit_margin_pct']):>9} "
            f"{_format_percent(row['record_coverage_pct']):>9} "
            f"{_format_percent(row['revenue_coverage_pct']):>9}"
        )


def print_analysis_summary(results: dict) -> None:
    """Print core financial KPIs, cost coverage warnings, and growth summary."""
    print("\n===== Sales & Financial Analysis =====")
    print(f"Total Revenue: {results['total_revenue']:,.2f}")

    financial_kpis = results.get("financial_kpis") or {}
    has_cost_column = results.get(
        "has_cost_column",
        financial_kpis.get(
            "has_cost_column",
            results.get("total_cost") is not None,
        ),
    )

    if has_cost_column:
        known_revenue = results.get(
            "known_revenue",
            financial_kpis.get("known_revenue"),
        )
        known_cost = results.get(
            "known_cost",
            results.get("total_cost"),
        )
        known_profit = results.get(
            "known_profit",
            results.get("net_profit"),
        )
        known_margin = results.get(
            "known_profit_margin_pct",
            results.get("profit_margin_pct"),
        )
        record_coverage = results.get(
            "record_coverage_pct",
            financial_kpis.get("record_coverage_pct"),
        )
        revenue_coverage = results.get(
            "revenue_coverage_pct",
            financial_kpis.get("revenue_coverage_pct"),
        )
        missing_cost_records = results.get(
            "missing_cost_records",
            financial_kpis.get("missing_cost_records", 0),
        )
        invalid_cost_records = results.get(
            "invalid_cost_records",
            financial_kpis.get("invalid_cost_records", 0),
        )
        cost_warning = results.get(
            "cost_warning",
            financial_kpis.get("cost_warning"),
        )

        print(f"Known Revenue: {_format_currency(known_revenue)}")
        print(f"Known Cost: {_format_currency(known_cost)}")
        print(f"Known Profit: {_format_currency(known_profit)}")
        print(f"Known Profit Margin: {_format_percent(known_margin)}")
        print(f"Record Coverage: {_format_percent(record_coverage)}")
        print(f"Revenue Coverage: {_format_percent(revenue_coverage)}")
        print(f"Missing Cost Records: {missing_cost_records}")
        print(f"Invalid Cost Records: {invalid_cost_records}")

        if cost_warning:
            print(f"\n{cost_warning}")

    print(f"Total Quantity Sold: {results['total_quantity_sold']:,.0f}")
    print(f"Total Orders: {results['total_orders']}")

    aov = results.get("average_order_value")
    if aov is not None:
        print(f"Average Order Value: {aov:,.2f}")

    missing_order_ids = results.get("missing_order_id_records", 0)
    unlinked_rev = results.get(
        "unlinked_revenue",
        financial_kpis.get("unlinked_revenue", 0.0),
    )
    if missing_order_ids:
        print(f"Missing Order ID Records: {missing_order_ids}")
    if unlinked_rev:
        print(f"Unlinked Revenue: {_format_currency(unlinked_rev)}")

    growth = results.get("growth_rates") or {}
    if growth.get("periods_count", 0) >= 2:
        overall_rev = growth.get("overall_revenue_growth_pct")
        avg_rev = growth.get("average_period_revenue_growth_pct")
        if overall_rev is not None:
            print(f"Overall Revenue Growth: {overall_rev:.2f}%")
        if avg_rev is not None:
            print(f"Avg Period Revenue Growth: {avg_rev:.2f}%")

    if has_cost_column and "by_product" in results:
        print_product_profitability_table(results["by_product"])
