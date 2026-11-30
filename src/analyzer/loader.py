"""Data loading utilities for CSV and Excel files and binary streams."""

import io
import logging
import warnings
from pathlib import Path
from typing import BinaryIO
from zipfile import BadZipFile

import pandas as pd

try:
    from python_calamine import CalamineError
except ImportError:  # pragma: no cover - optional runtime guard
    CalamineError = RuntimeError

logger = logging.getLogger(__name__)

SUPPORTED_FORMATS = {".csv", ".xlsx", ".xls"}
CANDIDATE_DELIMITERS = (";", "\t")


def _normalize_format(file_format: str | None) -> str:
    """Normalize a format string such as 'csv' or '.CSV' to '.csv'."""
    if not file_format:
        return ""
    cleaned = file_format.strip().lower()
    if not cleaned:
        return ""
    return cleaned if cleaned.startswith(".") else f".{cleaned}"


def _read_csv_with_delimiter(
    source: Path | bytes,
    encoding: str,
) -> pd.DataFrame:
    """Read CSV data and auto-detect ';' or '\\t' if comma parsing yields 1 column."""
    def _open_source() -> Path | io.BytesIO:
        return io.BytesIO(source) if isinstance(source, bytes) else source

    df = pd.read_csv(_open_source(), encoding=encoding)

    if len(df.columns) == 1:
        header = str(df.columns[0])
        first_cell = str(df.iloc[0, 0]) if not df.empty else ""
        sample_text = f"{header}\n{first_cell}"

        for delimiter in CANDIDATE_DELIMITERS:
            if delimiter in sample_text:
                candidate_df = pd.read_csv(
                    _open_source(),
                    encoding=encoding,
                    sep=delimiter,
                )
                if len(candidate_df.columns) > 1:
                    return candidate_df

    return df


def _load_csv(
    source: Path | bytes,
    source_label: str,
    encoding: str | None,
) -> pd.DataFrame:
    """Load CSV with utf-8-sig default and warned cp1256 fallback on UnicodeDecodeError."""
    if encoding is not None:
        return _read_csv_with_delimiter(source, encoding=encoding)

    try:
        return _read_csv_with_delimiter(source, encoding="utf-8-sig")
    except UnicodeDecodeError:
        message = (
            f"Failed to decode '{source_label}' as UTF-8 (utf-8-sig); "
            "fell back to 'cp1256'. If text appears garbled, pass an explicit "
            "encoding (e.g., encoding='latin-1' or encoding='cp1252')."
        )
        warnings.warn(message, UserWarning, stacklevel=3)
        logger.warning(message)
        return _read_csv_with_delimiter(source, encoding="cp1256")


def load_data(
    file_path: str | Path | BinaryIO,
    *,
    encoding: str | None = None,
    sheet_name: str | int = 0,
    file_format: str | None = None,
) -> pd.DataFrame:
    """
    Load a CSV or Excel file or binary stream and return its data as a DataFrame.

    Args:
        file_path: Path to the input data file or a readable binary stream
            (such as ``io.BytesIO``).
        encoding: Optional explicit CSV character encoding. When omitted, tries
            ``utf-8-sig`` first and falls back to ``cp1256`` with a warning on
            ``UnicodeDecodeError``.
        sheet_name: Worksheet name or 0-based index for Excel files.
        file_format: Optional explicit format override (e.g., ``".csv"``,
            ``"xlsx"``, ``".xls"``). Required for unnamed binary streams.

    Returns:
        A pandas DataFrame containing the loaded data.

    Raises:
        FileNotFoundError: If a path input does not exist.
        ValueError: If the format is missing/unsupported or the file has no data rows.
        RuntimeError: If the file/stream cannot be read or is corrupted.
    """
    explicit_suffix = _normalize_format(file_format)

    if isinstance(file_path, (str, Path)):
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        suffix = explicit_suffix or path.suffix.lower()
        source_label = path.name
        display_source = str(path)
        raw_source: Path | bytes = path
    elif hasattr(file_path, "read"):
        stream_name = getattr(file_path, "name", None)
        inferred_suffix = (
            Path(str(stream_name)).suffix.lower()
            if isinstance(stream_name, (str, Path)) and str(stream_name)
            else ""
        )
        suffix = explicit_suffix or inferred_suffix
        source_label = (
            Path(str(stream_name)).name
            if isinstance(stream_name, (str, Path)) and str(stream_name)
            else "<stream>"
        )
        display_source = source_label

        if not suffix:
            raise ValueError(
                "file_format must be provided for unnamed binary streams."
            )

        raw_data = file_path.read()
        if not isinstance(raw_data, (bytes, bytearray)):
            raise ValueError("Binary stream must return bytes when read.")
        raw_source = bytes(raw_data)
    else:
        raise TypeError(
            "file_path must be a file path (str | Path) or a binary stream."
        )

    if suffix not in SUPPORTED_FORMATS:
        raise ValueError(f"Unsupported file format: {suffix}")

    if isinstance(raw_source, bytes) and len(raw_source) == 0:
        raise ValueError(f"Input file is empty: {display_source}")

    try:
        if suffix == ".csv":
            df = _load_csv(raw_source, source_label, encoding=encoding)
        elif suffix == ".xls":
            excel_input = (
                io.BytesIO(raw_source)
                if isinstance(raw_source, bytes)
                else raw_source
            )
            df = pd.read_excel(
                excel_input,
                sheet_name=sheet_name,
                engine="calamine",
            )
        else:
            excel_input = (
                io.BytesIO(raw_source)
                if isinstance(raw_source, bytes)
                else raw_source
            )
            df = pd.read_excel(
                excel_input,
                sheet_name=sheet_name,
                engine="openpyxl",
            )
    except pd.errors.EmptyDataError as error:
        raise ValueError(f"Input file is empty: {display_source}") from error
    except (
        ValueError,
        OSError,
        ImportError,
        BadZipFile,
        CalamineError,
        UnicodeDecodeError,
        pd.errors.ParserError,
    ) as error:
        raise RuntimeError(f"Failed to load file: {display_source}") from error

    if df.empty or len(df.columns) == 0:
        raise ValueError(f"Input file contains no data rows: {display_source}")

    return df
