
import pandas as pd
import pytest

from analyzer.loader import load_data


def test_load_csv():
    df = load_data("data/raw/sales_data.csv")

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 20
    assert "product" in df.columns


def test_file_not_found():
    with pytest.raises(FileNotFoundError):
        load_data("data/raw/missing.csv")


def test_unsupported_format(tmp_path):
    file_path = tmp_path / "data.txt"
    file_path.write_text("test")

    with pytest.raises(ValueError):
        load_data(file_path)
