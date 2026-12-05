"""Project configuration, defaults, and cross-platform writable path helpers."""

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"

CHARTS_DIR = PROJECT_ROOT / "reports" / "charts"
EXPORTS_DIR = PROJECT_ROOT / "reports" / "exports"

DEFAULT_DATA_FILE = RAW_DATA_DIR / "sales_data.csv"
CLEANED_DATA_FILE = PROCESSED_DATA_DIR / "cleaned_sales_data.csv"

# Default data cleaning and outlier detection settings.
DEFAULT_MISSING_STRATEGY = "drop"  # Supported: "drop", "median", "mean"
DEFAULT_OUTLIER_METHOD = "iqr"  # Supported: "iqr", "zscore", "mad"
DEFAULT_OUTLIER_ACTION = "flag"  # Supported: "flag", "cap", "remove"
DEFAULT_OUTLIER_MODE = "global"  # Supported: "global", "grouped"
DEFAULT_OUTLIER_GROUP_BY = None  # Configurable grouping column for grouped mode
DEFAULT_OUTLIER_MIN_SAMPLE_SIZE = 8
DEFAULT_IQR_MULTIPLIER = 1.5
DEFAULT_ZSCORE_THRESHOLD = 3.0
DEFAULT_MAD_THRESHOLD = 3.5
DEFAULT_OUTLIER_COLUMNS = ("quantity", "unit_price", "unit_cost")
DEFAULT_DROP_DUPLICATES = False
DEFAULT_DECIMAL_SEPARATOR = "."  # Supported: ".", ","
DEFAULT_DAYFIRST = False

# Default time-series growth aggregation frequency ("D", "W", "ME", "Q", "Y", "auto").
DEFAULT_GROWTH_FREQ = "D"
DEFAULT_FILL_MISSING_PERIODS = True


def is_path_writable(target_dir: Path) -> bool:
    """Return True if ``target_dir`` or its nearest existing parent is writable."""
    current = target_dir
    while not current.exists():
        parent = current.parent
        if parent == current:
            return False
        current = parent
    return os.access(current, os.W_OK)


def resolve_user_documents_dir(documents_hint: str | Path | None = None) -> Path:
    """Resolve a safe cross-platform user Documents/BusinessDataAnalyzer directory."""
    if documents_hint:
        base = Path(documents_hint)
    else:
        docs_candidate = Path.home() / "Documents"
        base = docs_candidate if is_path_writable(docs_candidate) else Path.home()
    return base / "BusinessDataAnalyzer"


def get_default_output_dir(
    kind: str = "exports",
    *,
    documents_hint: str | Path | None = None,
) -> Path:
    """
    Return a writable default output directory ('exports' or 'charts').

    Uses the repository ``reports/<kind>`` folder during writable local development,
    and falls back seamlessly to ``~/Documents/BusinessDataAnalyzer/<kind>`` when
    running from a frozen bundle (e.g., Windows Program Files or macOS .app) or a
    read-only installation directory.
    """
    repo_target = EXPORTS_DIR if kind == "exports" else CHARTS_DIR
    is_frozen = bool(getattr(sys, "frozen", False))
    if not is_frozen and is_path_writable(repo_target):
        return repo_target
    return resolve_user_documents_dir(documents_hint) / kind
