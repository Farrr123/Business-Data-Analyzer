<div align="center">

# Business Data Analyzer

**Local-First, Cross-Platform Sales & Financial Analytics Suite (Desktop GUI + Headless CLI)**

![Version](https://img.shields.io/badge/version-1.0.0-1B2A4A?style=flat-square)
![Python](https://img.shields.io/badge/python-3.12%2B-2E6B9E?style=flat-square&logo=python&logoColor=white)
![UI](https://img.shields.io/badge/UI-PySide6%20(Qt6)-1E8449?style=flat-square)
![Tests](https://img.shields.io/badge/tests-152%20passed-1E8449?style=flat-square)
![Code Style](https://img.shields.io/badge/linter-ruff-2E6B9E?style=flat-square)
![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-555555?style=flat-square)

*Turn raw, messy CSV & Excel sales exports into validated financial KPIs, Pareto ABC insights, interactive charts, and print-ready executive Excel workbooks — 100% locally and privately.*

</div>

---

## Visual Showcase

> **Calm, Apple-Inspired Desktop Workspace** — Built with pure `PySide6` + custom QSS design tokens and minimalist SVG iconography (zero GPLv3 widget dependencies).

| Executive Insights & Pareto ABC | Smart Import & Column Mapping |
| :---: | :---: |
| ![Executive Insights](docs/screenshots/insights_overview.png) | ![Import and Mapping](docs/screenshots/import_map.png) |

| Data Quality & Statistical Safeguards | One-Click Export Center & Excel Report |
| :---: | :---: |
| ![Quality and Cleaning](docs/screenshots/quality_clean.png) | ![Export Center](docs/screenshots/export_center.png) |

---

## Why Business Data Analyzer?

Real-world business spreadsheets are rarely clean: they arrive with Arabic/English headers, Windows `cp1256` encoding, formatted currency strings (`"1,500.50 EGP"`), `DD/MM/YYYY` dates, missing unit costs, multi-line invoices, negative-quantity returns, and even formula-injection payloads.

**Business Data Analyzer** solves this with a strict separation between a **stateless, accounting-grade analytics engine** and a **calm, non-blocking Desktop MVP** — ensuring raw source files are never mutated and financial figures are never silently distorted.

---

## Key Capabilities

### 1. Desktop Application (`PySide6`)
* **4-Step Linear Workflow:** `Import & Map` → `Quality & Clean` → `Insights` → `Export`.
* **Non-Blocking Architecture:** Heavy ingestion, cleaning, analysis, and Excel/chart exports run on background `QThread` workers with live progress feedback and graceful `closeEvent()` shutdown.
* **Smart Column Auto-Mapper:** Automatically detects and maps both **English** and **Arabic** business headers (e.g., `الصنف`, `الكمية`, `سعر الوحدة`, `سعر التكلفة`, `المحافظة`, `طريقة الدفع`, `رقم الفاتورة`) with inline duplicate-column and non-numeric type guards.
* **High-Performance Tables & UX Safety:** `QAbstractTableModel` preview & breakdown views with instant multi-column search (`QSortFilterProxyModel`), sortable columns, `NoScrollComboBox` (prevents accidental wheel-scroll edits), and `QSettings` session persistence.

### 2. Accounting-Grade Financial Engine
* **Strict Known-Cost Basis:** Missing or invalid `unit_cost` values are **never** silently treated as `0.00`. Profit and margin KPIs are computed strictly on known-cost records, displaying `N/A` when unavailable alongside transparent **Record Coverage %** and **Revenue Coverage %** banners.
* **Multi-Line Invoice & Return Integrity:** Distinguishes exact duplicate rows from legitimate multi-line invoices (`order_id`), tracks `Unlinked Revenue`, and quarantines negative-quantity rows as **Potential Returns** instead of corrupting sales totals.
* **Pareto ABC & Growth Analytics:** Automatic `A / B / C` revenue classification (`A`: top 80%, `B`: next 15%, `C`: remaining 5%), period-over-period growth (with optional calendar gap filling), and geometric mean period growth.

### 3. Statistical Data Cleaning
* **Missing Value Policies:** `drop`, `median`, or `mean` (with per-product imputation and global fallback warnings).
* **Outlier Detection:** `IQR`, `MAD` (Modified Z-Score with zero-MAD safeguard), and `Z-Score` in both **`global`** and **`grouped`** modes (`flag`, `cap`, or `remove`).
* **International File Ingestion:** Supports `.csv`, `.xlsx`, and `.xls` with automatic `UTF-8-SIG` → `cp1256` encoding fallback, delimiter detection, European decimal support, and `dayfirst` (`DD/MM/YYYY`) date parsing.

### 4. Print-Ready Executive Excel & Chart Export
* **5-Sheet Styled Workbook:** `Summary` (1-page landscape executive dashboard), `By Product` (Pareto ABC + Revenue vs. Profit chart), `By Region` (descending horizontal bar chart), `By Payment Method`, and `Financial KPIs` (`ISNUMBER`-guarded conditional formatting).
* **Security Built-In:** All exported text cells are sanitized against **Excel Formula Injection** (`=`, `+`, `-`, `@`).
* **300-DPI Charts:** Thread-safe object-oriented Matplotlib rendering (`FigureCanvasAgg`) for both embedded GUI charts and standalone PNG exports.

---

## Architecture Overview

```text
Business-Data-Analyzer/
├── gui.py                         # Desktop application launcher (PySide6)
├── main.py                        # Headless CLI entry point
├── pyproject.toml                 # Package metadata, dependencies & scripts
├── src/analyzer/
│   ├── __init__.py                # Public API & single-source __version__ (1.0.0)
│   ├── config.py                  # Cross-platform writable paths & defaults
│   ├── models.py                  # AnalysisConfig & PipelineResult dataclasses
│   ├── pipeline.py                # Stateless end-to-end orchestration (BytesIO-ready)
│   ├── loader.py                  # CSV/Excel ingestion (UTF-8 / cp1256 fallback)
│   ├── validator.py               # Pre-cleaning data quality diagnostics
│   ├── cleaner.py                 # Imputation, deduplication, return quarantine & outliers
│   ├── metrics.py                 # Known-cost KPIs, coverage & period growth
│   ├── sales_analysis.py          # Aggregations, AOV & product profitability
│   ├── charts.py                  # Thread-safe Matplotlib 300-DPI chart engine
│   ├── reporter.py                # Structured terminal summary formatter
│   ├── cli.py                     # Installable CLI argument parser
│   ├── excel/                     # Modular OpenPyXL workbook & print-layout builders
│   └── ui/                        # Pure PySide6 Desktop MVP (theme, icons, workers, pages)
├── scripts/
│   ├── inspect_data.py            # Quick dataset inspection utility
│   └── render_excel_preview.py    # Linux LibreOffice + pdftoppm visual QA renderer
└── tests/                         # 152 automated unit, integration, Arabic E2E & GUI tests
```

---

## Quick Start (Windows, Linux & macOS)

### 1. Clone & Create Virtual Environment

```bash
git clone https://github.com/Farrr123/Business-Data-Analyzer.git
cd Business-Data-Analyzer
python -m venv .venv
```

Activate the environment:
* **Linux / macOS:** `source .venv/bin/activate`
* **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`

### 2. Install Dependencies

```bash
# Core engine + Desktop GUI (PySide6)
pip install -e ".[gui]"

# Or install directly from requirements.txt
pip install -r requirements.txt
```

*(For headless server/CLI-only deployments without Qt: `pip install -e .`)*

### 3. Launch the Application

**Desktop GUI:**
```bash
python gui.py
```

**Headless CLI:**
```bash
# Run on the bundled sample dataset
python main.py

# Run on a custom file with explicit options
python main.py --input path/to/sales.csv --currency SAR --outlier-method mad --dayfirst
```

---

## Quality Assurance & Testing

The repository is verified with **152 automated tests**, zero `ruff` lint errors, and a strict **Qt Runtime Warning Gate** (`qInstallMessageHandler`) that fails tests on unexpected Qt warnings.

```bash
# Run the full test suite (headless-safe on Linux/CI)
QT_QPA_PLATFORM=offscreen pytest -v

# On Windows PowerShell
$env:QT_QPA_PLATFORM="offscreen"; pytest -v

# Run linter
ruff check .

# Optional: Render Excel workbook pages to PNG for visual QA (Linux with LibreOffice + poppler)
python scripts/render_excel_preview.py --input reports/exports/sales_report.xlsx --output-dir reports/preview
```

### Verified Scenarios
* Clean & minimal 3-column datasets (`product`, `quantity`, `unit_price`) with all-missing optional columns.
* Hostile dirty Arabic `cp1256` CSVs (Arabic headers, formatted currency, `DD/MM/YYYY` dates, partial costs, negative-quantity returns, exact duplicates vs. multi-line invoices, and formula-injection payloads).
* Cross-platform writable export path fallback (`Documents/BusinessDataAnalyzer` for read-only/frozen installs).
* LibreOffice PDF/PNG visual verification confirming zero `###` clipping, zero page-split charts, and clean print pagination.

---

<div align="center">
  <sub>Built with precision in Python & PySide6 · Local-first & Private</sub>
</div>