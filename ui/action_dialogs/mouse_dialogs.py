"""Dialogs for configuring mouse actions."""

from PySide6.QtWidgets import (
    QFormLayout, QComboBox, QSpinBox, QHBoxLayout, QPushButton, QLabel, QCheckBox, QLineEdit, QDoubleSpinBox
)
from PySide6.QtCore import Qt

from ui.action_dialogs.base_dialog import BaseActionDialog, VarLineEdit
from ui.action_dialogs.time_widgets import DurationInput
from core.actions import MouseClickAction, MouseMoveAction, ScrollAction


class MouseClickDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Mouse Click")

        form = QFormLayout()
        
        # Coordinates
        coord_layout = QHBoxLayout()
        self.input_x = VarLineEdit("{VAR_X} or 500", existing_vars, allowed_types=["number"])
        self.input_y = VarLineEdit("{VAR_Y} or 300", existing_vars, allowed_types=["number"])
        
        self.btn_pick = QPushButton("Pick...")
        self.btn_pick.setToolTip("Pick coordinate from full screen")
        self.btn_pick.clicked.connect(self._start_point_pick)
        
        coord_layout.addWidget(QLabel("X:"))
        coord_layout.addWidget(self.input_x)
        coord_layout.addWidget(QLabel("Y:"))
        coord_layout.addWidget(self.input_y)
        coord_layout.addWidget(self.btn_pick)
        coord_layout.addStretch()
        
        form.addRow("Position:", coord_layout)

        # Button
        self.combo_button = QComboBox()
        self.combo_button.addItems(["Left", "Right", "Middle"])
        form.addRow("Button:", self.combo_button)

        # Click Type
        self.combo_type = QComboBox()
        self.combo_type.addItems(["Single Click", "Double Click", "Triple Click", "Button Down", "Button Up"])
        form.addRow("Click Type:", self.combo_type)

        # Modifiers
        mod_layout = QHBoxLayout()
        self.chk_ctrl = QCheckBox("Ctrl")
        self.chk_alt = QCheckBox("Alt")
        self.chk_shift = QCheckBox("Shift")
        mod_layout.addWidget(self.chk_ctrl)
        mod_layout.addWidget(self.chk_alt)
        mod_layout.addWidget(self.chk_shift)
        mod_layout.addStretch()
        form.addRow("Modifiers:", mod_layout)

        self.content_layout.addLayout(form)
        self.input_x.line_edit.textChanged.connect(self._validate_coords)
        self.input_y.line_edit.textChanged.connect(self._validate_coords)

    def _validate_coords(self):
        """Verify absolute coordinates are within the primary monitor boundary."""
        x_str = self.input_x.text().strip()
        y_str = self.input_y.text().strip()
        from PySide6.QtWidgets import QApplication
        screen = QApplication.primaryScreen().geometry()
        sw, sh = screen.width(), screen.height()
        try:
            if x_str.isdigit() and y_str.isdigit():
                x = int(x_str)
                y = int(y_str)
                if x < 0 or x > sw or y < 0 or y > sh:
                    self.set_validation_message(f"⚠️ Coordinates ({x}, {y}) lie outside primary screen boundary ({sw}x{sh})", is_error=False)
                    return
        except Exception:
            pass
        self.set_validation_message("")

    def _start_point_pick(self):
        from core.image_finder import capture_window, _find_hwnd
        from ui.action_dialogs.overlay import pil_to_qpixmap, ZoomedPointSelectorDialog
        from ui.action_dialogs.window_combo import WindowComboWidget
        import win32gui
        
        window_title = WindowComboWidget.LAST_SELECTED_WINDOW
        mode = "gdi"
        
        pil_img = capture_window(window_title, mode)
        if not pil_img:
            # Fallback to full screen if window capture fails
            window_title = ""
            pil_img = capture_window("", mode)
            if not pil_img:
                return
                
        self._pick_offset_x = 0
        self._pick_offset_y = 0
        
        if window_title:
            hwnd = _find_hwnd(window_title)
            if hwnd:
                try:
                    l, t, _, _ = win32gui.GetWindowRect(hwnd)
                    self._pick_offset_x = l
                    self._pick_offset_y = t
                except Exception:
                    pass
                    
        pixmap = pil_to_qpixmap(pil_img)
        self.setWindowOpacity(0.0)
        
        self.selector = ZoomedPointSelectorDialog(pixmap, self)
        self.selector.point_selected.connect(self._on_zoomed_point_selected)
        self.selector.finished.connect(lambda: self.setWindowOpacity(1.0))
        self.selector.exec()

    def _on_zoomed_point_selected(self, x, y, color):
        # Translate to absolute screen coordinates
        abs_x = self._pick_offset_x + x
        abs_y = self._pick_offset_y + y
        self.input_x.setText(str(abs_x))
        self.input_y.setText(str(abs_y))
        self.setWindowOpacity(1.0)

    def load_action(self, action: MouseClickAction):
        super().load_action(action)
        self.input_x.setText(str(action.x))
        self.input_y.setText(str(action.y))
        self.combo_button.setCurrentText(action.button.capitalize())
        
        type_map = {"single": 0, "double": 1, "triple": 2}
        self.combo_type.setCurrentIndex(type_map.get(action.click_type, 0))
        
        self.chk_ctrl.setChecked("ctrl" in action.modifiers)
        self.chk_alt.setChecked("alt" in action.modifiers)
        self.chk_shift.setChecked("shift" in action.modifiers)

    def save_action(self, action: MouseClickAction):
        super().save_action(action)
        action.x = self.input_x.text().strip()
        action.y = self.input_y.text().strip()
        action.button = self.combo_button.currentText().lower()
        
        idx = self.combo_type.currentIndex()
        action.click_type = ["single", "double", "triple", "down", "up"][idx]
        
        mods = []
        if self.chk_ctrl.isChecked(): mods.append("ctrl")
        if self.chk_alt.isChecked(): mods.append("alt")
        if self.chk_shift.isChecked(): mods.append("shift")
        action.modifiers = mods


class MouseMoveDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Mouse Move")
        form = QFormLayout()
        
        coord_layout = QHBoxLayout()
        self.input_x = VarLineEdit("{VAR_X} or 500", existing_vars, allowed_types=["number"])
        self.input_y = VarLineEdit("{VAR_Y} or 300", existing_vars, allowed_types=["number"])
        
        self.btn_pick = QPushButton("Pick...")
        self.btn_pick.setToolTip("Pick coordinate from full screen")
        self.btn_pick.clicked.connect(self._start_point_pick)
        
        coord_layout.addWidget(QLabel("X:"))
        coord_layout.addWidget(self.input_x)
        coord_layout.addWidget(QLabel("Y:"))
        coord_layout.addWidget(self.input_y)
        coord_layout.addWidget(self.btn_pick)
        coord_layout.addStretch()
        
        form.addRow("End Position:", coord_layout)
        
        self.duration_input = DurationInput(
            initial_ms=0,
            show_hours=True,
            existing_vars=existing_vars,
            min_ms=0,
            max_ms=86400000
        )
        form.addRow("Duration:", self.duration_input)
        
        self.content_layout.addLayout(form)
        self.input_x.line_edit.textChanged.connect(self._validate_coords)
        self.input_y.line_edit.textChanged.connect(self._validate_coords)

    def _validate_coords(self):
        """Verify absolute coordinates are within the primary monitor boundary."""
        x_str = self.input_x.text().strip()
        y_str = self.input_y.text().strip()
        from PySide6.QtWidgets import QApplication
        screen = QApplication.primaryScreen().geometry()
        sw, sh = screen.width(), screen.height()
        try:
            if x_str.isdigit() and y_str.isdigit():
                x = int(x_str)
                y = int(y_str)
                if x < 0 or x > sw or y < 0 or y > sh:
                    self.set_validation_message(f"⚠️ Coordinates ({x}, {y}) lie outside primary screen boundary ({sw}x{sh})", is_error=False)
                    return
        except Exception:
            pass
        self.set_validation_message("")

    def _start_point_pick(self):
        from core.image_finder import capture_window, _find_hwnd
        from ui.action_dialogs.overlay import pil_to_qpixmap, ZoomedPointSelectorDialog
        from ui.action_dialogs.window_combo import WindowComboWidget
        import win32gui
        
        window_title = WindowComboWidget.LAST_SELECTED_WINDOW
        mode = "gdi"
        
        pil_img = capture_window(window_title, mode)
        if not pil_img:
            # Fallback to full screen if window capture fails
            window_title = ""
            pil_img = capture_window("", mode)
            if not pil_img:
                return
                
        self._pick_offset_x = 0
        self._pick_offset_y = 0
        
        if window_title:
            hwnd = _find_hwnd(window_title)
            if hwnd:
                try:
                    l, t, _, _ = win32gui.GetWindowRect(hwnd)
                    self._pick_offset_x = l
                    self._pick_offset_y = t
                except Exception:
                    pass
                    
        pixmap = pil_to_qpixmap(pil_img)
        self.setWindowOpacity(0.0)
        
        self.selector = ZoomedPointSelectorDialog(pixmap, self)
        self.selector.point_selected.connect(self._on_zoomed_point_selected)
        self.selector.finished.connect(lambda: self.setWindowOpacity(1.0))
        self.selector.exec()

    def _on_zoomed_point_selected(self, x, y, color):
        # Translate to absolute screen coordinates
        abs_x = self._pick_offset_x + x
        abs_y = self._pick_offset_y + y
        self.input_x.setText(str(abs_x))
        self.input_y.setText(str(abs_y))
        self.setWindowOpacity(1.0)

    def load_action(self, action: MouseMoveAction):
        super().load_action(action)
        self.input_x.setText(str(action.x))
        self.input_y.setText(str(action.y))
        # Duration field stores seconds; convert to ms for widget
        try:
            secs = float(action.duration)
            self.duration_input.set_value(str(int(secs * 1000)))
        except (ValueError, TypeError):
            # Contains a variable expression — pass through
            self.duration_input.set_value(action.duration)

    def save_action(self, action: MouseMoveAction):
        super().save_action(action)
        action.x = self.input_x.text().strip()
        action.y = self.input_y.text().strip()
        # Convert ms back to seconds for storage
        raw = self.duration_input.value()
        try:
            ms = float(raw)
            action.duration = str(ms / 1000.0)
        except (ValueError, TypeError):
            # Variable expression — store as-is
            action.duration = raw


class ScrollDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Scroll Wheel")

        form = QFormLayout()
        
        self.spin_dy = VarLineEdit("Positive = Up, Negative = Down", existing_vars, allowed_types=["number"])
        self.spin_dx = VarLineEdit("Horizontal scroll", existing_vars, allowed_types=["number"])
        
        form.addRow("Vertical (dy):", self.spin_dy)
        form.addRow("Horizontal (dx):", self.spin_dx)

        self.content_layout.addLayout(form)

    def load_action(self, action: ScrollAction):
        super().load_action(action)
        self.spin_dx.setText(str(action.dx))
        self.spin_dy.setText(str(action.dy))

    def save_action(self, action: ScrollAction):
        super().save_action(action)
        action.dx = self.spin_dx.text().strip()
        action.dy = self.spin_dy.text().strip()
