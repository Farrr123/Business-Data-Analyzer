"""Console reporting utilities for quality, cleaning, and financial summaries."""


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

    if cleaning_report.get("imputed_values"):
        print(f"Imputed values: {cleaning_report['imputed_values']}")

    if cleaning_report.get("duplicates_removed"):
        print(f"Duplicates removed: {cleaning_report['duplicates_removed']}")

    print(f"Outlier rows detected: {cleaning_report['total_outlier_rows']}")


def print_analysis_summary(results: dict) -> None:
    """Print core financial KPIs and growth rate summary."""
    print("\n===== Sales & Financial Analysis =====")
    print(f"Total Revenue: {results['total_revenue']:,.2f}")

    total_cost = results.get("total_cost")
    net_profit = results.get("net_profit")
    profit_margin_pct = results.get("profit_margin_pct")

    if total_cost is not None and net_profit is not None:
        print(f"Total Cost: {total_cost:,.2f}")
        print(f"Net Profit: {net_profit:,.2f}")
        if profit_margin_pct is not None:
            print(f"Profit Margin: {profit_margin_pct:.2f}%")
        else:
            print("Profit Margin: N/A")

    print(f"Total Quantity Sold: {results['total_quantity_sold']:,.0f}")
    print(f"Total Orders: {results['total_orders']}")

    aov = results.get("average_order_value")
    if aov is not None:
        print(f"Average Order Value: {aov:,.2f}")

    growth = results.get("growth_rates") or {}
    if growth.get("periods_count", 0) >= 2:
        overall_rev = growth.get("overall_revenue_growth_pct")
        avg_rev = growth.get("average_period_revenue_growth_pct")
        if overall_rev is not None:
            print(f"Overall Revenue Growth: {overall_rev:.2f}%")
        if avg_rev is not None:
            print(f"Avg Period Revenue Growth: {avg_rev:.2f}%")
