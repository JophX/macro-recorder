"""Beautiful, keyboard-searchable command palette dialog for adding macro actions."""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget, 
    QListWidgetItem, QLabel, QWidget, QFrame, QPushButton,
    QGraphicsDropShadowEffect
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from ui.theme import Colors


def hex_to_rgba(hex_color: str, alpha: float) -> str:
    """Convert hex color (#RRGGBB) to rgba(R, G, B, A) string for QSS compatibility."""
    hex_color = hex_color.lstrip('#')
    if len(hex_color) == 6:
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        return f"rgba({r}, {g}, {b}, {alpha})"
    return hex_color


class ActionItemWidget(QWidget):
    """Rich visual widget for action list items showing icon, title, description, and category."""

    def __init__(self, name: str, desc: str, cat: str, icon_text: str, color: str, parent=None):
        super().__init__(parent)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(14)
        
        # Disable subpixel antialiasing/ClearType fringing to guarantee smooth grayscale edges
        from ui.theme import get_app_font
        base_font = get_app_font()
        base_font.setStyleStrategy(QFont.StyleStrategy.NoSubpixelAntialias)

        # 1. Circle/Square colored icon label
        self.icon_label = QLabel(icon_text)
        self.icon_label.setObjectName("IconLabel")
        self.icon_label.setFixedWidth(36)
        self.icon_label.setFixedHeight(36)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        icon_font = QFont(base_font)
        icon_font.setBold(True)
        icon_font.setPointSizeF(15)
        self.icon_label.setFont(icon_font)
        layout.addWidget(self.icon_label)
        
        # 2. Text layout (Title bold, Description secondary)
        text_widget = QWidget()
        text_layout = QVBoxLayout(text_widget)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(4)
        
        self.name_label = QLabel(name)
        self.name_label.setObjectName("NameLabel")
        name_font = QFont(base_font)
        name_font.setBold(True)
        name_font.setPointSizeF(12.5)
        self.name_label.setFont(name_font)
        text_layout.addWidget(self.name_label)
        
        self.desc_label = QLabel(desc)
        self.desc_label.setObjectName("DescLabel")
        self.desc_label.setWordWrap(True)
        desc_font = QFont(base_font)
        desc_font.setPointSizeF(10.5)
        self.desc_label.setFont(desc_font)
        text_layout.addWidget(self.desc_label)
        
        layout.addWidget(text_widget, 1)
        
        # 3. Category badge
        self.cat_badge = QLabel(cat.upper())
        self.cat_badge.setObjectName("CatBadge")
        self.cat_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        badge_font = QFont(base_font)
        badge_font.setBold(True)
        badge_font.setPointSizeF(9.5)
        self.cat_badge.setFont(badge_font)
        layout.addWidget(self.cat_badge)

        solid_color = hex_to_rgba(color, 1.0)
        border_color = hex_to_rgba(color, 0.3)
        bg_color = hex_to_rgba(color, 0.08)

        # Style all subcomponents cleanly with scoped QSS, forcing transparent backgrounds where needed
        self.setStyleSheet(f"""
            QWidget {{
                background: transparent;
            }}
            QLabel#IconLabel {{
                background-color: {solid_color};
                color: white;
                border-radius: 8px;
            }}
            QLabel#NameLabel {{
                color: {Colors.TEXT_PRIMARY};
            }}
            QLabel#DescLabel {{
                color: {Colors.TEXT_MUTED};
            }}
            QLabel#CatBadge {{
                color: {solid_color};
                border: 1.5px solid {border_color};
                background-color: {bg_color};
                border-radius: 6px;
                padding: 4px 10px;
            }}
        """)

    def sizeHint(self):
        from PySide6.QtCore import QSize
        # Provide a generous and comfortable height to prevent any text clipping
        return QSize(600, 68)


