"""Base configuration dialog for macro actions."""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QLineEdit, QFormLayout, QFrame, QComboBox, QMenu, QWidget, QToolButton,
    QCompleter
)
from PySide6.QtCore import Qt, QStringListModel, QEvent, QObject
from ui.theme import Colors
from config import SYSTEM_VARIABLES

_VAR_BTN_STYLE = f"""
    QToolButton {{
        background-color: {Colors.BG_MEDIUM};
        border: 1px solid {Colors.ACCENT_BLUE};
        border-radius: 6px;
        padding: 4px 7px;
        color: {Colors.ACCENT_BLUE};
        font-weight: 600;
        font-size: 9pt;
    }}
    QToolButton:hover {{
        background-color: {Colors.ACCENT_BLUE};
        color: white;
    }}
    QToolButton:disabled {{
        background-color: {Colors.BG_DARK};
        border-color: {Colors.BORDER_DARK};
        color: {Colors.TEXT_DISABLED};
    }}
"""

def get_next_numbered_var(base_name, existing_vars):
    """Find the next logical, non-conflicting numbered variable name."""
    if not existing_vars or base_name not in existing_vars:
        return base_name
    i = 2
    while f"{base_name}_{i}" in existing_vars:
        i += 1
    return f"{base_name}_{i}"


class TabCompletionFilter(QObject):
    """Event filter to capture Tab keypresses for empty-field default creation and var cycling."""
    def __init__(self, parent_widget):
        super().__init__(parent_widget)
        self.parent_widget = parent_widget
        self.cycle_index = -1

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress:
            # Accessibility: intercept Down Arrow or Ctrl+Space for completion/cycling, letting Tab traverse focus normally
            is_cycle_key = False
            if event.key() == Qt.Key.Key_Down:
                is_cycle_key = True
            elif event.key() == Qt.Key.Key_Space and bool(event.modifiers() & Qt.ControlModifier):
                is_cycle_key = True
                
            if is_cycle_key:
                line_edit = obj
                text = line_edit.text().strip()
                
                # If the autocompletion popup is currently open, let the completer handle it
                if line_edit.completer() and line_edit.completer().popup() and line_edit.completer().popup().isVisible():
                    return False
            
                # 1. VarNameEdit: Tab behavior based on creation_mode
                if isinstance(self.parent_widget, VarNameEdit):
                    creation_mode = getattr(self.parent_widget, "creation_mode", True)
                    if creation_mode:
                        # Creation Mode: auto populate next numbered variable name
                        if not text:
                            base = getattr(self.parent_widget, "default_base", "MY_VAR")
                            next_var = get_next_numbered_var(base, self.parent_widget.existing_vars)
                            line_edit.setText(next_var)
                            line_edit.selectAll()
                            return True
                    else:
                        # Cycling Mode: cycle through unbraced initiated variables
                        vars_list = []
                        if self.parent_widget.existing_vars:
                            for var, v_type in self.parent_widget.existing_vars.items():
                                if "any" in self.parent_widget.allowed_types or v_type in self.parent_widget.allowed_types:
                                    vars_list.append(var)
                        if self.parent_widget.show_system_vars:
                            for var, v_type in SYSTEM_VARIABLES.items():
                                if "any" in self.parent_widget.allowed_types or v_type in self.parent_widget.allowed_types:
                                    vars_list.append(var)
                        
                        if vars_list:
                            if not text or text in vars_list:
                                if not text:
                                    self.cycle_index = 0
                                else:
                                    try:
                                        idx = vars_list.index(text)
                                        self.cycle_index = (idx + 1) % len(vars_list)
                                    except ValueError:
                                        self.cycle_index = 0
                                
                                next_var = vars_list[self.cycle_index]
                                line_edit.setText(next_var)
                                line_edit.selectAll()
                                return True
                
                # 2. VarLineEdit: Tab on empty or single braced variable -> Cycle existing variables
                elif isinstance(self.parent_widget, VarLineEdit):
                    vars_list = []
                    if self.parent_widget.existing_vars:
                        for var, v_type in self.parent_widget.existing_vars.items():
                            if "any" in self.parent_widget.allowed_types or v_type in self.parent_widget.allowed_types:
                                vars_list.append(var)
                    for var, v_type in SYSTEM_VARIABLES.items():
                        if "any" in self.parent_widget.allowed_types or v_type in self.parent_widget.allowed_types:
                            vars_list.append(var)
                    
                    if vars_list:
                        is_braced_var = False
                        current_var = ""
                        if text.startswith("{") and text.endswith("}"):
                            current_var = text[1:-1]
                            if current_var in vars_list:
                                is_braced_var = True
                                
                        if not text or is_braced_var:
                            if not text:
                                self.cycle_index = 0
                            else:
                                try:
                                    idx = vars_list.index(current_var)
                                    self.cycle_index = (idx + 1) % len(vars_list)
                                except ValueError:
                                    self.cycle_index = 0
                            
                            next_var = vars_list[self.cycle_index]
                            line_edit.setText(f"{{{next_var}}}")
                            line_edit.selectAll()
                            return True
                            
        return False


