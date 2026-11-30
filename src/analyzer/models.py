"""Typed configuration and result models for the Business Data Analyzer pipeline."""

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

import pandas as pd

from analyzer.config import (
    DEFAULT_DAYFIRST,
    DEFAULT_DECIMAL_SEPARATOR,
    DEFAULT_DROP_DUPLICATES,
    DEFAULT_FILL_MISSING_PERIODS,
    DEFAULT_GROWTH_FREQ,
    DEFAULT_IQR_MULTIPLIER,
    DEFAULT_MAD_THRESHOLD,
    DEFAULT_MISSING_STRATEGY,
    DEFAULT_OUTLIER_ACTION,
    DEFAULT_OUTLIER_COLUMNS,
    DEFAULT_OUTLIER_GROUP_BY,
    DEFAULT_OUTLIER_METHOD,
    DEFAULT_OUTLIER_MIN_SAMPLE_SIZE,
    DEFAULT_OUTLIER_MODE,
    DEFAULT_ZSCORE_THRESHOLD,
)

PipelineStatus = Literal[
    "success",
    "stopped_missing_columns",
    "stopped_empty_after_cleaning",
]


@dataclass(slots=True)
class AnalysisConfig:
    """Configuration options controlling ingestion, cleaning, analysis, and reports."""

    # Input options
    encoding: str | None = None
    sheet_name: str | int = 0
    decimal_separator: str = DEFAULT_DECIMAL_SEPARATOR
    dayfirst: bool = DEFAULT_DAYFIRST
    column_map: dict[str, str] | None = None

    # Cleaning & outlier detection options
    missing_strategy: str = DEFAULT_MISSING_STRATEGY
    outlier_method: str = DEFAULT_OUTLIER_METHOD
    outlier_action: str = DEFAULT_OUTLIER_ACTION
    outlier_mode: str = DEFAULT_OUTLIER_MODE
    outlier_group_by: str | None = DEFAULT_OUTLIER_GROUP_BY
    outlier_min_sample_size: int = DEFAULT_OUTLIER_MIN_SAMPLE_SIZE
    iqr_multiplier: float = DEFAULT_IQR_MULTIPLIER
    zscore_threshold: float = DEFAULT_ZSCORE_THRESHOLD
    mad_threshold: float = DEFAULT_MAD_THRESHOLD
    outlier_columns: tuple[str, ...] = DEFAULT_OUTLIER_COLUMNS
    drop_duplicates: bool = DEFAULT_DROP_DUPLICATES

    # Analysis options
    growth_freq: str = DEFAULT_GROWTH_FREQ
    fill_missing_periods: bool = DEFAULT_FILL_MISSING_PERIODS

    # Report options (pure/no-side-effects by default for library/GUI/API reuse)
    currency_symbol: str = "EGP"
    generate_charts: bool = False
    export_excel: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Return a serializable dictionary snapshot of the configuration."""
        return asdict(self)


@dataclass(slots=True)
class PipelineResult:
    """Structured output returned by run_pipeline()."""

    status: PipelineStatus
    quality_report: dict[str, Any]
    cleaning_report: dict[str, Any] | None = None
    cleaned_df: pd.DataFrame | None = None
    analysis_results: dict[str, Any] | None = None
    chart_paths: list[Path] = field(default_factory=list)
    excel_path: Path | None = None
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
