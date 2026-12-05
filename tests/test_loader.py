from pathlib import Path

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
    file_path.write_text("test", encoding="utf-8")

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
    file_path = Path(__file__).resolve().parent / "fixtures" / "sample.xls"

    df = load_data(file_path)

    assert len(df) == 2
    assert list(df.columns) == [
        "order_id",
        "quantity",
        "unit_price",
    ]
    assert df.loc[0, "order_id"] == 1


def test_load_csv_utf8_bom_strips_bom(tmp_path):
    file_path = tmp_path / "bom_sales.csv"
    file_path.write_text(
        "order_id,quantity,unit_price\n1,2,100\n",
        encoding="utf-8-sig",
    )

    df = load_data(file_path)

    assert list(df.columns) == ["order_id", "quantity", "unit_price"]
    assert df.loc[0, "order_id"] == 1


def test_load_csv_cp1256_fallback_warns_and_explicit_encoding_succeeds(
    tmp_path,
):
    file_path = tmp_path / "arabic_cp1256.csv"
    content = "order_id,product,quantity,unit_price\n1,لابتوب,2,25000\n"
    file_path.write_bytes(content.encode("cp1256"))

    with pytest.warns(UserWarning, match="cp1256"):
        df_fallback = load_data(file_path)
    assert df_fallback.loc[0, "product"] == "لابتوب"

    # Explicit encoding succeeds without fallback warning.
    df_explicit = load_data(file_path, encoding="cp1256")
    assert df_explicit.loc[0, "product"] == "لابتوب"


def test_load_csv_semicolon_and_tab_delimiters(tmp_path):
    semi_path = tmp_path / "semi.csv"
    semi_path.write_text(
        "order_id;quantity;unit_price\n1;2;100\n2;3;200\n",
        encoding="utf-8",
    )
    df_semi = load_data(semi_path)
    assert list(df_semi.columns) == ["order_id", "quantity", "unit_price"]
    assert len(df_semi) == 2

    tab_path = tmp_path / "tab.csv"
    tab_path.write_text(
        "order_id\tquantity\tunit_price\n1\t2\t100\n",
        encoding="utf-8",
    )
    df_tab = load_data(tab_path)
    assert list(df_tab.columns) == ["order_id", "quantity", "unit_price"]


def test_load_empty_and_header_only_csv_raise_value_error(tmp_path):
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_data(empty_file)

    header_only = tmp_path / "header_only.csv"
    header_only.write_text("order_id,quantity,unit_price\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no data rows"):
        load_data(header_only)


def test_load_corrupted_xls_raises_runtime_error(tmp_path):
    corrupt_xls = tmp_path / "corrupt.xls"
    corrupt_xls.write_bytes(b"Not a valid binary xls workbook")

    with pytest.raises(RuntimeError, match="Failed to load file"):
        load_data(corrupt_xls)


def test_load_excel_explicit_sheet_name(tmp_path):
    file_path = tmp_path / "multi_sheet.xlsx"
    first = pd.DataFrame({"order_id": [1], "quantity": [1], "unit_price": [10]})
    second = pd.DataFrame({"order_id": [99], "quantity": [5], "unit_price": [50]})
    with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
        first.to_excel(writer, sheet_name="First", index=False)
        second.to_excel(writer, sheet_name="Sales", index=False)

    df = load_data(file_path, sheet_name="Sales")
    assert df.loc[0, "order_id"] == 99


def test_load_binary_streams_csv_and_excel():
    import io

    csv_stream = io.BytesIO(b"order_id;quantity;unit_price\n1;2;150\n")
    df_csv = load_data(csv_stream, file_format=".csv")
    assert list(df_csv.columns) == ["order_id", "quantity", "unit_price"]
    assert df_csv.loc[0, "unit_price"] == 150

    # Named stream infers format from .name without explicit file_format.
    named_stream = io.BytesIO(b"order_id,quantity,unit_price\n7,3,200\n")
    named_stream.name = "upload.csv"
    df_named = load_data(named_stream)
    assert df_named.loc[0, "order_id"] == 7

    # Excel BytesIO stream.
    excel_buf = io.BytesIO()
    pd.DataFrame({"order_id": [5], "quantity": [2], "unit_price": [90]}).to_excel(
        excel_buf, index=False, engine="openpyxl"
    )
    excel_buf.seek(0)
    df_xlsx = load_data(excel_buf, file_format="xlsx")
    assert df_xlsx.loc[0, "order_id"] == 5

    # Unnamed stream without file_format raises ValueError.
    with pytest.raises(ValueError, match="file_format"):
        load_data(io.BytesIO(b"order_id,quantity,unit_price\n1,2,10\n"))
