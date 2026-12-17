"""Macro Recorder — Application Entry Point."""

import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from ui.main_window import MainWindow
from ui.theme import apply_dark_palette, get_app_font
from ui.stylesheet import get_stylesheet
from config import APP_NAME


def main():
    # High DPI support
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setFont(get_app_font())

    # Apply dark theme
    apply_dark_palette(app)
    app.setStyleSheet(get_stylesheet())

    # Create and show main window
    window = MainWindow()
    window.show()

    code = app.exec()
    import os
    os._exit(code)


if __name__ == "__main__":
    main()
