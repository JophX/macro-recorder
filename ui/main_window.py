"""Main application window — assembles all UI components."""

import os
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QMessageBox, QFileDialog
)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QCloseEvent, QIcon, QPixmap, QPainter, QColor, QKeySequence, QShortcut

from ui.ribbon_toolbar import RibbonToolbar
from ui.action_list import ActionListView
from ui.status_bar import StatusBarWidget
from ui.tray_icon import TrayIcon
from ui.debugger_dock import ConsoleDock, VariableDebuggerDock
from ui.theme import Colors
from core.recorder import MacroRecorder
from core.hotkey_manager import HotkeyManager
from core.player import MacroPlayer
from core.macro import Macro
from core.trigger_manager import TriggerManager
from core.triggers import TriggerConfig
from ui.trigger_dialog import TriggerManagerDialog
from core.actions import (
    Action, MouseClickAction, MouseMoveAction, ScrollAction,
    KeyPressAction, TextAction, WaitAction, WindowFocusAction,
    FindImageAction, OCRAction,
    FindPixelAction, VariableAction,
    IfAction, EndIfAction, GotoAction, LabelAction,
    GroupAction, EndGroupAction, BeepAction, StringOperationAction,
    WaitKeyAction, CheckKeyStateAction, LoopAction, EndLoopAction
)
from ui.action_dialogs.mouse_dialogs import MouseClickDialog, ScrollDialog, MouseMoveDialog
from ui.action_dialogs.keyboard_dialogs import KeyPressDialog, TextDialog, WaitKeyDialog, CheckKeyDialog
from ui.action_dialogs.wait_dialogs import WaitDialog
from ui.action_dialogs.control_dialogs import WindowFocusDialog, BeepDialog
from ui.action_dialogs.vision_dialogs import FindImageDialog, OCRDialog, FindPixelDialog
from ui.action_dialogs.logic_dialogs import IfDialog, GotoDialog, LabelDialog, VariableDialog, GroupDialog, StringOperationDialog, LoopDialog
from ui.settings_dialog import SettingsDialog
from ui.action_dialogs.add_action_dialog import AddActionDialog
from core.settings_manager import SettingsManager
from config import (
    APP_NAME, APP_VERSION, DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT, MACRO_FILE_EXTENSION, MACRO_FILE_FILTER,
    SYSTEM_VARIABLES
)