class AddActionDialog(QDialog):
    """Command palette dialog with interactive search filter and keyboard navigation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Action")
        # Add 20px padding to window size to accommodate drop shadow margins
        self.setFixedWidth(670)
        self.setFixedHeight(520)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        
        self.selected_action_type = None
        
        self._setup_data()
        self._setup_ui()
        self._filter_list("")

    def _setup_data(self):
        self.actions_metadata = [
            # Mouse
            {"name": "Mouse Click", "type": "mouse_click", "cat": "Mouse", "icon": "C", "color": Colors.MOUSE_COLOR, "desc": "Add a mouse click (left, right, middle) at a screen position"},
            {"name": "Mouse Move", "type": "mouse_move", "cat": "Mouse", "icon": "⬈", "color": Colors.MOUSE_COLOR, "desc": "Move mouse cursor dynamically along a path or directly to coordinates"},
            {"name": "Scroll Wheel", "type": "mouse_scroll", "cat": "Mouse", "icon": "⇅", "color": Colors.MOUSE_COLOR, "desc": "Add a mouse scroll wheel vertical or horizontal action"},
            # Keyboard
            {"name": "Key Press", "type": "key_press", "cat": "Keyboard", "icon": "⌨", "color": Colors.KEYBOARD_COLOR, "desc": "Simulate pressing or releasing a single keyboard key"},
            {"name": "Wait for Hotkey", "type": "wait_hotkey", "cat": "Keyboard", "icon": "⏳", "color": Colors.KEYBOARD_COLOR, "desc": "Pause macro execution globally until a specific hotkey is pressed"},
            {"name": "Check Key State", "type": "check_key_state", "cat": "Keyboard", "icon": "❓", "color": Colors.KEYBOARD_COLOR, "desc": "Check if a keyboard key is currently held down"},
            {"name": "Text Output", "type": "text_output", "cat": "Keyboard", "icon": "✍", "color": Colors.KEYBOARD_COLOR, "desc": "Automatically type a block of text instantly or key-by-key"},
            # Timing
            {"name": "Wait Time", "type": "wait_time", "cat": "Timing", "icon": "⏱", "color": Colors.WAIT_COLOR, "desc": "Pause macro execution for a specified duration in milliseconds"},
            # Vision
            {"name": "Find Image", "type": "find_image", "cat": "Vision", "icon": "🔍", "color": Colors.FIND_COLOR, "desc": "Find a template image on screen and save coordinates to variables"},
            {"name": "Find Pixel", "type": "find_pixel", "cat": "Vision", "icon": "⛶", "color": Colors.FIND_COLOR, "desc": "Search for a specific hex color on screen in a targeted crop area"},
            {"name": "Find Text (OCR)", "type": "find_text", "cat": "Vision", "icon": "Aa", "color": Colors.FIND_COLOR, "desc": "Scan screen area for text using Tesseract OCR engine"},
            # Variables
            {"name": "Set Variable", "type": "variable_set", "cat": "Variables", "icon": "x=", "color": Colors.VARIABLE_COLOR, "desc": "Initialize, increment, decrement, or adjust a user-defined variable"},
            {"name": "String Operation", "type": "string_operation", "cat": "Variables", "icon": "A|B", "color": Colors.VARIABLE_COLOR, "desc": "Manipulate text (regex extract, replace, split, trim, upper/lower)"},
            # Flow
            {"name": "If-Then-Else", "type": "if_then_else", "cat": "Flow", "icon": "If", "color": Colors.CONTROL_COLOR, "desc": "Add a conditional block evaluating variables, pixel matches, or image states"},
            {"name": "Loop Start", "type": "loop", "cat": "Flow", "icon": "↻", "color": Colors.CONTROL_COLOR, "desc": "Add a loop block to repeat a set of actions a specific number of times"},
            {"name": "Goto", "type": "goto", "cat": "Flow", "icon": "→", "color": Colors.CONTROL_COLOR, "desc": "Jump macro execution execution directly to a label anchor"},
            {"name": "Label", "type": "label", "cat": "Flow", "icon": "🏷", "color": Colors.CONTROL_COLOR, "desc": "Add a label/anchor to jump execution to using Goto actions"},
            {"name": "Group Start", "type": "group", "cat": "Flow", "icon": "G", "color": Colors.CONTROL_COLOR, "desc": "Group multiple actions together for layout organisation"},
            # Misc
            {"name": "Window Focus", "type": "window_focus", "cat": "Misc", "icon": "☐", "color": Colors.CONTROL_COLOR, "desc": "Bring a target application window to the foreground by title or class"},
            {"name": "Beep", "type": "beep", "cat": "Misc", "icon": "🔊", "color": Colors.DEBUG_COLOR, "desc": "Play a system beep sound at specific frequency and duration"},
        ]

    def _setup_ui(self):
        # Translucent glass border frame
        main_frame = QFrame(self)
        main_frame.setObjectName("MainFrame")
        main_frame.setStyleSheet(f"""
            QFrame#MainFrame {{
                background-color: {Colors.BG_DARKEST};
                border: 1.5px solid {Colors.BORDER_LIGHT};
                border-radius: 12px;
            }}
        """)
        
        # Add a soft drop shadow to blend the translucent rounded corners perfectly
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(16)
        shadow.setColor(QColor(0, 0, 0, 160))
        shadow.setOffset(0, 4)
        main_frame.setGraphicsEffect(shadow)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.addWidget(main_frame)
        
        frame_layout = QVBoxLayout(main_frame)
        frame_layout.setContentsMargins(16, 16, 16, 16)
        frame_layout.setSpacing(12)
        
        # Search layout
        search_layout = QHBoxLayout()
        search_layout.setSpacing(8)
        
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search actions... (use ↑↓ arrows to navigate)")
        self.search_edit.setStyleSheet(f"""
            QLineEdit {{
                background-color: {Colors.BG_INPUT};
                border: 1.5px solid {Colors.BORDER_MEDIUM};
                border-radius: 8px;
                padding: 10px 14px;
                color: {Colors.TEXT_PRIMARY};
                font-size: 11pt;
            }}
            QLineEdit:focus {{
                border-color: {Colors.ACCENT_BLUE};
            }}
        """)
        self.search_edit.textChanged.connect(self._filter_list)
        self.search_edit.installEventFilter(self)
        search_layout.addWidget(self.search_edit)
        
        frame_layout.addLayout(search_layout)
        
        # Action list
        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet(f"""
            QListWidget {{
                background-color: transparent;
                border: none;
                padding: 2px;
            }}
            QListWidget::item {{
                background-color: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.BORDER_DARK};
                border-radius: 8px;
                margin-bottom: 6px;
                padding: 4px;
            }}
            QListWidget::item:hover {{
                background-color: {Colors.HOVER_BG};
                border-color: {Colors.BORDER_LIGHT};
            }}
            QListWidget::item:selected {{
                background-color: {Colors.SELECTED_BG};
                border-color: {Colors.ACCENT_BLUE};
            }}
        """)
        self.list_widget.itemDoubleClicked.connect(self._on_item_activated)
        self.list_widget.installEventFilter(self)
        frame_layout.addWidget(self.list_widget)
        
        # Cancel / ESC tip layout
        bottom_layout = QHBoxLayout()
        esc_label = QLabel("Press ESC to cancel  •  Enter to select")
        esc_label.setStyleSheet(f"background: transparent; color: {Colors.TEXT_MUTED}; font-size: 9.5pt;")
        bottom_layout.addWidget(esc_label)
        
        bottom_layout.addStretch()
        
        btn_cancel = QPushButton("Close")
        btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background-color: {Colors.BG_LIGHT};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 6px;
                color: {Colors.TEXT_PRIMARY};
                padding: 6px 16px;
                font-size: 10pt;
            }}
            QPushButton:hover {{
                background-color: {Colors.BG_LIGHTER};
            }}
        """)
        btn_cancel.clicked.connect(self.reject)
        bottom_layout.addWidget(btn_cancel)
        
        frame_layout.addLayout(bottom_layout)

    def _filter_list(self, query: str):
        self.list_widget.clear()
        query = query.strip().lower()
        
        if not query:
            # If no search query, display all in default metadata order
            matched_items = [(0, item) for item in self.actions_metadata]
        else:
            matched_items = []
            for item in self.actions_metadata:
                name_lower = item["name"].lower()
                cat_lower = item["cat"].lower()
                desc_lower = item["desc"].lower()
                
                # Calculate priority score
                if query in name_lower:
                    # Give even higher priority if the name starts with the query
                    score = 4 if name_lower.startswith(query) else 3
                    matched_items.append((score, item))
                elif query in cat_lower:
                    score = 2
                    matched_items.append((score, item))
                elif query in desc_lower:
                    score = 1
                    matched_items.append((score, item))

            # Sort matched items by score descending (highest priority first)
            matched_items.sort(key=lambda x: x[0], reverse=True)

        for score, item in matched_items:
            list_item = QListWidgetItem(self.list_widget)
            list_item.setData(Qt.ItemDataRole.UserRole, item["type"])
            
            # Custom rich widget
            widget = ActionItemWidget(
                name=item["name"],
                desc=item["desc"],
                cat=item["cat"],
                icon_text=item["icon"],
                color=item["color"]
            )
            list_item.setSizeHint(widget.sizeHint())
            self.list_widget.addItem(list_item)
            self.list_widget.setItemWidget(list_item, widget)
            
        # Automatically select the first item when filtering
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def _on_item_activated(self, item):
        self.selected_action_type = item.data(Qt.ItemDataRole.UserRole)
        self.accept()

    def eventFilter(self, watched, event):
        # Keyboard handling inside search edit and list widget
        if event.type() == event.Type.KeyPress:
            key = event.key()
            
            # Pressing Enter selects currently selected list item
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                current_item = self.list_widget.currentItem()
                if current_item:
                    self._on_item_activated(current_item)
                    return True
                    
            # Escape key rejects
            elif key == Qt.Key.Key_Escape:
                self.reject()
                return True
                
            # Pressing Down arrow inside search edit shifts focus to list widget
            elif watched == self.search_edit and key == Qt.Key.Key_Down:
                if self.list_widget.count() > 0:
                    self.list_widget.setFocus()
                    self.list_widget.setCurrentRow(0)
                    return True
                    
            # Up arrow at first list element shifts focus back to search edit
            elif watched == self.list_widget and key == Qt.Key.Key_Up:
                if self.list_widget.currentRow() == 0:
                    self.search_edit.setFocus()
                    return True
                    
        return super().eventFilter(watched, event)
