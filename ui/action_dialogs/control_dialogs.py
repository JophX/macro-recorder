"""Dialogs for configuring control flow actions."""

from PySide6.QtWidgets import QFormLayout, QLineEdit, QSpinBox, QHBoxLayout, QLabel
from ui.action_dialogs.base_dialog import BaseActionDialog
from ui.action_dialogs.window_combo import WindowComboWidget
from ui.action_dialogs.time_widgets import DurationInput
from core.actions import WindowFocusAction, BeepAction


class WindowFocusDialog(BaseActionDialog):
    def __init__(self, parent=None):
        super().__init__(parent, title="Window Focus")

        form = QFormLayout()

        # Window selector (type or pick from list)
        self.window_combo = WindowComboWidget(placeholder="Type or select a window")
        form.addRow("Window:", self.window_combo)

        self.input_class = QLineEdit()
        self.input_class.setPlaceholderText("Optional — Chrome_WidgetWin_1")
        form.addRow("Class Name:", self.input_class)

        # Geometry
        geo_layout = QHBoxLayout()
        self.spin_x = QSpinBox(); self.spin_x.setRange(-9999, 9999)
        self.spin_y = QSpinBox(); self.spin_y.setRange(-9999, 9999)
        self.spin_w = QSpinBox(); self.spin_w.setRange(0, 9999)
        self.spin_h = QSpinBox(); self.spin_h.setRange(0, 9999)

        geo_layout.addWidget(QLabel("X:")); geo_layout.addWidget(self.spin_x)
        geo_layout.addWidget(QLabel("Y:")); geo_layout.addWidget(self.spin_y)
        geo_layout.addWidget(QLabel("W:")); geo_layout.addWidget(self.spin_w)
        geo_layout.addWidget(QLabel("H:")); geo_layout.addWidget(self.spin_h)

        form.addRow("Position/Size:", geo_layout)

        self.content_layout.addLayout(form)
        self.window_combo.combo.currentTextChanged.connect(self._update_validation)
        self._update_validation()

    def _update_validation(self):
        """Ensure a window title is provided to focus."""
        window = self.window_combo.current_text().strip()
        if not window:
            self.set_validation_message("⚠️ Please specify a target window to focus", is_error=True)
        else:
            self.set_validation_message(f"ℹ️ Will search and bring window '{window}' to the foreground")

    def load_action(self, action: WindowFocusAction):
        super().load_action(action)
        self.window_combo.set_text(action.window_title)
        self.input_class.setText(action.window_class)
        self.spin_x.setValue(action.window_x)
        self.spin_y.setValue(action.window_y)
        self.spin_w.setValue(action.window_width)
        self.spin_h.setValue(action.window_height)

    def save_action(self, action: WindowFocusAction):
        super().save_action(action)
        action.window_title = self.window_combo.current_text()
        action.window_class = self.input_class.text()
        action.window_x = self.spin_x.value()
        action.window_y = self.spin_y.value()
        action.window_width = self.spin_w.value()
        action.window_height = self.spin_h.value()


class BeepDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Play Sound (Beep)")
        form = QFormLayout()

        self.spin_freq = QSpinBox()
        self.spin_freq.setRange(37, 32767)
        self.spin_freq.setValue(800)
        self.spin_freq.setSuffix(" Hz")
        form.addRow("Frequency:", self.spin_freq)

        self.duration_input = DurationInput(
            initial_ms=300,
            show_hours=False,
            existing_vars=existing_vars,
            min_ms=10,
            max_ms=10000
        )
        form.addRow("Duration:", self.duration_input)

        # Premium Play Sample button
        from PySide6.QtWidgets import QPushButton
        from ui.theme import Colors
        import threading
        import winsound

        self.btn_play = QPushButton("🎵 Play Sample Beep")
        self.btn_play.setStyleSheet(f"""
            QPushButton {{
                background-color: {Colors.BG_LIGHTER};
                color: {Colors.ACCENT_GREEN};
                border: 1px solid {Colors.BORDER_LIGHT};
                border-radius: 4px;
                padding: 6px 12px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {Colors.HOVER_BG};
                color: {Colors.ACCENT_BLUE};
                border: 1px solid {Colors.ACCENT_BLUE};
            }}
            QPushButton:pressed {{
                background-color: {Colors.BG_MEDIUM};
            }}
        """)
        self.btn_play.clicked.connect(self._play_sample)
        form.addRow("", self.btn_play)

        self.content_layout.addLayout(form)

    def _play_sample(self):
        import threading
        import winsound
        freq = self.spin_freq.value()
        try:
            dur = int(float(self.duration_input.value() or "300"))
        except (ValueError, TypeError):
            dur = 300
        
        def run():
            try:
                winsound.Beep(freq, dur)
            except Exception:
                pass
                
        threading.Thread(target=run, daemon=True).start()

    def load_action(self, action: BeepAction):
        super().load_action(action)
        self.spin_freq.setValue(action.frequency)
        self.duration_input.set_value(str(action.duration_ms))

    def save_action(self, action: BeepAction):
        super().save_action(action)
        action.frequency = self.spin_freq.value()
        action.duration_ms = int(float(self.duration_input.value() or "300"))
