"""Background pipeline & export QThread workers and non-destructive preview helpers."""

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from PySide6.QtCore import QObject, QThread, Signal, Slot

from analyzer.charts import (
    plot_orders_by_payment_method,
    plot_quantity_by_product,
    plot_quantity_by_region,
    plot_revenue_by_payment_method,
    plot_revenue_by_product,
    plot_revenue_by_region,
)
from analyzer.exporter import export_to_excel
from analyzer.loader import load_data
from analyzer.models import AnalysisConfig, PipelineResult
from analyzer.pipeline import run_pipeline

try:
    from python_calamine import CalamineWorkbook
except ImportError:  # pragma: no cover - optional runtime guard
    CalamineWorkbook = None

STAGE_LABELS: dict[str, str] = {
    "load": "Loading dataset…",
    "validate": "Validating schema & data quality…",
    "clean": "Cleaning records & evaluating outliers…",
    "analyze": "Computing sales & financial KPIs…",
    "charts": "Generating visual charts…",
    "export": "Building formatted Excel workbook…",
    "complete": "Analysis complete",
    "stopped_missing_columns": "Stopped — missing required columns",
    "stopped_empty_after_cleaning": "Stopped — no valid rows after cleaning",
}

_CHART_PLOTTERS = (
    plot_revenue_by_product,
    plot_quantity_by_product,
    plot_revenue_by_region,
    plot_quantity_by_region,
    plot_revenue_by_payment_method,
    plot_orders_by_payment_method,
)


@dataclass(slots=True)
class ExportOutcome:
    """Structured result emitted by ``ExportWorker`` on successful report export."""

    excel_path: Path
    chart_paths: list[Path] = field(default_factory=list)


def list_excel_sheets(file_path: str | Path) -> list[str]:
    """Return worksheet names for .xlsx / .xls files, or [] for CSV files."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            return [str(name) for name in wb.sheetnames]
        finally:
            wb.close()

    if suffix == ".xls" and CalamineWorkbook is not None:
        wb_xls = CalamineWorkbook.from_path(str(path))
        return [str(name) for name in wb_xls.sheet_names]

    return []


def load_preview_dataframe(
    file_path: str | Path,
    *,
    encoding: str | None = None,
    sheet_name: str | int = 0,
    max_rows: int = 50,
) -> tuple[pd.DataFrame, int]:
    """
    Load an input file via ``load_data`` and return ``(preview_df, total_rows)``.

    Ensures CSV delimiter detection, UTF-8/cp1256 fallback, and Excel engines
    match ``run_pipeline`` behavior identically.
    """
    df = load_data(file_path, encoding=encoding, sheet_name=sheet_name)
    total_rows = len(df)
    preview_df = df.head(max_rows).copy()
    return preview_df, total_rows


class PipelineWorker(QObject):
    """QObject worker executing ``run_pipeline()`` safely inside a ``QThread``."""

    progress = Signal(str, int)
    finished = Signal(object)
    error = Signal(str)

    def __init__(
        self,
        source: str | Path,
        config: AnalysisConfig,
        *,
        output_dir: str | Path | None = None,
        excel_output_path: str | Path | None = None,
        charts_output_dir: str | Path | None = None,
    ) -> None:
        super().__init__()
        self._source = source
        self._config = config
        self._output_dir = output_dir
        self._excel_output_path = excel_output_path
        self._charts_output_dir = charts_output_dir

    def _handle_progress(self, stage: str, percent: int) -> None:
        readable = STAGE_LABELS.get(stage, stage)
        self.progress.emit(readable, int(percent))

    @Slot()
    def run(self) -> None:
        """Execute the stateless pipeline and emit ``finished`` or ``error``."""
        try:
            result: PipelineResult = run_pipeline(
                self._source,
                config=self._config,
                output_dir=self._output_dir,
                excel_output_path=self._excel_output_path,
                charts_output_dir=self._charts_output_dir,
                on_progress=self._handle_progress,
            )
        except Exception as exc:
            self.error.emit(str(exc))
            return

        self.finished.emit(result)


class ExportWorker(QObject):
    """QObject worker exporting Excel workbooks and optional PNG charts on a QThread."""

    progress = Signal(str, int)
    finished = Signal(object)
    error = Signal(str)

    def __init__(
        self,
        result: PipelineResult,
        excel_path: str | Path,
        *,
        currency_symbol: str = "EGP",
        export_charts: bool = False,
        charts_dir: str | Path | None = None,
    ) -> None:
        super().__init__()
        self._result = result
        self._excel_path = Path(excel_path)
        self._currency_symbol = currency_symbol
        self._export_charts = export_charts
        self._charts_dir = Path(charts_dir) if charts_dir is not None else None

    @Slot()
    def run(self) -> None:
        """Export the formatted workbook and optional 300-DPI PNG charts."""
        try:
            if self._result.analysis_results is None:
                raise ValueError("No analysis results available to export.")

            self.progress.emit("Building formatted Excel workbook…", 35)
            self._excel_path.parent.mkdir(parents=True, exist_ok=True)
            export_to_excel(
                self._result.analysis_results,
                self._excel_path,
                currency_symbol=self._currency_symbol,
                metadata=self._result.metadata,
                cleaning_report=self._result.cleaning_report,
            )

            chart_paths: list[Path] = []
            if self._export_charts and self._charts_dir is not None:
                self.progress.emit("Rendering 300-DPI PNG charts…", 75)
                self._charts_dir.mkdir(parents=True, exist_ok=True)
                for plotter in _CHART_PLOTTERS:
                    saved = plotter(
                        self._result.analysis_results,
                        output_dir=self._charts_dir,
                    )
                    if saved is not None:
                        chart_paths.append(saved)

            self.progress.emit("Export complete", 100)
            self.finished.emit(
                ExportOutcome(
                    excel_path=self._excel_path,
                    chart_paths=chart_paths,
                )
            )
        except Exception as exc:
            self.error.emit(str(exc))


class WorkerRunnerThread(QThread):
    """
    Safe QThread wrapper executing a worker's ``run()`` callable without
    transferring QObject thread-affinity via ``moveToThread``.
    """

    def __init__(
        self,
        worker: PipelineWorker | ExportWorker,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.worker = worker

    def run(self) -> None:
        self.worker.run()
