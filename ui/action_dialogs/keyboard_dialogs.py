"""Dialogs for configuring keyboard and text actions."""

from PySide6.QtWidgets import (
    QFormLayout, QComboBox, QLineEdit, QHBoxLayout, QCheckBox, QTextEdit, QSpinBox, QToolButton, QMenu, QLabel
)
from PySide6.QtCore import Qt

from ui.action_dialogs.base_dialog import BaseActionDialog, VarLineEdit, VarNameEdit, _VAR_BTN_STYLE
from ui.action_dialogs.time_widgets import DurationInput
from ui.theme import Colors
from core.actions import KeyPressAction, TextAction, WaitKeyAction, CheckKeyStateAction


class KeyPressDialog(BaseActionDialog):
    def __init__(self, parent=None):
        super().__init__(parent, title="Key Press")

        form = QFormLayout()
        
        self.input_key = QLineEdit()
        self.input_key.setPlaceholderText("enter, space, a, b")
        form.addRow("Key:", self.input_key)

        self.combo_type = QComboBox()
        self.combo_type.addItems(["Press and Release (Tap)", "Press down", "Release up"])
        form.addRow("Action:", self.combo_type)

        mod_layout = QHBoxLayout()
        self.chk_ctrl = QCheckBox("Ctrl")
        self.chk_alt = QCheckBox("Alt")
        self.chk_shift = QCheckBox("Shift")
        self.chk_win = QCheckBox("Win")
        mod_layout.addWidget(self.chk_ctrl)
        mod_layout.addWidget(self.chk_alt)
        mod_layout.addWidget(self.chk_shift)
        mod_layout.addWidget(self.chk_win)
        mod_layout.addStretch()
        form.addRow("Modifiers:", mod_layout)

        self.content_layout.addLayout(form)

    def load_action(self, action: KeyPressAction):
        super().load_action(action)
        self.input_key.setText(action.key)
        
        type_map = {"tap": 0, "press": 1, "release": 2}
        self.combo_type.setCurrentIndex(type_map.get(action.press_type, 0))
        
        self.chk_ctrl.setChecked("ctrl" in action.modifiers)
        self.chk_alt.setChecked("alt" in action.modifiers)
        self.chk_shift.setChecked("shift" in action.modifiers)
        self.chk_win.setChecked("win" in action.modifiers)

    def save_action(self, action: KeyPressAction):
        super().save_action(action)
        action.key = self.input_key.text()
        
        idx = self.combo_type.currentIndex()
        action.press_type = ["tap", "press", "release"][idx]
        
        mods = []
        if self.chk_ctrl.isChecked(): mods.append("ctrl")
        if self.chk_alt.isChecked(): mods.append("alt")
        if self.chk_shift.isChecked(): mods.append("shift")
        if self.chk_win.isChecked(): mods.append("win")
        action.modifiers = mods


class TextDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Text Output")
        self.existing_vars = existing_vars or {}

        form = QFormLayout()
        
        txt_layout = QHBoxLayout()
        self.text_edit = QTextEdit()
        self.text_edit.setPlaceholderText("Enter text to type... Use {VAR_NAME} to insert variables.")
        self.text_edit.setMinimumHeight(100)
        txt_layout.addWidget(self.text_edit, 1)

        self.btn_var = QToolButton()
        self.btn_var.setText("{ } ▼")
        self.btn_var.setToolTip("Insert a variable reference")
        self.btn_var.setStyleSheet(_VAR_BTN_STYLE)
        self.btn_var.clicked.connect(self._show_var_menu)
        txt_layout.addWidget(self.btn_var, 0, Qt.AlignmentFlag.AlignTop)
        
        form.addRow("Text:", txt_layout)

        self.combo_mode = QComboBox()
        self.combo_mode.addItems(["Instant (Paste)", "Key-by-key", "Human-like (Random delays)"])
        form.addRow("Typing Mode:", self.combo_mode)

        self.duration_input = DurationInput(
            initial_ms=50,
            show_hours=False,
            existing_vars=existing_vars,
            min_ms=0,
            max_ms=5000
        )
        form.addRow("Key Delay:", self.duration_input)

        self.content_layout.addLayout(form)

    def _show_var_menu(self):
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 8px;
                padding: 4px;
            }}
            QMenu::item {{
                padding: 6px 16px;
                border-radius: 4px;
            }}
            QMenu::item:selected {{
                background-color: {Colors.ACCENT_BLUE};
                color: white;
            }}
            QMenu::item:disabled {{
                color: {Colors.TEXT_DISABLED};
            }}
        """)
        added_custom = False
        if self.existing_vars:
            sect = menu.addAction("--- Custom Variables ---")
            sect.setEnabled(False)
            for var, v_type in self.existing_vars.items():
                action = menu.addAction(f"{{{var}}}  ({v_type})")
                action.triggered.connect(lambda checked, v=var: self._insert_var(v))
                added_custom = True
                
        added_sys = False
        from config import SYSTEM_VARIABLES
        sys_vars = SYSTEM_VARIABLES
        if sys_vars:
            if added_custom:
                menu.addSeparator()
            sect = menu.addAction("--- System Variables ---")
            sect.setEnabled(False)
            for var, v_type in sys_vars.items():
                action = menu.addAction(f"{{{var}}}  ({v_type})")
                action.triggered.connect(lambda checked, v=var: self._insert_var(v))
                added_sys = True

        if not added_custom and not added_sys:
            menu.addAction("No variables defined yet").setEnabled(False)
        menu.exec(self.btn_var.mapToGlobal(self.btn_var.rect().bottomLeft()))

    def _insert_var(self, var_name):
        cursor = self.text_edit.textCursor()
        cursor.insertText(f"{{{var_name}}}")
        self.text_edit.setFocus()

    def load_action(self, action: TextAction):
        super().load_action(action)
        self.text_edit.setPlainText(action.text)
        
        mode_map = {"instant": 0, "key_by_key": 1, "human_like": 2}
        self.combo_mode.setCurrentIndex(mode_map.get(action.typing_mode, 0))
        self.duration_input.set_value(str(action.delay_ms))

    def save_action(self, action: TextAction):
        super().save_action(action)
        action.text = self.text_edit.toPlainText()
        
        idx = self.combo_mode.currentIndex()
        action.typing_mode = ["instant", "key_by_key", "human_like"][idx]
        action.delay_ms = int(float(self.duration_input.value() or "50"))

class WaitKeyDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Wait for Keypress")
        form = QFormLayout()
        
        self.combo_mode = QComboBox()
        self.combo_mode.addItems(["Wait for ANY Key", "Wait for Specific Key"])
        self.combo_mode.currentIndexChanged.connect(self._on_mode_changed)
        form.addRow("Mode:", self.combo_mode)
        
        self.input_key = QLineEdit()
        self.input_key.setPlaceholderText("enter, esc, a")
        self.lbl_key = QLabel("Target Key:")
        form.addRow(self.lbl_key, self.input_key)
        
        self.timeout_input = DurationInput(
            initial_ms=0,
            show_hours=True,
            existing_vars=existing_vars,
            min_ms=0,
            max_ms=86400000
        )
        form.addRow("Timeout (0 = infinite):", self.timeout_input)
        
        self.input_key_var = VarNameEdit("PRESSED_KEY", existing_vars, default_base="PRESSED_KEY")
        form.addRow("Save pressed key to:", self.input_key_var)
        
        self.input_success_var = VarNameEdit("KEY_SUCCESS", existing_vars, default_base="KEY_SUCCESS")
        form.addRow("Save success to:", self.input_success_var)

        self.content_layout.addLayout(form)
        self._on_mode_changed(0)

    def _on_mode_changed(self, idx):
        visible = (idx == 1)
        self.input_key.setVisible(visible)
        self.lbl_key.setVisible(visible)

    def load_action(self, action: WaitKeyAction):
        super().load_action(action)
        self.combo_mode.setCurrentIndex(0 if action.wait_mode == "any" else 1)
        self.input_key.setText(action.target_key)
        self.timeout_input.set_value(str(action.timeout_ms))
        self.input_key_var.setText(action.out_key_var)
        self.input_success_var.setText(action.out_success_var)

    def save_action(self, action: WaitKeyAction):
        super().save_action(action)
        action.wait_mode = "any" if self.combo_mode.currentIndex() == 0 else "specific"
        action.target_key = self.input_key.text()
        action.timeout_ms = int(float(self.timeout_input.value() or "0"))
        action.out_key_var = self.input_key_var.text()
        action.out_success_var = self.input_success_var.text()

class CheckKeyDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Check Key State (Is it held down?)")
        form = QFormLayout()
        
        self.input_key = QLineEdit()
        self.input_key.setPlaceholderText("shift, esc, ctrl, alt")
        form.addRow("Key to Check:", self.input_key)
        
        self.input_state_var = VarNameEdit("IS_HELD", existing_vars, default_base="IS_HELD")
        form.addRow("Save result to:", self.input_state_var)
        
        self.content_layout.addLayout(form)

    def load_action(self, action: CheckKeyStateAction):
        super().load_action(action)
        self.input_key.setText(action.target_key)
        self.input_state_var.setText(action.out_state_var)

    def save_action(self, action: CheckKeyStateAction):
        super().save_action(action)
        action.target_key = self.input_key.text()
        action.out_state_var = self.input_state_var.text()
