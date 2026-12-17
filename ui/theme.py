"""Dark mode theme and QSS stylesheet for the application."""

from PySide6.QtGui import QPalette, QColor, QFont
from PySide6.QtCore import Qt


class Colors:
    """Application color palette."""
    BG_DARKEST = "#0d1117"
    BG_DARK = "#161b22"
    BG_MEDIUM = "#1c2128"
    BG_LIGHT = "#21262d"
    BG_LIGHTER = "#2d333b"
    BG_INPUT = "#1a1f27"

    BORDER_DARK = "#21262d"
    BORDER_MEDIUM = "#30363d"
    BORDER_LIGHT = "#3d444d"

    TEXT_PRIMARY = "#e6edf3"
    TEXT_SECONDARY = "#8b949e"
    TEXT_MUTED = "#6e7681"
    TEXT_DISABLED = "#484f58"

    ACCENT_BLUE = "#58a6ff"
    ACCENT_GREEN = "#3fb950"
    ACCENT_RED = "#f85149"
    ACCENT_ORANGE = "#d29922"
    ACCENT_PURPLE = "#bc8cff"
    ACCENT_CYAN = "#39d2c0"

    RECORD_RED = "#f85149"
    PLAY_GREEN = "#3fb950"
    STOP_ORANGE = "#d29922"
    SELECTED_BG = "#1e4063"
    HOVER_BG = "#212d3b"

    MOUSE_COLOR = "#58a6ff"
    KEYBOARD_COLOR = "#bc8cff"
    WAIT_COLOR = "#d29922"
    FIND_COLOR = "#39d2c0"
    CAPTURE_COLOR = "#f0883e"
    VARIABLE_COLOR = "#3fb950"
    CONTROL_COLOR = "#f778ba"
    DEBUG_COLOR = "#8b949e"


def get_app_font():
    font = QFont("Inter", 10)
    font.insertSubstitutions("Inter", ["Roboto", "Segoe UI", "Arial"])
    font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    return font


def apply_dark_palette(app):
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(Colors.BG_DARK))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(Colors.TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.Base, QColor(Colors.BG_DARKEST))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(Colors.BG_MEDIUM))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(Colors.BG_MEDIUM))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(Colors.TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.Text, QColor(Colors.TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.Button, QColor(Colors.BG_MEDIUM))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(Colors.TEXT_PRIMARY))
    palette.setColor(QPalette.ColorRole.Link, QColor(Colors.ACCENT_BLUE))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(Colors.ACCENT_BLUE))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor(Colors.TEXT_DISABLED))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(Colors.TEXT_DISABLED))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(Colors.TEXT_DISABLED))
    app.setPalette(palette)
