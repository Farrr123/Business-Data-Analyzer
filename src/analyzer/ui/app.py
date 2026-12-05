"""Installable PySide6 application bootstrap (`business-data-analyzer-gui`)."""

import sys

from PySide6.QtWidgets import QApplication

from analyzer import __version__
from analyzer.ui.icons import create_app_icon
from analyzer.ui.main_window import SETTINGS_ORG, MainWindow
from analyzer.ui.theme import build_stylesheet, configure_application_font


def main(argv: list[str] | None = None) -> int:
    """Configure cross-platform fonts, icons, QSS, and launch MainWindow."""
    args = sys.argv if argv is None else [sys.argv[0], *argv]
    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(args)

    app.setOrganizationName(SETTINGS_ORG)
    app.setApplicationName("Business Data Analyzer")
    app.setApplicationDisplayName("Business Data Analyzer")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(create_app_icon())

    configure_application_font(app)
    app.setStyleSheet(build_stylesheet())

    window = MainWindow()
    window.show()
    return app.exec()