class VarLineEdit(QWidget):
    """A QLineEdit with a '{x}' button to insert variable *references* like {VAR_NAME}.
    
    Use this for fields that READ variable values (coordinates, durations, expressions, etc.).
    """
    def __init__(self, placeholder="", existing_vars=None, allowed_types=None, parent=None):
        super().__init__(parent)
        self.allowed_types = allowed_types or ["text", "number", "boolean", "time", "date"]
        self.existing_vars = existing_vars or {}
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        
        self.line_edit = QLineEdit()
        self.line_edit.setPlaceholderText(placeholder)
        layout.addWidget(self.line_edit, 1)
        
        self.btn_var = QToolButton()
        self.btn_var.setText("{x} Insert")
        self.btn_var.setToolTip("Insert a variable reference")
        self.btn_var.setStyleSheet(_VAR_BTN_STYLE)
        self.btn_var.clicked.connect(self._show_var_menu)
        layout.addWidget(self.btn_var)

        # Setup Completer
        self.completer = QCompleter(self)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer.setFilterMode(Qt.MatchFlag.MatchContains)
        
        # Style the completer popup cleanly matching theme and preventing black corners/background bugs
        popup = self.completer.popup()
        popup.setStyleSheet(f"""
            QListView {{
                background-color: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 0px;
                color: {Colors.TEXT_PRIMARY};
                selection-background-color: {Colors.ACCENT_BLUE};
                selection-color: white;
                padding: 2px;
            }}
        """)
        
        self.completer_model = QStringListModel(self)
        self.completer.setModel(self.completer_model)
        self.line_edit.setCompleter(self.completer)
        
        # Install empty-tab cycle event filter
        self.tab_filter = TabCompletionFilter(self)
        self.line_edit.installEventFilter(self.tab_filter)
        
        self.update_completions()

    def update_completions(self, existing_vars=None):
        """Update the autocomplete completion choices dynamically."""
        if existing_vars is not None:
            self.existing_vars = existing_vars
            
        vars_list = []
        if self.existing_vars:
            for var, v_type in self.existing_vars.items():
                if "any" in self.allowed_types or v_type in self.allowed_types:
                    vars_list.append(var)
        for var, v_type in SYSTEM_VARIABLES.items():
            if "any" in self.allowed_types or v_type in self.allowed_types:
                vars_list.append(var)
                
        braced_list = [f"{{{var}}}" for var in vars_list]
        self.completer_model.setStringList(braced_list)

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
        # 1. Show custom variables first
        if self.existing_vars:
            for var, v_type in self.existing_vars.items():
                if "any" in self.allowed_types or v_type in self.allowed_types:
                    if not added_custom:
                        sect = menu.addAction("--- Custom Variables ---")
                        sect.setEnabled(False)
                        added_custom = True
                    action = menu.addAction(f"{{{var}}}  ({v_type})")
                    action.triggered.connect(lambda checked, v=var: self._insert_var(v))

        added_sys = False
        sys_vars = SYSTEM_VARIABLES
        # 2. Show system variables second
        for var, v_type in sys_vars.items():
            if "any" in self.allowed_types or v_type in self.allowed_types:
                if not added_sys:
                    if added_custom:
                        menu.addSeparator()
                    sect = menu.addAction("--- System Variables ---")
                    sect.setEnabled(False)
                    added_sys = True
                action = menu.addAction(f"{{{var}}}  ({v_type})")
                action.triggered.connect(lambda checked, v=var: self._insert_var(v))
                    
        if not added_sys and not added_custom:
            menu.addAction("No variables defined yet").setEnabled(False)
            
        menu.exec(self.btn_var.mapToGlobal(self.btn_var.rect().bottomLeft()))

    def _insert_var(self, var_name):
        current_text = self.line_edit.text().strip()
        # Temporarily detach completer to prevent unwanted dropdown popup on manual insert
        self.line_edit.setCompleter(None)
        
        # If the field currently contains just a number (recorded coordinate), replace it completely!
        import re
        if re.match(r'^\d+$', current_text):
            self.line_edit.setText(f"{{{var_name}}}")
        else:
            self.line_edit.insert(f"{{{var_name}}}")
            
        self.line_edit.setFocus()
        
        # Re-attach the completer and explicitly hide it
        self.line_edit.setCompleter(self.completer)
        if self.completer.popup():
            self.completer.popup().hide()

    def text(self): return self.line_edit.text()
    def setText(self, text): self.line_edit.setText(text)
    def setPlaceholderText(self, text): self.line_edit.setPlaceholderText(text)
    def setEnabled(self, enabled):
        self.line_edit.setEnabled(enabled)
        self.btn_var.setEnabled(enabled)


