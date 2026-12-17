"""System tray icon with context menu for controlling the recorder."""

from PySide6.QtWidgets import QSystemTrayIcon, QMenu
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QAction
from PySide6.QtCore import Signal, QSize
from ui.theme import Colors


def _create_tray_icon_pixmap(color: str = Colors.ACCENT_BLUE, size: int = 64) -> QPixmap:
    """Create a simple colored circle icon for the tray."""
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(QColor("transparent"))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(color))
    painter.setPen(QColor(color).darker(120))
    margin = size // 8
    painter.drawEllipse(margin, margin, size - 2 * margin, size - 2 * margin)
    painter.setPen(QColor("white"))
    font = painter.font()
    font.setPixelSize(size // 2)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), 0x0084, "M")  # AlignCenter
    painter.end()
    return pixmap


class TrayIcon(QSystemTrayIcon):
    """System tray icon with recording/playback controls."""

    record_requested = Signal()
    stop_requested = Signal()
    play_requested = Signal()
    show_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self._icons = {
            "idle": QIcon(_create_tray_icon_pixmap(Colors.ACCENT_BLUE)),
            "recording": QIcon(_create_tray_icon_pixmap(Colors.RECORD_RED)),
            "playing": QIcon(_create_tray_icon_pixmap(Colors.PLAY_GREEN)),
            "paused": QIcon(_create_tray_icon_pixmap(Colors.ACCENT_ORANGE)),
        }

        self.setIcon(self._icons["idle"])
        self.setToolTip("Macro Recorder — Idle")

        menu = QMenu()
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 6px;
                padding: 4px;
                color: {Colors.TEXT_PRIMARY};
            }}
            QMenu::item {{
                padding: 6px 20px;
                border-radius: 4px;
            }}
            QMenu::item:selected {{
                background-color: {Colors.ACCENT_BLUE};
                color: white;
            }}
            QMenu::separator {{
                height: 1px;
                background-color: {Colors.BORDER_MEDIUM};
                margin: 4px 8px;
            }}
        """)

        self._show_action = menu.addAction("Show Window")
        self._show_action.triggered.connect(self.show_requested.emit)
        menu.addSeparator()

        self._record_action = menu.addAction("⏺  Record (Ctrl+Shift+R)")
        self._record_action.triggered.connect(self.record_requested.emit)

        self._stop_action = menu.addAction("⏹  Stop (Ctrl+Shift+S)")
        self._stop_action.triggered.connect(self.stop_requested.emit)
        self._stop_action.setEnabled(False)

        self._play_action = menu.addAction("▶  Play (Ctrl+Shift+P)")
        self._play_action.triggered.connect(self.play_requested.emit)
        menu.addSeparator()

        quit_action = menu.addAction("Quit")
        quit_action.triggered.connect(self.quit_requested.emit)

        self.setContextMenu(menu)
        self.activated.connect(self._on_activated)

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_requested.emit()

    def set_state(self, state: str):
        """Update icon and tooltip based on state."""
        icon = self._icons.get(state, self._icons["idle"])
        self.setIcon(icon)
        state_text = state.capitalize()
        self.setToolTip(f"Macro Recorder — {state_text}")

        is_active = state in ("recording", "playing", "paused")
        self._record_action.setEnabled(not is_active)
        self._stop_action.setEnabled(is_active)
        
        # Unified Play / Pause / Resume tray text
        self._play_action.setEnabled(state in ("idle", "playing", "paused"))
        if state == "playing":
            self._play_action.setText("⏸  Pause (Ctrl+Shift+P)")
        elif state == "paused":
            self._play_action.setText("▶  Resume (Ctrl+Shift+P)")
        else:
            self._play_action.setText("▶  Play (Ctrl+Shift+P)")
            
        if state == "recording":
            self._play_action.setEnabled(False)
