"""Dialogs for configuring logic flow actions (If, Goto, Label, Variable)."""

from PySide6.QtWidgets import (
    QFormLayout, QLineEdit, QComboBox, QCheckBox, QStackedWidget, QWidget,
    QSpinBox, QLabel, QHBoxLayout, QPushButton, QVBoxLayout
)
from PySide6.QtCore import QDate, QTime, QTimer
from ui.action_dialogs.base_dialog import BaseActionDialog, VarNameEdit, VarLineEdit
from ui.action_dialogs.time_widgets import TimeOfDayInput
from ui.theme import Colors
from core.actions import IfAction, GotoAction, LabelAction, VariableAction, GroupAction, StringOperationAction, LoopAction
from config import SYSTEM_VARIABLES
import datetime

class IfDialog(BaseActionDialog):
    _SYS_VARS = SYSTEM_VARIABLES

    # Map display names to internal/stored values for the player
    _MATCH_DISPLAY_TO_INTERNAL = {
        "equals": "equals",
        "not equals": "not equals",
        "greater than": ">",
        "less than": "<",
        "greater or equal": ">=",
        "less or equal": "<=",
        "is true": "is true",
        "is false": "is false",
        "contains": "contains",
        "does not contain": "does not contain",
        "is empty": "is empty",
        "is not empty": "is not empty",
        "matches pattern (regex)": "regex",
    }
    _MATCH_INTERNAL_TO_DISPLAY = {v: k for k, v in _MATCH_DISPLAY_TO_INTERNAL.items()}
    # Legacy symbol aliases that also map to display names
    _MATCH_INTERNAL_TO_DISPLAY.update({
        "==": "equals",
        "!=": "not equals",
        "regex": "matches pattern (regex)",
    })

    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="If Condition")
        self.existing_vars = existing_vars or {}
        self._is_legacy = False
        
        form = QFormLayout()
        
        # Hidden combo_type — only shown when loading legacy actions
        self.combo_type = QComboBox()
        self.combo_type.addItems(["variable_matches"])
        self.combo_type.currentTextChanged.connect(self._on_type_changed)
        self.lbl_condition_type = QLabel("Condition Type:")
        form.addRow(self.lbl_condition_type, self.combo_type)
        self.combo_type.setVisible(False)
        self.lbl_condition_type.setVisible(False)

        # Variable match fields (always visible for new actions)
        self.var_name = VarNameEdit("OCR_TEXT", existing_vars, show_system_vars=True, default_base="OCR_TEXT", creation_mode=False, allowed_types=["text", "number", "boolean", "time", "date", "list"])
        self.var_name.line_edit.textChanged.connect(self._on_var_changed)
        
        self.var_match = QComboBox()
        self.var_match.currentTextChanged.connect(self._update_if_val_state)
        self.var_val = VarLineEdit("Expected Value", self.existing_vars)
        
        form.addRow("Variable Name:", self.var_name)
        form.addRow("Condition:", self.var_match)
        form.addRow("Expected Value:", self.var_val)
        
        # Legacy placeholder (hidden by default, shown only for legacy actions)
        self.lbl_legacy = QLabel("⚠️ <i>Legacy condition mode active. Values are read-only.</i>")
        self.lbl_legacy.setStyleSheet(f"color: {Colors.TEXT_SECONDARY};")
        self.lbl_legacy.setVisible(False)
        form.addRow(self.lbl_legacy)

        self.content_layout.addLayout(form)
        self._on_var_changed(self.var_name.text())

    def _on_type_changed(self, ctype: str):
        is_var = (ctype == "variable_matches")
        self.var_name.setVisible(is_var)
        self.var_match.setVisible(is_var)
        self.var_val.setVisible(is_var)
        self.lbl_legacy.setVisible(not is_var)

    def _on_var_changed(self, var_name: str):
        var_name = var_name.strip().strip('{}').strip()
        if var_name in self._SYS_VARS:
            v_type = self._SYS_VARS[var_name]
        else:
            v_type = self.existing_vars.get(var_name, "text")
            
        self.var_match.blockSignals(True)
        self.var_match.clear()
        
        if v_type == "boolean":
            self.var_match.addItems(["is true", "is false"])
        elif v_type == "number" or v_type == "time":
            self.var_match.addItems(["equals", "not equals", "greater than", "less than", "greater or equal", "less or equal"])
        elif v_type == "list":
            self.var_match.addItems(["contains", "does not contain", "is empty", "is not empty"])
        else:
            self.var_match.addItems(["contains", "does not contain", "equals", "not equals", "matches pattern (regex)"])
            
        self.var_match.blockSignals(False)
        self._update_if_val_state()

    def _update_if_val_state(self):
        op = self.var_match.currentText()
        if op in ("is true", "is false", "is empty", "is not empty"):
            self.var_val.setEnabled(False)
            self.var_val.setPlaceholderText("N/A for boolean/empty check")
        else:
            self.var_val.setEnabled(True)
            var_name = self.var_name.text().strip().strip('{}').strip()
            if var_name in self._SYS_VARS:
                v_type = self._SYS_VARS[var_name]
            else:
                v_type = self.existing_vars.get(var_name, "text")
                
            if v_type == "number" or v_type == "time":
                self.var_val.setPlaceholderText("Number / Expression")
            elif v_type == "list":
                self.var_val.setPlaceholderText("Item to match")
            else:
                self.var_val.setPlaceholderText("Expected Value")

    def load_action(self, action: IfAction):
        super().load_action(action)
        
        # Dynamically show legacy UI if loading a non-variable_matches action
        if action.condition_type not in ["variable_matches"]:
            self._is_legacy = True
            self.combo_type.addItem(action.condition_type)
            self.combo_type.setVisible(True)
            self.lbl_condition_type.setVisible(True)
            
        self.combo_type.setCurrentText(action.condition_type)
        if action.condition_type == "variable_matches":
            self.var_name.setText(action.variable_name)  # Triggers _on_var_changed
            # Map internal match_type to display name
            display = self._MATCH_INTERNAL_TO_DISPLAY.get(action.match_type, action.match_type)
            self.var_match.setCurrentText(display)
            self.var_val.setText(action.expected_text)

    def save_action(self, action: IfAction):
        super().save_action(action)
        action.condition_type = self.combo_type.currentText()
        if action.condition_type == "variable_matches":
            action.variable_name = self.var_name.text()
            # Map display name back to internal match_type for the player
            display_text = self.var_match.currentText()
            action.match_type = self._MATCH_DISPLAY_TO_INTERNAL.get(display_text, display_text)
            action.expected_text = self.var_val.text()

