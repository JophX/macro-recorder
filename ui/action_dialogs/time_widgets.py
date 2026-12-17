"""Reusable time input widgets for duration and time-of-day entry."""

from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QSpinBox, QLabel,
    QPushButton, QStackedWidget
)
from PySide6.QtCore import Qt, Signal
import datetime

from ui.theme import Colors
from ui.action_dialogs.base_dialog import VarLineEdit

# ── Shared styling ──────────────────────────────────────────────────────────

_SEGMENT_SPIN_STYLE = f"""
    QSpinBox#segment_spin {{
        background-color: {Colors.BG_LIGHT} !important;
        border: 1px solid {Colors.BORDER_LIGHT} !important;
        border-radius: 6px !important;
        padding: 4px 6px !important;
        color: {Colors.TEXT_PRIMARY} !important;
        font-size: 12pt !important;
        font-weight: 600 !important;
        font-family: 'Consolas', 'Cascadia Code', monospace !important;
        min-width: 48px !important;
    }}
    QSpinBox#segment_spin:focus {{
        border: 1px solid {Colors.ACCENT_BLUE} !important;
        background-color: {Colors.BG_LIGHTER} !important;
    }}
    QSpinBox#segment_spin::up-button, QSpinBox#segment_spin::down-button {{
        width: 0px !important;
        height: 0px !important;
        background: transparent !important;
        border: none !important;
    }}
    QSpinBox#segment_spin::up-arrow, QSpinBox#segment_spin::down-arrow {{
        width: 0px !important;
        height: 0px !important;
        background: transparent !important;
    }}
"""

_SEPARATOR_STYLE = f"""
    color: {Colors.TEXT_SECONDARY};
    background: transparent !important;
    background-color: transparent !important;
    border: none !important;
    font-size: 11pt;
    font-weight: 600;
    margin-left: 2px;
    margin-right: 6px;
"""

_TOTAL_LABEL_STYLE = f"""
    QLabel {{
        color: {Colors.ACCENT_CYAN} !important;
        font-size: 8.5pt !important;
        font-weight: 600 !important;
        padding: 2px 2px !important;
        background: transparent !important;
        border: none !important;
    }}
"""

_FRAME_STYLE = f"""
    QWidget#duration_frame {{
        background-color: {Colors.BG_DARKEST};
        border: 1px solid {Colors.BORDER_MEDIUM};
        border-radius: 8px;
    }}
"""

_MODE_BTN_STYLE = f"""
    QPushButton {{
        background-color: {Colors.BG_LIGHTER};
        border: 1px solid {Colors.BORDER_MEDIUM};
        border-radius: 5px;
        padding: 4px 10px;
        color: {Colors.TEXT_SECONDARY};
        font-size: 8pt;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {Colors.ACCENT_BLUE};
        color: white;
        border-color: {Colors.ACCENT_BLUE};
    }}
    QPushButton:checked {{
        background-color: {Colors.ACCENT_BLUE};
        color: white;
        border-color: {Colors.ACCENT_BLUE};
    }}
"""

_QUICK_BTN_STYLE = f"""
    QPushButton {{
        background-color: {Colors.BG_LIGHTER} !important;
        border: 1px solid {Colors.BORDER_MEDIUM} !important;
        border-radius: 5px !important;
        padding: 3px 8px !important;
        color: {Colors.TEXT_MUTED} !important;
        font-size: 7pt !important;
    }}
    QPushButton:hover {{
        background-color: {Colors.ACCENT_BLUE} !important;
        color: white !important;
        border-color: {Colors.ACCENT_BLUE} !important;
    }}
"""


def format_duration_ms(ms) -> str:
    """Format a millisecond value into a human-readable string.
    
    Examples: '500ms', '1.5s', '2m 30s', '1h 15m 30s'
    """
    try:
        ms = int(float(ms))
    except (ValueError, TypeError):
        return str(ms)

    if ms < 0:
        return f"-{format_duration_ms(-ms)}"
    if ms == 0:
        return "0ms"
    if ms < 1000:
        return f"{ms}ms"

    s = ms / 1000.0
    if s < 60:
        # Show as seconds — strip trailing zeros
        if ms % 1000 == 0:
            return f"{int(s)}s"
        return f"{s:.1f}s".rstrip('0').rstrip('.')  + "s" if not f"{s:.1f}".endswith('s') else f"{s:.1f}s"

    total_s = ms // 1000
    hours = total_s // 3600
    mins = (total_s % 3600) // 60
    secs = total_s % 60
    remaining_ms = ms % 1000

    parts = []
    if hours > 0:
        parts.append(f"{hours}h")
    if mins > 0:
        parts.append(f"{mins}m")
    if secs > 0:
        parts.append(f"{secs}s")
    if remaining_ms > 0 and hours == 0:  # Don't show ms for hour-scale durations
        parts.append(f"{remaining_ms}ms")

    return " ".join(parts) if parts else "0ms"


