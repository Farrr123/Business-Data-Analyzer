from analyzer.charts import (
    plot_orders_by_payment_method,
    plot_quantity_by_product,
    plot_quantity_by_region,
    plot_revenue_by_payment_method,
    plot_revenue_by_product,
    plot_revenue_by_region,
)
from analyzer.cleaner import clean_data
from analyzer.config import (
    DEFAULT_DATA_FILE,
    DEFAULT_DROP_DUPLICATES,
    DEFAULT_IQR_MULTIPLIER,
    DEFAULT_MISSING_STRATEGY,
    DEFAULT_OUTLIER_ACTION,
    DEFAULT_OUTLIER_COLUMNS,
    DEFAULT_OUTLIER_METHOD,
    DEFAULT_ZSCORE_THRESHOLD,
    EXPORTS_DIR,
)
from analyzer.exporter import export_to_excel
from analyzer.loader import load_data
from analyzer.reporter import (
    print_analysis_summary,
    print_cleaning_report,
    print_quality_report,
)
from analyzer.sales_analysis import analyze_sales
from analyzer.validator import validate_data


def main() -> None:
    file_path = DEFAULT_DATA_FILE

    try:
        df = load_data(file_path)
    except (FileNotFoundError, ValueError, RuntimeError) as error:
        print(f"Error loading data: {error}")
        return

    print("Data loaded successfully!")

    quality_report = validate_data(df)
    print_quality_report(quality_report)

    missing_required_columns = quality_report["critical_issues"][
        "missing_required_columns"
    ]
    if missing_required_columns:
        print("\nCritical data quality issues found: missing required columns!")
        print("Analysis stopped. Please fix the data before continuing.")
        return

    cleaned_df, cleaning_report = clean_data(
        df,
        missing_strategy=DEFAULT_MISSING_STRATEGY,
        outlier_method=DEFAULT_OUTLIER_METHOD,
        outlier_action=DEFAULT_OUTLIER_ACTION,
        iqr_multiplier=DEFAULT_IQR_MULTIPLIER,
        zscore_threshold=DEFAULT_ZSCORE_THRESHOLD,
        outlier_columns=DEFAULT_OUTLIER_COLUMNS,
        drop_duplicates=DEFAULT_DROP_DUPLICATES,
    )
    print_cleaning_report(cleaning_report)

    if cleaned_df.empty:
        print("\nNo valid rows remaining after cleaning!")
        print("Analysis stopped. Please check the input data.")
        return

    results = analyze_sales(cleaned_df)
    print_analysis_summary(results)

    # Invoke the six imported graphics functions.
    plot_revenue_by_product(results)
    plot_quantity_by_product(results)
    plot_revenue_by_region(results)
    plot_quantity_by_region(results)
    plot_revenue_by_payment_method(results)
    plot_orders_by_payment_method(results)

    # Export the results to an Excel file.
    try:
        export_to_excel(results, EXPORTS_DIR / "sales_report.xlsx")
    except OSError as error:
        print(f"Error exporting report: {error}")
        return


if __name__ == "__main__":
    main()
