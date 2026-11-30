"""Backward-compatible facade for Excel workbook report export."""

from pathlib import Path
from typing import BinaryIO

from analyzer.config import DEFAULT_DATA_FILE, EXPORTS_DIR
from analyzer.excel.workbook import export_to_excel as _export_to_excel


def export_to_excel(
    results: dict,
    output_path: str | Path | BinaryIO,
    *,
    currency_symbol: str = "EGP",
    metadata: dict | None = None,
    cleaning_report: dict | None = None,
) -> Path | None:
    """Export sales and financial analysis results to a formatted Excel workbook."""
    return _export_to_excel(
        results,
        output_path,
        currency_symbol=currency_symbol,
        metadata=metadata,
        cleaning_report=cleaning_report,
    )


__all__ = ["export_to_excel"]


if __name__ == "__main__":
    from analyzer.loader import load_data
    from analyzer.sales_analysis import analyze_sales

    df = load_data(DEFAULT_DATA_FILE)
    analysis_results = analyze_sales(df)

    export_to_excel(
        analysis_results,
        EXPORTS_DIR / "sales_report.xlsx",
    )