# ── DurationInput ───────────────────────────────────────────────────────────

class DurationInput(QWidget):
    """A segmented time input with [H]:[M]:[S].[ms] and expression mode toggle.
    
    Stores/returns total milliseconds as a string (compatible with variable expressions).
    
    Args:
        initial_ms: Default duration in milliseconds
        show_hours: Show the hours segment
        existing_vars: Dict of variable names for {x} expression mode
        min_ms: Minimum allowed duration
        max_ms: Maximum allowed duration
    """
    
    value_changed = Signal()

    def __init__(self, initial_ms=1000, show_hours=True, existing_vars=None,
                 min_ms=0, max_ms=86400000, parent=None):
        super().__init__(parent)
        self._show_hours = show_hours
        self._min_ms = min_ms
        self._max_ms = max_ms
        self._building = True

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        # ── Segmented Selector (Mode Toggle) ──
        self.seg_container = QWidget()
        self.seg_container.setStyleSheet(f"""
            QWidget {{
                background-color: {Colors.BG_INPUT};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 6px;
            }}
        """)
        self.seg_container.setFixedHeight(30)
        
        seg_btn_layout = QHBoxLayout(self.seg_container)
        seg_btn_layout.setContentsMargins(2, 2, 2, 2)
        seg_btn_layout.setSpacing(2)
        
        self.btn_seg = QPushButton("⏱ Quick Edit")
        self.btn_seg.setCheckable(True)
        self.btn_seg.setAutoExclusive(True)
        self.btn_seg.setChecked(True)
        self.btn_seg.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent !important;
                border: none !important;
                border-radius: 4px !important;
                padding: 4px 14px !important;
                color: {Colors.TEXT_SECONDARY} !important;
                font-size: 8.5pt !important;
                font-weight: 600 !important;
            }}
            QPushButton:hover {{
                background-color: {Colors.BG_LIGHTER} !important;
                color: {Colors.TEXT_PRIMARY} !important;
                border: none !important;
            }}
            QPushButton:checked {{
                background-color: {Colors.ACCENT_BLUE} !important;
                color: white !important;
                border: none !important;
            }}
        """)
        
        self.btn_expr = QPushButton("{x} Expression")
        self.btn_expr.setCheckable(True)
        self.btn_expr.setAutoExclusive(True)
        self.btn_expr.setStyleSheet(self.btn_seg.styleSheet())
        
        seg_btn_layout.addWidget(self.btn_seg)
        seg_btn_layout.addWidget(self.btn_expr)

        self.btn_seg.clicked.connect(self._on_seg_btn_clicked)
        self.btn_expr.clicked.connect(self._on_expr_btn_clicked)

        mode_row = QHBoxLayout()
        mode_row.setContentsMargins(0, 0, 0, 0)
        mode_row.addWidget(self.seg_container)
        mode_row.addStretch()
        outer.addLayout(mode_row)

        # ── Stacked: segments vs expression ──
        self.stack = QStackedWidget()

        # Page 0: Segmented spinboxes
        seg_page = QWidget()
        seg_page.setObjectName("duration_frame")
        seg_page.setStyleSheet(_FRAME_STYLE)
        seg_layout = QVBoxLayout(seg_page)
        seg_layout.setContentsMargins(10, 8, 10, 8)
        seg_layout.setSpacing(6)

        spin_row = QHBoxLayout()
        spin_row.setSpacing(2)

        if show_hours:
            self.spin_h = QSpinBox()
            self.spin_h.setObjectName("segment_spin")
            self.spin_h.setRange(0, 23)
            self.spin_h.setStyleSheet(_SEGMENT_SPIN_STYLE)
            self.spin_h.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.spin_h.valueChanged.connect(self._on_segment_changed)
            spin_row.addWidget(self.spin_h)

            lbl_h = QLabel("h")
            lbl_h.setStyleSheet(_SEPARATOR_STYLE)
            spin_row.addWidget(lbl_h)

            sep1 = QLabel(":")
            sep1.setStyleSheet(_SEPARATOR_STYLE)
            sep1.setFixedWidth(10)
            sep1.setAlignment(Qt.AlignmentFlag.AlignCenter)
            spin_row.addWidget(sep1)
        else:
            self.spin_h = None

        self.spin_m = QSpinBox()
        self.spin_m.setObjectName("segment_spin")
        self.spin_m.setRange(0, 59)
        self.spin_m.setStyleSheet(_SEGMENT_SPIN_STYLE)
        self.spin_m.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spin_m.valueChanged.connect(self._on_segment_changed)
        spin_row.addWidget(self.spin_m)

        lbl_m = QLabel("m")
        lbl_m.setStyleSheet(_SEPARATOR_STYLE)
        spin_row.addWidget(lbl_m)

        sep2 = QLabel(":")
        sep2.setStyleSheet(_SEPARATOR_STYLE)
        sep2.setFixedWidth(10)
        sep2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        spin_row.addWidget(sep2)

        self.spin_s = QSpinBox()
        self.spin_s.setObjectName("segment_spin")
        self.spin_s.setRange(0, 59)
        self.spin_s.setStyleSheet(_SEGMENT_SPIN_STYLE)
        self.spin_s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spin_s.valueChanged.connect(self._on_segment_changed)
        spin_row.addWidget(self.spin_s)

        lbl_s = QLabel("s")
        lbl_s.setStyleSheet(_SEPARATOR_STYLE)
        spin_row.addWidget(lbl_s)

        sep3 = QLabel(".")
        sep3.setStyleSheet(_SEPARATOR_STYLE)
        sep3.setFixedWidth(10)
        sep3.setAlignment(Qt.AlignmentFlag.AlignCenter)
        spin_row.addWidget(sep3)

        self.spin_ms = QSpinBox()
        self.spin_ms.setObjectName("segment_spin")
        self.spin_ms.setRange(0, 999)
        self.spin_ms.setStyleSheet(_SEGMENT_SPIN_STYLE)
        self.spin_ms.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spin_ms.valueChanged.connect(self._on_segment_changed)
        spin_row.addWidget(self.spin_ms)

        lbl_ms = QLabel("ms")
        lbl_ms.setStyleSheet(_SEPARATOR_STYLE)
        spin_row.addWidget(lbl_ms)

        spin_row.addStretch()
        seg_layout.addLayout(spin_row)

        # Quick-set preset buttons
        preset_row = QHBoxLayout()
        preset_row.setSpacing(4)
        for label, ms_val in [("100ms", 100), ("500ms", 500), ("1s", 1000),
                               ("5s", 5000), ("30s", 30000), ("1m", 60000),
                               ("5m", 300000)]:
            if ms_val > max_ms:
                continue
            btn = QPushButton(label)
            btn.setStyleSheet(_QUICK_BTN_STYLE)
            btn.setFixedHeight(20)
            btn.clicked.connect(lambda checked, v=ms_val: self.set_ms(v))
            preset_row.addWidget(btn)
        preset_row.addStretch()
        seg_layout.addLayout(preset_row)

        # Total label
        self.lbl_total = QLabel("= 1000 ms")
        self.lbl_total.setStyleSheet(_TOTAL_LABEL_STYLE)
        seg_layout.addWidget(self.lbl_total)

        self.stack.addWidget(seg_page)  # index 0

        # Page 1: Expression mode
        expr_page = QWidget()
        expr_layout = QHBoxLayout(expr_page)
        expr_layout.setContentsMargins(0, 0, 0, 0)
        expr_layout.setSpacing(6)

        self.expr_input = VarLineEdit("1500 or {DELAY_MS}", existing_vars, allowed_types=["number"])
        expr_layout.addWidget(self.expr_input, 1)

        self.stack.addWidget(expr_page)  # index 1

        outer.addWidget(self.stack)

        # Initial value
        self._building = False
        self.set_ms(initial_ms)

    def _on_seg_btn_clicked(self):
        if self._building:
            return
        if self.stack.currentIndex() != 0:
            self.stack.setCurrentIndex(0)
            try:
                ms = int(float(self.expr_input.text().strip()))
                self.set_ms(ms)
            except (ValueError, TypeError):
                pass
            self.value_changed.emit()

    def _on_expr_btn_clicked(self):
        if self._building:
            return
        if self.stack.currentIndex() != 1:
            self.stack.setCurrentIndex(1)
            current_ms = self._get_total_ms()
            self.expr_input.setText(str(current_ms))
            self.value_changed.emit()

    def _update_button_states(self):
        self._building = True
        if self.stack.currentIndex() == 0:
            self.btn_seg.setChecked(True)
        else:
            self.btn_expr.setChecked(True)
        self._building = False

    def _on_segment_changed(self):
        if self._building:
            return
        self._update_total_label()
        self.value_changed.emit()

    def _get_total_ms(self) -> int:
        h = self.spin_h.value() if self.spin_h else 0
        m = self.spin_m.value()
        s = self.spin_s.value()
        ms = self.spin_ms.value()
        return h * 3600000 + m * 60000 + s * 1000 + ms

    def _update_total_label(self):
        total = self._get_total_ms()
        human = format_duration_ms(total)
        if human.endswith("ms") and " " not in human:
            self.lbl_total.setText(f"= {human}")
        else:
            self.lbl_total.setText(f"= {total:,} ms  ({human})")

    def set_ms(self, ms: int):
        """Set the widget value from total milliseconds."""
        self._building = True
        ms = max(self._min_ms, min(self._max_ms, ms))

        if self.spin_h:
            self.spin_h.setValue(ms // 3600000)
            ms %= 3600000
        self.spin_m.setValue(ms // 60000)
        ms %= 60000
        self.spin_s.setValue(ms // 1000)
        self.spin_ms.setValue(ms % 1000)

        self._building = False
        self._update_total_label()

    def value(self) -> str:
        """Return the duration as a string (ms or expression).
        
        If in segment mode, returns the total ms as a string.
        If in expression mode, returns the raw text (may contain {VAR} references).
        """
        if self.stack.currentIndex() == 1:
            return self.expr_input.text().strip()
        return str(self._get_total_ms())

    def set_value(self, val_str: str):
        """Load a value from a string. If it's a pure number, use segments. Otherwise expression mode."""
        val_str = str(val_str).strip()
        try:
            ms = int(float(val_str))
            self.stack.setCurrentIndex(0)
            self.set_ms(ms)
        except (ValueError, TypeError):
            # Contains a variable reference — switch to expression mode
            self.stack.setCurrentIndex(1)
            self.expr_input.setText(val_str)
        self._update_button_states()