class VarNameEdit(QWidget):
    """A QLineEdit with a '{x}' button to pick an existing variable NAME (no braces).
    
    Use this for fields that WRITE/SAVE to a variable or select/modify variables.
    """
    def __init__(self, placeholder="MY_VARIABLE", existing_vars=None, parent=None, show_system_vars=False, default_base="MY_VAR", creation_mode=True, allowed_types=None):
        super().__init__(parent)
        self.allowed_types = allowed_types or ["text", "number", "boolean", "time", "date"]
        self.existing_vars = existing_vars or {}
        self.show_system_vars = show_system_vars
        self.default_base = default_base
        self.creation_mode = creation_mode
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        
        self.line_edit = QLineEdit()
        self.line_edit.setPlaceholderText(placeholder)
        layout.addWidget(self.line_edit, 1)
        
        self.btn_var = QToolButton()
        self.btn_var.setText("{x} Select")
        self.btn_var.setToolTip("Pick an existing variable or type a new name")
        self.btn_var.setStyleSheet(_VAR_BTN_STYLE)
        self.btn_var.clicked.connect(self._show_var_menu)
        layout.addWidget(self.btn_var)

        # Setup Completer
        self.completer = QCompleter(self)
        self.completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.completer.setFilterMode(Qt.MatchFlag.MatchContains)
        
        # Style the completer popup cleanly matching theme and preventing black corners/background bugs
        popup = self.completer.popup()
        popup.setStyleSheet(f"""
            QListView {{
                background-color: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 0px;
                color: {Colors.TEXT_PRIMARY};
                selection-background-color: {Colors.ACCENT_BLUE};
                selection-color: white;
                padding: 2px;
            }}
        """)
        
        self.completer_model = QStringListModel(self)
        self.completer.setModel(self.completer_model)
        self.line_edit.setCompleter(self.completer)
        
        # Install empty-tab default creation filter
        self.tab_filter = TabCompletionFilter(self)
        self.line_edit.installEventFilter(self.tab_filter)
        
        self.update_completions()

    def update_completions(self, existing_vars=None):
        """Update the autocomplete completion choices dynamically."""
        if existing_vars is not None:
            self.existing_vars = existing_vars
            
        vars_list = []
        if self.existing_vars:
            for var, v_type in self.existing_vars.items():
                if "any" in self.allowed_types or v_type in self.allowed_types:
                    vars_list.append(var)
        if self.show_system_vars and not self.creation_mode:
            for var, v_type in SYSTEM_VARIABLES.items():
                if "any" in self.allowed_types or v_type in self.allowed_types:
                    vars_list.append(var)
            
        self.completer_model.setStringList(vars_list)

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
        added = False
        
        # 1. Custom variables first
        if self.existing_vars:
            header_cust = menu.addAction("--- Custom Variables ---")
            header_cust.setEnabled(False)
            for var, v_type in self.existing_vars.items():
                if "any" in self.allowed_types or v_type in self.allowed_types:
                    action = menu.addAction(f"{var}  ({v_type})")
                    action.triggered.connect(lambda checked, v=var: self._pick_var(v))
                    added = True

        # 2. System variables second
        if self.show_system_vars and not self.creation_mode:
            if added:
                menu.addSeparator()
            sys_vars = SYSTEM_VARIABLES
            header_sys = menu.addAction("--- System Variables ---")
            header_sys.setEnabled(False)
            
            for var, v_type in sys_vars.items():
                if "any" in self.allowed_types or v_type in self.allowed_types:
                    action = menu.addAction(f"{var}  ({v_type})")
                    action.triggered.connect(lambda checked, v=var: self._pick_var(v))
                    added = True
                    
        if not added:
            menu.addAction("No matching variables").setEnabled(False)
            
        menu.exec(self.btn_var.mapToGlobal(self.btn_var.rect().bottomLeft()))

    def _pick_var(self, var_name):
        # Temporarily detach completer to prevent unwanted dropdown popup on manual select
        self.line_edit.setCompleter(None)
        self.line_edit.setText(var_name)
        self.line_edit.setFocus()
        
        # Re-attach the completer and explicitly hide it
        self.line_edit.setCompleter(self.completer)
        if self.completer.popup():
            self.completer.popup().hide()

    def text(self):
        """Return the variable name, auto-stripping braces, falling back to placeholder if empty."""
        val = self.line_edit.text().strip()
        if not val and self.line_edit.placeholderText():
            p = self.line_edit.placeholderText().strip()
            # Legacy compat: strip "e.g. " prefix if still present from old code
            if p.startswith("e.g. "):
                p = p[5:].strip()
            return p.strip('{}').strip()
        return val.strip().strip('{}').strip()
    
    def setText(self, text): self.line_edit.setText(text)
    def currentText(self):
        """Backwards-compatible alias for text()."""
        return self.text()
    def setCurrentText(self, text): self.setText(text)
    def setPlaceholderText(self, text): self.line_edit.setPlaceholderText(text)


