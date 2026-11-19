from analyzer.loader import load_data
from analyzer.validator import validate_data
from analyzer.sales_analysis import analyze_sales

from analyzer.charts import (
    plot_revenue_by_product,
    plot_quantity_by_product,
    plot_revenue_by_region,
    plot_quantity_by_region,
    plot_revenue_by_payment_method,
    plot_orders_by_payment_method,
)

from analyzer.exporter import export_to_excel


def main():
    file_path = "data/raw/sales_data.csv"

    df = load_data(file_path)

    print("Data loaded successfully!")
    print(f"Total rows: {len(df)}")
    print(f"Total columns: {len(df.columns)}")

    print("\n===== Data Quality Report =====")

    quality_report = validate_data(df)

    for key, value in quality_report.items():
        print(f"{key}: {value}")

    print("\n===== Sales Analysis =====")

    results = analyze_sales(df)

    print(f"Total Revenue: {results['total_revenue']}")
    print(f"Total Quantity Sold: {results['total_quantity_sold']}")
    print(f"Total Orders: {results['total_orders']}")
    
    # Invoke the six imported graphics functions.
    plot_revenue_by_product(results)
    plot_quantity_by_product(results)
    plot_revenue_by_region(results)
    plot_quantity_by_region(results)
    plot_revenue_by_payment_method(results)
    plot_orders_by_payment_method(results)
    
    # Export the results to an Excel file
    export_to_excel(results, "reports/exports/sales_report.xlsx")
    
if __name__ == "__main__":
    main()