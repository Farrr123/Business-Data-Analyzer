"""Workbook assembly and export orchestration supporting paths and BinaryIO streams."""

from pathlib import Path
from typing import BinaryIO

from openpyxl import Workbook

from analyzer.excel.dashboard import build_summary_dashboard
from analyzer.excel.detail_sheets import (
    build_by_payment_method_sheet,
    build_by_product_sheet,
    build_by_region_sheet,
)
from analyzer.excel.financial_sheet import build_financial_kpis_sheet

SHEET_ORDER = [
    "Summary",
    "By Product",
    "By Region",
    "By Payment Method",
    "Financial KPIs",
]


def export_to_excel(
    results: dict,
    output_path: str | Path | BinaryIO,
    *,
    currency_symbol: str = "EGP",
    metadata: dict | None = None,
    cleaning_report: dict | None = None,
) -> Path | None:
    """
    Build and save the formatted multi-sheet Excel report workbook.

    Args:
        results: Output dictionary from ``analyze_sales()``.
        output_path: Destination filesystem path (``str | Path``) or writable
            binary stream (e.g., ``io.BytesIO``).
        currency_symbol: Currency display symbol (default ``"EGP"``).
        metadata: Optional pipeline metadata dictionary for the dashboard footer.
        cleaning_report: Optional cleaning report for the dashboard footer.

    Returns:
        The saved ``Path`` when writing to disk, or ``None`` when writing to a stream.
    """
    workbook = Workbook()
    default_sheet = workbook.active
    if default_sheet is not None:
        workbook.remove(default_sheet)

    # 1. Build Financial KPIs first so By Product can reference ProductProfitabilityTable.
    product_profit_bounds = build_financial_kpis_sheet(
        workbook,
        results,
        currency_symbol=currency_symbol,
    )

    # 2. Build the 3 detail sheets and capture dynamic TableBounds.
    detail_bounds = {
        "By Product": build_by_product_sheet(
            workbook,
            results,
            currency_symbol=currency_symbol,
            product_profit_bounds=product_profit_bounds,
        ),
        "By Region": build_by_region_sheet(
            workbook,
            results,
            currency_symbol=currency_symbol,
        ),
        "By Payment Method": build_by_payment_method_sheet(
            workbook,
            results,
            currency_symbol=currency_symbol,
        ),
    }

    # 3. Build executive Summary dashboard linked dynamically via detail_bounds.
    build_summary_dashboard(
        workbook,
        results,
        detail_bounds,
        currency_symbol=currency_symbol,
        metadata=metadata,
        cleaning_report=cleaning_report,
    )

    # 4. Enforce exact 5-sheet order and activate Summary on open.
    workbook._sheets = [workbook[name] for name in SHEET_ORDER]
    workbook.active = 0

    if isinstance(output_path, (str, Path)):
        target_path = Path(output_path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        workbook.save(target_path)
        return target_path

    if hasattr(output_path, "write"):
        workbook.save(output_path)
        return None

    raise TypeError(
        "output_path must be a file path (str | Path) or a writable binary stream."
    )
