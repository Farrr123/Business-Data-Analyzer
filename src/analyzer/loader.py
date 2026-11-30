
from pathlib import Path
from zipfile import BadZipFile

import pandas as pd


def load_data(file_path: str | Path) -> pd.DataFrame:
    """
    Load a CSV or Excel file and return its data as a DataFrame.

    Args:
        file_path: Path to the input data file.

    Returns:
        A pandas DataFrame containing the loaded data.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the file extension is unsupported.
        RuntimeError: If the file cannot be read.
    """

    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    supported_formats = {
        ".csv",
        ".xlsx",
        ".xls",
    }

    if file_path.suffix.lower() not in supported_formats:
        raise ValueError(
            f"Unsupported file format: {file_path.suffix}"
        )

    try:
        if file_path.suffix.lower() == ".csv":
            return pd.read_csv(file_path)

        if file_path.suffix.lower() == ".xls":
            return pd.read_excel(file_path, engine="calamine")

        return pd.read_excel(file_path, engine="openpyxl")

    except (ValueError, OSError, ImportError, BadZipFile) as error:
        raise RuntimeError(
            f"Failed to load file: {file_path}"
        ) from error
