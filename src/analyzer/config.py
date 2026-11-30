"""Project configuration and shared constants."""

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