class BaseActionDialog(QDialog):
    """Base class for all action configuration dialogs."""

    def __init__(self, parent=None, title="Edit Action"):
        super().__init__(parent)
        
        category_map = {
            "Mouse Click": "[Mouse] Click",
            "Scroll": "[Mouse] Scroll",
            "Mouse Move": "[Mouse] Move",
            "Key Press": "[Keyboard] Key Press",
            "Type Text": "[Keyboard] Type Text",
            "Wait Hotkey": "[Keyboard] Wait Hotkey",
            "Check Key State": "[Keyboard] Check Key State",
            "Wait Time": "[Timing] Wait Time",
            "Focus Window": "[Control] Focus Window",
            "Beep": "[Control] Beep",
            "Find Image": "[Vision] Find Image",
            "OCR Scan": "[Vision] OCR Scan",
            "Find Pixel": "[Vision] Find Pixel",
            "If Condition": "[Logic] If Condition",
            "Goto": "[Logic] Goto",
            "Label": "[Logic] Label",
            "Variable Set": "[Logic] Variable Set",
            "Group": "[Logic] Group",
            "String Operation": "[Logic] String Operation",
        }
        self.setWindowTitle(category_map.get(title, title))
        self.setMinimumWidth(400)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(16, 16, 16, 16)
        self._main_layout.setSpacing(12)

        # Content area (to be populated by subclasses)
        self.content_layout = QVBoxLayout()
        self._main_layout.addLayout(self.content_layout)

        # Common fields: Label and Comment
        self._add_common_fields()

        # Validation Bar
        self.lbl_validation = QLabel()
        self.lbl_validation.setStyleSheet(f"color: {Colors.ACCENT_ORANGE}; font-size: 9pt; font-weight: 500; margin-top: 6px;")
        self.lbl_validation.setWordWrap(True)
        self.lbl_validation.setVisible(False)
        self._main_layout.addWidget(self.lbl_validation)

        # Bottom buttons
        self._main_layout.addStretch()
        
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {Colors.BORDER_MEDIUM};")
        self._main_layout.addWidget(sep)

        btn_layout = QHBoxLayout()
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.reject)
        
        self.btn_ok = QPushButton("OK")
        self.btn_ok.setProperty("class", "primary")
        self.btn_ok.clicked.connect(self.accept)
        
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_cancel)
        btn_layout.addWidget(self.btn_ok)
        self._main_layout.addLayout(btn_layout)

    def set_validation_message(self, text, is_error=False):
        """Set a validation message. Orange/cyan for notices (keeps OK enabled), red for errors (disables OK)."""
        if not text:
            self.lbl_validation.setVisible(False)
            self.btn_ok.setEnabled(True)
        else:
            self.lbl_validation.setText(text)
            self.lbl_validation.setVisible(True)
            if is_error:
                self.lbl_validation.setStyleSheet(f"color: {Colors.ACCENT_RED}; font-size: 9pt; font-weight: 500; margin-top: 6px;")
                self.btn_ok.setEnabled(False)
            else:
                self.lbl_validation.setStyleSheet(f"color: {Colors.ACCENT_ORANGE}; font-size: 9pt; font-weight: 500; margin-top: 6px;")
                self.btn_ok.setEnabled(True)

    def _add_common_fields(self):
        self.btn_notes = QPushButton("▶  Notes && Optional Fields")
        self.btn_notes.setCheckable(True)
        self.btn_notes.setStyleSheet(f"""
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
        self._main_layout.addWidget(self.btn_notes)

        self.notes_container = QWidget()
        form = QFormLayout(self.notes_container)
        form.setContentsMargins(0, 6, 0, 0)
        form.setSpacing(6)
        
        self.input_label = QLineEdit()
        self.input_label.setPlaceholderText("Optional target name for Goto/Repeat")
        
        self.input_comment = QLineEdit()
        self.input_comment.setPlaceholderText("Notes about this action")
        
        form.addRow("Label:", self.input_label)
        form.addRow("Comment:", self.input_comment)
        
        self._main_layout.addWidget(self.notes_container)

        self.btn_notes.clicked.connect(self._on_notes_toggled)
        self.notes_container.setVisible(False)

    def _on_notes_toggled(self, checked):
        self.btn_notes.setText("▼  Notes && Optional Fields" if checked else "▶  Notes && Optional Fields")
        self.notes_container.setVisible(checked)
        # Let Qt recalculate layout constraints first, then resize safely on the next event loop tick
        # to avoid QWindowsWindow::setGeometry warnings from stale minimum-size constraints.
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self._safe_resize_after_toggle)

    def _safe_resize_after_toggle(self):
        """Resize the dialog after a collapsible section toggle.
        
        Called on the next event-loop tick (via QTimer.singleShot(0, ...)) so
        that Qt has already processed the visibility change and updated the
        layout's minimum-size constraints.  This avoids the
        'QWindowsWindow::setGeometry: Unable to set geometry ...' warning
        that occurs when resize() is called while the old minimum size is
        still in effect.
        """
        self.layout().activate()
        hint = self.minimumSizeHint()
        self.resize(self.width(), hint.height())

    def load_action(self, action):
        """Load data from action. Subclasses should override and call super()."""
        self.input_label.setText(action.label or "")
        self.input_comment.setText(action.comment or "")
        if action.label or action.comment:
            self.btn_notes.setChecked(True)
            self._on_notes_toggled(True)

    def save_action(self, action):
        """Save data to action. Subclasses should override and call super()."""
        action.label = self.input_label.text().strip()
        action.comment = self.input_comment.text().strip()

    def showEvent(self, event):
        """Auto-focus the first interactive input field when the dialog opens."""
        super().showEvent(event)
        # Walk content_layout children to find first focusable input
        for widget in self._find_inputs(self.content_layout):
            widget.setFocus()
            return

    def _find_inputs(self, layout):
        """Recursively find QLineEdit widgets in a layout."""
        results = []
        if layout is None:
            return results
        for i in range(layout.count()):
            item = layout.itemAt(i)
            w = item.widget()
            if w:
                if isinstance(w, QLineEdit):
                    results.append(w)
                elif isinstance(w, VarLineEdit):
                    results.append(w.line_edit)
                elif isinstance(w, VarNameEdit):
                    results.append(w.line_edit)
                else:
                    # Check child layouts inside widgets
                    child_layout = w.layout()
                    if child_layout:
                        results.extend(self._find_inputs(child_layout))
            elif item.layout():
                results.extend(self._find_inputs(item.layout()))
        return results
