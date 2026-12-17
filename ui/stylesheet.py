"""QSS stylesheet for the dark theme."""

from ui.theme import Colors


def get_stylesheet():
    """Return the complete QSS stylesheet string."""
    C = Colors
    return f"""
    QWidget {{
        background-color: {C.BG_DARK};
        color: {C.TEXT_PRIMARY};
        font-family: "Segoe UI";
        font-size: 10pt;
    }}
    QMainWindow {{
        background-color: {C.BG_DARKEST};
    }}
    QMainWindow::separator {{
        background-color: {C.BORDER_MEDIUM};
        width: 5px; height: 5px;
    }}
    QMainWindow::separator:hover {{
        background-color: {C.ACCENT_BLUE};
    }}

    /* Dock Widgets */
    QDockWidget {{
        font-weight: 600;
        color: {C.TEXT_SECONDARY};
        border: 1px solid {C.BORDER_DARK};
    }}
    QDockWidget::title {{
        background-color: {C.BG_MEDIUM};
        padding: 6px 8px;
        border-bottom: 1px solid {C.BORDER_DARK};
    }}

    /* Menu */
    QMenuBar {{
        background-color: {C.BG_DARK};
        border-bottom: 1px solid {C.BORDER_DARK};
        padding: 2px;
    }}
    QMenuBar::item {{
        background: transparent;
        padding: 6px 12px;
        border-radius: 4px;
    }}
    QMenuBar::item:selected {{
        background-color: {C.BG_LIGHT};
    }}
    QMenu {{
        background-color: {C.BG_MEDIUM};
        border: 1px solid {C.BORDER_MEDIUM};
        border-radius: 8px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 24px 6px 12px;
        border-radius: 4px;
    }}
    QMenu::item:selected {{
        background-color: {C.ACCENT_BLUE};
        color: white;
    }}
    QMenu::separator {{
        height: 1px;
        background-color: {C.BORDER_MEDIUM};
        margin: 4px 8px;
    }}

    /* Tabs (Ribbon) */
    QTabWidget::pane {{
        border: 1px solid {C.BORDER_DARK};
        background-color: {C.BG_DARK};
    }}
    QTabBar::tab {{
        background-color: {C.BG_DARK};
        color: {C.TEXT_SECONDARY};
        border: none;
        padding: 8px 18px;
        font-weight: 500;
    }}
    QTabBar::tab:selected {{
        color: {C.ACCENT_BLUE};
        border-bottom: 2px solid {C.ACCENT_BLUE};
        background-color: {C.BG_DARKEST};
    }}
    QTabBar::tab:hover:!selected {{
        color: {C.TEXT_PRIMARY};
        background-color: {C.BG_LIGHT};
    }}

    /* Tool Buttons */
    QToolButton {{
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 6px 10px;
        color: {C.TEXT_SECONDARY};
    }}
    QToolButton:hover {{
        background-color: {C.BG_LIGHT};
        border-color: {C.BORDER_MEDIUM};
        color: {C.TEXT_PRIMARY};
    }}
    QToolButton:pressed {{
        background-color: {C.BG_LIGHTER};
    }}
    QToolButton:checked {{
        background-color: {C.SELECTED_BG};
        border-color: {C.ACCENT_BLUE};
        color: {C.ACCENT_BLUE};
    }}
    QToolButton:focus {{
        border-color: {C.ACCENT_BLUE};
    }}

    /* Push Buttons */
    QPushButton {{
        background-color: {C.BG_MEDIUM};
        border: 1px solid {C.BORDER_MEDIUM};
        border-radius: 8px;
        padding: 8px 16px;
        color: {C.TEXT_PRIMARY};
        font-weight: 500;
    }}
    QPushButton:hover {{
        background-color: {C.BG_LIGHT};
        border-color: {C.BORDER_LIGHT};
    }}
    QPushButton:pressed {{
        background-color: {C.BG_LIGHTER};
    }}
    QPushButton:disabled {{
        background-color: {C.BG_DARK};
        color: {C.TEXT_DISABLED};
        border-color: {C.BORDER_DARK};
    }}
    QPushButton:focus {{
        border-color: {C.ACCENT_BLUE};
    }}

    /* Tree/Table/List Views */
    QTreeView, QTableView, QListView {{
        background-color: {C.BG_DARKEST};
        alternate-background-color: {C.BG_DARK};
        border: 1px solid {C.BORDER_DARK};
        border-radius: 8px;
        gridline-color: {C.BORDER_DARK};
        outline: none;
    }}
    QTreeView::item, QTableView::item, QListView::item {{
        padding: 6px 8px;
        border: none;
    }}
    QTreeView::item:selected, QTableView::item:selected {{
        background-color: {C.SELECTED_BG};
        color: {C.TEXT_PRIMARY};
    }}
    QTreeView::item:hover, QTableView::item:hover {{
        background-color: {C.HOVER_BG};
    }}
    QHeaderView::section {{
        background-color: {C.BG_MEDIUM};
        color: {C.TEXT_SECONDARY};
        border: none;
        border-right: 1px solid {C.BORDER_DARK};
        border-bottom: 1px solid {C.BORDER_DARK};
        padding: 6px 8px;
        font-weight: 600;
        font-size: 9pt;
    }}

    /* Scrollbars */
    QScrollBar:vertical {{
        background-color: transparent; width: 10px;
    }}
    QScrollBar::handle:vertical {{
        background-color: {C.BORDER_MEDIUM}; border-radius: 5px; min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{
        background-color: {C.BORDER_LIGHT};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
    QScrollBar:horizontal {{
        background-color: transparent; height: 10px;
    }}
    QScrollBar::handle:horizontal {{
        background-color: {C.BORDER_MEDIUM}; border-radius: 5px; min-width: 30px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}

    /* Inputs */
    QLineEdit, QTextEdit, QPlainTextEdit {{
        background-color: {C.BG_INPUT};
        border: 1px solid {C.BORDER_MEDIUM};
        border-radius: 8px;
        padding: 8px 12px;
        color: {C.TEXT_PRIMARY};
        selection-background-color: {C.ACCENT_BLUE};
    }}
    QLineEdit:focus, QTextEdit:focus {{
        border-color: {C.ACCENT_BLUE};
    }}
    QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled {{
        background-color: {C.BG_DARK};
        color: {C.TEXT_DISABLED};
        border-color: {C.BORDER_DARK};
    }}

    /* Spin/Combo */
    QSpinBox, QDoubleSpinBox {{
        background-color: {C.BG_INPUT};
        border: 1px solid {C.BORDER_MEDIUM};
        border-radius: 8px;
        padding: 6px 8px;
        padding-right: 20px;
    }}
    QSpinBox:focus, QDoubleSpinBox:focus {{
        border-color: {C.ACCENT_BLUE};
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button {{
        subcontrol-origin: border;
        subcontrol-position: top right;
        width: 20px;
        border-left: 1px solid {C.BORDER_MEDIUM};
        border-bottom: 1px solid {C.BORDER_MEDIUM};
        border-top-right-radius: 6px;
        background-color: {C.BG_MEDIUM};
    }}
    QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover {{
        background-color: {C.BG_LIGHT};
    }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        image: url(ui/arrow_up.svg);
        width: 8px;
        height: 8px;
    }}
    QSpinBox::up-arrow:hover, QDoubleSpinBox::up-arrow:hover {{
        image: url(ui/arrow_up_hover.svg);
    }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-origin: border;
        subcontrol-position: bottom right;
        width: 20px;
        border-left: 1px solid {C.BORDER_MEDIUM};
        border-bottom-right-radius: 6px;
        background-color: {C.BG_MEDIUM};
    }}
    QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
        background-color: {C.BG_LIGHT};
    }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        image: url(ui/arrow_down.svg);
        width: 8px;
        height: 8px;
    }}
    QSpinBox::down-arrow:hover, QDoubleSpinBox::down-arrow:hover {{
        image: url(ui/arrow_down_hover.svg);
    }}
    QSpinBox:disabled, QDoubleSpinBox:disabled {{
        background-color: {C.BG_DARK};
        color: {C.TEXT_DISABLED};
        border-color: {C.BORDER_DARK};
    }}
    QSpinBox::up-button:disabled, QDoubleSpinBox::up-button:disabled,
    QSpinBox::down-button:disabled, QDoubleSpinBox::down-button:disabled {{
        background-color: {C.BG_DARK};
        border-color: {C.BORDER_DARK};
    }}
    QSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:disabled {{
        image: url(ui/arrow_up_disabled.svg);
    }}
    QSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:disabled {{
        image: url(ui/arrow_down_disabled.svg);
    }}
    QComboBox {{
        background-color: {C.BG_INPUT};
        border: 1px solid {C.BORDER_MEDIUM};
        border-radius: 8px;
        padding: 6px 10px;
    }}
    QComboBox:focus {{
        border-color: {C.ACCENT_BLUE};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 20px;
        border-left: 1px solid {C.BORDER_MEDIUM};
        background-color: {C.BG_MEDIUM};
        border-top-right-radius: 6px;
        border-bottom-right-radius: 6px;
    }}
    QComboBox::down-arrow {{
        image: url(ui/arrow_down.svg);
        width: 10px;
        height: 10px;
    }}
    QComboBox::down-arrow:hover {{
        image: url(ui/arrow_down_hover.svg);
    }}
    QComboBox:disabled {{
        background-color: {C.BG_DARK};
        color: {C.TEXT_DISABLED};
        border-color: {C.BORDER_DARK};
    }}
    QComboBox::drop-down:disabled {{
        background-color: {C.BG_DARK};
        border-color: {C.BORDER_DARK};
    }}
    QComboBox::down-arrow:disabled {{
        image: url(ui/arrow_down_disabled.svg);
    }}
    QComboBox QAbstractItemView {{
        background-color: {C.BG_MEDIUM};
        border: 1px solid {C.BORDER_MEDIUM};
        selection-background-color: {C.ACCENT_BLUE};
    }}

    /* Slider */
    QSlider::groove:horizontal {{
        background-color: {C.BORDER_MEDIUM}; height: 4px; border-radius: 2px;
    }}
    QSlider::handle:horizontal {{
        background-color: {C.ACCENT_BLUE};
        width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
    }}

    /* CheckBox */
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{
        width: 16px; height: 16px;
        border: 2px solid {C.BORDER_LIGHT};
        border-radius: 4px;
        background-color: {C.BG_INPUT};
    }}
    QCheckBox::indicator:checked {{
        background-color: {C.ACCENT_BLUE};
        border-color: {C.ACCENT_BLUE};
    }}

    /* StatusBar */
    QStatusBar {{
        background-color: {C.BG_DARK};
        border-top: 1px solid {C.BORDER_DARK};
        color: {C.TEXT_SECONDARY};
        font-size: 9pt;
    }}
    QStatusBar::item {{ border: none; }}

    /* Tooltip */
    QToolTip {{
        background-color: {C.BG_MEDIUM};
        border: 1px solid {C.BORDER_MEDIUM};
        border-radius: 4px;
        padding: 4px 8px;
        color: {C.TEXT_PRIMARY};
    }}

    /* GroupBox */
    QGroupBox {{
        border: 1px solid {C.BORDER_MEDIUM};
        border-radius: 6px;
        margin-top: 12px;
        padding-top: 14px;
        font-weight: 600;
        color: {C.TEXT_SECONDARY};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
    }}

    /* Splitter */
    QSplitter::handle {{ background-color: {C.BORDER_DARK}; }}
    QSplitter::handle:horizontal {{ width: 2px; }}
    QSplitter::handle:vertical {{ height: 2px; }}

    QDialog {{ background-color: {C.BG_DARK}; }}
    """