class MainWindow(QMainWindow):
    """Main application window for Macro Recorder."""

    def __init__(self):
        super().__init__()

        self._current_file = None
        self._is_modified = False

        self._current_macro_triggers = []
        self._undo_stack = []
        self._redo_stack = []
        self._is_undoing_or_redoing = False
        self.recorder = MacroRecorder(self)
        self.player = MacroPlayer(self)
        self.trigger_manager = TriggerManager(self)
        self.hotkeys = HotkeyManager(self)
        self.hotkeys.setup_default_hotkeys()

        self._setup_window()
        self._setup_ui()
        self._setup_shortcuts()
        self._connect_signals()
        self._update_title()
        self._load_autosave()

    def _setup_window(self):
        self.setMinimumSize(QSize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT))
        self.resize(DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)

        icon_pixmap = QPixmap(64, 64)
        icon_pixmap.fill(QColor("transparent"))
        painter = QPainter(icon_pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(Colors.ACCENT_BLUE))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(4, 4, 56, 56, 12, 12)
        painter.setPen(QColor("white"))
        font = painter.font()
        font.setPixelSize(32)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(icon_pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "M")
        painter.end()
        self.setWindowIcon(QIcon(icon_pixmap))

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.ribbon = RibbonToolbar()
        main_layout.addWidget(self.ribbon)

        self.action_list = ActionListView()
        main_layout.addWidget(self.action_list, 1)

        self.status_bar = StatusBarWidget()
        self.setStatusBar(self.status_bar)

        self.console_dock = ConsoleDock(self)
        self.console_dock.setObjectName("console_dock")
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.console_dock)
        self.console_dock.setVisible(False)

        self.variable_dock = VariableDebuggerDock(self)
        self.variable_dock.setObjectName("variable_dock")
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.variable_dock)
        self.variable_dock.setVisible(False)

        self.tray_icon = TrayIcon(self)
        self.tray_icon.show()

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+N"), self).activated.connect(self._on_new)
        QShortcut(QKeySequence("Ctrl+O"), self).activated.connect(self._on_open)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self._on_save)
        QShortcut(QKeySequence("Ctrl+Shift+S"), self).activated.connect(self._on_save_as)
        QShortcut(QKeySequence("Delete"), self).activated.connect(self._on_delete_selected)
        QShortcut(QKeySequence("Ctrl+Z"), self).activated.connect(self._on_undo)
        QShortcut(QKeySequence("Ctrl+Y"), self).activated.connect(self._on_redo)
        
        QShortcut(QKeySequence("Ctrl+C"), self).activated.connect(self.action_list._copy_actions)
        QShortcut(QKeySequence("Ctrl+X"), self).activated.connect(self._on_cut)
        QShortcut(QKeySequence("Ctrl+V"), self).activated.connect(self._on_paste)
        QShortcut(QKeySequence("Ctrl+Shift+A"), self).activated.connect(self._on_open_add_action_palette)

    def _connect_signals(self):
        self.ribbon.new_requested.connect(self._on_new)
        self.ribbon.open_requested.connect(self._on_open)
        self.ribbon.save_requested.connect(self._on_save)
        self.ribbon.save_as_requested.connect(self._on_save_as)

        self.tray_icon.show_requested.connect(self._show_from_tray)
        self.tray_icon.quit_requested.connect(self._on_quit)

        self.ribbon.btn_console.toggled.connect(self.console_dock.setVisible)
        self.console_dock.visibilityChanged.connect(self.ribbon.btn_console.setChecked)
        self.ribbon.btn_variables.toggled.connect(self.variable_dock.setVisible)
        self.variable_dock.visibilityChanged.connect(self.ribbon.btn_variables.setChecked)
        self.ribbon.settings_requested.connect(self._on_settings_requested)
        self.ribbon.about_requested.connect(self._on_about)
        self.ribbon.btn_triggers.clicked.connect(self._on_manage_triggers)
        self.trigger_manager.log_message.connect(self.console_dock.log)
        self.trigger_manager.trigger_fired.connect(self.player.handle_trigger)
        
        self.ribbon.record_requested.connect(self._on_record_start)
        self.ribbon.stop_record_requested.connect(self._on_record_stop)
        self.ribbon.add_action_requested.connect(self._on_add_action)
        self.ribbon.open_add_action_palette.connect(self._on_open_add_action_palette)
        self.action_list.open_palette_requested.connect(self._on_open_add_action_palette)
        
        # New unified Play/Pause toggles
        self.ribbon.play_requested.connect(self._on_play_pause_toggle)
        self.ribbon.step_requested.connect(self._on_play_step)
        self.ribbon.stop_play_requested.connect(self._on_play_stop)
        self.ribbon.speed_changed.connect(self._on_speed_changed)
        self.ribbon.repetitions_changed.connect(self._on_repetitions_changed)
        self.ribbon.mouse_mode_changed.connect(self._on_mouse_mode_changed)
        self.ribbon.optimise_requested.connect(self._on_optimise)

        self.hotkeys.record_pressed.connect(self._on_record_start)
        self.hotkeys.stop_pressed.connect(self._on_record_stop)
        # Ctrl+Shift+P acts as a play/pause toggle for convenience
        self.hotkeys.play_pressed.connect(self._on_play_pause_toggle)
        self.hotkeys.pause_pressed.connect(self._on_play_pause_toggle)
        self.hotkeys.step_pressed.connect(self._on_play_step)

        self.tray_icon.record_requested.connect(self._on_record_start)
        self.tray_icon.stop_requested.connect(self._on_record_stop)
        self.tray_icon.play_requested.connect(self._on_play_pause_toggle)

        self.recorder.action_recorded.connect(self._on_action_recorded)
        self.recorder.state_changed.connect(self._on_recording_state_changed)

        self.player.state_changed.connect(self._on_playback_state_changed)
        self.player.progress_updated.connect(self._on_playback_progress)
        self.player.repetition_updated.connect(self._on_playback_repetition)
        self.player.playback_finished.connect(self._on_playback_finished)
        self.player.error_occurred.connect(self._on_playback_error)
        self.player.log_message.connect(self.console_dock.log)
        self.player.variables_changed.connect(self.variable_dock.update_variables)

        # Sync Wait Checkbox from Ribbon directly to Player
        self.ribbon.chk_filter_waits.toggled.connect(self._on_filter_waits_toggled)
        self.player.skip_waits = self.ribbon.chk_filter_waits.isChecked()
        
        self.ribbon.chk_filter_moves.toggled.connect(self._on_filter_moves_toggled)
        self.player.skip_mouse_moves = self.ribbon.chk_filter_moves.isChecked()
        
        self.ribbon.chk_filter_keys.toggled.connect(self._on_filter_keys_toggled)
        self.player.skip_keyboard = self.ribbon.chk_filter_keys.isChecked()

        self.action_list.action_double_clicked.connect(self._on_action_double_clicked)
        self.action_list.order_changed.connect(self._on_order_changed)

    def _on_order_changed(self):
        self._resync_variables()
        self._set_modified(True)

    def _on_cut(self):
        self.action_list._cut_actions()
        self._resync_variables()
        self._set_modified(True)

    def _on_paste(self):
        self.action_list._paste_actions()
        self._resync_variables()
        self._set_modified(True)

    def _update_title(self):
        name = "Untitled"
        if self._current_file:
            name = os.path.basename(self._current_file)
        modified = " *" if self._is_modified else ""
        self.setWindowTitle(f"{APP_NAME} — {name}{modified}")

    def _set_modified(self, modified: bool = True):
        self._is_modified = modified
        self._update_title()
        if modified and not getattr(self, "_is_undoing_or_redoing", False):
            if hasattr(self, "_redo_stack"):
                self._redo_stack.clear()

    def _update_action_count(self):
        count = self.action_list.action_model.rowCount()
        self.status_bar.set_action_count(count)

    def _on_action_recorded(self, action):
        self.action_list.action_model.add_action(action)
        idx = self.action_list.action_model.index(self.action_list.action_model.rowCount() - 1, 0)
        self.action_list.scrollTo(idx)
        self._update_action_count()
        self._set_modified(True)

    def _on_recording_state_changed(self, is_recording: bool):
        if is_recording:
            self.set_state("recording")
        else:
            self.set_state("idle")

    def _on_record_start(self):
        self.recorder.start_recording()

    def _on_record_stop(self):
        self.recorder.stop_recording()

    def _on_settings_requested(self):
        dialog = SettingsDialog(self)
        if dialog.exec():
            from core.ocr_engine import set_tesseract_path
            set_tesseract_path(SettingsManager.get("tesseract_path"))

    def _on_about(self):
        from config import APP_NAME, APP_VERSION
        QMessageBox.about(
            self, f"About {APP_NAME}",
            f"<h3>{APP_NAME} v{APP_VERSION}</h3>"
            f"<p>A modern, intuitive macro recording and automation suite built with PySide6.</p>"
            f"<p>© 2026 MacroRecorder. All rights reserved.</p>"
        )

    def _resync_variables(self):
        """Ensure variable types cascade correctly from top to bottom."""
        known_vars = {}
        model = self.action_list.action_model
        actions = model.get_actions()
        changed_rows = []

        for i, action in enumerate(actions):
            if isinstance(action, VariableAction) and action.variable_name:
                if action.variable_name in known_vars:
                    # Force subsequent actions to match the original type definition
                    if getattr(action, "var_type", "text") != known_vars[action.variable_name]:
                        action.var_type = known_vars[action.variable_name]
                        changed_rows.append(i)
                else:
                    known_vars[action.variable_name] = getattr(action, "var_type", "text")
            
            # Record other variables implicitly spawned by vision/logic
            elif isinstance(action, (FindImageAction, FindPixelAction)):
                if action.target_variable: known_vars[action.target_variable] = "boolean"
                if action.out_x_var: known_vars[action.out_x_var] = "number"
                if action.out_y_var: known_vars[action.out_y_var] = "number"
            elif isinstance(action, OCRAction):
                if action.target_variable:
                    known_vars[action.target_variable] = "number" if getattr(action, "scan_mode", "MultiList") == "Numbers" else "text"
                if getattr(action, "is_found_var", ""): known_vars[action.is_found_var] = "boolean"
                if action.out_x_var: known_vars[action.out_x_var] = "number"
                if action.out_y_var: known_vars[action.out_y_var] = "number"
            elif isinstance(action, LoopAction) and action.iterator_name:
                iter_var = action.iterator_name.strip('{}')
                known_vars[f"{iter_var}_INDEX"] = "number"
                if action.loop_mode == "count":
                    known_vars[iter_var] = "number"
                else:
                    known_vars[iter_var] = "text"
                    known_vars[f"{iter_var}_X"] = "number"
                    known_vars[f"{iter_var}_Y"] = "number"
            elif isinstance(action, StringOperationAction):
                if action.target_variable:
                    known_vars[action.target_variable] = "number" if action.operation == "extract_number" else "text"
            elif isinstance(action, WaitKeyAction):
                if action.out_key_var: known_vars[action.out_key_var] = "text"
                if action.out_success_var: known_vars[action.out_success_var] = "boolean"
            elif isinstance(action, CheckKeyStateAction):
                if action.out_state_var: known_vars[action.out_state_var] = "boolean"

        # Trigger UI redraw for all actions to update design-time warnings instantly
        if actions:
            model.dataChanged.emit(model.index(0, 0), model.index(len(actions) - 1, 4))

    def _get_all_variables(self, limit_row: int = None) -> dict:
        vars_dict = {}
        actions = self.action_list.action_model.get_actions()
        for i, action in enumerate(actions):
            if limit_row is not None and i >= limit_row:
                break
            if isinstance(action, VariableAction) and action.variable_name:
                vars_dict[action.variable_name] = getattr(action, "var_type", "text")
            elif isinstance(action, (FindImageAction, FindPixelAction)):
                if action.target_variable: vars_dict[action.target_variable] = "boolean"
                if action.out_x_var: vars_dict[action.out_x_var] = "number"
                if action.out_y_var: vars_dict[action.out_y_var] = "number"
            elif isinstance(action, OCRAction):
                if action.target_variable:
                    vars_dict[action.target_variable] = "number" if getattr(action, "scan_mode", "MultiList") == "Numbers" else "text"
                if getattr(action, "is_found_var", ""): vars_dict[action.is_found_var] = "boolean"
                if action.out_x_var: vars_dict[action.out_x_var] = "number"
                if action.out_y_var: vars_dict[action.out_y_var] = "number"
            elif isinstance(action, LoopAction) and action.iterator_name:
                iter_var = action.iterator_name.strip('{}')
                vars_dict[f"{iter_var}_INDEX"] = "number"
                if action.loop_mode == "count":
                    vars_dict[iter_var] = "number"
                else:
                    vars_dict[iter_var] = "text"
                    vars_dict[f"{iter_var}_X"] = "number"
                    vars_dict[f"{iter_var}_Y"] = "number"
            elif isinstance(action, StringOperationAction):
                if action.target_variable:
                    if action.operation == "extract_number":
                        vars_dict[action.target_variable] = "number"
                    else:
                        vars_dict[action.target_variable] = "text"
            elif isinstance(action, WaitKeyAction):
                if action.out_key_var: vars_dict[action.out_key_var] = "text"
                if action.out_success_var: vars_dict[action.out_success_var] = "boolean"
            elif isinstance(action, CheckKeyStateAction):
                if action.out_state_var: vars_dict[action.out_state_var] = "boolean"
        return vars_dict

    def _get_all_labels(self) -> list:
        """Scan the current macro for defined labels on any action."""
        labels = []
        for action in self.action_list.action_model.get_actions():
            # Check the general label property
            if getattr(action, 'label', ''):
                if action.label not in labels:
                    labels.append(action.label)
            # Check dedicated Label actions
            if isinstance(action, LabelAction) and getattr(action, 'label_name', ''):
                if action.label_name not in labels:
                    labels.append(action.label_name)
        return labels

    def _get_preceding_window_title(self, limit_row: int = None) -> str:
        """Scan backward from limit_row - 1 to find the most recent action targeting a window."""
        if limit_row is None:
            limit_row = self.action_list.action_model.rowCount()
            
        actions = self.action_list.action_model.get_actions()
        for i in range(min(limit_row - 1, len(actions) - 1), -1, -1):
            act = actions[i]
            title = getattr(act, 'window_title', '')
            if title:
                return title
        return ""

    def _open_action_dialog(self, action: Action, limit_row: int = None) -> bool:
        from PySide6.QtWidgets import QDialog
        dialog = None
        existing_vars = self._get_all_variables(limit_row)

        # Check if the action has a window_title attribute and if it's currently empty.
        # If so, pre-populate from the preceding action's target window.
        auto_selected = False
        if hasattr(action, 'window_title') and not getattr(action, 'window_title', ''):
            preceding_window = self._get_preceding_window_title(limit_row)
            if preceding_window:
                action.window_title = preceding_window
                auto_selected = True

        if isinstance(action, MouseClickAction):
            dialog = MouseClickDialog(self, existing_vars=existing_vars)
        elif isinstance(action, MouseMoveAction):
            dialog = MouseMoveDialog(self, existing_vars=existing_vars)
        elif isinstance(action, ScrollAction):
            dialog = ScrollDialog(self, existing_vars=existing_vars)
        elif isinstance(action, KeyPressAction):
            dialog = KeyPressDialog(self)
        elif isinstance(action, TextAction):
            dialog = TextDialog(self, existing_vars=existing_vars)
        elif isinstance(action, WaitKeyAction):
            dialog = WaitKeyDialog(self, existing_vars=existing_vars)
        elif isinstance(action, CheckKeyStateAction):
            dialog = CheckKeyDialog(self, existing_vars=existing_vars)
        elif isinstance(action, WaitAction):
            dialog = WaitDialog(self, existing_vars=existing_vars)
        elif isinstance(action, WindowFocusAction):
            dialog = WindowFocusDialog(self)
        elif isinstance(action, BeepAction):
            dialog = BeepDialog(self, existing_vars=existing_vars)
        elif isinstance(action, FindImageAction):
            dialog = FindImageDialog(self, existing_vars=existing_vars)
        elif isinstance(action, OCRAction):
            dialog = OCRDialog(self, existing_vars=existing_vars)
        elif isinstance(action, FindPixelAction):
            dialog = FindPixelDialog(self, existing_vars=existing_vars)
        elif isinstance(action, VariableAction):
            dialog = VariableDialog(self, existing_vars=existing_vars)
        elif isinstance(action, StringOperationAction):
            dialog = StringOperationDialog(self, existing_vars=existing_vars)
        elif isinstance(action, IfAction):
            dialog = IfDialog(self, existing_vars=existing_vars)
        elif isinstance(action, GotoAction):
            existing_labels = self._get_all_labels()
            dialog = GotoDialog(self, existing_labels=existing_labels)
        elif isinstance(action, LabelAction):
            dialog = LabelDialog(self)
        elif isinstance(action, GroupAction):
            dialog = GroupDialog(self)
        elif isinstance(action, LoopAction):
            dialog = LoopDialog(self, existing_vars=existing_vars)
        elif isinstance(action, (EndIfAction, EndGroupAction, EndLoopAction)):
            return True
        else:
            QMessageBox.information(self, "Edit Action", f"Editing not implemented yet for {action.action_type}.")
            return False

        if dialog:
            if auto_selected and hasattr(dialog, 'window_combo'):
                dialog.window_combo.show_auto_selected_notice(True)
            dialog.load_action(action)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                dialog.save_action(action)
                return True
        return False

    def _on_action_double_clicked(self, row: int):
        action = self.action_list.action_model.get_actions()[row]
        # Clone current macro actions state for parameter-level undo before modifying
        old_actions = [a.clone() for a in self.action_list.action_model.get_actions()]
        
        if self._open_action_dialog(action, limit_row=row):
            self._undo_stack.append(old_actions)
            self._resync_variables()
            idx = self.action_list.action_model.index(row, 2)
            self.action_list.action_model.dataChanged.emit(idx, idx)
            self._set_modified(True)

    def _on_open_add_action_palette(self):
        dialog = AddActionDialog(self)
        if dialog.exec():
            action_type = dialog.selected_action_type
            if action_type:
                self._on_add_action(action_type)

    def _on_add_action(self, action_type: str):
        type_to_class = {
            "mouse_click": MouseClickAction, "mouse_move": MouseMoveAction,
            "mouse_scroll": ScrollAction, "key_press": KeyPressAction,
            "text_output": TextAction, "wait_time": WaitAction,
            "wait_hotkey": WaitKeyAction,
            "check_key_state": CheckKeyStateAction,
            "window_focus": WindowFocusAction, "find_image": FindImageAction,
            "find_text": OCRAction, "find_pixel": FindPixelAction,
            "variable_set": VariableAction, "if_then_else": IfAction,
            "goto": GotoAction, "label": LabelAction, "group": GroupAction,
            "beep": BeepAction,
            "string_operation": StringOperationAction,
            "loop": LoopAction,
        }

        is_block = (action_type in ("if_then_else", "group", "loop"))
        action_class = type_to_class.get(action_type)
        if not action_class:
            QMessageBox.information(self, "Add Action", f"Cannot manually add action type: {action_type}")
            return

        new_action = action_class()
        selected = self.action_list.get_selected_rows()
        insert_idx = selected[-1] + 1 if selected else self.action_list.action_model.rowCount()
        
        # Clone current macro actions state for undo before adding new action
        old_actions = [a.clone() for a in self.action_list.action_model.get_actions()]
        
        if self._open_action_dialog(new_action, limit_row=insert_idx):
            self._undo_stack.append(old_actions)
            self.action_list.action_model.add_action(new_action, insert_idx)
            if is_block:
                if action_type == "group":
                    end_marker = EndGroupAction()
                elif action_type == "loop":
                    end_marker = EndLoopAction()
                else:
                    end_marker = EndIfAction()
                self.action_list.action_model.add_action(end_marker, insert_idx + 1)
            self._resync_variables()
            self._update_action_count()
            self._set_modified(True)

    def _on_delete_selected(self):
        rows = self.action_list.get_selected_rows()
        if not rows: return
        
        # Store for undo
        model = self.action_list.action_model
        deleted_actions = [(row, model.get_actions()[row]) for row in rows]
        self._undo_stack.append([a.clone() for a in model.get_actions()])
        
        if len(rows) >= 3:
            counts = {}
            from config import ACTION_INFO
            for _, action in deleted_actions:
                name = ACTION_INFO.get(action.action_type, (action.action_type.replace('_', ' ').title(), None, None))[0]
                counts[name] = counts.get(name, 0) + 1
            
            summary_parts = []
            for name, count in counts.items():
                summary_parts.append(f"{count} {name}{'s' if count != 1 else ''}")
            summary_str = ", ".join(summary_parts)

            result = QMessageBox.question(
                self, "Confirm Delete",
                f"Delete {len(rows)} actions: {summary_str}?\n\nYou can undo this action with Ctrl+Z.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
            )
            if result != QMessageBox.StandardButton.Yes:
                self._undo_stack.pop()
                return
        for row in reversed(rows):
            self.action_list.action_model.remove_action(row)
        self._resync_variables()
        self._update_action_count()
        self._set_modified(True)

    def _on_undo(self):
        if not hasattr(self, "_undo_stack") or not self._undo_stack:
            return
        
        self._is_undoing_or_redoing = True
        try:
            current_state = [a.clone() for a in self.action_list.action_model.get_actions()]
            self._redo_stack.append(current_state)
            
            previous_state = self._undo_stack.pop()
            self.action_list.action_model.set_actions(previous_state)
                
            self._resync_variables()
            self._update_action_count()
            self._set_modified(True)
            self.console_dock.log("Undo: Restored previous macro state", "info")
        finally:
            self._is_undoing_or_redoing = False

    def _on_redo(self):
        if not hasattr(self, "_redo_stack") or not self._redo_stack:
            return
        
        self._is_undoing_or_redoing = True
        try:
            current_state = [a.clone() for a in self.action_list.action_model.get_actions()]
            self._undo_stack.append(current_state)
            
            next_state = self._redo_stack.pop()
            self.action_list.action_model.set_actions(next_state)
                
            self._resync_variables()
            self._update_action_count()
            self._set_modified(True)
            self.console_dock.log("Redo: Restored next macro state", "info")
        finally:
            self._is_undoing_or_redoing = False

    def _save_autosave(self):
        import json
        import os
        from config import get_config_dir
        autosave_path = os.path.join(get_config_dir(), "last_session.json")
        try:
            macro = Macro()
            macro.actions = self.action_list.action_model.get_actions()
            macro.triggers = self._current_macro_triggers
            macro.playback_speed = self.ribbon.speed_spin.value()
            macro.repetitions = self.ribbon.rep_spin.value()
            ui_mode = self.ribbon.mouse_mode_combo.currentText()
            macro.mouse_path_mode = "recorded" if "Recorded" in ui_mode else "direct"
            
            data = {
                "current_file": self._current_file,
                "is_modified": self._is_modified,
                "macro": macro.to_dict(),
                "geometry": self.saveGeometry().toBase64().data().decode("utf-8"),
                "windowState": self.saveState().toBase64().data().decode("utf-8"),
                "filter_skip_waits": self.ribbon.chk_filter_waits.isChecked(),
                "filter_skip_moves": self.ribbon.chk_filter_moves.isChecked(),
                "filter_skip_keys": self.ribbon.chk_filter_keys.isChecked(),
                "ribbon_tab_index": self.ribbon.currentIndex()
            }
            with open(autosave_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Autosave failed: {e}")

    def _load_autosave(self):
        import json
        import os
        from config import get_config_dir
        autosave_path = os.path.join(get_config_dir(), "last_session.json")
        if not os.path.exists(autosave_path):
            return
        try:
            with open(autosave_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            macro_data = data.get("macro")
            if macro_data:
                macro = Macro.from_dict(macro_data)
                self.action_list.action_model.set_actions(macro.actions)
                self._current_macro_triggers = macro.triggers
                self.ribbon.speed_spin.setValue(macro.playback_speed)
                self.ribbon.rep_spin.setValue(macro.repetitions)
                idx = 0 if macro.mouse_path_mode == "recorded" else 1
                self.ribbon.mouse_mode_combo.setCurrentIndex(idx)
                
            self._current_file = data.get("current_file")
            self._set_modified(data.get("is_modified", False))
            self._update_action_count()

            # Restore Window Geometry & Dock States
            from PySide6.QtCore import QByteArray
            geom = data.get("geometry")
            if geom:
                self.restoreGeometry(QByteArray.fromBase64(geom.encode("utf-8")))
            state = data.get("windowState")
            if state:
                self.restoreState(QByteArray.fromBase64(state.encode("utf-8")))

            # Restore filter checkbox states
            self.ribbon.chk_filter_waits.setChecked(data.get("filter_skip_waits", False))
            self.ribbon.chk_filter_moves.setChecked(data.get("filter_skip_moves", False))
            self.ribbon.chk_filter_keys.setChecked(data.get("filter_skip_keys", False))

            # Restore active ribbon tab
            tab_idx = data.get("ribbon_tab_index")
            if tab_idx is not None:
                self.ribbon.setCurrentIndex(tab_idx)
                
        except Exception as e:
            print(f"Autoload failed: {e}")

    def _run_preflight_check(self) -> bool:
        import re
        actions = self.action_list.action_model.get_actions()
        
        for i, action in enumerate(actions):
            if not action.enabled:
                continue
                
            defined_vars = self._get_all_variables(i)
            system_vars = set(SYSTEM_VARIABLES.keys())
            
            # Check all string properties for {VAR} references
            for attr_name, attr_val in vars(action).items():
                if isinstance(attr_val, str) and attr_val:
                    matches = re.findall(r'\{([^}]+)\}', attr_val)
                    for var in matches:
                        if re.match(r'^[A-Za-z0-9_]+$', var):
                            if var in system_vars:
                                continue
                            if var not in defined_vars:
                                self.action_list.highlight_row(i)
                                QMessageBox.warning(
                                    self,
                                    "Pre-flight Check Failure",
                                    f"Pre-flight validation failed at Step {i+1} ({action.action_type}):\n\n"
                                    f"The variable '{{{var}}}' is used here but has not been defined earlier in the macro.\n\n"
                                    f"Please add a 'Variable Set' action or vision/OCR action defining '{{{var}}}' before Step {i+1}."
                                )
                                return False
                                
            # Check for missing Goto labels
            if action.action_type == "goto":
                target_label = getattr(action, "target_label", "")
                if target_label:
                    all_labels = self._get_all_labels()
                    if target_label not in all_labels:
                        self.action_list.highlight_row(i)
                        QMessageBox.warning(
                            self,
                            "Pre-flight Check Failure",
                            f"Pre-flight validation failed at Step {i+1} (Goto):\n\n"
                            f"Target label '{target_label}' does not exist in this macro.\n\n"
                            f"Please add a 'Label' action named '{target_label}'."
                        )
                        return False
                        
        return True

    def _start_playback(self, step_mode=False):
        actions = self.action_list.action_model.get_actions()
        if not actions:
            return

        if not self._run_preflight_check():
            return

        macro = Macro()
        macro.actions = actions
        macro.triggers = self._current_macro_triggers
        macro.playback_speed = self.ribbon.speed_spin.value()
        macro.repetitions = self.ribbon.rep_spin.value()
        
        ui_mode = self.ribbon.mouse_mode_combo.currentText()
        macro.mouse_path_mode = "recorded" if "Recorded" in ui_mode else "direct"
        
        # Strictly enforce filter states right before playback begins
        self.player.skip_waits = self.ribbon.chk_filter_waits.isChecked()
        self.player.skip_mouse_moves = self.ribbon.chk_filter_moves.isChecked()
        self.player.skip_keyboard = self.ribbon.chk_filter_keys.isChecked()

        selected = self.action_list.get_selected_rows()
        start_idx = selected[0] if selected else 0

        # Auto-show debugger ONLY if we are stepping
        if step_mode:
            self.variable_dock.setVisible(True)

        self.console_dock.clear_log()
        self.variable_dock.clear_variables()
        
        # Hide any active visualizer overlay before starting playback
        self.action_list._hide_visualizer_overlay()
        
        mode_text = "Step Mode" if step_mode else "Playback"
        self.console_dock.log(f"--- {mode_text} Started ---", "info")
        
        self.status_bar.update_trigger_badge(len(self._current_macro_triggers))
        self.trigger_manager.set_triggers(self._current_macro_triggers)
        self.trigger_manager.start()
        self.player.play(macro, start_index=start_idx, step_mode=step_mode)

    def _on_play_pause_toggle(self):
        """Unified toggle for Play / Pause / Resume."""
        if self.player.is_playing:
            if self.player._is_paused:
                self.player.resume()
            else:
                self.player.pause()
        else:
            self._start_playback(step_mode=False)

    def _on_play_step(self):
        if not self.player.is_playing:
            self._start_playback(step_mode=True)
        else:
            self.player.step()

    def _on_play_stop(self):
        self.player.stop()

    def _on_playback_state_changed(self, state: str):
        if state == "idle":
            self.trigger_manager.stop()
            self.status_bar.update_trigger_badge(0)
            if not self.recorder.is_recording:
                self.set_state("idle")
        else:
            self.set_state(state)

    def _on_playback_progress(self, current: int, total: int):
        self.status_bar.set_playback_position(current, total, self.player.repetitions, self.player.repetitions)
        self.action_list.highlight_row(current - 1)

    def _on_playback_repetition(self, current: int, total: int):
        pass

    def _on_playback_finished(self):
        self.status_bar.clear_position()
        self.action_list.clear_highlight()

    def _on_playback_error(self, err: str):
        self.console_dock.log(f"Error: {err}", "error")
        self.status_bar.clear_position()
        self.action_list.clear_highlight()
        QMessageBox.warning(self, "Playback Error", f"An error occurred during playback:\n{err}")

    def _on_speed_changed(self, speed: float):
        self.player.speed = speed

    def _on_repetitions_changed(self, reps: int):
        self.player.repetitions = reps

    def _on_mouse_mode_changed(self, text: str):
        pass

    def _on_filter_waits_toggled(self, checked: bool):
        self.player.skip_waits = checked

    def _on_filter_moves_toggled(self, checked: bool):
        self.player.skip_mouse_moves = checked

    def _on_filter_keys_toggled(self, checked: bool):
        self.player.skip_keyboard = checked

    def _on_optimise(self):
        """Open the Script Optimiser dialog."""
        from PySide6.QtWidgets import QDialog
        from ui.optimiser_dialog import OptimiserDialog

        actions = self.action_list.action_model.get_actions()
        if not actions:
            QMessageBox.information(self, "Script Optimiser",
                                    "No actions to optimise. Record or add some actions first.")
            return

        # Store current state for undo
        old_actions = [a.clone() for a in actions]

        dialog = OptimiserDialog(actions, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            result = dialog.get_result()
            if result is not None:
                # Push to undo stack
                self._undo_stack.append(old_actions)

                self.action_list.action_model.set_actions(result)
                self._resync_variables()
                self._update_action_count()
                self._set_modified(True)
                self.console_dock.log(
                    f"[Optimiser] Applied: {len(old_actions)} → {len(result)} actions",
                    "success"
                )

    def _on_new(self):
        if self._is_modified:
            result = QMessageBox.question(
                self, "Unsaved Changes",
                "Do you want to save changes before creating a new macro?",
                QMessageBox.StandardButton.Save |
                QMessageBox.StandardButton.Discard |
                QMessageBox.StandardButton.Cancel
            )
            if result == QMessageBox.StandardButton.Save:
                self._on_save()
            elif result == QMessageBox.StandardButton.Cancel:
                return

        self.action_list.action_model.clear()
        self._current_file = None
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._set_modified(False)
        self._update_action_count()

    def _on_open(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Macro", "",
            MACRO_FILE_FILTER
        )
        if not path:
            return
        try:
            macro = Macro.load_from_file(path)
            self.action_list.action_model.set_actions(macro.actions)
            self._current_macro_triggers = macro.triggers
            self.ribbon.speed_spin.setValue(macro.playback_speed)
            self.ribbon.rep_spin.setValue(macro.repetitions)
            
            idx = 0 if macro.mouse_path_mode == "recorded" else 1
            self.ribbon.mouse_mode_combo.setCurrentIndex(idx)
            
            self._current_file = path
            self._undo_stack.clear()
            self._redo_stack.clear()
            self._set_modified(False)
            self._update_action_count()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to open file:\n{e}")

    def _on_save(self):
        if self._current_file:
            self._save_to_file(self._current_file)
        else:
            self._on_save_as()

    def _on_save_as(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Macro As", "",
            MACRO_FILE_FILTER
        )
        if not path: return
        if not path.endswith(MACRO_FILE_EXTENSION):
            path += MACRO_FILE_EXTENSION
        self._save_to_file(path)

    def _save_to_file(self, path: str):
        try:
            macro = Macro()
            macro.actions = self.action_list.action_model.get_actions()
            macro.triggers = self._current_macro_triggers
            macro.playback_speed = self.ribbon.speed_spin.value()
            macro.repetitions = self.ribbon.rep_spin.value()
            
            ui_mode = self.ribbon.mouse_mode_combo.currentText()
            macro.mouse_path_mode = "recorded" if "Recorded" in ui_mode else "direct"
            
            macro.save_to_file(path)
            self._current_file = path
            self._set_modified(False)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save file:\n{e}")

    def _show_from_tray(self):
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _on_quit(self):
        self._save_autosave()
        self.tray_icon.hide()
        from PySide6.QtWidgets import QApplication
        QApplication.quit()

    def _on_manage_triggers(self):
        macro_triggers = getattr(self, "_current_macro_triggers", [])
        dialog = TriggerManagerDialog(self, triggers=macro_triggers)
        if dialog.exec():
            self._current_macro_triggers = [TriggerConfig.from_dict(t) for t in dialog.triggers]
            self._set_modified(True)

    def closeEvent(self, event: QCloseEvent):
        if self.recorder.is_recording:
            reply = QMessageBox.question(
                self,
                "Recording in Progress",
                "Recording in progress — stop recording and close?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                event.ignore()
                return

        self.hotkeys.cleanup()
        try:
            self.player.state_changed.disconnect()
            self.recorder.state_changed.disconnect()
        except:
            pass

        if self.recorder.is_recording:
            self.recorder.stop_recording()
        if self.player.is_playing:
            self.player.stop()

        minimize_to_tray = SettingsManager.get("minimize_to_tray", False)
        if minimize_to_tray and self.tray_icon.isVisible():
            self._save_autosave()
            self.hide()
            self.tray_icon.showMessage(
                APP_NAME,
                "Macro Recorder is still running in the system tray.",
                TrayIcon.MessageIcon.Information,
                2000
            )
            event.ignore()
        else:
            self._save_autosave()
            self.tray_icon.hide()
            event.accept()

    def set_state(self, state: str):
        """Unified state manager."""
        self.status_bar.set_state(state)
        self.tray_icon.set_state(state)
        self.ribbon.update_playback_ui(state)
        
        # Disable editing toolbar controls during playback or recording for state safety
        self.ribbon.set_editing_enabled(state == "idle")

        if state == "recording":
            self.ribbon.set_recording_state(True)
        else:
            self.ribbon.set_recording_state(False)
            if state == "idle":
                self.status_bar.clear_position()
