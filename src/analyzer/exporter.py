from pathlib import Path

import pandas as pd

from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

def export_to_excel(results, filename):
    filename = Path(filename)
    filename.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(filename, engine="openpyxl") as writer:
        results["by_product"].reset_index().to_excel(
            writer,
            sheet_name="By Product",
            index=False
        )

        results["by_region"].reset_index().to_excel(
            writer,
            sheet_name="By Region",
            index=False
        )

        results["by_payment_method"].reset_index().to_excel(
            writer,
            sheet_name="By Payment Method",
            index=False
        )

        # Summary table for total revenue and total quantity sold and total orders
        summary_data = pd.DataFrame({
            "Metric": [
                "Total Revenue",
                "Total Quantity Sold",
                "Total Orders"
            ],
            "Value": [
                results["total_revenue"],
                results["total_quantity_sold"],
                results["total_orders"]
            ]
        })
        summary_data.to_excel(
            writer,
            sheet_name="Summary",
            index=False
        )
        
        for sheet in writer.sheets.values():
            # Adjust column widths based on content
            for column_cells in sheet.columns:
                max_length = max(len(str(cell.value or "")) for cell in column_cells)
                adjusted_width = max_length + 4
                sheet.column_dimensions[
                    get_column_letter(column_cells[0].column)
                ].width = adjusted_width
            
            # Apply formatting to header row
            for cell in sheet[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(
                                        fill_type="solid",
                                        fgColor="FF1F4E78"
                                                        )
                
            
            # Freeze header row
            sheet.freeze_panes = "A2"
            
            # Apply center alignment to all cells
            for row in sheet.iter_rows():
                            for cell in row:
                                cell.alignment = Alignment(
                                                            horizontal="center",
                                                            vertical="center"
                                                        )
            
            # Apply number formatting to the total revenue column in all sheets
            for cell in sheet[1]:
                if cell.value == "total_revenue":
                    column_index = cell.column
                    for row in sheet.iter_rows(
                        min_row=2,
                        min_col=column_index,
                        max_col=column_index,
                    ):
                        for value_cell in row:
                            value_cell.number_format = '#,##0.00 "EGP"'
            # Apply number formatting to the total revenue column in the summary sheet
            if sheet.title == "Summary":
                for cell in sheet[1]:
                    if cell.value == "Value":
                        column_index = cell.column
                        for row in sheet.iter_rows(
                            min_row=2,
                            min_col=column_index,
                            max_col=column_index,
                        ):
                            for value_cell in row:
                                if value_cell.row == 2:  # Total Revenue row
                                    value_cell.number_format = '#,##0.00 "EGP"'
                                else:
                                    value_cell.number_format = '#,##0'

if __name__ == "__main__":
    from analyzer.loader import load_data
    from analyzer.sales_analysis import analyze_sales

    df = load_data("data/raw/sales_data.csv")
    results = analyze_sales(df)

    export_to_excel(
        results,
        "reports/exports/sales_report.xlsx"
    )