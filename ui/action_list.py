from typing import Optional
from PySide6.QtWidgets import (
    QTreeView, QHeaderView, QAbstractItemView, QMenu, QStyledItemDelegate,
    QLabel, QFrame, QGraphicsOpacityEffect, QStyle
)
from PySide6.QtCore import Qt, QAbstractItemModel, QModelIndex, Signal, QTimer, QPoint, QRect, QEvent
from PySide6.QtGui import QColor, QAction, QPainter, QFont, QPixmap, QPen
from ui.theme import Colors
from config import ACTION_INFO


class ActionListModel(QAbstractItemModel):
    """Model for the action list, backed by a list of Action objects."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._actions = []

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._actions)

    def columnCount(self, parent=QModelIndex()):
        return 5  # #, Enabled, Action, Label, Comment

    def index(self, row, column, parent=QModelIndex()):
        if not self.hasIndex(row, column, parent):
            return QModelIndex()
        return self.createIndex(row, column)

    def parent(self, index):
        return QModelIndex()

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self._actions):
            return None

        action = self._actions[index.row()]
        col = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return str(index.row() + 1)
            elif col == 1:
                return ""  # Rendered natively as a check box
            elif col == 2:
                # Custom delegate paints column 2, but return a fallback string just in case
                info = ACTION_INFO.get(action.action_type)
                name = info[0] if info else action.action_type
                desc = action.get_description()
                return f"{name}: {desc}" if desc != action.action_type else name
            elif col == 3:
                return action.label
            elif col == 4:
                return action.comment

        elif role == Qt.ItemDataRole.ForegroundRole:
            if not action.enabled:
                return QColor(Colors.TEXT_DISABLED)
            if col == 0:
                return QColor(Colors.TEXT_MUTED)
            if col == 3:
                return QColor(Colors.ACCENT_ORANGE)
            if col == 4:
                return QColor(Colors.TEXT_MUTED)

        elif role == Qt.ItemDataRole.TextAlignmentRole:
            if col == 0:
                return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            if col == 1:
                return Qt.AlignmentFlag.AlignCenter

        elif role == Qt.ItemDataRole.CheckStateRole:
            if col == 1:
                return Qt.CheckState.Checked if action.enabled else Qt.CheckState.Unchecked

        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            headers = ["#", "✓", "Action", "Label", "Comment"]
            return headers[section] if section < len(headers) else ""
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
            
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if index.column() in (3, 4):  # Label and Comment editable
            base |= Qt.ItemFlag.ItemIsEditable
        if index.column() == 1:  # Check box editable
            base |= Qt.ItemFlag.ItemIsUserCheckable
        return base

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if not index.isValid() or index.row() >= len(self._actions):
            return False
        action = self._actions[index.row()]
        if index.column() == 1:
            if role == Qt.ItemDataRole.CheckStateRole:
                is_checked = (value == Qt.CheckState.Checked or value == Qt.CheckState.Checked.value or value == 2)
                self.set_action_enabled(index.row(), is_checked)
                return True
        elif index.column() == 3:
            action.label = str(value)
            self.dataChanged.emit(index, index)
            return True
        elif index.column() == 4:
            action.comment = str(value)
            self.dataChanged.emit(index, index)
            return True
        return False

    def _compute_indent(self, target_row):
        indent = 0
        for i in range(target_row):
            action = self._actions[i]
            if action.action_type in ("if_condition", "if_then_else", "group_start", "loop_start"):
                indent += 1
            elif action.action_type in ("end_if", "group_end", "loop_end"):
                indent = max(0, indent - 1)
        if target_row < len(self._actions):
            target_action = self._actions[target_row]
            if target_action.action_type in ("end_if", "group_end", "loop_end"):
                indent = max(0, indent - 1)
        return indent

    # ── Public API ──

    def get_actions(self):
        return self._actions

    def set_actions(self, actions):
        self.beginResetModel()
        self._actions = list(actions)
        self.endResetModel()

    def add_action(self, action, index=None):
        pos = index if index is not None else len(self._actions)
        self.beginInsertRows(QModelIndex(), pos, pos)
        self._actions.insert(pos, action)
        self.endInsertRows()
        if pos < len(self._actions) - 1:
            self.dataChanged.emit(self.index(pos + 1, 0), self.index(len(self._actions) - 1, 4))

    def remove_action(self, row):
        if 0 <= row < len(self._actions):
            self.beginRemoveRows(QModelIndex(), row, row)
            self._actions.pop(row)
            self.endRemoveRows()
            if row < len(self._actions):
                self.dataChanged.emit(self.index(row, 0), self.index(len(self._actions) - 1, 4))

    def move_action(self, from_row, to_row):
        if from_row == to_row or from_row + 1 == to_row:
            return -1
        action = self._actions[from_row]
        self.beginMoveRows(QModelIndex(), from_row, from_row,
                           QModelIndex(), to_row)
        self._actions.pop(from_row)
        # Adjust insertion index if moving downwards
        insert_row = to_row if to_row < from_row else to_row - 1
        self._actions.insert(insert_row, action)
        self.endMoveRows()
        return insert_row

    def clear(self):
        self.beginResetModel()
        self._actions.clear()
        self.endResetModel()

    def set_action_enabled(self, row, enabled):
        if 0 <= row < len(self._actions):
            action = self._actions[row]
            action.enabled = enabled
            
            # If it's a group or loop, automatically toggle all nested child actions up to its matching end marker
            if action.action_type in ("group_start", "loop_start"):
                depth = 1
                end_row = row + 1
                start_type = action.action_type
                end_type = "group_end" if start_type == "group_start" else "loop_end"
                
                while end_row < len(self._actions) and depth > 0:
                    a = self._actions[end_row]
                    if a.action_type == start_type:
                        depth += 1
                    elif a.action_type == end_type:
                        depth -= 1
                    end_row += 1
                
                for r in range(row, end_row):
                    self._actions[r].enabled = enabled
                    idx_start = self.index(r, 0)
                    idx_end = self.index(r, self.columnCount() - 1)
                    self.dataChanged.emit(idx_start, idx_end)
            else:
                idx_start = self.index(row, 0)
                idx_end = self.index(row, self.columnCount() - 1)
                self.dataChanged.emit(idx_start, idx_end)

    def toggle_enabled(self, row):
        if 0 <= row < len(self._actions):
            self.set_action_enabled(row, not self._actions[row].enabled)

    def get_defined_variables_at(self, row_idx: int) -> dict:
        """Scan all actions up to row_idx (exclusive) to gather defined variables and their types."""
        from config import SYSTEM_VARIABLES
        from core.actions import (
            VariableAction, FindImageAction, FindPixelAction, OCRAction,
            LoopAction, StringOperationAction, WaitKeyAction, CheckKeyStateAction
        )
        vars_dict = {k: v for k, v in SYSTEM_VARIABLES.items()}
        
        for i in range(row_idx):
            if i >= len(self._actions):
                break
            action = self._actions[i]
            if not action.enabled:
                continue
            # 1. VariableAction
            if isinstance(action, VariableAction) and action.variable_name:
                vars_dict[action.variable_name] = getattr(action, "var_type", "text")
            # 2. FindImageAction/FindPixelAction
            elif isinstance(action, (FindImageAction, FindPixelAction)):
                if action.target_variable: vars_dict[action.target_variable] = "boolean"
                if action.out_x_var: vars_dict[action.out_x_var] = "number"
                if action.out_y_var: vars_dict[action.out_y_var] = "number"
            # 3. OCRAction
            elif isinstance(action, OCRAction):
                if action.target_variable:
                    vars_dict[action.target_variable] = "number" if getattr(action, "scan_mode", "MultiList") == "Numbers" else "text"
                if getattr(action, "is_found_var", ""): vars_dict[action.is_found_var] = "boolean"
                if action.out_x_var: vars_dict[action.out_x_var] = "number"
                if action.out_y_var: vars_dict[action.out_y_var] = "number"
            # 4. LoopAction
            elif isinstance(action, LoopAction) and action.iterator_name:
                iter_var = action.iterator_name.strip('{}')
                vars_dict[f"{iter_var}_INDEX"] = "number"
                if action.loop_mode == "count":
                    vars_dict[iter_var] = "number"
                else:
                    vars_dict[iter_var] = "text"
                    vars_dict[f"{iter_var}_X"] = "number"
                    vars_dict[f"{iter_var}_Y"] = "number"
            # 5. StringOperationAction
            elif isinstance(action, StringOperationAction):
                if action.target_variable:
                    vars_dict[action.target_variable] = "number" if action.operation == "extract_number" else "text"
            # 6. WaitKeyAction
            elif isinstance(action, WaitKeyAction):
                if action.out_key_var: vars_dict[action.out_key_var] = "text"
                if action.out_success_var: vars_dict[action.out_success_var] = "boolean"
            # 7. CheckKeyStateAction
            elif isinstance(action, CheckKeyStateAction):
                if action.out_state_var: vars_dict[action.out_state_var] = "boolean"
                
        return vars_dict

    def get_action_warning(self, row_idx: int) -> Optional[str]:
        """Verify the action for design-time errors or warnings before execution."""
        if row_idx < 0 or row_idx >= len(self._actions):
            return None
        action = self._actions[row_idx]
        if not action.enabled:
            return None
            
        import re
        
        # 1. Check for Undefined Variables {VAR} in any string fields
        defined_vars = self.get_defined_variables_at(row_idx)
        
        # 1. Check Explicit Variable Fields
        if action.action_type == "if_condition" and getattr(action, "condition_type", "") == "variable_matches":
            var = getattr(action, "variable_name", "").strip('{}').strip()
            if var and var not in defined_vars:
                return f"Undefined variable '{{{var}}}' used"
                
        if action.action_type == "loop_start" and getattr(action, "loop_mode", "") == "list":
            var = getattr(action, "list_variable", "").strip('{}').strip()
            if var and var not in defined_vars:
                return f"Undefined variable '{{{var}}}' used"
                
        # 2. Check for braced references {VAR} in any string fields
        for attr_name, attr_val in vars(action).items():
            if attr_name in ("variable_name", "list_variable") and action.action_type in ("if_condition", "loop_start"):
                continue
            if isinstance(attr_val, str) and attr_val:
                matches = re.findall(r'\{([^}]+)\}', attr_val)
                for var in matches:
                    if re.match(r'^[A-Za-z0-9_]+$', var):
                        if var not in defined_vars:
                            return f"Undefined variable '{{{var}}}' used"
                            
        # 2. Check Goto Action targeting non-existent labels
        if action.action_type == "goto":
            target_label = getattr(action, "target_label", "")
            if target_label:
                # Scan for all defined labels in the macro
                all_labels = []
                for act in self._actions:
                    if not act.enabled:
                        continue
                    if getattr(act, 'label', ''):
                        all_labels.append(act.label)
                    if act.action_type == "label" and getattr(act, 'label_name', ''):
                        all_labels.append(act.label_name)
                if target_label not in all_labels:
                    return f"Label '{target_label}' does not exist"
                    
        # 3. Check Focus Window, OCR, Find Image, Find Pixel action targeting a window that is not currently running/available
        window_title = getattr(action, "window_title", "")
        if window_title:
            try:
                import win32gui
                open_windows = []
                def enum_windows_callback(hwnd, extra):
                    if win32gui.IsWindowVisible(hwnd):
                        t = win32gui.GetWindowText(hwnd)
                        if t:
                            open_windows.append(t)
                    return True
                win32gui.EnumWindows(enum_windows_callback, None)
                
                found = False
                for w in open_windows:
                    if window_title.lower() in w.lower():
                        found = True
                        break
                if not found:
                    return f"Window '{window_title}' not currently open"
            except Exception:
                pass
                
        return None


class ActionListDelegate(QStyledItemDelegate):
    """Custom delegate for rendering actions with visually rich category chips, bold names, and indent guides."""

    def __init__(self, parent=None):
        super().__init__(parent)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 1. Background drawing
        bg_color = QColor(Colors.BG_DARKEST)
        if option.state & QStyle.StateFlag.State_Selected:
            bg_color = QColor(Colors.SELECTED_BG)
        elif option.state & QStyle.StateFlag.State_MouseOver:
            bg_color = QColor(Colors.HOVER_BG)
        elif index.row() % 2 == 1:
            bg_color = QColor(Colors.BG_DARK)

        painter.fillRect(option.rect, bg_color)

        model = index.model()
        if index.row() >= len(model.get_actions()):
            painter.restore()
            return

        action = model.get_actions()[index.row()]

        if index.column() == 2:
            # Custom paint for column 2 (Action Name + Category Badge + Parameters)
            indent = model._compute_indent(index.row())
            
            info = ACTION_INFO.get(action.action_type)
            name = info[0] if info else action.action_type
            desc = action.get_description()
            category = info[2] if info else ""
            
            # Draw Indentation Guides
            indent_width = 20
            for i in range(indent):
                line_x = option.rect.left() + i * indent_width + 12
                pen = painter.pen()
                pen.setColor(QColor(Colors.BORDER_MEDIUM))
                pen.setWidth(1)
                # Faint dash or solid line
                pen.setStyle(Qt.PenStyle.SolidLine)
                painter.setPen(pen)
                painter.drawLine(line_x, option.rect.top(), line_x, option.rect.bottom())
                
            x = option.rect.left() + indent * indent_width + 8
            
            # Draw Category Pill/Badge
            if category:
                cat_colors = {
                    "Mouse": Colors.MOUSE_COLOR,
                    "Keyboard": Colors.KEYBOARD_COLOR,
                    "Wait": Colors.WAIT_COLOR,
                    "Bitmap/OCR": Colors.FIND_COLOR,
                    "Capture": Colors.CAPTURE_COLOR,
                    "Variables": Colors.VARIABLE_COLOR,
                    "Control": Colors.CONTROL_COLOR,
                    "Debug": Colors.DEBUG_COLOR,
                }
                cat_color_hex = cat_colors.get(category, Colors.TEXT_PRIMARY)
                cat_color = QColor(cat_color_hex)
                
                if not action.enabled:
                    cat_color = QColor(Colors.TEXT_DISABLED)
                
                # Low opacity background for pill
                pill_bg = QColor(cat_color)
                pill_bg.setAlpha(35 if action.enabled else 20) # ~14% opacity
                
                pill_text = category.upper()
                font_pill = QFont(option.font)
                font_pill.setPointSizeF(7.5)
                font_pill.setBold(True)
                painter.setFont(font_pill)
                
                metrics = painter.fontMetrics()
                pill_w = metrics.horizontalAdvance(pill_text) + 8
                pill_h = 16
                pill_y = option.rect.top() + (option.rect.height() - pill_h) // 2
                
                pill_rect = QRect(x, pill_y, pill_w, pill_h)
                
                painter.setBrush(pill_bg)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(pill_rect, 4, 4)
                
                # Text inside pill
                painter.setPen(cat_color)
                painter.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, pill_text)
                
                x += pill_w + 8
                
            # Draw Action Name (Bold)
            font_name = QFont(option.font)
            font_name.setBold(True)
            painter.setFont(font_name)
            metrics_name = painter.fontMetrics()
            
            if not action.enabled:
                painter.setPen(QColor(Colors.TEXT_DISABLED))
            else:
                painter.setPen(QColor(Colors.TEXT_PRIMARY))
                
            name_y = option.rect.top() + (option.rect.height() + metrics_name.ascent() - metrics_name.descent()) // 2
            painter.drawText(x, name_y, name)
            
            x += metrics_name.horizontalAdvance(name)
            
            # Draw Description (Regular)
            if desc and desc != action.action_type:
                font_desc = QFont(option.font)
                font_desc.setBold(False)
                painter.setFont(font_desc)
                
                if not action.enabled:
                    painter.setPen(QColor(Colors.TEXT_DISABLED))
                else:
                    painter.setPen(QColor(Colors.TEXT_MUTED))
                    
                desc_text = f": {desc}"
                painter.drawText(x, name_y, desc_text)
                
            # Check for warnings/errors and draw warning label
            warning = model.get_action_warning(index.row())
            if warning:
                gap = 12
                if desc and desc != action.action_type:
                    font_desc = QFont(option.font)
                    font_desc.setBold(False)
                    painter.setFont(font_desc)
                    x += painter.fontMetrics().horizontalAdvance(f": {desc}")
                x += gap
                
                warning_color = QColor(Colors.ACCENT_ORANGE)
                font_warn = QFont(option.font)
                font_warn.setPointSizeF(8.5)
                font_warn.setBold(True)
                painter.setFont(font_warn)
                
                metrics_warn = painter.fontMetrics()
                warn_text = f"⚠️  {warning}"
                
                painter.setPen(warning_color)
                warn_y = option.rect.top() + (option.rect.height() + metrics_warn.ascent() - metrics_warn.descent()) // 2
                painter.drawText(x, warn_y, warn_text)
                
        else:
            # Default paint for other columns
            text = str(model.data(index, Qt.ItemDataRole.DisplayRole) or "")
            col = index.column()
            
            if col == 1:
                # Handled separately below (draw check box manually)
                pass
            else:
                painter.setPen(QColor(Colors.TEXT_PRIMARY))
                fg = model.data(index, Qt.ItemDataRole.ForegroundRole)
                
                # Highlight Column 0 in bold orange if there is a warning!
                if col == 0:
                    warning = model.get_action_warning(index.row())
                    if warning:
                        fg = Colors.ACCENT_ORANGE
                        font_warn = QFont(option.font)
                        font_warn.setBold(True)
                        painter.setFont(font_warn)
                        
                if fg:
                    painter.setPen(QColor(fg))
                    
                align = model.data(index, Qt.ItemDataRole.TextAlignmentRole) or (Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                
                if not action.enabled:
                    painter.setPen(QColor(Colors.TEXT_DISABLED))
                    
                painter.setFont(option.font)
                metrics = painter.fontMetrics()
                
                rect = option.rect.adjusted(6, 0, -6, 0)
                painter.drawText(rect, align, text)
                
        # Draw check box for column 1 manually to style it beautifully
        if index.column() == 1:
            cb_size = 14
            cb_x = option.rect.left() + (option.rect.width() - cb_size) // 2
            cb_y = option.rect.top() + (option.rect.height() - cb_size) // 2
            cb_rect = QRect(cb_x, cb_y, cb_size, cb_size)
            
            if action.enabled:
                painter.setBrush(QColor(Colors.ACCENT_GREEN))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(cb_rect, 3, 3)
                
                # Check mark path
                painter.setPen(QPen(QColor("white"), 1.5))
                p1 = QPoint(cb_x + 3, cb_y + 7)
                p2 = QPoint(cb_x + 6, cb_y + 10)
                p3 = QPoint(cb_x + 11, cb_y + 4)
                painter.drawLine(p1, p2)
                painter.drawLine(p2, p3)
            else:
                painter.setBrush(QColor(Colors.BG_INPUT))
                pen = QPen(QColor(Colors.BORDER_LIGHT), 1.5)
                painter.setPen(pen)
                painter.drawRoundedRect(cb_rect, 3, 3)
                
        painter.restore()

    def editorEvent(self, event, model, option, index):
        # Allow checking/unchecking with a single click in column 1
        if index.column() == 1 and event.type() == QEvent.Type.MouseButtonRelease:
            if event.button() == Qt.MouseButton.LeftButton:
                action = model.get_actions()[index.row()]
                new_state = not action.enabled
                
                # Retrieve the view (ActionListView) to check for selection
                view = option.widget
                selected_rows = view.get_selected_rows() if hasattr(view, "get_selected_rows") else []
                
                # If the clicked row is part of a multiple selection, toggle all selected items!
                if index.row() in selected_rows:
                    for row in selected_rows:
                        model.set_action_enabled(row, new_state)
                else:
                    model.set_action_enabled(index.row(), new_state)
                return True
        return super().editorEvent(event, model, option, index)


class ActionListView(QTreeView):
    """Custom tree view for displaying macro actions."""

    action_double_clicked = Signal(int)  # row index
    selection_changed = Signal()
    order_changed = Signal()
    open_palette_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._model = ActionListModel()
        self.setModel(self._model)
        self.setItemDelegate(ActionListDelegate(self))
        self._clipboard = []

        # Appearance
        self.setRootIsDecorated(False)
        self.setAlternatingRowColors(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setUniformRowHeights(True)
        self.setIndentation(0)
        self.setSortingEnabled(False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        
        # Custom internal drag
        self.setDragDropMode(QAbstractItemView.DragDropMode.NoDragDrop)
        self.setDragEnabled(False)
        self.setAcceptDrops(False)
        
        self._is_custom_dragging = False
        self._drag_start_pos = None
        self._drop_target_row = -1
        self._dragged_rows = []
        
        # Ghost widget
        self._drag_ghost = QLabel(self.viewport())
        self._drag_ghost.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._drag_ghost.hide()
        opacity = QGraphicsOpacityEffect(self._drag_ghost)
        opacity.setOpacity(0.85)
        self._drag_ghost.setGraphicsEffect(opacity)
        
        # Drop indicator line
        self._drop_line = QFrame(self.viewport())
        self._drop_line.setStyleSheet(f"background-color: {Colors.ACCENT_BLUE};")
        self._drop_line.setFixedHeight(2)
        self._drop_line.hide()
        
        self._scroll_timer = QTimer(self)
        self._scroll_timer.setInterval(30)
        self._scroll_timer.timeout.connect(self._auto_scroll)
        self._scroll_dir = 0

        # Column widths
        header = self.header()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        header.resizeSection(0, 40)   # #
        header.resizeSection(1, 30)   # Enabled check box
        header.resizeSection(3, 100)  # Label
        header.resizeSection(4, 150)  # Comment

        # Real-time warnings refresh timer (runs every 2.0s)
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(2000)
        self._refresh_timer.timeout.connect(self.viewport().update)
        self._refresh_timer.start()

        # Signals
        self.doubleClicked.connect(self._on_double_click)
        self.customContextMenuRequested.connect(self._show_context_menu)

        # Setup selection visualizer
        self._visual_overlay = None
        self._overlay_timer = QTimer(self)
        self._overlay_timer.setSingleShot(True)
        self._overlay_timer.timeout.connect(self._show_delayed_overlay)
        self.selectionModel().selectionChanged.connect(self._on_selection_changed)

    def _on_selection_changed(self, selected, deselected):
        self.selection_changed.emit()
        self._overlay_timer.stop()
        
        # Suppress and hide design-time overlay if playback is running
        if self.window() and hasattr(self.window(), "player") and self.window().player.is_playing:
            self._hide_visualizer_overlay()
            return
            
        rows = self.get_selected_rows()
        if len(rows) == 1:
            self._overlay_timer.start(250) # 250ms delay to ignore quick selections/double clicks!
        else:
            self._hide_visualizer_overlay()

    def _show_delayed_overlay(self):
        rows = self.get_selected_rows()
        if len(rows) == 1:
            row = rows[0]
            action = self._model.get_actions()[row]
            
            # Find previous coordinate-based action if any
            prev_action = None
            if row > 0:
                prev_action = self._model.get_actions()[row - 1]
                
            self._show_visualizer_overlay(action, row + 1, prev_action)

    def _show_visualizer_overlay(self, action, step_num, prev_action):
        from ui.screen_overlay import ActionVisualizerOverlay
        if self._visual_overlay is None:
            # Instantiate overlay with our parent window to tie lifecycle
            self._visual_overlay = ActionVisualizerOverlay(self.window())
        self._visual_overlay.show_action(action, step_num, prev_action)

    def _hide_visualizer_overlay(self):
        if self._visual_overlay is not None:
            self._visual_overlay.hide_overlay()

    def destroy(self, destroyWindow=True, destroySubWindows=True):
        self._overlay_timer.stop()
        if hasattr(self, "_refresh_timer"):
            self._refresh_timer.stop()
        if self._visual_overlay is not None:
            self._visual_overlay.close()
        super().destroy(destroyWindow, destroySubWindows)

    @property
    def action_model(self) -> ActionListModel:
        return self._model

    def _on_double_click(self, index):
        if index.isValid():
            self._overlay_timer.stop()
            self._hide_visualizer_overlay()
            self.action_double_clicked.emit(index.row())

    def paintEvent(self, event):
        super().paintEvent(event)
        # 5. Empty State Welcoming Overlay Widget (Zero Data State)
        if self._model.rowCount() == 0:
            painter = QPainter(self.viewport())
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            rect = self.viewport().rect()
            
            # Welcome Friendly Title
            font_title = QFont(self.font())
            font_title.setPointSizeF(13)
            font_title.setBold(True)
            painter.setFont(font_title)
            painter.setPen(QColor(Colors.TEXT_SECONDARY))
            
            title_text = "No actions yet"
            painter.drawText(rect.adjusted(10, 0, -10, -40), Qt.AlignmentFlag.AlignCenter, title_text)
            
            # Welcome Subtext
            font_body = QFont(self.font())
            font_body.setPointSizeF(9.5)
            font_body.setBold(False)
            painter.setFont(font_body)
            painter.setPen(QColor(Colors.TEXT_MUTED))
            
            body_text = "Press Ctrl+Shift+R to start recording, or use the Ribbon to add actions manually."
            painter.drawText(rect.adjusted(10, 30, -10, 0), Qt.AlignmentFlag.AlignCenter, body_text)
            painter.end()

    def _show_context_menu(self, pos):
        index = self.indexAt(pos)
        menu = QMenu(self)

        selected_rows = self.get_selected_rows()

        if not selected_rows:
            paste_action = menu.addAction("📋  Paste")
            paste_action.setShortcut("Ctrl+V")
            paste_action.setEnabled(bool(self._clipboard))
            paste_action.triggered.connect(self._paste_actions)
            menu.exec(self.viewport().mapToGlobal(pos))
            return

        if len(selected_rows) > 1:
            # ── Multiple Selected Actions Menu ──
            enable_action = menu.addAction(f"🟢  Enable Selected ({len(selected_rows)})")
            enable_action.triggered.connect(lambda: self._set_selected_enabled(True))
            
            disable_action = menu.addAction(f"🔴  Disable Selected ({len(selected_rows)})")
            disable_action.triggered.connect(lambda: self._set_selected_enabled(False))
            menu.addSeparator()

            group_action = menu.addAction("📁  Group Selected")
            group_action.triggered.connect(self._group_selected)
            menu.addSeparator()

            copy_action = menu.addAction("📄  Copy Selected")
            copy_action.setShortcut("Ctrl+C")
            copy_action.triggered.connect(self._copy_actions)

            cut_action = menu.addAction("✂️  Cut Selected")
            cut_action.setShortcut("Ctrl+X")
            cut_action.triggered.connect(self._cut_actions)

            paste_action = menu.addAction("📋  Paste")
            paste_action.setShortcut("Ctrl+V")
            paste_action.setEnabled(bool(self._clipboard))
            paste_action.triggered.connect(self._paste_actions)
            menu.addSeparator()

            del_action = menu.addAction("🗑️  Delete Selected")
            del_action.setShortcut("Del")
            del_action.triggered.connect(self._delete_selected)
        else:
            # ── Single Selected Action Menu ──
            row = selected_rows[0]
            action_obj = self._model.get_actions()[row]

            edit_action = menu.addAction("✏️  Edit Action")
            edit_action.triggered.connect(lambda: self.action_double_clicked.emit(row))
            menu.addSeparator()

            # Beautiful separate Enable/Disable action labels!
            is_group = (action_obj.action_type == "group_start")
            type_label = "Group" if is_group else "Action"
            
            enable_action = menu.addAction(f"🟢  Enable {type_label}")
            enable_action.triggered.connect(lambda: self._model.set_action_enabled(row, True))
            
            disable_action = menu.addAction(f"🔴  Disable {type_label}")
            disable_action.triggered.connect(lambda: self._model.set_action_enabled(row, False))
            menu.addSeparator()

            dup_action = menu.addAction("📋  Duplicate")
            dup_action.triggered.connect(lambda: self._duplicate_action(row))
            
            if action_obj.action_type == "window_focus":
                sel_win_action = menu.addAction("🔍  Select All in Window")
                sel_win_action.triggered.connect(lambda: self._select_window_group(row))

            group_action = menu.addAction("📁  Group Action")
            group_action.triggered.connect(self._group_selected)
            menu.addSeparator()

            copy_action = menu.addAction("📄  Copy")
            copy_action.setShortcut("Ctrl+C")
            copy_action.triggered.connect(self._copy_actions)

            cut_action = menu.addAction("✂️  Cut")
            cut_action.setShortcut("Ctrl+X")
            cut_action.triggered.connect(self._cut_actions)

            paste_action = menu.addAction("📋  Paste")
            paste_action.setShortcut("Ctrl+V")
            paste_action.setEnabled(bool(self._clipboard))
            paste_action.triggered.connect(self._paste_actions)
            menu.addSeparator()

            del_action = menu.addAction("🗑️  Delete")
            del_action.setShortcut("Del")
            del_action.triggered.connect(lambda: self._model.remove_action(row))

        menu.exec(self.viewport().mapToGlobal(pos))

    def _duplicate_action(self, row):
        actions = self._model.get_actions()
        if 0 <= row < len(actions):
            import copy
            new_action = copy.deepcopy(actions[row])
            self._model.add_action(new_action, row + 1)

    def _copy_actions(self):
        rows = self.get_selected_rows()
        actions = self._model.get_actions()
        self._clipboard = [actions[r].clone() for r in rows]

    def _cut_actions(self):
        self._copy_actions()
        rows = self.get_selected_rows()
        for row in reversed(rows):
            self._model.remove_action(row)

    def _paste_actions(self):
        if not self._clipboard: return
        rows = self.get_selected_rows()
        insert_idx = rows[-1] + 1 if rows else self._model.rowCount()
        
        for i, action in enumerate(self._clipboard):
            self._model.add_action(action.clone(), insert_idx + i)
            
        self.clearSelection()
        from PySide6.QtCore import QItemSelectionModel
        for i in range(len(self._clipboard)):
            idx = self._model.index(insert_idx + i, 0)
            self.selectionModel().select(idx, QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start_pos = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not self._is_custom_dragging and self._drag_start_pos:
            if event.buttons() & Qt.MouseButton.LeftButton:
                if (event.pos() - self._drag_start_pos).manhattanLength() > 5:
                    self._start_custom_drag()
                
        if self._is_custom_dragging:
            self._update_drag_visuals(event.pos())
            
            # Auto-scroll zones
            margin = 30
            if event.pos().y() < margin:
                self._scroll_dir = -1
                if not self._scroll_timer.isActive(): self._scroll_timer.start()
            elif event.pos().y() > self.viewport().height() - margin:
                self._scroll_dir = 1
                if not self._scroll_timer.isActive(): self._scroll_timer.start()
            else:
                self._scroll_timer.stop()
                
            return # consume event
            
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._is_custom_dragging:
            self._is_custom_dragging = False
            self._drag_ghost.hide()
            self._drop_line.hide()
            self._scroll_timer.stop()
            
            if self._drop_target_row >= 0:
                self._execute_drop(self._drop_target_row)
                
            self._drag_start_pos = None
            self._drop_target_row = -1
            return
            
        self._drag_start_pos = None
        super().mouseReleaseEvent(event)

    def _start_custom_drag(self):
        self._dragged_rows = self.get_selected_rows()
        if not self._dragged_rows:
            return
            
        self._is_custom_dragging = True
        
        idx_under_mouse = self.indexAt(self._drag_start_pos)
        if idx_under_mouse.isValid():
            rect = self.visualRect(idx_under_mouse)
        else:
            first_idx = self._model.index(self._dragged_rows[0], 0)
            rect = self.visualRect(first_idx)
            
        rect.setX(0)
        rect.setWidth(self.viewport().width())
        
        pixmap = self.viewport().grab(rect)
        self._drag_ghost.setPixmap(pixmap)
        self._drag_ghost.resize(pixmap.size())
        
        self._drag_ghost.show()
        self._drop_line.show()
        self._drag_ghost.raise_()
        self._drop_line.raise_()

    def _update_drag_visuals(self, pos: QPoint):
        # Move ghost natively inside viewport (clamp it)
        ghost_y = pos.y() - (self._drag_ghost.height() // 2)
        ghost_y = max(0, min(ghost_y, self.viewport().height() - self._drag_ghost.height()))
        self._drag_ghost.move(0, ghost_y)
        
        # Calculate drop target
        index = self.indexAt(pos)
        if index.isValid():
            rect = self.visualRect(index)
            if pos.y() < rect.center().y():
                self._drop_target_row = index.row()
                line_y = rect.top()
            else:
                self._drop_target_row = index.row() + 1
                line_y = rect.bottom()
        else:
            self._drop_target_row = self._model.rowCount()
            if self._model.rowCount() > 0:
                last_idx = self._model.index(self._model.rowCount() - 1, 0)
                rect = self.visualRect(last_idx)
                if rect.isValid():
                    line_y = rect.bottom()
                else:
                    line_y = self.viewport().height() - 2
            else:
                line_y = 0
                
        line_y = max(0, min(line_y, self.viewport().height() - self._drop_line.height()))
        self._drop_line.setGeometry(0, line_y, self.viewport().width(), 2)

    def _auto_scroll(self):
        if self._scroll_dir != 0:
            vbar = self.verticalScrollBar()
            vbar.setValue(vbar.value() + self._scroll_dir * 15)
            pos = self.viewport().mapFromGlobal(self.cursor().pos())
            self._update_drag_visuals(pos)

    def _execute_drop(self, to_row):
        selected_rows = self.get_selected_rows()
        if not selected_rows:
            return

        adj_to_row = to_row
        for r in selected_rows:
            if r < to_row:
                adj_to_row -= 1

        actions = self._model.get_actions()
        moved_actions = [actions[r] for r in selected_rows]

        for r in reversed(selected_rows):
            self._model.remove_action(r)

        for i, act in enumerate(moved_actions):
            self._model.add_action(act, adj_to_row + i)

        self.clearSelection()
        from PySide6.QtCore import QItemSelectionModel
        for i in range(len(moved_actions)):
            idx = self._model.index(adj_to_row + i, 0)
            self.selectionModel().select(idx, QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
        self.scrollTo(self._model.index(adj_to_row, 0))
        self.order_changed.emit()

    def _select_window_group(self, row):
        actions = self._model.get_actions()
        if actions[row].action_type != "window_focus": return
        end_row = len(actions) - 1
        for i in range(row + 1, len(actions)):
            if actions[i].action_type == "window_focus":
                end_row = i - 1
                break
        self.clearSelection()
        from PySide6.QtCore import QItemSelectionModel
        for i in range(row, end_row + 1):
            idx = self._model.index(i, 0)
            self.selectionModel().select(idx, QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)

    def _group_selected(self):
        rows = self.get_selected_rows()
        if not rows: return
        from core.actions import GroupAction, EndGroupAction
        start = rows[0]
        end = rows[-1]
        self._model.add_action(EndGroupAction(), end + 1)
        self._model.add_action(GroupAction(), start)
        self.clearSelection()

    def _set_selected_enabled(self, enabled: bool):
        for row in self.get_selected_rows():
            self._model.set_action_enabled(row, enabled)

    def _delete_selected(self):
        rows = self.get_selected_rows()
        for row in reversed(rows):
            self._model.remove_action(row)

    def get_selected_rows(self):
        return sorted(set(idx.row() for idx in self.selectedIndexes()))

    def highlight_row(self, row):
        """Highlight a specific row (e.g., during playback)."""
        if 0 <= row < self._model.rowCount():
            idx = self._model.index(row, 0)
            self.scrollTo(idx)
            self.setCurrentIndex(idx)

    def clear_highlight(self):
        self.clearSelection()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_A and not event.modifiers():
            if self.state() != QAbstractItemView.State.EditingState:
                self.open_palette_requested.emit()
                event.accept()
                return
        super().keyPressEvent(event)
