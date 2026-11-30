"""Data loading utilities for CSV and Excel files."""

import logging
import warnings
from pathlib import Path
from zipfile import BadZipFile

import pandas as pd

try:
    from python_calamine import CalamineError
except ImportError:  # pragma: no cover - optional runtime guard
    CalamineError = RuntimeError

logger = logging.getLogger(__name__)

SUPPORTED_FORMATS = {".csv", ".xlsx", ".xls"}
CANDIDATE_DELIMITERS = (";", "\t")


def _read_csv_with_delimiter(
    file_path: Path,
    encoding: str,
) -> pd.DataFrame:
    """Read a CSV file and auto-detect ';' or '\\t' if comma parsing yields 1 column."""
    df = pd.read_csv(file_path, encoding=encoding)

    if len(df.columns) == 1:
        header = str(df.columns[0])
        first_cell = str(df.iloc[0, 0]) if not df.empty else ""
        sample_text = f"{header}\n{first_cell}"

        for delimiter in CANDIDATE_DELIMITERS:
            if delimiter in sample_text:
                candidate_df = pd.read_csv(
                    file_path,
                    encoding=encoding,
                    sep=delimiter,
                )
                if len(candidate_df.columns) > 1:
                    return candidate_df

    return df


def _load_csv(file_path: Path, encoding: str | None) -> pd.DataFrame:
    """Load CSV with utf-8-sig default and warned cp1256 fallback on UnicodeDecodeError."""
    if encoding is not None:
        return _read_csv_with_delimiter(file_path, encoding=encoding)

    try:
        return _read_csv_with_delimiter(file_path, encoding="utf-8-sig")
    except UnicodeDecodeError:
        message = (
            f"Failed to decode '{file_path.name}' as UTF-8 (utf-8-sig); "
            "fell back to 'cp1256'. If text appears garbled, pass an explicit "
            "encoding (e.g., encoding='latin-1' or encoding='cp1252')."
        )
        warnings.warn(message, UserWarning, stacklevel=3)
        logger.warning(message)
        return _read_csv_with_delimiter(file_path, encoding="cp1256")


def load_data(
    file_path: str | Path,
    *,
    encoding: str | None = None,
    sheet_name: str | int = 0,
) -> pd.DataFrame:
    """
    Load a CSV or Excel file and return its data as a DataFrame.

    Args:
        file_path: Path to the input data file.
        encoding: Optional explicit CSV character encoding. When omitted, tries
            ``utf-8-sig`` first and falls back to ``cp1256`` with a warning on
            ``UnicodeDecodeError``.
        sheet_name: Worksheet name or 0-based index for Excel files.

    Returns:
        A pandas DataFrame containing the loaded data.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the file extension is unsupported or the file has no data rows.
        RuntimeError: If the file cannot be read or is corrupted.
    """
    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported file format: {path.suffix}")

    try:
        if suffix == ".csv":
            df = _load_csv(path, encoding=encoding)
        elif suffix == ".xls":
            df = pd.read_excel(
                path,
                sheet_name=sheet_name,
                engine="calamine",
            )
        else:
            df = pd.read_excel(
                path,
                sheet_name=sheet_name,
                engine="openpyxl",
            )
    except pd.errors.EmptyDataError as error:
        raise ValueError(f"Input file is empty: {path}") from error
    except (
        ValueError,
        OSError,
        ImportError,
        BadZipFile,
        CalamineError,
        UnicodeDecodeError,
        pd.errors.ParserError,
    ) as error:
        raise RuntimeError(f"Failed to load file: {path}") from error

    if df.empty or len(df.columns) == 0:
        raise ValueError(f"Input file contains no data rows: {path}")

    return df