class VariableDialog(BaseActionDialog):
    _SYS_VARS = SYSTEM_VARIABLES

    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Modify Variable")
        self.existing_vars = existing_vars or {}
        self._building = True  # Prevent premature signal handling

        # QTimer for dynamic system variables live preview
        self.live_timer = QTimer()
        self.live_timer.setInterval(1000)
        self.live_timer.timeout.connect(self._on_live_timer_tick)

        # Premium header status card to show exactly what variable is being modified
        self.header_card = QLabel()
        self.header_card.setStyleSheet(f"""
            QLabel {{
                background-color: {Colors.HOVER_BG};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 8px;
                padding: 10px 12px;
                color: {Colors.TEXT_PRIMARY};
                font-size: 9.5pt;
                font-weight: 500;
            }}
        """)
        self.header_card.setWordWrap(True)
        self.header_card.setText("💡 <i>Please enter a Variable Name below to begin.</i>")
        self.content_layout.addWidget(self.header_card)

        form = QFormLayout()

        self.input_name = VarNameEdit("USER_COUNT", self.existing_vars, default_base="MY_VAR", creation_mode=False, allowed_types=["text", "number", "boolean", "time", "date", "list"])
        self.input_name.line_edit.textChanged.connect(self._update_type_lock)
        form.addRow("Variable Name:", self.input_name)

        self.combo_var_type = QComboBox()
        self.combo_var_type.addItems(["text", "number", "boolean", "time", "date", "list"])
        self.combo_var_type.currentTextChanged.connect(self._on_type_changed)
        form.addRow("Variable Type:", self.combo_var_type)

        # Standard Value Input (VarLineEdit) is ALWAYS visible, allowing users to type, insert variables, or delete at any time.
        self.input_val = VarLineEdit("Value, {OTHER_VAR}, or Expression", self.existing_vars)
        self.input_val.line_edit.textChanged.connect(self._update_type_lock)
        self.input_val.line_edit.textChanged.connect(self._on_text_val_changed)
        form.addRow("Value:", self.input_val)

        self.lbl_hint = QLabel("Plain text naturally concatenates: {A} and {B}")
        self.lbl_hint.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-size: 8pt;")
        form.addRow("", self.lbl_hint)

        # --- Advanced Options progressive disclosure section ---
        self.btn_advanced = QPushButton("▶  Advanced Options")
        self.btn_advanced.setCheckable(True)
        self.btn_advanced.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                color: {Colors.ACCENT_BLUE};
                text-align: left;
                padding: 4px 0px;
                font-weight: bold;
                font-size: 9.5pt;
            }}
            QPushButton:hover {{
                color: {Colors.TEXT_PRIMARY};
            }}
        """)
        form.addRow("", self.btn_advanced)

        self.advanced_container = QWidget()
        adv_form = QFormLayout(self.advanced_container)
        adv_form.setContentsMargins(0, 4, 0, 0)
        adv_form.setSpacing(6)

        self.combo_op = QComboBox()
        self.combo_op.addItems(["Set (=)", "Add (+)", "Subtract (-)", "Multiply (*)", "Divide (/)"])
        self.combo_op.currentIndexChanged.connect(self._update_type_lock)
        adv_form.addRow("Operation:", self.combo_op)

        # Global Value Input Mode dropdown (Standard vs. Math/Expression)
        self.combo_mode = QComboBox()
        self.combo_mode.addItems(["Static Value (Spinbox / Date Selector / Text)", "Math Expression / System Variable"])
        self.combo_mode.currentIndexChanged.connect(self._on_mode_changed)
        adv_form.addRow("Input Mode:", self.combo_mode)

        # --- Stacked Quick Adjust Helper Area (shown underneath the text field) ---
        self.value_stack = QStackedWidget()

        # Page 0: Standard empty helper page (when no helper is active)
        self._page_empty = QWidget()
        self.value_stack.addWidget(self._page_empty)  # index 0

        # Page 1: Time input capsule helper
        self.time_input = TimeOfDayInput()
        self.time_input.value_changed.connect(self._on_time_helper_changed)
        self.value_stack.addWidget(self.time_input)  # index 1

        # Page 2: Date input capsule helper
        self._page_date = QWidget()
        date_layout = QVBoxLayout(self._page_date)
        date_layout.setContentsMargins(0, 0, 0, 0)
        date_layout.setSpacing(6)

        date_row = QHBoxLayout()
        date_row.setSpacing(6)
        self.spin_year = QSpinBox(); self.spin_year.setRange(2000, 2099); self.spin_year.setPrefix("Y: ")
        self.spin_month = QSpinBox(); self.spin_month.setRange(1, 12); self.spin_month.setPrefix("M: ")
        self.spin_day = QSpinBox(); self.spin_day.setRange(1, 31); self.spin_day.setPrefix("D: ")
        
        self.spin_year.valueChanged.connect(self._on_date_helper_changed)
        self.spin_month.valueChanged.connect(self._on_date_helper_changed)
        self.spin_day.valueChanged.connect(self._on_date_helper_changed)
        
        date_row.addWidget(self.spin_year)
        date_row.addWidget(self.spin_month)
        date_row.addWidget(self.spin_day)
        date_layout.addLayout(date_row)

        btn_row_date = QHBoxLayout()
        self.btn_use_today = QPushButton("📅  Use Today")
        self.btn_use_today.setStyleSheet(f"""
            QPushButton {{
                background-color: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.ACCENT_BLUE};
                border-radius: 6px; padding: 6px 12px;
                color: {Colors.ACCENT_BLUE}; font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {Colors.ACCENT_BLUE}; color: white; }}
        """)
        self.btn_use_today.clicked.connect(self._fill_today)
        btn_row_date.addWidget(self.btn_use_today)
        btn_row_date.addStretch()
        date_layout.addLayout(btn_row_date)

        self.lbl_date_hint = QLabel("Stored as YYYY-MM-DD text — comparisons work naturally")
        self.lbl_date_hint.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-size: 8pt;")
        date_layout.addWidget(self.lbl_date_hint)
        self.value_stack.addWidget(self._page_date)  # index 2

        # Wrap Quick Adjust label + stack in a single container so hiding it
        # truly collapses the QFormLayout row (hiding label+field separately
        # still leaves row spacing).
        self.quick_adjust_container = QWidget()
        qa_layout = QHBoxLayout(self.quick_adjust_container)
        qa_layout.setContentsMargins(0, 0, 0, 0)
        qa_layout.setSpacing(6)
        self.lbl_quick_adjust = QLabel("Quick Adjust:")
        qa_layout.addWidget(self.lbl_quick_adjust)
        qa_layout.addWidget(self.value_stack, 1)
        adv_form.addRow(self.quick_adjust_container)
        
        form.addRow(self.advanced_container)
        self.content_layout.addLayout(form)

        self.btn_advanced.clicked.connect(self._on_advanced_toggled)
        self.advanced_container.setVisible(False)

        self._building = False
        # Trigger initial state
        self._on_type_changed(self.combo_var_type.currentText())
        self._update_type_lock()

    # --- Date helpers ---
    def _fill_today(self):
        today = datetime.date.today()
        self.spin_year.setValue(today.year)
        self.spin_month.setValue(today.month)
        self.spin_day.setValue(today.day)

    # --- UI state morphing and live syncing ---
    def _on_live_timer_tick(self):
        """Update read-only time segment capsules dynamically using local PC clock."""
        val = self.input_val.text().strip()
        import datetime
        now = datetime.datetime.now()
        
        self._building = True
        if val == "{SYSTEM_TIME}":
            self.time_input.set_seconds(now.hour * 3600 + now.minute * 60 + now.second)
        elif val == "{SYSTEM_HOUR}":
            self.time_input.spin_h.setValue(now.hour)
        elif val == "{SYSTEM_MINUTE}":
            self.time_input.spin_m.setValue(now.minute)
        elif val == "{SYSTEM_SECOND}":
            self.time_input.spin_s.setValue(now.second)
        self._building = False

    def _on_text_val_changed(self, text):
        if self._building:
            return
        var_type = self.combo_var_type.currentText()
        if var_type == "time":
            self._update_time_helper_from_text()
        elif var_type == "date":
            self._update_date_helper_from_text()

    def _update_time_helper_from_text(self):
        text = self.input_val.text().strip()
        
        # Stop live timer by default
        self.live_timer.stop()
        
        # Check for system/dynamic variables to show appropriate segments
        if text == "{SYSTEM_TIME}":
            self.time_input.set_active_fields(show_h=True, show_m=True, show_s=True, editable=False)
            self.live_timer.start()
            self._on_live_timer_tick()
            return
        elif text == "{SYSTEM_HOUR}":
            self.time_input.set_active_fields(show_h=True, show_m=False, show_s=False, editable=False)
            self.live_timer.start()
            self._on_live_timer_tick()
            return
        elif text == "{SYSTEM_MINUTE}":
            self.time_input.set_active_fields(show_h=False, show_m=True, show_s=False, editable=False)
            self.live_timer.start()
            self._on_live_timer_tick()
            return
        elif text == "{SYSTEM_SECOND}":
            self.time_input.set_active_fields(show_h=False, show_m=False, show_s=True, editable=False)
            self.live_timer.start()
            self._on_live_timer_tick()
            return
            
        try:
            val = int(float(text))
            # Enable all segments for static numeric values
            self.time_input.set_active_fields(show_h=True, show_m=True, show_s=True, editable=True)
            self.time_input.set_seconds(val)
        except (ValueError, TypeError):
            # Other expressions/user variables -> gray out all three segments completely
            self.time_input.set_active_fields(show_h=True, show_m=True, show_s=True, editable=False)

    def _update_date_helper_from_text(self):
        text = self.input_val.text().strip()
        try:
            parts = text.split("-")
            if len(parts) == 3:
                y = int(parts[0])
                m = int(parts[1])
                d = int(parts[2])
                self.spin_year.setValue(y)
                self.spin_month.setValue(m)
                self.spin_day.setValue(d)
                self.spin_year.setEnabled(True)
                self.spin_month.setEnabled(True)
                self.spin_day.setEnabled(True)
                self.btn_use_today.setEnabled(True)
                return
        except:
            pass
        # Dynamic expression/variable — disable/gray out date helper
        self.spin_year.setEnabled(False)
        self.spin_month.setEnabled(False)
        self.spin_day.setEnabled(False)
        self.btn_use_today.setEnabled(False)

    def _on_time_helper_changed(self):
        if self._building:
            return
        self._building = True
        self.input_val.setText(str(self.time_input.get_seconds()))
        self._building = False

    def _on_date_helper_changed(self):
        if self._building:
            return
        self._building = True
        y = self.spin_year.value()
        m = self.spin_month.value()
        d = self.spin_day.value()
        self.input_val.setText(f"{y:04d}-{m:02d}-{d:02d}")
        self._building = False

    def _on_type_changed(self, type_text):
        """Swap the value input panel based on the selected type."""
        if type_text == "time":
            self.combo_op.setEnabled(True)
        elif type_text == "date":
            self.combo_op.setCurrentIndex(0)
            self.combo_op.setEnabled(False)
        else:
            self.combo_op.setEnabled(True)
            
        self._update_value_panel_visibility()
        self._update_header_card()

    def _update_value_panel_visibility(self):
        if self._building:
            return
            
        mode = self.combo_mode.currentIndex()
        var_type = self.combo_var_type.currentText()
        
        # Keep input_val always visible and enabled
        self.input_val.setEnabled(True)
        
        show_helper = False
        if mode == 1:  # Math Expression / System Variable
            self.value_stack.setCurrentIndex(0)  # Hide quick adjust helper
            self.lbl_hint.setText("Math: {SYSTEM_TIME} + 300   |   14:00 = 50400 secs since midnight")
        else:  # Static Value
            if var_type == "time":
                self.value_stack.setCurrentIndex(1)  # Show TimeOfDayInput helper
                self._update_time_helper_from_text()
                show_helper = True
            elif var_type == "date":
                self.value_stack.setCurrentIndex(2)  # Show Date helper
                self._update_date_helper_from_text()
                show_helper = True
            else:
                self.value_stack.setCurrentIndex(0)  # Hide helper
                if var_type == "boolean":
                    self.lbl_hint.setText("Type 'True' or 'False'")
                elif var_type == "list":
                    self.lbl_hint.setText("Enter elements separated by commas or JSON array: a, b, c")
                else:
                    self.lbl_hint.setText("Plain text naturally concatenates: {A} and {B}")

        self.quick_adjust_container.setVisible(show_helper)

        # Recalculate layout and resize parent window dynamically if advanced options are open
        if hasattr(self, 'btn_advanced') and self.btn_advanced.isChecked():
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, self._safe_resize_after_toggle)

    def _update_header_card(self):
        """Update status card showing details about the active variable."""
        name = self.input_name.text().strip('{}').strip()
        var_type = self.combo_var_type.currentText()
        
        if not name:
            self.header_card.setText("💡 <i>Please enter a Variable Name above to begin.</i>")
            return
            
        sys_var_match = next((k for k in self._SYS_VARS if k.upper() == name.upper()), None)
        if sys_var_match:
            self.header_card.setText(f"⚙️ <b>System Variable:</b> <span style='color:{Colors.ACCENT_BLUE}; font-weight:bold;'>{sys_var_match}</span> &nbsp;|&nbsp; Type: <span style='color:{Colors.ACCENT_PURPLE};'>{var_type}</span> <span style='color:{Colors.ACCENT_RED}; font-weight:bold;'>(Read-Only)</span>")
        else:
            self.header_card.setText(f"✏️ <b>Variable:</b> <span style='color:{Colors.ACCENT_GREEN}; font-weight:bold;'>{name}</span> &nbsp;|&nbsp; Type: <span style='color:{Colors.ACCENT_PURPLE};'>{var_type}</span>")

    def _update_type_lock(self, *args):
        """Auto-set and lock the type dropdown when editing an already-defined variable."""
        if self._building:
            return
        name = self.input_name.text().strip('{}').strip()

        # CRITICAL SAFETY LOCK: Check if it's a read-only system variable (case-insensitively)
        sys_var_match = next((k for k in self._SYS_VARS if k.upper() == name.upper()), None)
        if sys_var_match:
            self.set_validation_message(f"❌ '{sys_var_match}' is a read-only system variable and cannot be modified.", is_error=True)
            self.combo_op.setEnabled(False)
            self.combo_var_type.setEnabled(False)
            self.combo_mode.setEnabled(False)
            self.input_val.setEnabled(False)
            self.value_stack.setEnabled(False)
            self._update_header_card()
            return
        else:
            self.set_validation_message("")
            self.combo_op.setEnabled(True)
            self.combo_mode.setEnabled(True)
            self.input_val.setEnabled(True)
            self.value_stack.setEnabled(True)

        # PRIMARY: if the variable NAME is already defined, auto-set type from existing_vars
        if name and name in self.existing_vars:
            resolved_type = self.existing_vars[name]
            self.combo_var_type.setCurrentText(resolved_type)
            self.combo_var_type.setEnabled(False)
            self.combo_var_type.setToolTip(f"Type locked to '{resolved_type}' — variable '{name}' is already defined.")
            self._update_header_card()
            return

        # SECONDARY: if the VALUE field is exactly one braced variable, infer type from it
        val = self.input_val.text().strip() if hasattr(self, "input_val") else ""
        import re
        m = re.match(r'^\{([^}]+)\}$', val)
        if m:
            var_name = m.group(1).strip()
            resolved_type = None
            if var_name in self._SYS_VARS:
                resolved_type = self._SYS_VARS[var_name]
            elif var_name in self.existing_vars:
                resolved_type = self.existing_vars[var_name]
            if resolved_type:
                self.combo_var_type.setCurrentText(resolved_type)
                # Lock type dropdown to ensure safety and prevent mismatches with the source variable
                self.combo_var_type.setEnabled(False)
                self.combo_var_type.setToolTip(f"Type locked to '{resolved_type}' — inferred from source variable '{var_name}'.")
                self._update_header_card()
                return

        # Otherwise: fully unlocked, user can pick any type freely
        self.combo_var_type.setEnabled(True)
        self.combo_var_type.setToolTip("")
        self._update_header_card()

    def _on_mode_changed(self, idx):
        self._update_value_panel_visibility()

    def _on_advanced_toggled(self, checked):
        self.btn_advanced.setText("▼  Advanced Options" if checked else "▶  Advanced Options")
        self.advanced_container.setVisible(checked)
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self._safe_resize_after_toggle)

    def load_action(self, action: VariableAction):
        super().load_action(action)
        self._building = True
        self.input_name.setText(action.variable_name)

        var_type = getattr(action, "var_type", "text")
        self.combo_var_type.setCurrentText(var_type)

        op = getattr(action, "operation", "set")
        op_map = {"set": 0, "add": 1, "subtract": 2, "multiply": 3, "divide": 4}
        self.combo_op.setCurrentIndex(op_map.get(op, 0))

        is_expr = getattr(action, "is_expression", False)
        self.combo_mode.setCurrentIndex(1 if is_expr else 0)

        # Auto-expand Advanced Options if action uses a math expression or custom operation
        if is_expr or op != "set":
            self.btn_advanced.setChecked(True)
            self._on_advanced_toggled(True)

        if is_expr:
            self.input_val.setText(action.variable_value)
        else:
            if var_type == "time":
                # Parse seconds-since-midnight into TimeOfDayInput
                try:
                    total_secs = int(float(action.variable_value)) % 86400
                    self.time_input.set_seconds(total_secs)
                except (ValueError, TypeError):
                    self.time_input.fill_current_time()
            elif var_type == "date":
                # Parse YYYY-MM-DD back into spinboxes
                try:
                    parts = action.variable_value.split("-")
                    self.spin_year.setValue(int(parts[0]))
                    self.spin_month.setValue(int(parts[1]))
                    self.spin_day.setValue(int(parts[2]))
                except (ValueError, IndexError):
                    self._fill_today()
            else:
                self.input_val.setText(action.variable_value)

        self._building = False
        self._on_type_changed(var_type)
        self._update_type_lock()
        self._update_header_card()

    def save_action(self, action: VariableAction):
        super().save_action(action)
        action.variable_name = self.input_name.text()
        action.var_type = self.combo_var_type.currentText()

        op_map = ["set", "add", "subtract", "multiply", "divide"]
        action.operation = op_map[self.combo_op.currentIndex()]

        action.is_expression = (self.combo_mode.currentIndex() == 1)

        if action.is_expression:
            action.variable_value = self.input_val.text()
        else:
            if action.var_type == "time":
                # Read seconds-since-midnight from TimeOfDayInput
                action.variable_value = str(self.time_input.get_seconds())
            elif action.var_type == "date":
                # Build YYYY-MM-DD string
                y = self.spin_year.value()
                m = self.spin_month.value()
                try:
                    # Safe clamp day
                    d = min(self.spin_day.value(), datetime.date(y, m, 1).replace(month=m % 12 + 1, day=1).__class__(y, m, self.spin_day.value()).day)
                except ValueError:
                    d = min(self.spin_day.value(), 28)
                action.variable_value = f"{y:04d}-{m:02d}-{d:02d}"
            else:
                action.variable_value = self.input_val.text()

class GotoDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_labels=None):
        super().__init__(parent, title="Goto Label")
        self.existing_labels = existing_labels or []
        form = QFormLayout()
        
        # Use an editable ComboBox so users can pick from a list OR type a new one
        self.input_target = QComboBox()
        self.input_target.setEditable(True)
        self.input_target.lineEdit().setPlaceholderText("Select or type a label name")
        
        items = []
        if existing_labels:
            items.extend(existing_labels)
        self.input_target.addItems(items)
        
        form.addRow("Target Label:", self.input_target)
        self.content_layout.addLayout(form)

        self.input_target.currentTextChanged.connect(self._update_goto_validation)
        self._update_goto_validation()

    def _update_goto_validation(self):
        """Verify if target label matches initiated labels, disabling OK when invalid."""
        lbl = self.input_target.currentText().strip()
        if not lbl:
            self.set_validation_message(
                "⚠️ Please select or type a target label name.",
                is_error=True
            )
        elif lbl in self.existing_labels:
            self.set_validation_message(f"✅ Linked to existing label: {lbl}")
        else:
            self.set_validation_message(
                f"❌ Target label '{lbl}' does not exist. "
                "This Goto would be skipped during playback. "
                "Create a Label action with this name first.",
                is_error=True
            )

    def load_action(self, action: GotoAction):
        super().load_action(action)
        self.input_target.setCurrentText(action.target_label)

    def save_action(self, action: GotoAction):
        super().save_action(action)
        action.target_label = self.input_target.currentText().strip() or "Empty"

class LabelDialog(BaseActionDialog):
    def __init__(self, parent=None):
        super().__init__(parent, title="Define Label")
        form = QFormLayout()
        self.input_name = QLineEdit()
        form.addRow("Label Name:", self.input_name)
        self.content_layout.addLayout(form)

    def load_action(self, action: LabelAction):
        super().load_action(action)
        self.input_name.setText(action.label_name)

    def save_action(self, action: LabelAction):
        super().save_action(action)
        action.label_name = self.input_name.text().strip() or "Empty"

class GroupDialog(BaseActionDialog):
    def __init__(self, parent=None):
        super().__init__(parent, title="Define Group")
        form = QFormLayout()
        self.input_name = QLineEdit()
        self.input_name.setPlaceholderText("Group Name")
        form.addRow("Group Name:", self.input_name)
        self.content_layout.addLayout(form)

    def load_action(self, action: GroupAction):
        super().load_action(action)
        self.input_name.setText(action.group_name)

    def save_action(self, action: GroupAction):
        super().save_action(action)
        action.group_name = self.input_name.text()

class StringOperationDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="String Operation")
        form = QFormLayout()
        
        self.input_source = VarLineEdit("{OCR_TEXT}", existing_vars)
        form.addRow("Source Text:", self.input_source)
        
        self.combo_op = QComboBox()
        self.combo_op.addItems(["Regex Extract", "Replace", "Split & Get Index", "Trim Whitespace", "To Uppercase", "To Lowercase", "Extract Number (Smart Parse)"])
        self.combo_op.currentIndexChanged.connect(self._on_op_changed)
        form.addRow("Operation:", self.combo_op)
        
        self.input_pattern = VarLineEdit("Regex Pattern / Search Text / Delimiter", existing_vars)
        self.lbl_pattern = QLabel("Pattern:")
        form.addRow(self.lbl_pattern, self.input_pattern)
        
        self.input_replace = VarLineEdit("Replacement Text / Part Index (0, 1...)", existing_vars, allowed_types=["number", "text"])
        self.lbl_replace = QLabel("Replace / Index:")
        form.addRow(self.lbl_replace, self.input_replace)
        
        self.input_target_var = VarNameEdit("RESULT_VAR", existing_vars, default_base="RESULT_VAR")
        form.addRow("Save to Var:", self.input_target_var)
        
        self.content_layout.addLayout(form)
        self._on_op_changed(0)
        
    def _on_op_changed(self, idx):
        show_pat = idx in [0, 1, 2]
        show_rep = idx in [1, 2]
        
        self.input_pattern.setVisible(show_pat)
        self.lbl_pattern.setVisible(show_pat)
        self.input_replace.setVisible(show_rep)
        self.lbl_replace.setVisible(show_rep)
        
        if idx == 0:
            self.lbl_pattern.setText("Regex Pattern:")
        elif idx == 1:
            self.lbl_pattern.setText("Text to Find:")
            self.lbl_replace.setText("Replace With:")
        elif idx == 2:
            self.lbl_pattern.setText("Delimiter:")
            self.lbl_replace.setText("Index (0+):")

    def load_action(self, action: StringOperationAction):
        super().load_action(action)
        self.input_source.setText(action.source_text)
        
        op_map = {"regex_extract": 0, "replace": 1, "split": 2, "trim": 3, "upper": 4, "lower": 5, "extract_number": 6}
        self.combo_op.setCurrentIndex(op_map.get(action.operation, 0))
        self.input_pattern.setText(action.pattern)
        self.input_replace.setText(action.replace_with)
        self.input_target_var.setText(action.target_variable)

    def save_action(self, action: StringOperationAction):
        super().save_action(action)
        action.source_text = self.input_source.text()
        ops = ["regex_extract", "replace", "split", "trim", "upper", "lower", "extract_number"]
        action.operation = ops[self.combo_op.currentIndex()]
        action.pattern = self.input_pattern.text()
        action.replace_with = self.input_replace.text()
        action.target_variable = self.input_target_var.text()

class LoopDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Loop Flow Control")
        self.existing_vars = existing_vars or {}
        
        form = QFormLayout()
        
        self.combo_mode = QComboBox()
        self.combo_mode.addItems(["Loop N Times", "Loop over List"])
        self.combo_mode.currentTextChanged.connect(self._on_mode_changed)
        form.addRow("Loop Type:", self.combo_mode)
        
        self.stack = QStackedWidget()
        
        # Page 0: Loop N Times
        w_count = QWidget()
        l_count = QFormLayout(w_count)
        self.input_count = VarLineEdit("Number or variable (10 or {COUNT})", self.existing_vars, allowed_types=["number"])
        l_count.addRow("Loop Count:", self.input_count)
        self.stack.addWidget(w_count)
        
        # Page 1: Loop over List
        w_list = QWidget()
        l_list = QFormLayout(w_list)
        self.input_list = VarNameEdit("COIN_LIST", self.existing_vars, default_base="COIN_LIST", creation_mode=False, allowed_types=["list", "text"])
        self.input_iterator = QLineEdit()
        self.input_iterator.setPlaceholderText("COIN")
        self.input_iterator.setText("ITEM")
        
        l_list.addRow("List Variable:", self.input_list)
        l_list.addRow("Iterator Name:", self.input_iterator)
        self.stack.addWidget(w_list)
        
        form.addRow(self.stack)
        self.content_layout.addLayout(form)
        
        # Connect signals for live validation
        self.combo_mode.currentTextChanged.connect(self._update_validation)
        self.input_count.line_edit.textChanged.connect(self._update_validation)
        self.input_list.line_edit.textChanged.connect(self._update_validation)
        self.input_iterator.textChanged.connect(self._update_validation)
        
        self._on_mode_changed(self.combo_mode.currentText())
        self._update_validation()
        
    def _on_mode_changed(self, mode: str):
        if mode == "Loop N Times":
            self.stack.setCurrentIndex(0)
        else:
            self.stack.setCurrentIndex(1)
        self.adjustSize()
        
    def _update_validation(self):
        """Ensure loop parameters are defined and guide the user on syntax."""
        mode = self.combo_mode.currentText()
        if mode == "Loop N Times":
            count = self.input_count.text().strip()
            if not count:
                self.set_validation_message("⚠️ Please specify a loop iteration count", is_error=True)
            else:
                self.set_validation_message(f"ℹ️ Will repeat nested actions {count} times.")
        else:
            list_var = self.input_list.text().strip()
            iterator = self.input_iterator.text().strip()
            if not list_var:
                self.set_validation_message("⚠️ Please specify a list variable to loop over (COIN_LIST)", is_error=True)
            elif not iterator:
                self.set_validation_message("⚠️ Please specify an iterator variable name (ITEM)", is_error=True)
            else:
                self.set_validation_message(
                    f"ℹ️ Will iterate over list '{list_var}' as '{iterator}'.\n"
                    f"Access coordinate properties inside loop using: {{{iterator}_X}} and {{{iterator}_Y}}."
                )

    def load_action(self, action: LoopAction):
        super().load_action(action)
        mode_idx = 0 if action.loop_mode == "count" else 1
        self.combo_mode.setCurrentIndex(mode_idx)
        self.input_count.setText(action.loop_count)
        self.input_list.setText(action.list_variable)
        self.input_iterator.setText(action.iterator_name)
        self._on_mode_changed(self.combo_mode.currentText())
        self._update_validation()

    def save_action(self, action: LoopAction):
        super().save_action(action)
        action.loop_mode = "count" if self.combo_mode.currentIndex() == 0 else "list"
        action.loop_count = self.input_count.text()
        action.list_variable = self.input_list.text()
        action.iterator_name = self.input_iterator.text().strip() or "ITEM"
