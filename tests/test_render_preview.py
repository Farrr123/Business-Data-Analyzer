"""Unit tests for scripts/render_excel_preview.py argument and binary handling."""

from pathlib import Path

import pytest

from scripts import render_excel_preview as preview


def test_build_parser_defaults_and_custom_args():
    parser = preview.build_parser()
    defaults = parser.parse_args([])
    assert defaults.input == Path("reports/exports/sales_report.xlsx")
    assert defaults.output_dir == Path("reports/preview")
    assert defaults.dpi == 150

    custom = parser.parse_args([
        "--input",
        "custom.xlsx",
        "--output-dir",
        "out_preview",
        "--dpi",
        "200",
    ])
    assert custom.input == Path("custom.xlsx")
    assert custom.output_dir == Path("out_preview")
    assert custom.dpi == 200


def test_main_returns_nonzero_on_missing_input_file(tmp_path, capsys):
    missing = tmp_path / "missing.xlsx"
    code = preview.main([
        "--input",
        str(missing),
        "--output-dir",
        str(tmp_path / "preview"),
    ])

    assert code == 1
    err = capsys.readouterr().err
    assert "Input workbook not found" in err


def test_main_returns_actionable_error_when_libreoffice_missing(
    monkeypatch,
    tmp_path,
    capsys,
):
    dummy = tmp_path / "report.xlsx"
    dummy.write_bytes(b"placeholder")

    monkeypatch.setattr(preview, "find_libreoffice_binary", lambda: None)

    code = preview.main([
        "--input",
        str(dummy),
        "--output-dir",
        str(tmp_path / "preview"),
    ])

    assert code == 1
    err = capsys.readouterr().err
    assert "LibreOffice" in err


def test_main_returns_actionable_error_when_pdftoppm_missing(
    monkeypatch,
    tmp_path,
    capsys,
):
    dummy = tmp_path / "report.xlsx"
    dummy.write_bytes(b"placeholder")

    monkeypatch.setattr(
        preview, "find_libreoffice_binary", lambda: "/usr/bin/soffice"
    )
    monkeypatch.setattr(preview, "find_pdftoppm_binary", lambda: None)

    code = preview.main([
        "--input",
        str(dummy),
        "--output-dir",
        str(tmp_path / "preview"),
    ])

    assert code == 1
    err = capsys.readouterr().err
    assert "pdftoppm" in err


def test_render_excel_preview_raises_when_missing_input(tmp_path):
    with pytest.raises(FileNotFoundError):
        preview.render_excel_preview(
            tmp_path / "nope.xlsx",
            tmp_path / "out",
        )
