"""Execution Logger (Console) and Variables Debugger dock widgets."""

import time
from PySide6.QtWidgets import QDockWidget, QTextEdit, QTableWidget, QTableWidgetItem, QHeaderView, QWidget, QVBoxLayout
from PySide6.QtGui import QTextCursor, QColor
from PySide6.QtCore import Qt
from ui.theme import Colors

class ConsoleDock(QDockWidget):
    def __init__(self, parent=None):
        super().__init__("Console Log", parent)
        self.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setStyleSheet(f"""
            background-color: {Colors.BG_DARKEST}; 
            color: {Colors.TEXT_PRIMARY}; 
            font-family: Consolas, monospace; 
            font-size: 9pt;
            padding: 4px;
            border: none;
            border-top: 1px solid {Colors.BORDER_MEDIUM};
        """)
        self.setWidget(self.text_edit)

    def log(self, message: str, level: str = "info"):
        colors = {
            "info": Colors.TEXT_SECONDARY,
            "action": Colors.ACCENT_BLUE,
            "success": Colors.ACCENT_GREEN,
            "warning": Colors.ACCENT_ORANGE,
            "error": Colors.ACCENT_RED,
            "variable": Colors.ACCENT_PURPLE,
            "logic": Colors.CONTROL_COLOR
        }
        color = colors.get(level, Colors.TEXT_PRIMARY)
        timestamp = time.strftime("%H:%M:%S")
        
        html = f'<span style="color: {Colors.TEXT_MUTED};">[{timestamp}]</span> <span style="color: {color};">{message}</span><br>'
        
        self.text_edit.moveCursor(QTextCursor.MoveOperation.End)
        self.text_edit.insertHtml(html)
        self.text_edit.moveCursor(QTextCursor.MoveOperation.End)

    def clear_log(self):
        self.text_edit.clear()


class VariableDebuggerDock(QDockWidget):
    def __init__(self, parent=None):
        super().__init__("Variables Debugger", parent)
        self.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.setMinimumWidth(260)
        
        self.var_table = QTableWidget(0, 3)
        self.var_table.setHorizontalHeaderLabels(["Name", "Type", "Value"])
        header = self.var_table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(40)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.var_table.verticalHeader().setVisible(False)
        self.var_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.var_table.setStyleSheet("border: none;")

        container = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.var_table)
        container.setLayout(layout)
        
        self.setWidget(container)

    def update_variables(self, vars_dict: dict):
        sys_vars = {k: v for k, v in vars_dict.items() if isinstance(v, dict) and v.get("is_system")}
        user_vars = {k: v for k, v in vars_dict.items() if not (isinstance(v, dict) and v.get("is_system"))}
        
        # Create a unique "schema" signature to know if we actually need a full layout rebuild
        current_schema = tuple(sorted(sys_vars.keys())) + tuple(sorted(user_vars.keys()))
        needs_rebuild = getattr(self, "_last_schema", None) != current_schema
        self._last_schema = current_schema
        
        if needs_rebuild:
            self.var_table.clearSpans()
            total_rows = len(sys_vars) + len(user_vars)
            if sys_vars: total_rows += 1 # Header row
            if user_vars: total_rows += 1 # Header row
            self.var_table.setRowCount(total_rows)
            
        row = 0
        
        def add_header(title, color):
            nonlocal row
            if needs_rebuild:
                item = QTableWidgetItem(title)
                item.setBackground(QColor(Colors.BG_DARK))
                item.setForeground(QColor(color))
                font = item.font()
                font.setBold(True)
                item.setFont(font)
                self.var_table.setItem(row, 0, item)
                self.var_table.setSpan(row, 0, 1, 3)
            row += 1
            
        def add_vars(v_dict, is_sys):
            nonlocal row
            for name, info in sorted(v_dict.items()):
                if isinstance(info, dict):
                    val = info.get("value", "")
                    v_type = info.get("type", "")
                else:
                    val = info
                    v_type = type(val).__name__
                    
                if needs_rebuild:
                    name_item = QTableWidgetItem(f"🔒 {name}" if is_sys else str(name))
                    if is_sys: name_item.setForeground(QColor(Colors.TEXT_MUTED))
                    self.var_table.setItem(row, 0, name_item)
                    
                    type_item = QTableWidgetItem(str(v_type))
                    if is_sys: type_item.setForeground(QColor(Colors.TEXT_MUTED))
                    self.var_table.setItem(row, 1, type_item)
                
                # Always parse the value
                val_str = str(val)
                if is_sys:
                    if name == "SYSTEM_TIME":
                        try:
                            v_int = int(float(val))
                            val_str = f"{v_int // 3600:02d}:{(v_int % 3600) // 60:02d}:{v_int % 60:02d}"
                        except: pass
                    elif name == "SYSTEM_TIMESTAMP":
                        try:
                            import datetime
                            val_str = datetime.datetime.fromtimestamp(float(val)).strftime('%Y-%m-%d %H:%M:%S')
                        except: pass
                    elif name in ("ELAPSED_TIME", "ELAPSED_MS"):
                        val_str = f"{float(val):.2f}s" if name == "ELAPSED_TIME" else f"{int(float(val))}ms"
                elif v_type == "time":
                    try:
                        import datetime
                        dt = datetime.datetime.fromtimestamp(float(val))
                        val_str = f"{dt.strftime('%H:%M:%S')} ({val})"
                    except Exception: pass
                    
                if needs_rebuild:
                    val_item = QTableWidgetItem(val_str)
                    val_item.setToolTip(val_str)
                    if is_sys: val_item.setForeground(QColor(Colors.TEXT_MUTED))
                    self.var_table.setItem(row, 2, val_item)
                else:
                    # High-performance fast update without invalidating Qt Layouts
                    item = self.var_table.item(row, 2)
                    if item and item.text() != val_str:
                        item.setText(val_str)
                        item.setToolTip(val_str)
                
                row += 1

        if sys_vars:
            add_header("⚙️ SYSTEM VARIABLES", Colors.TEXT_SECONDARY)
            add_vars(sys_vars, True)
            
        if user_vars:
            add_header("👤 USER VARIABLES", Colors.ACCENT_PURPLE)
            add_vars(user_vars, False)

    def clear_variables(self):
        self.var_table.setRowCount(0)
        self._last_schema = None
