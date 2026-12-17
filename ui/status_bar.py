"""Status bar widget showing recording/playback state and action count."""

from PySide6.QtWidgets import QStatusBar, QLabel, QWidget, QHBoxLayout
from PySide6.QtCore import Qt
from ui.theme import Colors


class StatusBarWidget(QStatusBar):
    """Custom status bar with state indicator, action count, trigger badge, and position info."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(28)

        # State indicator (colored dot + text)
        self._state_container = QWidget()
        state_layout = QHBoxLayout(self._state_container)
        state_layout.setContentsMargins(8, 0, 8, 0)
        state_layout.setSpacing(6)

        self._state_dot = QLabel("●")
        self._state_dot.setFixedWidth(14)
        self._state_dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        state_layout.addWidget(self._state_dot)

        self._state_label = QLabel("Idle")
        self._state_label.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-weight: 500;")
        state_layout.addWidget(self._state_label)

        self.addWidget(self._state_container)

        # Separator 1
        self._sep1 = QLabel("│")
        self._sep1.setStyleSheet(f"color: {Colors.BORDER_MEDIUM};")
        self.addWidget(self._sep1)

        # Action count
        self._action_count = QLabel("0 actions")
        self._action_count.setStyleSheet(f"color: {Colors.TEXT_MUTED};")
        self.addWidget(self._action_count)

        # Background Trigger Armed badge (hidden by default)
        self._trigger_badge = QLabel("⚡ 0 Triggers Armed")
        self._trigger_badge.setStyleSheet(
            f"background-color: #2c2115; color: {Colors.ACCENT_ORANGE}; "
            f"border: 1px solid #4a341e; border-radius: 4px; padding: 1px 6px; "
            f"font-size: 8.5pt; font-weight: bold;"
        )
        self._trigger_badge.setVisible(False)
        self.addWidget(self._trigger_badge)

        # Right side — playback position
        self._position_label = QLabel("")
        self._position_label.setStyleSheet(f"color: {Colors.TEXT_MUTED};")
        self.addPermanentWidget(self._position_label)

        # Hotkey hint (much more visible, dynamic)
        self._hotkey_hint = QLabel("")
        self._hotkey_hint.setStyleSheet(f"color: {Colors.TEXT_MUTED}; font-size: 8.5pt; font-weight: 500;")
        self.addPermanentWidget(self._hotkey_hint)

        self.set_state("idle")

    def set_state(self, state: str):
        """Set the current state: 'idle', 'recording', 'playing', 'paused'."""
        styles = {
            "idle": (Colors.TEXT_MUTED, "Idle"),
            "recording": (Colors.RECORD_RED, "Recording"),
            "playing": (Colors.PLAY_GREEN, "Playing"),
            "paused": (Colors.ACCENT_ORANGE, "Paused"),
        }
        color, text = styles.get(state, styles["idle"])
        self._state_dot.setStyleSheet(f"color: {color}; font-size: 12pt;")
        self._state_label.setText(text)
        self._state_label.setStyleSheet(f"color: {color}; font-weight: 600;")

        # Update dynamic hotkey hints based on state
        if state == "idle":
            self._hotkey_hint.setText("Ctrl+Shift+R Record  │  Ctrl+Shift+P Play")
        elif state == "recording":
            self._hotkey_hint.setText("🔴  Ctrl+Shift+S Stop Recording")
        elif state == "playing":
            self._hotkey_hint.setText("Ctrl+Shift+P Pause  │  Ctrl+Shift+S Stop  │  Ctrl+Shift+D Step")
        elif state == "paused":
            self._hotkey_hint.setText("Ctrl+Shift+P Resume  │  Ctrl+Shift+S Stop  │  Ctrl+Shift+D Step")

    def set_action_count(self, count: int):
        self._action_count.setText(f"{count} action{'s' if count != 1 else ''}")

    def update_trigger_badge(self, active_count: int):
        """Show or hide the background triggers badge based on armed count."""
        if active_count > 0:
            self._trigger_badge.setText(f"⚡ {active_count} Trigger{'s' if active_count != 1 else ''} Armed")
            self._trigger_badge.setVisible(True)
        else:
            self._trigger_badge.setVisible(False)

    def set_playback_position(self, current: int, total: int, repetition: int = 0, total_reps: int = 0):
        if total > 0:
            if total_reps == 0:
                rep_text = f"  │  Rep {repetition}/∞"
            elif total_reps > 1:
                rep_text = f"  │  Rep {repetition}/{total_reps}"
            else:
                rep_text = ""
            self._position_label.setText(f"Step {current}/{total}{rep_text}")
        else:
            self._position_label.setText("")

    def clear_position(self):
        self._position_label.setText("")