# ── TimeOfDayInput ──────────────────────────────────────────────────────────

class TimeOfDayInput(QWidget):
    """A segmented time-of-day input: [HH]:[MM]:[SS] with live total label.
    
    Stores/returns seconds since midnight (0-86399).
    """

    value_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._building = True

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(4)

        # Framed segment area
        frame = QWidget()
        frame.setObjectName("duration_frame")
        frame.setStyleSheet(_FRAME_STYLE)
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(10, 8, 10, 8)
        frame_layout.setSpacing(6)

        spin_row = QHBoxLayout()
        spin_row.setSpacing(2)

        self.spin_h = QSpinBox()
        self.spin_h.setObjectName("segment_spin")
        self.spin_h.setRange(0, 23)
        self.spin_h.setStyleSheet(_SEGMENT_SPIN_STYLE)
        self.spin_h.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spin_h.valueChanged.connect(self._on_changed)
        spin_row.addWidget(self.spin_h)

        self.lbl_h = QLabel("h")
        self.lbl_h.setStyleSheet(_SEPARATOR_STYLE)
        spin_row.addWidget(self.lbl_h)

        self.sep1 = QLabel(":")
        self.sep1.setStyleSheet(_SEPARATOR_STYLE)
        self.sep1.setFixedWidth(12)
        self.sep1.setAlignment(Qt.AlignmentFlag.AlignCenter)
        spin_row.addWidget(self.sep1)

        self.spin_m = QSpinBox()
        self.spin_m.setObjectName("segment_spin")
        self.spin_m.setRange(0, 59)
        self.spin_m.setStyleSheet(_SEGMENT_SPIN_STYLE)
        self.spin_m.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spin_m.valueChanged.connect(self._on_changed)
        spin_row.addWidget(self.spin_m)

        self.lbl_m = QLabel("m")
        self.lbl_m.setStyleSheet(_SEPARATOR_STYLE)
        spin_row.addWidget(self.lbl_m)

        self.sep2 = QLabel(":")
        self.sep2.setStyleSheet(_SEPARATOR_STYLE)
        self.sep2.setFixedWidth(12)
        self.sep2.setAlignment(Qt.AlignmentFlag.AlignCenter)
        spin_row.addWidget(self.sep2)

        self.spin_s = QSpinBox()
        self.spin_s.setObjectName("segment_spin")
        self.spin_s.setRange(0, 59)
        self.spin_s.setStyleSheet(_SEGMENT_SPIN_STYLE)
        self.spin_s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spin_s.valueChanged.connect(self._on_changed)
        spin_row.addWidget(self.spin_s)

        self.lbl_s = QLabel("s")
        self.lbl_s.setStyleSheet(_SEPARATOR_STYLE)
        spin_row.addWidget(self.lbl_s)

        spin_row.addStretch()
        frame_layout.addLayout(spin_row)

        # Quick-set + Use Current Time
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        self.btn_now = QPushButton("⏱  Use Current Time")
        self.btn_now.setStyleSheet(f"""
            QPushButton {{
                background-color: {Colors.BG_LIGHTER} !important;
                border: 1px solid {Colors.ACCENT_BLUE} !important;
                border-radius: 5px !important;
                padding: 4px 12px !important;
                color: {Colors.ACCENT_BLUE} !important;
                font-weight: 600 !important;
                font-size: 8pt !important;
            }}
            QPushButton:hover {{
                background-color: {Colors.ACCENT_BLUE} !important;
                color: white !important;
                border-color: {Colors.ACCENT_BLUE} !important;
            }}
        """)
        self.btn_now.setFixedHeight(26)
        self.btn_now.clicked.connect(self.fill_current_time)
        btn_row.addWidget(self.btn_now)
        btn_row.addStretch()
        frame_layout.addLayout(btn_row)

        # Total label
        self.lbl_total = QLabel("= 0 seconds since midnight")
        self.lbl_total.setStyleSheet(_TOTAL_LABEL_STYLE)
        frame_layout.addWidget(self.lbl_total)

        outer.addWidget(frame)
        self._building = False
        self._update_total()

    def set_active_fields(self, show_h: bool, show_m: bool, show_s: bool, editable: bool = True):
        """Dramatically show or hide specific time segments, grayout non-editable fields, and auto-toggle button."""
        self.spin_h.setVisible(show_h)
        self.lbl_h.setVisible(show_h)
        self.sep1.setVisible(show_h and (show_m or show_s))
        self.spin_h.setEnabled(editable and show_h)

        self.spin_m.setVisible(show_m)
        self.lbl_m.setVisible(show_m)
        self.sep2.setVisible(show_m and show_s)
        self.spin_m.setEnabled(editable and show_m)

        self.spin_s.setVisible(show_s)
        self.lbl_s.setVisible(show_s)
        self.spin_s.setEnabled(editable and show_s)

        self.btn_now.setVisible(editable)

    def _on_changed(self):
        if self._building:
            return
        self._update_total()
        self.value_changed.emit()

    def _update_total(self):
        total = self.spin_h.value() * 3600 + self.spin_m.value() * 60 + self.spin_s.value()
        h_str = ""
        parts = []
        if self.spin_h.isVisible(): parts.append(f"{self.spin_h.value():02d}h")
        if self.spin_m.isVisible(): parts.append(f"{self.spin_m.value():02d}m")
        if self.spin_s.isVisible(): parts.append(f"{self.spin_s.value():02d}s")
        h_str = " ".join(parts)
        self.lbl_total.setText(f"= {total:,} secs since midnight  ({h_str})")

    def fill_current_time(self):
        now = datetime.datetime.now()
        self._building = True
        self.spin_h.setValue(now.hour)
        self.spin_m.setValue(now.minute)
        self.spin_s.setValue(now.second)
        self._building = False
        self._update_total()

    def get_seconds(self) -> int:
        """Return total seconds since midnight."""
        return self.spin_h.value() * 3600 + self.spin_m.value() * 60 + self.spin_s.value()

    def set_seconds(self, total_secs: int):
        """Set from total seconds since midnight."""
        total_secs = max(0, min(86399, total_secs))
        self._building = True
        self.spin_h.setValue(total_secs // 3600)
        self.spin_m.setValue((total_secs % 3600) // 60)
        self.spin_s.setValue(total_secs % 60)
        self._building = False
        self._update_total()
