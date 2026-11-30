"""Reusable, stateless analysis pipeline for CLI, Desktop GUI, and API callers."""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from analyzer.charts import (
    plot_orders_by_payment_method,
    plot_quantity_by_product,
    plot_quantity_by_region,
    plot_revenue_by_payment_method,
    plot_revenue_by_product,
    plot_revenue_by_region,
)
from analyzer.cleaner import clean_data
from analyzer.config import CHARTS_DIR, EXPORTS_DIR
from analyzer.exporter import export_to_excel
from analyzer.loader import load_data
from analyzer.models import AnalysisConfig, PipelineResult
from analyzer.sales_analysis import analyze_sales
from analyzer.validator import validate_data

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str, int], None]

_CHART_PLOTTERS = (
    plot_revenue_by_product,
    plot_quantity_by_product,
    plot_revenue_by_region,
    plot_quantity_by_region,
    plot_revenue_by_payment_method,
    plot_orders_by_payment_method,
)


def _notify(
    on_progress: ProgressCallback | None,
    stage: str,
    percent: int,
) -> None:
    """Safely invoke an optional progress callback."""
    if on_progress is not None:
        on_progress(stage, percent)


def _describe_source(source: str | Path | BinaryIO) -> str:
    """Return a readable identifier for the input file path or binary stream."""
    if isinstance(source, (str, Path)):
        return str(source)
    name = getattr(source, "name", None)
    return str(name) if name else "<stream>"


def _collect_quality_warnings(quality_report: dict) -> list[str]:
    """Extract non-empty quality warning messages into a flat list."""
    messages: list[str] = []
    for issue, details in quality_report.get("warnings", {}).items():
        if details:
            readable = issue.replace("_", " ").capitalize()
            messages.append(f"{readable}: {details}")
    return messages


def run_pipeline(
    source: str | Path | BinaryIO,
    config: AnalysisConfig | None = None,
    *,
    output_dir: Path | str | None = None,
    excel_output_path: Path | str | None = None,
    charts_output_dir: Path | str | None = None,
    file_format: str | None = None,
    on_progress: ProgressCallback | None = None,
) -> PipelineResult:
    """
    Execute the full business data analysis pipeline statelessly.

    Does not write charts or Excel files unless explicitly requested via
    ``config.generate_charts`` / ``config.export_excel`` or explicit output paths.
    Never writes to global report directories when explicit output paths are given.
    """
    cfg = config if config is not None else AnalysisConfig()
    metadata = {
        "source": _describe_source(source),
        "config": cfg.to_dict(),
    }

    _notify(on_progress, "load", 10)
    logger.info("Loading input source: %s", metadata["source"])
    df = load_data(
        source,
        encoding=cfg.encoding,
        sheet_name=cfg.sheet_name,
        file_format=file_format,
    )

    if cfg.column_map:
        df = df.rename(columns=cfg.column_map)

    _notify(on_progress, "validate", 25)
    quality_report = validate_data(
        df,
        decimal_separator=cfg.decimal_separator,
        dayfirst=cfg.dayfirst,
    )
    collected_warnings = _collect_quality_warnings(quality_report)

    missing_required = quality_report["critical_issues"][
        "missing_required_columns"
    ]
    if missing_required:
        logger.warning(
            "Pipeline stopped due to missing required columns: %s",
            missing_required,
        )
        _notify(on_progress, "stopped_missing_columns", 100)
        return PipelineResult(
            status="stopped_missing_columns",
            quality_report=quality_report,
            warnings=collected_warnings,
            metadata=metadata,
        )

    _notify(on_progress, "clean", 45)
    cleaned_df, cleaning_report = clean_data(
        df,
        missing_strategy=cfg.missing_strategy,
        outlier_method=cfg.outlier_method,
        outlier_action=cfg.outlier_action,
        outlier_mode=cfg.outlier_mode,
        outlier_group_by=cfg.outlier_group_by,
        outlier_min_sample_size=cfg.outlier_min_sample_size,
        iqr_multiplier=cfg.iqr_multiplier,
        zscore_threshold=cfg.zscore_threshold,
        mad_threshold=cfg.mad_threshold,
        outlier_columns=cfg.outlier_columns,
        drop_duplicates=cfg.drop_duplicates,
        decimal_separator=cfg.decimal_separator,
        dayfirst=cfg.dayfirst,
    )

    if cleaning_report.get("potential_returns_warning"):
        collected_warnings.append(cleaning_report["potential_returns_warning"])
    collected_warnings.extend(cleaning_report.get("imputation_warnings", []))

    if cleaned_df.empty:
        logger.warning("Pipeline stopped: no valid rows remaining after cleaning.")
        _notify(on_progress, "stopped_empty_after_cleaning", 100)
        return PipelineResult(
            status="stopped_empty_after_cleaning",
            quality_report=quality_report,
            cleaning_report=cleaning_report,
            cleaned_df=cleaned_df,
            warnings=collected_warnings,
            metadata=metadata,
        )

    _notify(on_progress, "analyze", 70)
    analysis_results = analyze_sales(
        cleaned_df,
        growth_freq=cfg.growth_freq,
        fill_missing_periods=cfg.fill_missing_periods,
    )

    if analysis_results.get("cost_warning"):
        collected_warnings.append(analysis_results["cost_warning"])
    period_warning = (analysis_results.get("growth_rates") or {}).get(
        "period_cost_warning"
    )
    if period_warning:
        collected_warnings.append(period_warning)

    should_generate_charts = (
        cfg.generate_charts or charts_output_dir is not None
    )
    should_export_excel = cfg.export_excel or excel_output_path is not None

    chart_paths: list[Path] = []
    if should_generate_charts:
        _notify(on_progress, "charts", 85)
        if charts_output_dir is not None:
            resolved_charts_dir = Path(charts_output_dir)
        elif output_dir is not None:
            resolved_charts_dir = Path(output_dir) / "charts"
        else:
            resolved_charts_dir = CHARTS_DIR

        for plotter in _CHART_PLOTTERS:
            saved_path = plotter(analysis_results, output_dir=resolved_charts_dir)
            if saved_path is not None:
                chart_paths.append(saved_path)

    excel_path: Path | None = None
    if should_export_excel:
        _notify(on_progress, "export", 95)
        if excel_output_path is not None:
            resolved_excel_path = Path(excel_output_path)
        elif output_dir is not None:
            resolved_excel_path = Path(output_dir) / "sales_report.xlsx"
        else:
            resolved_excel_path = EXPORTS_DIR / "sales_report.xlsx"

        export_to_excel(
            analysis_results,
            resolved_excel_path,
            currency_symbol=cfg.currency_symbol,
            metadata=metadata,
            cleaning_report=cleaning_report,
        )
        excel_path = resolved_excel_path

    _notify(on_progress, "complete", 100)
    return PipelineResult(
        status="success",
        quality_report=quality_report,
        cleaning_report=cleaning_report,
        cleaned_df=cleaned_df,
        analysis_results=analysis_results,
        chart_paths=chart_paths,
        excel_path=excel_path,
        warnings=collected_warnings,
        metadata=metadata,
    )
