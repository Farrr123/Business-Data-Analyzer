"""Project configuration and shared constants."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"

CHARTS_DIR = PROJECT_ROOT / "reports" / "charts"
EXPORTS_DIR = PROJECT_ROOT / "reports" / "exports"

DEFAULT_DATA_FILE = RAW_DATA_DIR / "sales_data.csv"
