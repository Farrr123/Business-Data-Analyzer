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
- `src/analyzer/models.py`: Typed `AnalysisConfig` and `PipelineResult` dataclasses.
- `src/analyzer/pipeline.py`: Reusable stateless `run_pipeline()` orchestrator for CLI, Desktop GUI, and API callers.
- `src/analyzer/charts.py`: Thread-safe OO Matplotlib (`FigureCanvasAgg`) PNG chart generation.
- `src/analyzer/excel/`: Modular Excel Design System (`styles.py`, `security.py`, `layout.py`, `dashboard.py`, `detail_sheets.py`, `financial_sheet.py`, `workbook.py`) with Formula Injection protection, dynamic `TableBounds`, and Linux-safe column sizing.
- `src/analyzer/exporter.py`: Backward-compatible facade for Excel export (`Path` or `BinaryIO` streams).
- `main.py`: Thin `argparse` CLI wrapper (`--input`, `--output`, `--currency`, `--freq`, `--outlier-mode`, etc.).

## Sample Data Note

The `unit_cost` values in `data/raw/sales_data.csv` are **synthetic sample values** provided strictly for demonstration and testing; they do not represent real accounting costs.

Missing or invalid cost entries (`NaN`, non-numeric, negative, or `±inf`) are preserved as `NaN` (never treated as zero and never silently imputed or dropped), while legitimate `0` costs are kept. Profit and profit margin are computed exclusively on records with valid known costs (`Known Profit / Known Revenue`) alongside Record Coverage and Revenue Coverage metrics and partial-data warnings.

## Running

```bash
/home/fady_hany/.venvs/business-data-analyzer/bin/python main.py
```
## Generated Reports

Running the pipeline generates the following outputs:

- `reports/exports/sales_report.xlsx`: A formatted Excel workbook containing 5 sheets (Landscape, fit-to-1-page-wide):
  - `Summary`: Executive dashboard with 3 core KPI cards, deterministic Executive Insights, 3 dynamically linked charts, and a Report Metadata & Data Quality footer.
  - `By Product`: Product sales breakdown with `Revenue Share %`, `ABC Class` (`A <= 80%`, `B <= 95%`, `C > 95%` cumulative revenue), Excel Table, and a Revenue vs. Known Profit (or Revenue Share %) chart.
  - `By Region`: Regional sales breakdown with `Revenue Share %`, Excel Table, and a sorted horizontal bar chart.
  - `By Payment Method`: Payment channel breakdown with `Total Orders`, `Revenue Share %`, Excel Table, and a Revenue by Payment Method chart.
  - `Financial KPIs`: Hybrid executive financial sheet with 5 KPI cards, wrapped cost-coverage status/warning banner, Financial Overview metrics, Period-over-Period Growth Table (with `ISNUMBER()`-guarded conditional formatting), and Product Profitability Table (known-cost basis with `N/A` integrity).
- `reports/charts/`: Generated PNG charts.

These files are generated locally and excluded from Git. Run `main.py` to regenerate them.

## Testing

```bash
/home/fady_hany/.venvs/business-data-analyzer/bin/python -m pytest
```
