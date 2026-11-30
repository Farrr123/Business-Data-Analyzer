# Business Data Analyzer

A modular Python tool for validating, cleaning, analyzing, and reporting business sales and financial performance using **NumPy**, **pandas**, **matplotlib**, and **openpyxl**.

## Architecture

- `src/analyzer/config.py`: Project paths and configurable cleaning/outlier/growth defaults (`IQR` / `Z-Score`, `flag` / `cap` / `remove`, `drop` / `median` / `mean`).
- `src/analyzer/loader.py`: Loads `.csv`, `.xlsx`, and `.xls` files.
- `src/analyzer/validator.py`: Non-mutating data quality audit (`critical_issues` and `warnings`).
- `src/analyzer/cleaner.py`: Safe data cleaning for missing (`NaN`/blank) and invalid values plus NumPy-based outlier detection (`IQR` & `Z-Score`).
- `src/analyzer/metrics.py`: Vectorized NumPy calculations for financial KPIs (total revenue, total cost, net profit, profit margin, AOV), period-over-period growth rates, and descriptive statistics.
- `src/analyzer/sales_analysis.py`: Orchestrates financial KPIs, growth metrics, descriptive statistics, and grouped sales/profitability breakdowns.
- `src/analyzer/reporter.py`: Formatted console reporting for quality, cleaning, and analysis summaries.
- `src/analyzer/charts.py`: Generates PNG charts into `reports/charts/`.
- `src/analyzer/exporter.py`: Exports a formatted Excel workbook (`Summary` dashboard, detail tables, and `Financial KPIs` sheet) into `reports/exports/sales_report.xlsx`.
- `main.py`: End-to-end pipeline entry point.

## Sample Data Note

The `unit_cost` values in `data/raw/sales_data.csv` are **synthetic sample values** provided strictly for demonstration and testing; they do not represent real accounting costs.

Missing or invalid cost entries (`NaN`, non-numeric, negative, or `±inf`) are preserved as `NaN` (never treated as zero and never silently imputed or dropped), while legitimate `0` costs are kept. Profit and profit margin are computed exclusively on records with valid known costs (`Known Profit / Known Revenue`) alongside Record Coverage and Revenue Coverage metrics and partial-data warnings.

## Running

```bash
/home/fady_hany/.venvs/business-data-analyzer/bin/python main.py
```
## Generated Reports

Running the pipeline generates the following outputs:

- `reports/exports/sales_report.xlsx`: A formatted Excel workbook containing:
  - `Summary`: Main dashboard and key business metrics.
  - `By Product`: Product-level sales and profitability analysis.
  - `By Region`: Regional sales and profitability analysis.
  - `By Payment Method`: Payment-method breakdown.
  - `Financial KPIs`: Financial metrics, cost coverage, and profitability.
- `reports/charts/`: Generated PNG charts.

These files are generated locally and excluded from Git. Run `main.py` to regenerate them.

## Testing

```bash
/home/fady_hany/.venvs/business-data-analyzer/bin/python -m pytest
```
