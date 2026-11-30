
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


def test_load_csv_with_uppercase_extension(tmp_path):
    file_path = tmp_path / "sales.CSV"
    file_path.write_text(
        "order_id,quantity,unit_price\n1,2,10\n",
        encoding="utf-8",
    )

    df = load_data(file_path)

    assert len(df) == 1
    assert df.loc[0, "order_id"] == 1


def test_load_excel(tmp_path):
    file_path = tmp_path / "sales.xlsx"
    expected = pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [3, 4],
        "unit_price": [10, 20],
    })
    expected.to_excel(file_path, index=False)

    df = load_data(file_path)

    pd.testing.assert_frame_equal(df, expected)


def test_corrupted_excel_file(tmp_path):
    file_path = tmp_path / "corrupted.xlsx"
    file_path.write_bytes(b"This is not a valid Excel file")

    with pytest.raises(RuntimeError, match="Failed to load file"):
        load_data(file_path)


def test_load_xls():
    file_path = (
        __file__.replace("test_loader.py", "fixtures/sample.xls")
    )

    df = load_data(file_path)

    assert len(df) == 2
    assert list(df.columns) == [
        "order_id",
        "quantity",
        "unit_price",
    ]
    assert df.loc[0, "order_id"] == 1
