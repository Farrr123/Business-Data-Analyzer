
from openpyxl import load_workbook

from analyzer.exporter import export_to_excel
from analyzer.sales_analysis import analyze_sales


def test_export_to_excel_creates_report(sample_sales_df, tmp_path):
    results = analyze_sales(sample_sales_df)

    output_file = tmp_path / "sales_report.xlsx"
    export_to_excel(results, output_file)

    assert output_file.exists()

    workbook = load_workbook(output_file)

    expected_sheets = [
        "By Product",
        "By Region",
        "By Payment Method",
        "Summary",
    ]

    assert workbook.sheetnames == expected_sheets

    # Check header formatting
    for sheet_name in expected_sheets:
        sheet = workbook[sheet_name]

        for cell in sheet[1]:
            assert cell.font.bold is True
            assert cell.fill.fgColor.rgb == "FF1F4E78"

    # Check Summary number formatting
    summary_sheet = workbook["Summary"]

    for row in summary_sheet.iter_rows(min_row=2, values_only=False):
        metric = row[0].value
        value_cell = row[1]

        if metric == "Total Revenue":
            assert value_cell.number_format == '#,##0.00 "EGP"'
        else:
            assert value_cell.number_format == '#,##0'

    # Check product revenue
    by_product_sheet = workbook["By Product"]

    laptop_revenue = None
    product_revenues = []

    for row in by_product_sheet.iter_rows(min_row=2, values_only=True):
        product, _, total_revenue = row

        product_revenues.append(total_revenue)

        if product == "Laptop":
            laptop_revenue = total_revenue

    assert laptop_revenue == 2000
    assert max(product_revenues) == 2000

    # Check total revenue in Summary
    total_revenue_summary = None

    for row in summary_sheet.iter_rows(min_row=2, values_only=True):
        metric, value = row

        if metric == "Total Revenue":
            total_revenue_summary = value
            break

    assert total_revenue_summary == 3100

    workbook.close()
