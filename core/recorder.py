"""Recording engine using pynput to capture mouse and keyboard events."""

import time
import threading
from typing import Optional, List, Tuple
from PySide6.QtCore import QObject, Signal, QTimer

from pynput import mouse, keyboard
import pynput.mouse._win32 as mouse_win32  # specific for Button conversion if needed

from core.actions import (
    Action, MouseClickAction, MouseMoveAction, ScrollAction,
    KeyPressAction, WindowFocusAction, WaitAction
)
from core.window_manager import get_foreground_window, WindowInfo
from config import DEFAULT_RECORDING


class MacroRecorder(QObject):
    """
    Captures mouse and keyboard input and converts them into Macro Actions.
    Runs on a separate thread via pynput listeners, and emits signals to GUI.
    """

    action_recorded = Signal(object)  # Emits Action instances
    state_changed = Signal(bool)      # True if recording, False if stopped

    # Consolidation window: if a key release arrives within this time after
    # its corresponding press, we merge them into a single "tap" action.
    KEY_TAP_THRESHOLD = 0.15  # 150ms

    def __init__(self, parent=None):
        super().__init__(parent)
        self.is_recording = False

        self._mouse_listener: Optional[mouse.Listener] = None
        self._keyboard_listener: Optional[keyboard.Listener] = None

        self._start_time = 0.0
        self._last_action_time = 0.0

        # Mouse path consolidation
        self._current_mouse_path: List[Tuple[int, int, float]] = []
        self._last_mouse_pos = (0, 0)
        self._path_start_time = 0.0

        # Window focus tracking
        self._last_window_hwnd = 0

        # Key consolidation: buffer pending press events
        # Maps key_name -> (KeyPressAction, timestamp)
        self._pending_presses = {}
        self._held_keys = set()
        
        # Mouse consolidation
        self._pending_mouse_presses = {}
        self._held_mouse_buttons = set()
        
        self._consolidation_lock = threading.Lock()

        # Smart Input Router (God Hook logic) state
        self._modifier_buffer = []
        self._keys_seen_down = set()
        self._consumed_keys = set()
        self._MODIFIER_KEYS = {'ctrl', 'ctrl_l', 'ctrl_r', 'shift', 'shift_l', 'shift_r', 'alt', 'alt_l', 'alt_r', 'alt_gr', 'cmd', 'cmd_l', 'cmd_r'}

        # Settings
        self.settings = dict(DEFAULT_RECORDING)

        # Ignore specific keys that shouldn't be recorded
        # (App hotkeys are Ctrl+Shift combos, handled by hotkey_manager with suppress=True)
        self._ignored_keys = set()

    def start_recording(self):
        """Start capturing input."""
        if self.is_recording:
            return

        self.is_recording = True
        now = time.time()
        self._start_time = now
        self._last_action_time = now
        self._current_mouse_path = []
        self._last_window_hwnd = 0
        
        # Grab actual mouse position so first jitter doesn't calculate distance from (0,0)
        from pynput.mouse import Controller
        self._last_mouse_pos = Controller().position
        
        self._pending_presses.clear()
        self._held_keys.clear()
        self._pending_mouse_presses.clear()
        self._held_mouse_buttons.clear()

        self._modifier_buffer.clear()
        self._keys_seen_down.clear()
        self._consumed_keys.clear()

        # Initial window focus
        if self.settings.get("capture_window_focus"):
            self._check_window_focus(now)

        # Start listeners
        self._mouse_listener = mouse.Listener(
            on_move=self._on_mouse_move,
            on_click=self._on_mouse_click,
            on_scroll=self._on_mouse_scroll
        )
        self._mouse_listener.start()

        if self.settings.get("record_keyboard"):
            self._keyboard_listener = keyboard.Listener(
                on_press=self._on_key_press,
                on_release=self._on_key_release
            )
            self._keyboard_listener.start()

        self.state_changed.emit(True)

    def stop_recording(self):
        """Stop capturing input."""
        if not self.is_recording:
            return

        self.is_recording = False

        if self._mouse_listener:
            self._mouse_listener.stop()
            self._mouse_listener = None

        if self._keyboard_listener:
            self._keyboard_listener.stop()
            self._keyboard_listener = None

        # Flush any pending mouse movement
        self._flush_mouse_path(time.time())

        # Flush any pending key presses that never got a release
        self._flush_pending_presses()

        self.state_changed.emit(False)

    def _flush_modifier_buffer(self):
        """Commit buffered modifier keys to the macro."""
        if not self._modifier_buffer:
            return
        for k_name, k_code, k_ts in self._modifier_buffer:
            self._process_key_press(k_name, k_code, k_ts)
        self._modifier_buffer.clear()

    def _flush_modifier_buffer(self):
        """Commit buffered modifier keys to the macro."""
        if not self._modifier_buffer:
            return
        for k_name, k_code, k_ts in self._modifier_buffer:
            self._process_key_press(k_name, k_code, k_ts)
        self._modifier_buffer.clear()

    def _flush_pending_presses(self):
        """Emit any buffered key or mouse press events that never received a matching release."""
        with self._consolidation_lock:
            for key_name, (action, ts) in list(self._pending_presses.items()):
                self.action_recorded.emit(action)
            self._pending_presses.clear()
            
            for btn_name, (action, ts) in list(self._pending_mouse_presses.items()):
                self.action_recorded.emit(action)
            self._pending_mouse_presses.clear()

    def _emit_action(self, action: Action, current_time: float):
        """Add a wait action if needed, then emit the main action."""
        if not self.is_recording:
            return

        # Check window focus change before action
        if self.settings.get("capture_window_focus"):
            self._check_window_focus(current_time)

        # Add wait time if significant time passed (reduced from 50ms to 20ms)
        time_diff = current_time - self._last_action_time
        if time_diff > 0.02:  # more than 20ms
            wait_action = WaitAction(
                timestamp=self._last_action_time,
                duration_ms=int(time_diff * 1000)
            )
            self.action_recorded.emit(wait_action)

        self.action_recorded.emit(action)
        self._last_action_time = current_time

    def _check_window_focus(self, current_time: float):
        """Check if active window changed, emit WindowFocusAction if so."""
        win_info = get_foreground_window()
        if not win_info:
            return

        # Don't record focus on our own app window during recording
        if "Macro Recorder" in win_info.title and "Untitled" in win_info.title:
            return

        if win_info.hwnd != self._last_window_hwnd:
            self._last_window_hwnd = win_info.hwnd
            action = WindowFocusAction(
                timestamp=current_time,
                window_title=win_info.title,
                window_class=win_info.class_name,
                window_x=win_info.x,
                window_y=win_info.y,
                window_width=win_info.width,
                window_height=win_info.height
            )
            # Emit directly to avoid wait cycle
            self.action_recorded.emit(action)
            # Sync the master clock so we don't get phantom waits later!
            self._last_action_time = current_time

    # ── Mouse Callbacks ──

    def _on_mouse_move(self, x, y):
        if not self.is_recording or not self.settings.get("record_mouse_paths"):
            return

        now = time.time()
        self._flush_modifier_buffer()
        self._flush_modifier_buffer()

        # Check minimum distance
        dx = x - self._last_mouse_pos[0]
        dy = y - self._last_mouse_pos[1]
        dist_sq = dx*dx + dy*dy
        min_dist = self.settings.get("min_mouse_movement", 5)

        # Do not start or continue a path for micro-jitters under the threshold
        if dist_sq < min_dist * min_dist:
            return

        self._last_mouse_pos = (x, y)

        if not self._current_mouse_path:
            # We are starting a new path. First, calculate the wait time since the last action.
            time_diff = now - self._last_action_time
            if time_diff > 0.02:
                wait_action = WaitAction(
                    timestamp=self._last_action_time,
                    duration_ms=int(time_diff * 1000)
                )
                self.action_recorded.emit(wait_action)

            self._path_start_time = now
            self._last_action_time = now

        offset = now - self._path_start_time
        self._current_mouse_path.append((int(x), int(y), offset))

    def _flush_mouse_path(self, current_time: float):
        """Convert accumulated mouse path into a MouseMoveAction."""
        if self._current_mouse_path:
            duration = self._current_mouse_path[-1][2]
            action = MouseMoveAction(
                timestamp=self._path_start_time,
                path=list(self._current_mouse_path),
                duration=duration
            )
            self.action_recorded.emit(action)

            # Update last action time to the end of the mouse path
            self._last_action_time = self._path_start_time + duration

            self._current_mouse_path.clear()

    def _on_mouse_click(self, x, y, button, pressed):
        if not self.is_recording:
            return

        now = time.time()
        self._flush_modifier_buffer()
        self._flush_mouse_path(now)

        btn_name = button.name if hasattr(button, "name") else "left"

        if pressed:
            action = MouseClickAction(
                timestamp=now,
                x=int(x),
                y=int(y),
                button=btn_name,
                click_type="down"
            )
            
            with self._consolidation_lock:
                if btn_name in self._held_mouse_buttons:
                    return
                self._held_mouse_buttons.add(btn_name)
                
                self._pending_mouse_presses[btn_name] = (action, now)

            def _flush_if_pending(expected_ts):
                with self._consolidation_lock:
                    if btn_name in self._pending_mouse_presses:
                        pending_action, pending_ts = self._pending_mouse_presses[btn_name]
                        if pending_ts == expected_ts:
                            self._pending_mouse_presses.pop(btn_name)
                            self._emit_action(pending_action, pending_ts)

            timer = threading.Timer(self.KEY_TAP_THRESHOLD, _flush_if_pending, args=(now,))
            timer.daemon = True
            timer.start()

        else:
            with self._consolidation_lock:
                self._held_mouse_buttons.discard(btn_name)

                if btn_name in self._pending_mouse_presses:
                    press_action, press_ts = self._pending_mouse_presses.pop(btn_name)
                    tap_action = MouseClickAction(
                        timestamp=press_ts,
                        x=int(x),
                        y=int(y),
                        button=btn_name,
                        click_type="single"
                    )
                    self._emit_action(tap_action, press_ts)
                    return

            action = MouseClickAction(
                timestamp=now,
                x=int(x),
                y=int(y),
                button=btn_name,
                click_type="up"
            )
            self._emit_action(action, now)

    def _on_mouse_scroll(self, x, y, dx, dy):
        if not self.is_recording:
            return

        now = time.time()
        self._flush_modifier_buffer()
        self._flush_mouse_path(now)

        action = ScrollAction(
            timestamp=now,
            x=int(x),
            y=int(y),
            dx=int(dx),
            dy=int(dy)
        )
        self._emit_action(action, now)

    # ── Keyboard Callbacks ──

    def _get_key_name(self, key) -> Tuple[str, Optional[int]]:
        """Extract string representation and keycode from a pynput key."""
        if hasattr(key, 'char') and key.char is not None:
            # Alphanumeric keys
            return key.char, getattr(key, 'vk', None)
        else:
            # Special keys (e.g., ctrl, shift)
            key_code = None
            # pynput special keys can have a .value which is a KeyCode object
            if hasattr(key, 'value') and hasattr(key.value, 'vk'):
                key_code = key.value.vk
            # Fallback to a direct .vk attribute if the above path doesn't exist
            elif hasattr(key, 'vk'):
                key_code = key.vk
            
            return key.name, key_code

    def _on_key_press(self, key):
        if not self.is_recording or key in self._ignored_keys:
            return

        now = time.time()
        key_name, key_code = self._get_key_name(key)
        
        self._keys_seen_down.add(key_name)
        
        # SMART ROUTER: Is this a modifier key? Buffer it.
        if key_name in self._MODIFIER_KEYS:
            self._modifier_buffer.append((key_name, key_code, now))
            return

        # SMART ROUTER: Check for Hotkeys
        mod_names = {k[0].split('_')[0] for k in self._modifier_buffer}
        
        # Check Stop Hotkey: Ctrl + Shift + S
        if 'ctrl' in mod_names and 'shift' in mod_names and key_name == 's':
            for k_name, _, _ in self._modifier_buffer:
                self._consumed_keys.add(k_name)
            self._consumed_keys.add(key_name)
            self._modifier_buffer.clear()
            return # Swallow the stop hotkey entirely

        # Not a hotkey. Flush buffer and process.
        self._flush_mouse_path(now)
        self._flush_modifier_buffer()
        self._process_key_press(key_name, key_code, now)

    def _process_key_press(self, key_name, key_code, timestamp):
        with self._consolidation_lock:
            if key_name in self._held_keys:
                return # Ignore OS auto-repeat events
            self._held_keys.add(key_name)

            action = KeyPressAction(
                timestamp=timestamp,
                key=key_name,
                key_code=key_code,
                press_type="press"
            )
            self._pending_presses[key_name] = (action, timestamp)

        def _flush_if_pending(expected_ts):
            with self._consolidation_lock:
                if key_name in self._pending_presses:
                    pending_action, pending_ts = self._pending_presses[key_name]
                    if pending_ts == expected_ts:
                        self._pending_presses.pop(key_name)
                        self._emit_action(pending_action, pending_ts)

        timer = threading.Timer(self.KEY_TAP_THRESHOLD, _flush_if_pending, args=(timestamp,))
        timer.daemon = True
        timer.start()

    def _on_key_release(self, key):
        if not self.is_recording or key in self._ignored_keys:
            return

        now = time.time()
        key_name, key_code = self._get_key_name(key)

        # SMART ROUTER: Start Bleed Fix
        if key_name not in self._keys_seen_down:
            return # Ignore releases for keys we never saw pressed

        # SMART ROUTER: Stop Bleed Fix
        if key_name in self._consumed_keys:
            self._consumed_keys.remove(key_name)
            return # Ignore releases for swallowed hotkeys

        # Check if releasing a buffered modifier (e.g. user just tapped Ctrl)
        if any(k[0] == key_name for k in self._modifier_buffer):
            self._flush_modifier_buffer()

        self._flush_mouse_path(now)
        self._process_key_release(key_name, key_code, now)

    def _process_key_release(self, key_name, key_code, timestamp):
        with self._consolidation_lock:
            self._held_keys.discard(key_name)

            if key_name in self._pending_presses:
                press_action, press_ts = self._pending_presses.pop(key_name)
                tap_action = KeyPressAction(
                    timestamp=press_ts,
                    key=key_name,
                    key_code=key_code,
                    press_type="tap"
                )
                self._emit_action(tap_action, press_ts)
                return

        action = KeyPressAction(
            timestamp=timestamp,
            key=key_name,
            key_code=key_code,
            press_type="release"
        )
        self._emit_action(action, timestamp)
