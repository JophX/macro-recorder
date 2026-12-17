"""Ribbon-style tabbed toolbar for the main window."""

from PySide6.QtWidgets import (
    QTabWidget, QWidget, QHBoxLayout, QVBoxLayout, QToolButton, QLabel,
    QSizePolicy, QSpinBox, QDoubleSpinBox, QComboBox, QCheckBox,
    QFrame
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from ui.theme import Colors


def _make_icon(text: str, color: str, size: int = 32) -> QIcon:
    """Create a simple text-based icon with a colored background circle."""
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(QColor("transparent"))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(color))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(2, 2, size - 4, size - 4, 6, 6)
    painter.setPen(QColor("white"))
    font = painter.font()
    font.setPixelSize(size // 2 - 2)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, text)
    painter.end()
    return QIcon(pixmap)


def _make_tool_button(text: str, icon_text: str, color: str, tooltip: str = "") -> QToolButton:
    """Create a styled tool button with icon above text."""
    btn = QToolButton()
    btn.setText(text)
    btn.setIcon(_make_icon(icon_text, color))
    btn.setIconSize(QSize(28, 28))
    btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    btn.setToolTip(tooltip or text)
    btn.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
    btn.setFixedHeight(66)
    btn.setMinimumWidth(52)
    btn.setStyleSheet("QToolButton { padding: 4px 4px 6px 4px; }")
    return btn


def _make_separator() -> QFrame:
    sep = QFrame()
    sep.setFrameShape(QFrame.Shape.VLine)
    sep.setStyleSheet(f"color: {Colors.BORDER_MEDIUM};")
    sep.setFixedWidth(1)
    return sep


def _make_button_group(group_label: str, buttons: list, color: str = Colors.TEXT_MUTED) -> QWidget:
    """Create a labeled group of buttons (Office-ribbon style).
    
    Layout:
        [ btn1 | btn2 | btn3 ]
           — GROUP LABEL —
    """
    container = QWidget()
    v_layout = QVBoxLayout(container)
    v_layout.setContentsMargins(2, 0, 2, 0)
    v_layout.setSpacing(0)

    btn_row = QHBoxLayout()
    btn_row.setSpacing(2)
    btn_row.setContentsMargins(0, 0, 0, 0)
    for btn in buttons:
        btn_row.addWidget(btn)
    v_layout.addLayout(btn_row)

    lbl = QLabel(group_label)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(
        f"color: {color}; font-size: 7pt; font-weight: 600; "
        f"padding: 0px; margin: 0px; border: none; background: transparent;"
    )
    lbl.setFixedHeight(14)
    v_layout.addWidget(lbl)

    return container


class RibbonToolbar(QTabWidget):
    new_requested = Signal()
    open_requested = Signal()
    save_requested = Signal()
    save_as_requested = Signal()
    export_csv_requested = Signal()
    settings_requested = Signal()
    about_requested = Signal()

    record_requested = Signal()
    stop_record_requested = Signal()
    add_action_requested = Signal(str)
    open_add_action_palette = Signal()

    play_requested = Signal()
    step_requested = Signal()
    stop_play_requested = Signal()
    speed_changed = Signal(float)
    repetitions_changed = Signal(int)
    mouse_mode_changed = Signal(str)
    optimise_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(115)
        self.setDocumentMode(True)

        self._build_file_tab()
        self._build_record_edit_tab()
        self._build_playback_tab()

        self.setCurrentIndex(1)

    def _build_file_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(4)

        self.btn_new = _make_tool_button("New", "N", Colors.ACCENT_BLUE, "New macro (Ctrl+N)")
        self.btn_open = _make_tool_button("Open", "O", Colors.ACCENT_BLUE, "Open macro (Ctrl+O)")
        self.btn_save = _make_tool_button("Save", "S", Colors.ACCENT_GREEN, "Save macro (Ctrl+S)")
        self.btn_save_as = _make_tool_button("Save As", "SA", Colors.ACCENT_GREEN, "Save As (Ctrl+Shift+S)")
        self.btn_export = _make_tool_button("CSV", "EX", Colors.ACCENT_PURPLE, "Export to CSV")
        self.btn_triggers = _make_tool_button("Triggers", "⚡", Colors.ACCENT_ORANGE, "Manage Background Triggers")
        self.btn_settings = _make_tool_button("Settings", "⚙", Colors.TEXT_SECONDARY, "Application settings")
        self.btn_about = _make_tool_button("About", "?", Colors.ACCENT_BLUE, "About Macro Recorder")

        self.btn_new.clicked.connect(self.new_requested.emit)
        self.btn_open.clicked.connect(self.open_requested.emit)
        self.btn_save.clicked.connect(self.save_requested.emit)
        self.btn_save_as.clicked.connect(self.save_as_requested.emit)
        self.btn_export.clicked.connect(self.export_csv_requested.emit)
        self.btn_settings.clicked.connect(self.settings_requested.emit)
        self.btn_about.clicked.connect(self.about_requested.emit)

        file_group = _make_button_group("FILE", [self.btn_new, self.btn_open, self.btn_save, self.btn_save_as])
        layout.addWidget(file_group)
        layout.addWidget(_make_separator())

        export_group = _make_button_group("EXPORT", [self.btn_export])
        layout.addWidget(export_group)
        layout.addWidget(_make_separator())

        trigger_group = _make_button_group("TRIGGERS", [self.btn_triggers])
        layout.addWidget(trigger_group)
        layout.addWidget(_make_separator())

        system_group = _make_button_group("SYSTEM", [self.btn_settings, self.btn_about])
        layout.addWidget(system_group)
        layout.addStretch()

        self.addTab(tab, "File")

    def _build_record_edit_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(0)

        # ── RECORD group ──
        self.btn_record = _make_tool_button("Record", "⏺", Colors.RECORD_RED, "Start recording (Ctrl+Shift+R)")
        self.btn_stop_rec = _make_tool_button("Stop", "⏹", Colors.STOP_ORANGE, "Stop recording (Ctrl+Shift+S)")
        self.btn_stop_rec.setEnabled(False)
        self.btn_record.clicked.connect(self.record_requested.emit)
        self.btn_stop_rec.clicked.connect(self.stop_record_requested.emit)

        rec_group = _make_button_group("RECORD", [self.btn_record, self.btn_stop_rec], Colors.RECORD_RED)
        layout.addWidget(rec_group)
        layout.addWidget(_make_separator())

        # ── PALETTE group ──
        self.btn_add_action = _make_tool_button(
            "+ Add Action", "✚", Colors.PLAY_GREEN,
            "Open searchable action menu (Ctrl+Shift+A or A)"
        )
        self.btn_add_action.clicked.connect(self.open_add_action_palette.emit)

        palette_group = _make_button_group("PALETTE", [self.btn_add_action], Colors.PLAY_GREEN)
        layout.addWidget(palette_group)
        layout.addWidget(_make_separator())

        # ── QUICK INSERT group ──
        self.btn_quick_click = _make_tool_button("Click", "🖱", Colors.ACCENT_BLUE, "Quick insert Mouse Click")
        self.btn_quick_text = _make_tool_button("Text", "⌨", Colors.ACCENT_PURPLE, "Quick insert Type Text")
        self.btn_quick_wait = _make_tool_button("Wait", "⏳", Colors.ACCENT_ORANGE, "Quick insert Wait Time")
        self.btn_quick_if = _make_tool_button("If", "❓", Colors.ACCENT_CYAN, "Quick insert If Condition")
        self.btn_quick_var = _make_tool_button("Var", "𝔁", Colors.ACCENT_GREEN, "Quick insert Variable Set")

        self.btn_quick_click.clicked.connect(lambda: self.add_action_requested.emit("mouse_click"))
        self.btn_quick_text.clicked.connect(lambda: self.add_action_requested.emit("text_output"))
        self.btn_quick_wait.clicked.connect(lambda: self.add_action_requested.emit("wait_time"))
        self.btn_quick_if.clicked.connect(lambda: self.add_action_requested.emit("if_then_else"))
        self.btn_quick_var.clicked.connect(lambda: self.add_action_requested.emit("variable_set"))

        quick_group = _make_button_group("QUICK INSERT", [
            self.btn_quick_click,
            self.btn_quick_text,
            self.btn_quick_wait,
            self.btn_quick_if,
            self.btn_quick_var
        ], Colors.ACCENT_BLUE)
        layout.addWidget(quick_group)
        layout.addWidget(_make_separator())

        # ── TOOLS group ──
        self.btn_optimise = _make_tool_button("Optimise", "⚡", Colors.ACCENT_CYAN, "Analyse and optimise macro patterns")
        self.btn_optimise.clicked.connect(self.optimise_requested.emit)
        tools_group = _make_button_group("TOOLS", [self.btn_optimise], Colors.ACCENT_CYAN)
        layout.addWidget(tools_group)

        layout.addStretch()
        self.addTab(tab, "Record && Edit")

    def _build_playback_tab(self):
        tab = QWidget()
        layout = QHBoxLayout(tab)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(0)

        # ── PLAYBACK group ──
        self.btn_play = _make_tool_button("Play", "▶", Colors.PLAY_GREEN, "Play macro (Ctrl+Shift+P)")
        self.btn_step = _make_tool_button("Debug", "🐞", Colors.ACCENT_PURPLE, "Start Debugger / Step mode (Ctrl+Shift+D)")
        self.btn_stop_play = _make_tool_button("Stop", "⏹", Colors.STOP_ORANGE, "Stop playback (Ctrl+Shift+S)")
        self.btn_stop_play.setEnabled(False)

        self.btn_play.clicked.connect(self.play_requested.emit)
        self.btn_step.clicked.connect(self.step_requested.emit)
        self.btn_stop_play.clicked.connect(self.stop_play_requested.emit)

        play_group = _make_button_group("PLAYBACK", [self.btn_play, self.btn_step, self.btn_stop_play])
        layout.addWidget(play_group)
        layout.addWidget(_make_separator())

        # ── DEBUG PANELS group ──
        self.btn_console = _make_tool_button("Console", "🖵", Colors.DEBUG_COLOR, "Toggle Console Log")
        self.btn_console.setCheckable(True)
        self.btn_console.setChecked(False)

        self.btn_variables = _make_tool_button("Variables", "x=", Colors.VARIABLE_COLOR, "Toggle Variable Debugger")
        self.btn_variables.setCheckable(True)
        self.btn_variables.setChecked(False)

        debug_group = _make_button_group("DEBUG PANELS", [self.btn_console, self.btn_variables])
        layout.addWidget(debug_group)
        layout.addWidget(_make_separator())

        # ── SPEED group ──
        speed_container = QWidget()
        speed_v = QVBoxLayout(speed_container)
        speed_v.setContentsMargins(6, 4, 6, 0)
        speed_v.setSpacing(4)

        speed_row = QHBoxLayout()
        speed_row.setSpacing(6)
        speed_label = QLabel("Speed:")
        speed_label.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-size: 9pt;")
        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setRange(0.1, 10.0)
        self.speed_spin.setSingleStep(0.25)
        self.speed_spin.setValue(1.0)
        self.speed_spin.setSuffix("x")
        self.speed_spin.setFixedWidth(90)
        self.speed_spin.valueChanged.connect(self.speed_changed.emit)
        speed_row.addWidget(speed_label)
        speed_row.addWidget(self.speed_spin)
        speed_v.addLayout(speed_row)

        rep_row = QHBoxLayout()
        rep_row.setSpacing(6)
        rep_label = QLabel("Reps:")
        rep_label.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-size: 9pt;")
        
        self.rep_spin = QSpinBox()
        self.rep_spin.setRange(1, 9999)
        self.rep_spin.setValue(1)
        self.rep_spin.setToolTip("Number of times to repeat the macro")
        self.rep_spin.setFixedWidth(56)
        self.rep_spin.valueChanged.connect(self._on_rep_spin_changed)
        
        self.chk_loop_forever = QCheckBox("∞")
        self.chk_loop_forever.setToolTip("Loop macro forever (infinite repetitions)")
        self.chk_loop_forever.setStyleSheet("font-size: 11pt; font-weight: bold;")
        self.chk_loop_forever.toggled.connect(self._on_loop_forever_toggled)

        # Override setValue and value on rep_spin instance to make it backwards-compatible
        def custom_setValue(val):
            if val == 0:
                self.chk_loop_forever.setChecked(True)
                self.rep_spin.setEnabled(False)
            else:
                self.chk_loop_forever.setChecked(False)
                self.rep_spin.setEnabled(True)
                QSpinBox.setValue(self.rep_spin, val)
        
        def custom_value():
            if self.chk_loop_forever.isChecked():
                return 0
            return QSpinBox.value(self.rep_spin)

        self.rep_spin.setValue = custom_setValue
        self.rep_spin.value = custom_value

        rep_row.addWidget(rep_label)
        rep_row.addWidget(self.rep_spin)
        rep_row.addWidget(self.chk_loop_forever)
        speed_v.addLayout(rep_row)

        speed_lbl = QLabel("SETTINGS")
        speed_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        speed_lbl.setStyleSheet(
            f"color: {Colors.TEXT_MUTED}; font-size: 7pt; font-weight: 600; "
            f"background: transparent; border: none;"
        )
        speed_lbl.setFixedHeight(14)
        speed_v.addWidget(speed_lbl)

        layout.addWidget(speed_container)
        layout.addWidget(_make_separator())

        # ── MOUSE MODE group ──
        mode_container = QWidget()
        mode_v = QVBoxLayout(mode_container)
        mode_v.setContentsMargins(6, 4, 6, 0)
        mode_v.setSpacing(4)

        mode_label = QLabel("Mouse Mode:")
        mode_label.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-size: 9pt;")
        self.mouse_mode_combo = QComboBox()
        self.mouse_mode_combo.addItems(["Recorded Path", "Direct Mode"])
        self.mouse_mode_combo.setFixedWidth(130)
        self.mouse_mode_combo.setToolTip("Recorded Path: smooth cursor playback along original path | Direct Mode: instantly teleports cursor to click positions")
        self.mouse_mode_combo.currentTextChanged.connect(self.mouse_mode_changed.emit)
        mode_v.addWidget(mode_label)
        mode_v.addWidget(self.mouse_mode_combo)

        mode_lbl = QLabel("MOUSE")
        mode_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mode_lbl.setStyleSheet(
            f"color: {Colors.TEXT_MUTED}; font-size: 7pt; font-weight: 600; "
            f"background: transparent; border: none;"
        )
        mode_lbl.setFixedHeight(14)
        mode_v.addWidget(mode_lbl)

        layout.addWidget(mode_container)
        layout.addWidget(_make_separator())

        # ── FILTERS group ──
        filter_container = QWidget()
        filter_v = QVBoxLayout(filter_container)
        filter_v.setContentsMargins(6, 4, 6, 0)
        filter_v.setSpacing(2)

        self.chk_filter_moves = QCheckBox("Ignore mouse moves (during playback)")
        self.chk_filter_keys = QCheckBox("Ignore keyboard (during playback)")
        self.chk_filter_waits = QCheckBox("Ignore waits (during playback)")
        filter_v.addWidget(self.chk_filter_moves)
        filter_v.addWidget(self.chk_filter_keys)
        filter_v.addWidget(self.chk_filter_waits)

        filter_lbl = QLabel("FILTERS")
        filter_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        filter_lbl.setStyleSheet(
            f"color: {Colors.TEXT_MUTED}; font-size: 7pt; font-weight: 600; "
            f"background: transparent; border: none;"
        )
        filter_lbl.setFixedHeight(14)
        filter_v.addWidget(filter_lbl)

        layout.addWidget(filter_container)
        layout.addStretch()
        self.addTab(tab, "Playback")

    def set_recording_state(self, recording: bool):
        self.btn_record.setEnabled(not recording)
        self.btn_stop_rec.setEnabled(recording)

    def set_editing_enabled(self, enabled: bool):
        """Enable/disable all action creation, palette, and quick-insert controls dynamically."""
        self.btn_add_action.setEnabled(enabled)
        self.btn_optimise.setEnabled(enabled)
        self.btn_quick_click.setEnabled(enabled)
        self.btn_quick_text.setEnabled(enabled)
        self.btn_quick_wait.setEnabled(enabled)
        self.btn_quick_if.setEnabled(enabled)
        self.btn_quick_var.setEnabled(enabled)

    def update_playback_ui(self, state: str):
        """Smart UI state manager for Playback buttons."""
        if state == "idle":
            self.btn_play.setText("Play")
            self.btn_play.setIcon(_make_icon("▶", Colors.PLAY_GREEN))
            self.btn_play.setToolTip("Play macro (Ctrl+Shift+P)")
            self.btn_play.setEnabled(True)
            
            self.btn_step.setText("Debug")
            self.btn_step.setIcon(_make_icon("🐞", Colors.ACCENT_PURPLE))
            self.btn_step.setToolTip("Start Debugger / Step mode (Ctrl+Shift+D)")
            self.btn_step.setEnabled(True)
            
            self.btn_stop_play.setEnabled(False)
            
        elif state == "playing":
            self.btn_play.setText("Pause")
            self.btn_play.setIcon(_make_icon("⏸", Colors.ACCENT_ORANGE))
            self.btn_play.setToolTip("Pause playback (Ctrl+Shift+P)")
            self.btn_play.setEnabled(True)
            
            self.btn_step.setText("Step")
            self.btn_step.setIcon(_make_icon("⏭", Colors.ACCENT_CYAN))
            self.btn_step.setEnabled(False) # Can't step while running at full speed
            
            self.btn_stop_play.setEnabled(True)
            
        elif state == "paused":
            self.btn_play.setText("Resume")
            self.btn_play.setIcon(_make_icon("▶", Colors.PLAY_GREEN))
            self.btn_play.setToolTip("Resume playback (Ctrl+Shift+P)")
            self.btn_play.setEnabled(True)
            
            self.btn_step.setText("Step")
            self.btn_step.setIcon(_make_icon("⏭", Colors.ACCENT_CYAN))
            self.btn_step.setToolTip("Step over next action (Ctrl+Shift+D)")
            self.btn_step.setEnabled(True)
            
            self.btn_stop_play.setEnabled(True)
            
        elif state == "recording":
            self.btn_play.setEnabled(False)
            self.btn_step.setEnabled(False)
            self.btn_stop_play.setEnabled(False)

    def _on_rep_spin_changed(self, val):
        if not self.chk_loop_forever.isChecked():
            self.repetitions_changed.emit(val)

    def _on_loop_forever_toggled(self, checked):
        self.rep_spin.setEnabled(not checked)
        if checked:
            self.repetitions_changed.emit(0)
        else:
            self.repetitions_changed.emit(self.rep_spin.value())
