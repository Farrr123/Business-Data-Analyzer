"""Tests for the thin argparse CLI wrapper in main.py."""

import pandas as pd

import main


def test_main_stops_on_critical_issues(tmp_path, capsys):
    csv_path = tmp_path / "missing_order_id.csv"
    pd.DataFrame({"quantity": [2], "unit_price": [100]}).to_csv(
        csv_path, index=False
    )

    exit_code = main.main([
        "--input",
        str(csv_path),
        "--no-charts",
        "--no-excel",
    ])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "missing required columns" in captured.out


def test_main_continues_on_warnings(tmp_path, capsys):
    csv_path = tmp_path / "warnings.csv"
    pd.DataFrame({
        "order_id": [1, 1],
        "quantity": [2, 2],
        "unit_price": [100, 100],
        "product": ["Laptop", "Laptop"],
        "region": ["Aswan", "Aswan"],
        "payment_method": ["Cash", "Cash"],
    }).to_csv(csv_path, index=False)

    exit_code = main.main([
        "--input",
        str(csv_path),
        "--no-charts",
        "--no-excel",
    ])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Total Revenue: 400.00" in captured.out


def test_main_continues_on_clean_data_and_writes_outputs_to_tmp_path(tmp_path):
    csv_path = tmp_path / "clean.csv"
    pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [2, 3],
        "unit_price": [100, 200],
        "product": ["Laptop", "Mouse"],
        "region": ["Aswan", "Cairo"],
        "payment_method": ["Cash", "Card"],
    }).to_csv(csv_path, index=False)

    excel_out = tmp_path / "out" / "report.xlsx"
    charts_out = tmp_path / "out" / "charts"

    exit_code = main.main([
        "--input",
        str(csv_path),
        "--output",
        str(excel_out),
        "--charts-dir",
        str(charts_out),
    ])

    assert exit_code == 0
    assert excel_out.is_file()
    assert len(list(charts_out.glob("*.png"))) == 6


def test_main_handles_missing_file(tmp_path, capsys):
    missing_path = tmp_path / "does_not_exist.csv"

    exit_code = main.main([
        "--input",
        str(missing_path),
        "--no-charts",
        "--no-excel",
    ])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "Error loading data" in captured.out


def test_main_handles_export_failure(monkeypatch, capsys, tmp_path):
    csv_path = tmp_path / "clean.csv"
    pd.DataFrame({
        "order_id": [1],
        "quantity": [2],
        "unit_price": [100],
        "product": ["Laptop"],
        "region": ["Aswan"],
        "payment_method": ["Cash"],
    }).to_csv(csv_path, index=False)

    def raise_export_error(*_, **__):
        raise OSError("Disk is full")

    monkeypatch.setattr(main, "run_pipeline", raise_export_error)

    exit_code = main.main(["--input", str(csv_path), "--no-charts"])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "Error exporting report" in captured.out


def test_main_cleans_invalid_rows_and_continues(tmp_path, capsys):
    csv_path = tmp_path / "dirty.csv"
    pd.DataFrame({
        "order_id": [1, 2, 3],
        "quantity": [2, -5, 3],
        "unit_price": [100, 200, None],
        "product": ["Laptop", "Mouse", "Keyboard"],
        "region": ["Cairo", "Aswan", "Giza"],
        "payment_method": ["Cash", "Card", "Wallet"],
    }).to_csv(csv_path, index=False)

    exit_code = main.main([
        "--input",
        str(csv_path),
        "--no-charts",
        "--no-excel",
    ])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Final rows: 1" in captured.out
    assert "Total Revenue: 200.00" in captured.out


def test_main_stops_when_no_valid_rows_after_cleaning(tmp_path, capsys):
    csv_path = tmp_path / "all_invalid.csv"
    pd.DataFrame({
        "order_id": [1, 2],
        "quantity": [-1, 0],
        "unit_price": [100, 200],
    }).to_csv(csv_path, index=False)

    exit_code = main.main([
        "--input",
        str(csv_path),
        "--no-charts",
        "--no-excel",
    ])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "No valid rows remaining after cleaning" in captured.out


def test_cli_parser_accepts_all_flags():
    parser = main.build_parser()
    args = parser.parse_args([
        "--input",
        "sales.csv",
        "--output",
        "out.xlsx",
        "--charts-dir",
        "charts",
        "--no-charts",
        "--no-excel",
        "--freq",
        "auto",
        "--encoding",
        "cp1256",
        "--sheet-name",
        "Sales",
        "--dayfirst",
        "--decimal-separator",
        ",",
        "--outlier-method",
        "mad",
        "--outlier-mode",
        "grouped",
        "--outlier-group-by",
        "product",
        "--currency",
        "USD",
    ])

    assert args.no_charts is True
    assert args.no_excel is True
    assert args.freq == "auto"
    assert args.encoding == "cp1256"
    assert args.sheet_name == "Sales"
    assert args.dayfirst is True
    assert args.decimal_separator == ","
    assert args.outlier_method == "mad"
    assert args.outlier_mode == "grouped"
    assert args.outlier_group_by == "product"
    assert args.currency == "USD"
