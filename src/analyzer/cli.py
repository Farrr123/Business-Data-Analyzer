"""Installable console CLI entry point (`business-data-analyzer`)."""

import argparse
import sys
from pathlib import Path

from analyzer import __version__
from analyzer.config import (
    CHARTS_DIR,
    DEFAULT_DATA_FILE,
    DEFAULT_DAYFIRST,
    DEFAULT_DECIMAL_SEPARATOR,
    DEFAULT_GROWTH_FREQ,
    DEFAULT_OUTLIER_GROUP_BY,
    DEFAULT_OUTLIER_METHOD,
    DEFAULT_OUTLIER_MODE,
    EXPORTS_DIR,
)
from analyzer.models import AnalysisConfig
from analyzer.pipeline import run_pipeline
from analyzer.reporter import (
    print_analysis_summary,
    print_cleaning_report,
    print_quality_report,
)


def parse_sheet_name(value: str) -> int | str:
    """Convert numeric sheet indices to int while preserving string sheet names."""
    return int(value) if value.isdigit() else value


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="business-data-analyzer",
        description="Validate, clean, analyze, and report business sales data.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_DATA_FILE,
        help="Path to the input CSV or Excel file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=EXPORTS_DIR / "sales_report.xlsx",
        help="Destination path for the exported Excel workbook.",
    )
    parser.add_argument(
        "--charts-dir",
        type=Path,
        default=CHARTS_DIR,
        help="Destination directory for generated PNG charts.",
    )
    parser.add_argument(
        "--no-charts",
        action="store_true",
        help="Skip PNG chart generation.",
    )
    parser.add_argument(
        "--no-excel",
        action="store_true",
        help="Skip Excel report export.",
    )
    parser.add_argument(
        "--freq",
        default=DEFAULT_GROWTH_FREQ,
        help="Growth aggregation frequency (D, W, M/ME, Q, Y, or auto).",
    )
    parser.add_argument(
        "--encoding",
        default=None,
        help="Explicit CSV character encoding (e.g., utf-8-sig, cp1256, latin-1).",
    )
    parser.add_argument(
        "--sheet-name",
        type=parse_sheet_name,
        default=0,
        help="Excel worksheet name or 0-based index (default: 0).",
    )
    parser.add_argument(
        "--dayfirst",
        action="store_true",
        default=DEFAULT_DAYFIRST,
        help="Parse ambiguous dates with day first (DD/MM/YYYY).",
    )
    parser.add_argument(
        "--decimal-separator",
        choices=[".", ","],
        default=DEFAULT_DECIMAL_SEPARATOR,
        help="Decimal separator used in formatted numeric strings.",
    )
    parser.add_argument(
        "--outlier-method",
        choices=["iqr", "zscore", "mad"],
        default=DEFAULT_OUTLIER_METHOD,
        help="Statistical outlier detection method.",
    )
    parser.add_argument(
        "--outlier-mode",
        choices=["global", "grouped"],
        default=DEFAULT_OUTLIER_MODE,
        help="Outlier detection scope ('global' or 'grouped').",
    )
    parser.add_argument(
        "--outlier-group-by",
        default=DEFAULT_OUTLIER_GROUP_BY,
        help="Grouping column when --outlier-mode=grouped.",
    )
    parser.add_argument(
        "--currency",
        default="EGP",
        help="Currency symbol displayed in reports (default: EGP).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the Business Data Analyzer CLI and return an exit code."""
    parser = build_parser()
    args = parser.parse_args([] if argv is None else argv)

    config = AnalysisConfig(
        encoding=args.encoding,
        sheet_name=args.sheet_name,
        decimal_separator=args.decimal_separator,
        dayfirst=args.dayfirst,
        outlier_method=args.outlier_method,
        outlier_mode=args.outlier_mode,
        outlier_group_by=args.outlier_group_by,
        growth_freq=args.freq,
        currency_symbol=args.currency,
        generate_charts=not args.no_charts,
        export_excel=not args.no_excel,
    )

    try:
        result = run_pipeline(
            args.input,
            config=config,
            excel_output_path=None if args.no_excel else args.output,
            charts_output_dir=None if args.no_charts else args.charts_dir,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as error:
        print(f"Error loading data: {error}")
        return 1
    except OSError as error:
        print(f"Error exporting report: {error}")
        return 1

    print("Data loaded successfully!")
    print_quality_report(result.quality_report)

    if result.status == "stopped_missing_columns":
        print("\nCritical data quality issues found: missing required columns!")
        print("Analysis stopped. Please fix the data before continuing.")
        return 1

    if result.cleaning_report is not None:
        print_cleaning_report(result.cleaning_report)

    if result.status == "stopped_empty_after_cleaning":
        print("\nNo valid rows remaining after cleaning!")
        print("Analysis stopped. Please check the input data.")
        return 1

    if result.analysis_results is not None:
        print_analysis_summary(result.analysis_results)

    return 0


def console_main() -> int:
    """Entry point invoked by `[project.scripts]` passing `sys.argv[1:]`."""
    return main(sys.argv[1:])
