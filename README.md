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

## Running

```bash
/home/fady_hany/.venvs/business-data-analyzer/bin/python main.py
```

## Testing

```bash
/home/fady_hany/.venvs/business-data-analyzer/bin/python -m pytest
```
