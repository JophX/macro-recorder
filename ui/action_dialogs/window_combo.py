"""Reusable window selector combo widget with refresh button."""

from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QComboBox, QToolButton, QLabel
from PySide6.QtCore import Qt
from core.window_manager import get_open_windows
from ui.theme import Colors


class WindowComboWidget(QWidget):
    """
    An editable QComboBox populated with open window titles, plus a refresh
    button. Users can both type a window name AND pick from the list.
    
    Usage:
        self.window_combo = WindowComboWidget()
        form.addRow("Window:", self.window_combo)
        
        # Get/set value:
        self.window_combo.current_text()
        self.window_combo.set_text("Notepad")
    """
    LAST_SELECTED_WINDOW = ""

    def __init__(self, parent=None, placeholder: str = "Leave empty for full screen"):
        super().__init__(parent)

        # Set up a vertical layout as the primary widget layout to house the controls and the notice label
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(2)

        # Top row layout for the combo box and refresh button
        top_layout = QHBoxLayout()
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(4)

        self.combo = QComboBox()
        self.combo.setEditable(True)
        self.combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo.lineEdit().setPlaceholderText(placeholder)
        self.combo.setMinimumWidth(200)
        top_layout.addWidget(self.combo, 1)

        self.btn_refresh = QToolButton()
        self.btn_refresh.setText("↻")
        self.btn_refresh.setToolTip("Refresh window list")
        self.btn_refresh.setFixedSize(28, 28)
        self.btn_refresh.setStyleSheet(f"""
            QToolButton {{
                background-color: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 4px;
                font-size: 14px;
                color: {Colors.TEXT_SECONDARY};
            }}
            QToolButton:hover {{
                background-color: {Colors.BG_LIGHT};
                color: {Colors.ACCENT_BLUE};
            }}
        """)
        self.btn_refresh.clicked.connect(self.refresh)
        top_layout.addWidget(self.btn_refresh)
        
        main_layout.addLayout(top_layout)

        # Create notice label (hidden by default)
        self.lbl_notice = QLabel("ℹ️ Target window auto-selected from preceding action")
        self.lbl_notice.setStyleSheet(f"color: {Colors.ACCENT_CYAN}; font-size: 8.5pt; font-style: italic; margin-top: 2px;")
        self.lbl_notice.setVisible(False)
        main_layout.addWidget(self.lbl_notice)

        # Populate on creation
        self.refresh()

        # Set default to last selected window if available
        if WindowComboWidget.LAST_SELECTED_WINDOW:
            self.set_text(WindowComboWidget.LAST_SELECTED_WINDOW)

        # Connect signal to update the globally shared last selected window title and clear the notice on interaction
        self.combo.currentTextChanged.connect(self._on_text_changed)

    def _on_text_changed(self, text):
        WindowComboWidget.LAST_SELECTED_WINDOW = text
        self.lbl_notice.setVisible(False)

    def show_auto_selected_notice(self, show: bool):
        """Show or hide the auto-selected notice label."""
        self.lbl_notice.setVisible(show)

    def refresh(self):
        """Reload the list of open windows, preserving the current text."""
        self.combo.blockSignals(True)
        current = self.combo.currentText()
        self.combo.clear()
        self.combo.addItem("")  # Allow empty (full screen)
        try:
            titles = get_open_windows()
            # Filter out our own window
            titles = [t for t in titles if "Macro Recorder" not in t]
            self.combo.addItems(titles)
        except Exception:
            pass
        # Restore previous text
        if current:
            self.combo.setCurrentText(current)
        self.combo.blockSignals(False)

    def current_text(self) -> str:
        return self.combo.currentText()

    def set_text(self, text: str):
        self.combo.blockSignals(True)
        self.combo.setCurrentText(text)
        WindowComboWidget.LAST_SELECTED_WINDOW = text
        self.combo.blockSignals(False)
