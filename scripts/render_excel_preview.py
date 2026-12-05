#!/usr/bin/env python3
"""Render an Excel workbook to PDF and per-page PNG previews using LibreOffice + pdftoppm."""

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_INPUT = Path("reports/exports/sales_report.xlsx")
DEFAULT_OUTPUT_DIR = Path("reports/preview")
DEFAULT_DPI = 150


def find_libreoffice_binary() -> str | None:
    """Locate soffice or libreoffice on PATH or standard OS install locations."""
    found = shutil.which("soffice") or shutil.which("libreoffice")
    if found:
        return found
    candidates = (
        Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
        Path("C:/Program Files/LibreOffice/program/soffice.exe"),
        Path("C:/Program Files (x86)/LibreOffice/program/soffice.exe"),
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def find_pdftoppm_binary() -> str | None:
    """Locate pdftoppm on PATH."""
    return shutil.which("pdftoppm")


def render_excel_preview(
    input_path: str | Path,
    output_dir: str | Path,
    *,
    dpi: int = DEFAULT_DPI,
) -> list[Path]:
    """
    Convert an .xlsx workbook to PDF via headless LibreOffice (with an isolated
    temporary user profile) and render each PDF page to PNG via pdftoppm.

    Returns a sorted list of generated PNG paths.
    """
    src = Path(input_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Input workbook not found: {src}")

    office_bin = find_libreoffice_binary()
    if office_bin is None:
        raise RuntimeError(
            "LibreOffice ('soffice' / 'libreoffice') was not found on PATH. "
            "Install it (e.g., `sudo apt install libreoffice`) and retry."
        )

    pdftoppm_bin = find_pdftoppm_binary()
    if pdftoppm_bin is None:
        raise RuntimeError(
            "'pdftoppm' was not found on PATH. "
            "Install poppler-utils (e.g., `sudo apt install poppler-utils`) and retry."
        )

    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # Clear stale PNGs matching this workbook stem so page counts stay accurate.
    for stale_png in out_dir.glob(f"{src.stem}-*.png"):
        stale_png.unlink()

    pdf_path = out_dir / f"{src.stem}.pdf"
    if pdf_path.exists():
        pdf_path.unlink()

    with tempfile.TemporaryDirectory(prefix="bda_lo_profile_") as profile_dir:
        profile_uri = Path(profile_dir).as_uri()
        lo_cmd = [
            office_bin,
            f"-env:UserInstallation={profile_uri}",
            "--headless",
            "--norestore",
            "--convert-to",
            "pdf:calc_pdf_Export",
            "--outdir",
            str(out_dir),
            str(src),
        ]
        lo_proc = subprocess.run(
            lo_cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if lo_proc.returncode != 0 or not pdf_path.is_file():
            details = (lo_proc.stderr or lo_proc.stdout).strip()
            raise RuntimeError(
                f"LibreOffice PDF conversion failed (exit {lo_proc.returncode}): "
                f"{details}"
            )

    ppm_prefix = out_dir / src.stem
    ppm_cmd = [
        pdftoppm_bin,
        "-png",
        "-r",
        str(dpi),
        str(pdf_path),
        str(ppm_prefix),
    ]
    ppm_proc = subprocess.run(
        ppm_cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if ppm_proc.returncode != 0:
        details = (ppm_proc.stderr or ppm_proc.stdout).strip()
        raise RuntimeError(
            f"pdftoppm PNG rendering failed (exit {ppm_proc.returncode}): "
            f"{details}"
        )

    return sorted(out_dir.glob(f"{src.stem}-*.png"))


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for Excel visual QA preview rendering."""
    parser = argparse.ArgumentParser(
        prog="render-excel-preview",
        description="Render an Excel workbook to PDF and PNG previews via LibreOffice.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="Path to the input .xlsx workbook (default: reports/exports/sales_report.xlsx).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory where PDF and PNG previews are saved (default: reports/preview).",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=DEFAULT_DPI,
        help="PNG rendering DPI for pdftoppm (default: 150).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point returning 0 on success or 1 on actionable error."""
    parser = build_parser()
    args = parser.parse_args([] if argv is None else argv)

    try:
        png_paths = render_excel_preview(
            args.input,
            args.output_dir,
            dpi=args.dpi,
        )
    except (FileNotFoundError, RuntimeError, OSError) as error:
        print(f"Preview rendering failed: {error}", file=sys.stderr)
        return 1

    print(f"Rendered {len(png_paths)} preview page(s):")
    for path in png_paths:
        print(f"  - {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
