"""Playback engine to execute recorded macro actions."""

import time
import threading
from typing import List, Optional
from PySide6.QtCore import QObject, Signal

from pynput.mouse import Controller as MouseController, Button as MouseButton
from pynput.keyboard import Controller as KeyboardController, Key as KeyboardKey

from core.actions import (
    Action, MouseClickAction, MouseMoveAction, ScrollAction,
    KeyPressAction, TextAction, WaitAction, WindowFocusAction,
    FindImageAction, OCRAction,
    FindPixelAction, VariableAction,
    IfAction, EndIfAction, GotoAction, LabelAction,
    GroupAction, EndGroupAction, BeepAction, StringOperationAction,
    WaitKeyAction, CheckKeyStateAction, LoopAction, EndLoopAction
)
from core.macro import Macro
from core.window_manager import set_foreground_window, set_window_position
from core.image_finder import capture_window, run_template_match, send_background_click
from core.ocr_engine import run_ocr, preprocess_image


class MacroPlayer(QObject):
    """
    Executes a list of actions using pynput controllers.
    Runs on a separate thread to avoid blocking the GUI.
    """

    state_changed = Signal(str)            # 'playing', 'paused', 'idle'
    progress_updated = Signal(int, int)    # current_action_idx, total_actions
    repetition_updated = Signal(int, int)  # current_rep, total_reps
    playback_finished = Signal()
    error_occurred = Signal(str)
    log_message = Signal(str, str)         # msg, level ('info', 'action', 'success', 'warning', 'error', 'variable', 'logic')
    variables_changed = Signal(dict)       # Live variable updates

    def __init__(self, parent=None):
        super().__init__(parent)
        self.mouse = MouseController()
        self.keyboard = KeyboardController()

        self._macro: Optional[Macro] = None
        self._thread: Optional[threading.Thread] = None

        self._is_playing = False
        self._is_paused = False
        self._stop_requested = False
        self._step_requested = False

        self.speed = 1.0
        self.repetitions = 1
        self.variables = {}
        self.variable_types = {}
        self._loop_stack = []
        self._pending_trigger_jump = None
        self.skip_waits = False
        self.skip_mouse_moves = False
        self.skip_keyboard = False

    @property
    def is_playing(self) -> bool:
        return self._is_playing

    def play(self, macro: Macro, start_index: int = 0, step_mode: bool = False):
        """Start playing the macro from a specific index."""
        if self._is_playing:
            return

        self._macro = macro
        self.speed = macro.playback_speed
        self.repetitions = macro.repetitions

        self._is_playing = True
        self._is_paused = step_mode
        self._step_requested = False
        self._stop_requested = False

        self.state_changed.emit("paused" if step_mode else "playing")

        self._thread = threading.Thread(
            target=self._playback_loop,
            args=(start_index,),
            daemon=True
        )
        self._thread.start()

    def stop(self):
        """Request playback to stop."""
        if not self._is_playing:
            return
        self._stop_requested = True
        self._is_paused = False  # unpause to allow thread to exit

    def pause(self):
        """Pause playback."""
        if self._is_playing and not self._is_paused:
            self._is_paused = True
            self.state_changed.emit("paused")

    def resume(self):
        """Resume playback."""
        if self._is_playing and self._is_paused:
            self._is_paused = False
            self._step_requested = False
            self.state_changed.emit("playing")

    def handle_trigger(self, config):
        """Called by the Background Trigger Manager when a condition is met."""
        if not self._is_playing:
            return
            
        if config.action_type == "goto_label":
            self._pending_trigger_jump = config.action_target
            # If the macro is currently paused/stepping, we might want to unpause it to handle the trigger
            self._is_paused = False 
            self.log_message.emit(f"[Player] Trigger '{config.name}' hijacking execution -> Goto '{config.action_target}'", "logic")
        elif config.action_type == "beep":
            try:
                import winsound
                winsound.Beep(800, 300)
            except: pass
            
    def step(self):
        """Step over the next action."""
        if self._is_playing:
            self._step_requested = True
            self._is_paused = False
            self.state_changed.emit("playing")

    def _wait_or_check_stop(self, duration_sec: float) -> bool:
        if duration_sec <= 0:
            return self._stop_requested

        end_time = time.perf_counter() + duration_sec
        last_emit = time.perf_counter()
        
        while time.perf_counter() < end_time:
            if self._stop_requested:
                return True
            while self._is_paused and not self._stop_requested:
                time.sleep(0.05)
                
            # LIVE TELEMETRY: Update the debugger variables at 10 FPS during waits!
            now = time.perf_counter()
            if now - last_emit > 0.1:
                self._emit_variables_changed()
                last_emit = now
                
            remaining = end_time - time.perf_counter()
            if remaining <= 0:
                break
            time.sleep(min(0.005, remaining))
        return False

    def _get_system_variables(self) -> dict:
        import time as time_mod
        import datetime
        now = datetime.datetime.now()
        elapsed = 0.0
        if hasattr(self, "_start_time") and self._start_time:
            elapsed = time_mod.time() - self._start_time
            
        return {
            "SYSTEM_TIME": now.hour * 3600 + now.minute * 60 + now.second,  # Seconds since midnight (0-86399)
            "SYSTEM_TIMESTAMP": time_mod.time(),  # Raw epoch seconds
            "SYSTEM_DATE": now.strftime("%Y-%m-%d"),
            "SYSTEM_HOUR": now.hour,
            "SYSTEM_MINUTE": now.minute,
            "SYSTEM_SECOND": now.second,
            "LOOP_COUNT": getattr(self, "_current_repetition", 1),
            "ELAPSED_TIME": elapsed,
            "ELAPSED_MS": int(elapsed * 1000),
        }

    def _resolve_text(self, val_str: str, action_name: str = "Action") -> str:
        if not val_str:
            return ""
        import re
        
        sys_vars = self._get_system_variables()
        
        def repl(m):
            var_name = m.group(1)
            if var_name in sys_vars:
                return str(sys_vars[var_name])
            if var_name not in self.variables:
                # FAIL FAST: Stop the macro if the variable hasn't been defined yet!
                raise ValueError(f"Undefined variable: '{{{var_name}}}'. Make sure it is defined before this step.")
            return str(self.variables[var_name])
            
        return re.sub(r'\{([^}]+)\}', repl, str(val_str))

    def _resolve_int(self, val_str: str, field_name: str, action_name: str) -> int:
        resolved = self._resolve_text(val_str, action_name)
        if not resolved: 
            return 0
        try:
            return int(float(resolved))
        except ValueError:
            raise ValueError(f"Playback Error: '{action_name}' expected a number for {field_name}, but got '{resolved}'.")

    def _resolve_float(self, val_str: str, field_name: str, action_name: str) -> float:
        resolved = self._resolve_text(val_str, action_name)
        if not resolved: 
            return 0.0
        try:
            return float(resolved)
        except ValueError:
            raise ValueError(f"Playback Error: '{action_name}' expected a number for {field_name}, but got '{resolved}'.")

    def _resolve_color(self, val_str: str, field_name: str, action_name: str) -> str:
        resolved = self._resolve_text(val_str, action_name).strip()
        if not resolved: 
            return "#FFFFFF"
        import re
        if not re.match(r'^#[0-9A-Fa-f]{6}$', resolved):
            raise ValueError(f"Playback Error: '{action_name}' expected a Hex Color for {field_name}, but got '{resolved}'.")
        return resolved

    def _find_label(self, label_name: str) -> int:
        if not label_name:
            return -1
        for i, a in enumerate(self._macro.actions):
            # Check the general label property that all actions have
            if getattr(a, 'label', '') == label_name:
                return i
            # Fallback for dedicated Label actions
            if isinstance(a, LabelAction) and getattr(a, 'label_name', '') == label_name:
                return i
        return -1

    def _set_variable(self, name: str, value, var_type: str, force: bool = False):
        """Strictly assigns a variable and prevents type recasting."""
        if not name:
            return
            
        name = name.strip('{}')
            
        if name in self.variable_types and not force:
            if self.variable_types[name] != var_type:
                raise TypeError(f"Type Mismatch Error: '{name}' is already defined as '{self.variable_types[name]}'. You cannot change it to '{var_type}'. Please create a new variable.")
        
        self.variable_types[name] = var_type
        self.variables[name] = value

    def _emit_variables_changed(self):
        info_dict = {}
        
        # 1. System Variables (Live Telemetry)
        sys_vars = self._get_system_variables()
        from config import SYSTEM_VARIABLES
        for name, val in sys_vars.items():
            v_type = SYSTEM_VARIABLES.get(name, "number")
            info_dict[name] = {"value": val, "type": v_type, "is_system": True}
            
        # 2. User Variables
        for name, val in self.variables.items():
            v_type = self.variable_types.get(name, "text")
            info_dict[name] = {"value": val, "type": v_type, "is_system": False}
            
        self.variables_changed.emit(info_dict)

    def _playback_loop(self, start_index: int):
        """Main playback loop executed in the background thread."""
        try:
            total_actions = len(self._macro.actions)
            if total_actions == 0:
                return

            self.variables = {}
            self.variable_types = {}
            self._loop_stack = []
            self._start_time = time.time()

            rep = 1
            # Loop indefinitely if repetitions == 0, otherwise stop at max reps
            while self.repetitions == 0 or rep <= self.repetitions:
                self.repetition_updated.emit(rep, self.repetitions)
                self._current_repetition = rep
                self._emit_variables_changed()

                i = start_index
                prev_timestamp = None
                prev_is_input = False

                while i < total_actions:
                    self.progress_updated.emit(i + 1, total_actions)

                    # --- TRIGGER HIJACK CHECK ---
                    if self._pending_trigger_jump:
                        target = self._find_label(self._pending_trigger_jump)
                        self._pending_trigger_jump = None
                        if target != -1:
                            i = target
                            prev_timestamp = None
                            prev_is_input = False
                            continue  # Instantly jump to the new index
                    # ----------------------------

                    # Pause evaluation - block until unpaused
                    while self._is_paused and not self._stop_requested:
                        time.sleep(0.05)

                    if self._stop_requested:
                        break

                    action = self._macro.actions[i]
                    next_i = i + 1

                    # Delay handling
                    if action.enabled and prev_timestamp is not None:
                        # Only apply implicit timeline sleeps between consecutive user input actions.
                        # Control/logic/vision/sound actions (If, EndIf, Goto, Label, Variable, Wait, Focus, Beep, OCR, etc.)
                        # are either control/logic or manually added actions that must not introduce delay gaps.
                        from core.actions import (
                            MouseClickAction, MouseMoveAction, ScrollAction,
                            KeyPressAction, TextAction, WaitKeyAction, CheckKeyStateAction
                        )
                        is_input_action = isinstance(action, (
                            MouseClickAction, MouseMoveAction, ScrollAction,
                            KeyPressAction, TextAction, WaitKeyAction, CheckKeyStateAction
                        ))
                        
                        if is_input_action and prev_is_input:
                            gap = (action.timestamp - prev_timestamp) / self.speed
                        else:
                            gap = 0
                        
                        # Timestamp corruption safeguard (catches mixed time.time() and perf_counter() actions)
                        # Prevents the engine from hanging for 50 years or silently skipping valid explicit waits.
                        if gap > 3600 or gap < -3600:
                            self.log_message.emit(f"[Warning] Extreme timeline jump detected ({gap:.1f}s). Skipping implicit gap.", "warning")
                            gap = 0
                            
                        if self.skip_waits:
                            gap = 0
                        elif gap < 0:
                            gap = 0
                            
                        if gap > 0.001 and not self._step_requested:
                            if self._wait_or_check_stop(gap):
                                break

                    # Execution
                    if action.enabled:
                        from core.actions import (
                            MouseClickAction, MouseMoveAction, ScrollAction,
                            KeyPressAction, TextAction, WaitKeyAction, CheckKeyStateAction
                        )
                        is_input_action = isinstance(action, (
                            MouseClickAction, MouseMoveAction, ScrollAction,
                            KeyPressAction, TextAction, WaitKeyAction, CheckKeyStateAction
                        ))
                        prev_is_input = is_input_action
                        
                        prev_timestamp = action.timestamp
                        result = self._execute_action(action, i)
                        self._emit_variables_changed()
                        
                        if isinstance(action, WaitAction):
                            # Resolve the text/variable into a float before doing math
                            dur_ms = self._resolve_float(action.duration_ms, "Duration", "Wait Time")
                            prev_timestamp += (dur_ms / 1000.0)
                            
                        # Logic Jump Handling
                        if isinstance(result, str):
                            if result == "__skip_to_endif__":
                                depth = 1
                                search_i = i + 1
                                while search_i < total_actions and depth > 0:
                                    a = self._macro.actions[search_i]
                                    if isinstance(a, IfAction): depth += 1
                                    elif isinstance(a, EndIfAction): depth -= 1
                                    if depth > 0: search_i += 1
                                next_i = search_i
                            elif result == "__skip_to_endloop__":
                                depth = 1
                                search_i = i + 1
                                while search_i < total_actions and depth > 0:
                                    a = self._macro.actions[search_i]
                                    if isinstance(a, LoopAction): depth += 1
                                    elif isinstance(a, EndLoopAction): depth -= 1
                                    if depth > 0: search_i += 1
                                next_i = search_i + 1
                            elif result == "__jump_to_loop__":
                                depth = 1
                                search_i = i - 1
                                while search_i >= 0 and depth > 0:
                                    a = self._macro.actions[search_i]
                                    if isinstance(a, EndLoopAction): depth += 1
                                    elif isinstance(a, LoopAction): depth -= 1
                                    if depth > 0: search_i -= 1
                                next_i = search_i
                            else:  # target label
                                target = self._find_label(result)
                                if target != -1:
                                    next_i = target
                                    prev_timestamp = None
                    
                    i = next_i
                    
                    # Step trap: pause at the end of the loop to prepare for next action
                    if self._step_requested:
                        self._is_paused = True
                        self._step_requested = False
                        self.state_changed.emit("paused")

                start_index = 0
                if self._stop_requested:
                    break
                    
                rep += 1  # Increment the repetition counter

        except Exception as e:
            self.error_occurred.emit(str(e))
        finally:
            self._is_playing = False
            self._is_paused = False
            self._stop_requested = False
            self._step_requested = False
            self._loop_stack = []
            self.state_changed.emit("idle")
            self.playback_finished.emit()

    def _execute_action(self, action: Action, i: int = None):
        """Execute a single action."""
        if i is None and self._macro:
            try:
                i = self._macro.actions.index(action)
            except:
                i = -1

        # ── Mouse Actions ──
        if isinstance(action, MouseMoveAction):
            if self.skip_mouse_moves:
                # Teleport to the final destination instantly and skip the wait
                if action.x and action.y:
                    rx = self._resolve_int(action.x, "X Coordinate", "Mouse Move")
                    ry = self._resolve_int(action.y, "Y Coordinate", "Mouse Move")
                    self.mouse.position = (rx, ry)
                elif action.path:
                    end_pos = action.path[-1]
                    self.mouse.position = (end_pos[0], end_pos[1])
                self.log_message.emit("[Mouse] Move skipped (teleported to end)", "info")
                return

            if action.x and action.y:
                rx = self._resolve_int(action.x, "X Coordinate", "Mouse Move")
                ry = self._resolve_int(action.y, "Y Coordinate", "Mouse Move")
                self.mouse.position = (rx, ry)
                self.log_message.emit(f"[Mouse] Move directly to ({rx}, {ry})", "action")
                duration = self._resolve_float(str(action.duration), "Duration", "Mouse Move") / self.speed
                self._wait_or_check_stop(duration)
            elif not action.path:
                self.log_message.emit(f"[Mouse] Move skipped (empty path)", "warning")
                return
            elif self._macro.mouse_path_mode == "direct":
                end_pos = action.path[-1]
                self.mouse.position = (end_pos[0], end_pos[1])
                self.log_message.emit(f"[Mouse] Move direct to ({end_pos[0]}, {end_pos[1]})", "action")
                
                # Safely resolve duration which can now be a string / variable
                try:
                    dur_val = float(action.duration)
                except (ValueError, TypeError):
                    dur_val = self._resolve_float(str(action.duration), "Duration", "Mouse Move")
                    
                duration = dur_val / self.speed
                self._wait_or_check_stop(duration)
            else:
                self.log_message.emit(f"[Mouse] Replaying path ({len(action.path)} pts)", "action")
                start_time = time.perf_counter()
                for pt in action.path:
                    if self._stop_requested:
                        break
                        
                    # Ensure the offset is safely treated as a float
                    try:
                        offset = float(pt[2])
                    except (ValueError, TypeError):
                        offset = 0.0
                        
                    target_time = start_time + (offset / self.speed)
                    wait_time = target_time - time.perf_counter()
                    if wait_time > 0:
                        if self._wait_or_check_stop(wait_time):
                            break
                    self.mouse.position = (pt[0], pt[1])

        elif isinstance(action, MouseClickAction):
            if action.x and action.y:
                rx = self._resolve_int(action.x, "X Coordinate", "Mouse Click")
                ry = self._resolve_int(action.y, "Y Coordinate", "Mouse Click")
                self.mouse.position = (rx, ry)
                time.sleep(0.05)
            
            pos = self.mouse.position
            btn_map = {
                "left": MouseButton.left,
                "right": MouseButton.right,
                "middle": MouseButton.middle
            }
            btn = btn_map.get(action.button, MouseButton.left)

            if action.click_type == "down":
                self.mouse.press(btn)
                self.log_message.emit(f"[Mouse] Button down {action.button} at ({pos[0]}, {pos[1]})", "action")
            elif action.click_type == "up":
                self.mouse.release(btn)
                self.log_message.emit(f"[Mouse] Button up {action.button} at ({pos[0]}, {pos[1]})", "action")
            else:
                count = 1
                if action.click_type == "double": count = 2
                elif action.click_type == "triple": count = 3

                self.mouse.click(btn, count)
                self.log_message.emit(f"[Mouse] {action.click_type.capitalize()} click {action.button} at ({pos[0]}, {pos[1]})", "action")

        elif isinstance(action, ScrollAction):
            dx = self._resolve_int(action.dx, "Horizontal Scroll", "Scroll")
            dy = self._resolve_int(action.dy, "Vertical Scroll", "Scroll")
            self.mouse.position = (action.x, action.y)
            self.mouse.scroll(dx, dy)
            self.log_message.emit(f"[Mouse] Scroll dx:{dx} dy:{dy} at ({action.x}, {action.y})", "action")

        # ── Keyboard Actions ──
        elif isinstance(action, KeyPressAction):
            if self.skip_keyboard:
                self.log_message.emit(f"[Keyboard] Skipped KeyPress '{action.key}'", "info")
                return
                
            key = getattr(KeyboardKey, action.key, None)
            if key is None:
                key = action.key

            try:
                if action.press_type == "press":
                    self.keyboard.press(key)
                elif action.press_type == "release":
                    self.keyboard.release(key)
                elif action.press_type == "tap":
                    self.keyboard.press(key)
                    time.sleep(0.05)  # 50ms hold so game engines register the tick
                    self.keyboard.release(key)
                    
                self.log_message.emit(f"[Keyboard] {action.press_type.capitalize()} '{action.key}'", "action")
            except ValueError:
                self.log_message.emit(f"[Keyboard] Invalid key '{action.key}'", "error")

        elif isinstance(action, TextAction):
            if self.skip_keyboard:
                self.log_message.emit(f"[Keyboard] Skipped Text Output", "info")
                return
                
            resolved_text = self._resolve_text(action.text, "Text Output")
            preview = resolved_text[:20] + "..." if len(resolved_text) > 20 else resolved_text
            self.log_message.emit(f"[Keyboard] Type text: '{preview}'", "action")
            if action.typing_mode == "instant":
                self.keyboard.type(resolved_text)
            else:
                delay = action.delay_ms / 1000.0 / self.speed
                for char in resolved_text:
                    if self._stop_requested:
                        break
                    self.keyboard.type(char)
                    self._wait_or_check_stop(delay)

        elif isinstance(action, WaitKeyAction):
            from pynput import keyboard
            self.log_message.emit(f"[Keyboard] Waiting for {'ANY key' if action.wait_mode == 'any' else action.target_key}...", "info")
            start_time = time.perf_counter()
            timeout_sec = action.timeout_ms / 1000.0
            
            key_pressed = ""
            success = False
            
            # Synchronous keyboard event listener loop
            with keyboard.Events() as events:
                while True:
                    if self._stop_requested:
                        break
                        
                    time_left = 0.1
                    if timeout_sec > 0:
                        elapsed = time.perf_counter() - start_time
                        if elapsed >= timeout_sec:
                            break
                        time_left = min(0.1, timeout_sec - elapsed)
                        
                    event = events.get(time_left)
                    if event and isinstance(event, keyboard.Events.Press):
                        pressed = event.key.char.lower() if hasattr(event.key, 'char') and event.key.char else event.key.name.lower()
                            
                        if action.wait_mode == "any" or pressed == action.target_key.lower().strip():
                            key_pressed = pressed
                            success = True
                            break
                                
            if action.out_key_var and success:
                self._set_variable(action.out_key_var, key_pressed, "text")
            if action.out_success_var:
                self._set_variable(action.out_success_var, success, "boolean")
                
            self.log_message.emit(f"[Keyboard] Wait finished. Success: {success}, Key: '{key_pressed}'", "success" if success else "warning")

        elif isinstance(action, CheckKeyStateAction):
            import keyboard # The global keyboard hook library
            is_pressed = False
            try:
                is_pressed = keyboard.is_pressed(action.target_key)
            except Exception as e:
                self.log_message.emit(f"[Keyboard] Failed to check key state for '{action.target_key}': {e}", "error")
                
            if action.out_state_var:
                self._set_variable(action.out_state_var, is_pressed, "boolean")
            
            self.log_message.emit(f"[Keyboard] Key '{action.target_key}' held down? {is_pressed}", "info")

        # ── Control Actions ──
        elif isinstance(action, WaitAction):
            if self.skip_waits:
                self.log_message.emit("[Wait] Skipped", "info")
            else:
                dur = self._resolve_float(action.duration_ms, "Duration", "Wait Time")
                duration = (dur / 1000.0) / self.speed
                self.log_message.emit(f"[Wait] {dur} ms", "info")
                self._wait_or_check_stop(duration)

        elif isinstance(action, WindowFocusAction):
            self.log_message.emit(f"[Control] Focus Window: '{action.window_title}'", "action")
            from core.window_manager import set_foreground_window
            set_foreground_window(title=action.window_title, class_name=action.window_class)
            self._wait_or_check_stop(0.2)

        elif isinstance(action, BeepAction):
            self.log_message.emit(f"[Sound] Beep {action.frequency}Hz for {action.duration_ms}ms", "info")
            try:
                import winsound
                winsound.Beep(int(action.frequency), int(action.duration_ms))
            except Exception as e:
                self.log_message.emit(f"[Sound] Failed to play beep: {e}", "warning")

        elif isinstance(action, FindImageAction):
            img = capture_window(action.window_title, action.capture_mode)
            found = False
            if img:
                ox, oy = 0, 0
                if action.crop_w > 0 and action.crop_h > 0:
                    ox, oy = action.crop_x, action.crop_y
                    img = img.crop((action.crop_x, action.crop_y, action.crop_x + action.crop_w, action.crop_y + action.crop_h))
                found, conf, pt = run_template_match(img, action.template_b64, action.threshold)
                
                if found and pt:
                    abs_x = ox + pt[0]
                    abs_y = oy + pt[1]
                    import win32gui
                    if action.window_title:
                        from core.image_finder import _find_hwnd
                        hwnd = _find_hwnd(action.window_title)
                        if hwnd:
                            l, t, _, _ = win32gui.GetWindowRect(hwnd)
                            abs_x += l
                            abs_y += t
                    if action.out_x_var:
                        self._set_variable(action.out_x_var, int(abs_x), "number")
                    if action.out_y_var:
                        self._set_variable(action.out_y_var, int(abs_y), "number")
                    self.log_message.emit(f"[Vision] Find Image: Found at ({abs_x}, {abs_y}) conf:{conf:.2f}", "success")
                else:
                    self.log_message.emit(f"[Vision] Find Image: Not found (max conf: {conf:.2f})", "warning")

            if action.target_variable:
                self._set_variable(action.target_variable, bool(found), "boolean")

        elif isinstance(action, OCRAction):
            img = capture_window(action.window_title, action.capture_mode)
            if img:
                ox, oy = 0, 0
                if action.crop_w > 0 and action.crop_h > 0:
                    ox, oy = action.crop_x, action.crop_y
                    img = img.crop((ox, oy, ox + action.crop_w, oy + action.crop_h))
                
                proc = preprocess_image(img, action.aggressive_bin, action.color_mask)
                from core.ocr_engine import run_ocr_with_coords
                
                target_text_resolved = self._resolve_text(action.target_text, "OCR Scan")
                text, cx, cy = run_ocr_with_coords(proc, action.scan_mode, target_text_resolved, getattr(action, "target_match_type", "contains"))
                
                if action.target_variable:
                    val = str(text).strip()
                    is_numeric_mode = (getattr(action, "scan_mode", "MultiList") == "Numbers")
                    
                    if is_numeric_mode:
                        from core.number_parser import parse_number
                        parsed_num = parse_number(val)
                        if parsed_num is not None:
                            if parsed_num.is_integer():
                                parsed_num = int(parsed_num)
                            self._set_variable(action.target_variable, parsed_num, "number", force=True)
                        else:
                            self._set_variable(action.target_variable, 0, "number", force=True)
                    else:
                        self._set_variable(action.target_variable, val, "text", force=True)
                    
                is_found = (cx != -1 and cy != -1)
                found_var = getattr(action, "is_found_var", "")
                if found_var:
                    self._set_variable(found_var, bool(is_found), "boolean")
                    
                if is_found:
                    cx //= 2
                    cy //= 2
                    abs_x = ox + cx
                    abs_y = oy + cy
                    import win32gui
                    if action.window_title:
                        from core.image_finder import _find_hwnd
                        hwnd = _find_hwnd(action.window_title)
                        if hwnd:
                            l, t, _, _ = win32gui.GetWindowRect(hwnd)
                            abs_x += l
                            abs_y += t
                            
                    if action.out_x_var:
                        self._set_variable(action.out_x_var, int(abs_x), "number")
                    if action.out_y_var:
                        self._set_variable(action.out_y_var, int(abs_y), "number")
                        
                    self.log_message.emit(f"[OCR] Scanned: '{text}' -> Found Target at ({abs_x}, {abs_y})", "success")
                else:
                    self.log_message.emit(f"[OCR] Scanned: '{text}'", "info")

        elif isinstance(action, FindPixelAction):
            img = capture_window(action.window_title, action.capture_mode)
            found = False
            if img:
                ox, oy = 0, 0
                if action.crop_w > 0 and action.crop_h > 0:
                    ox, oy = action.crop_x, action.crop_y
                    img = img.crop((action.crop_x, action.crop_y, action.crop_x + action.crop_w, action.crop_y + action.crop_h))
                from core.image_finder import run_pixel_match
                hex_col = self._resolve_color(action.target_color, "Target Color", "Find Pixel")
                found, pt = run_pixel_match(img, hex_col, action.tolerance)
                
                if found and pt:
                    abs_x = ox + pt[0]
                    abs_y = oy + pt[1]
                    import win32gui
                    if action.window_title:
                        from core.image_finder import _find_hwnd
                        hwnd = _find_hwnd(action.window_title)
                        if hwnd:
                            l, t, _, _ = win32gui.GetWindowRect(hwnd)
                            abs_x += l
                            abs_y += t
                    if action.out_x_var:
                        self._set_variable(action.out_x_var, int(abs_x), "number")
                    if action.out_y_var:
                        self._set_variable(action.out_y_var, int(abs_y), "number")
                    self.log_message.emit(f"[Vision] Find Pixel: '{hex_col}' found at ({abs_x}, {abs_y})", "success")
                else:
                    self.log_message.emit(f"[Vision] Find Pixel: '{hex_col}' not found", "warning")

            if action.target_variable:
                self._set_variable(action.target_variable, bool(found), "boolean")

        elif isinstance(action, VariableAction):
            import re
            is_expr = getattr(action, "is_expression", False)
            target_type = getattr(action, "var_type", "text")
            operation = getattr(action, "operation", "set")

            # 1. Resolve input value
            if is_expr:
                try:
                    safe_dict = {
                        'int': int, 'float': float, 'str': str, 'bool': bool,
                        'abs': abs, 'min': min, 'max': max, 'round': round, 'len': len
                    }
                    
                    sys_vars = self._get_system_variables()
                    
                    # Preprocess to allow {VAR} syntax in math expressions gracefully
                    def check_var_and_replace(m):
                        var_name = m.group(1)
                        if var_name in sys_vars:
                            return var_name
                        if var_name not in self.variables:
                            raise ValueError(f"Undefined variable: '{{{var_name}}}'. Make sure it is defined before this step.")
                        return var_name
                        
                    expr_str = re.sub(r'\{([^}]+)\}', check_var_and_replace, action.variable_value)
                    
                    val = eval(expr_str, {"__builtins__": {}}, {**safe_dict, **sys_vars, **self.variables})
                except NameError as e:
                    raise ValueError(f"Undefined variable in expression: {e}")
                except Exception as e:
                    if isinstance(e, ValueError):
                        raise e
                    self.log_message.emit(f"[Variable] Eval error for '{action.variable_value}': {e}", "error")
                    raise ValueError(f"Playback Error: 'Variable Set' failed to evaluate '{action.variable_value}'. Error: {e}")
            else:
                val = action.variable_value
                sys_vars = self._get_system_variables()
                def repl(m):
                    var_name = m.group(1)
                    if var_name in sys_vars:
                        return str(sys_vars[var_name])
                    return str(self.variables.get(var_name, ""))
                val = re.sub(r'\{([^}]+)\}', repl, str(val))

            # 2. Convert to target type
            if target_type == "number":
                try: val = float(val) if '.' in str(val) else int(val)
                except ValueError: val = 0
            elif target_type == "boolean":
                if isinstance(val, str):
                    val = (val.lower() == "true")
                else:
                    val = bool(val)
            elif target_type == "time":
                # Time is stored as seconds since midnight (int 0-86399)
                try: val = int(float(val)) % 86400
                except (ValueError, TypeError): val = 0
            elif target_type == "date":
                # Date is stored as YYYY-MM-DD string
                val = str(val)
            elif target_type == "list":
                if isinstance(val, list):
                    pass
                elif isinstance(val, str):
                    val = val.strip()
                    if (val.startswith('[') and val.endswith(']')) or (val.startswith('{') and val.endswith('}')):
                        try:
                            import json
                            val = json.loads(val)
                            if not isinstance(val, list):
                                val = [val]
                        except:
                            val = [x.strip() for x in val.split(',') if x.strip()]
                    else:
                        val = [x.strip() for x in val.split(',') if x.strip()]
                else:
                    val = [val]
            else:
                val = str(val)

            # 3. Apply Operation
            var_name = action.variable_name
            if operation == "set":
                self._set_variable(var_name, val, target_type)
            else:
                # Math operations require the current value to be a number
                current = self.variables.get(var_name, 0)
                try:
                    current = float(current) if '.' in str(current) else int(current)
                except ValueError:
                    current = 0
                
                try:
                    num_val = float(val) if '.' in str(val) else int(val)
                except ValueError:
                    num_val = 0

                if operation == "add":
                    self._set_variable(var_name, current + num_val, "number")
                elif operation == "subtract":
                    self._set_variable(var_name, current - num_val, "number")
                elif operation == "multiply":
                    self._set_variable(var_name, current * num_val, "number")
                elif operation == "divide":
                    if num_val != 0:
                        self._set_variable(var_name, current / num_val, "number")
                    else:
                        self.log_message.emit(f"[Variable] Division by zero prevented for {var_name}", "warning")

            self.log_message.emit(f"[Variable] {operation.capitalize()} {{{var_name}}} = {self.variables[var_name]}", "variable")

        elif isinstance(action, StringOperationAction):
            import re
            source = self._resolve_text(action.source_text, "String Operation")
            result = source
            
            try:
                if action.operation == "regex_extract":
                    match = re.search(self._resolve_text(action.pattern, "String Operation"), source)
                    result = match.group(0) if match else ""
                elif action.operation == "replace":
                    pat = self._resolve_text(action.pattern, "String Operation")
                    rep = self._resolve_text(action.replace_with, "String Operation")
                    result = source.replace(pat, rep)
                elif action.operation == "split":
                    pat = self._resolve_text(action.pattern, "String Operation")
                    parts = source.split(pat) if pat else list(source)
                    idx = self._resolve_int(action.replace_with, "Index", "String Split")
                    result = parts[idx].strip() if 0 <= idx < len(parts) else ""
                elif action.operation == "trim":
                    result = source.strip()
                elif action.operation == "upper":
                    result = source.upper()
                elif action.operation == "lower":
                    result = source.lower()
                elif action.operation == "extract_number":
                    from core.number_parser import parse_number
                    parsed = parse_number(source)
                    result = parsed if parsed is not None else 0
            except Exception as e:
                self.log_message.emit(f"[StringOp] Error processing string: {e}", "error")
                result = ""

            if action.target_variable:
                var_type = "number" if action.operation == "extract_number" else "text"
                self._set_variable(action.target_variable, result, var_type, force=True)
                self.log_message.emit(f"[StringOp] {action.operation} result -> {{{action.target_variable}}} = '{result}'", "variable")

        elif isinstance(action, IfAction):
            condition_met = False
            if action.condition_type == "variable_matches":
                sys_vars = self._get_system_variables()
                var_name_clean = action.variable_name.strip('{}')
                if var_name_clean in sys_vars:
                    var_val = sys_vars[var_name_clean]
                else:
                    var_val = self.variables.get(var_name_clean, "")
                exp_val = action.expected_text
                
                # Helper to check if a value is boolean or represents a boolean
                def is_bool_repr(val):
                    if isinstance(val, bool):
                        return True
                    return str(val).lower().strip() in ("true", "false")

                def to_bool(val):
                    if isinstance(val, bool):
                        return val
                    if isinstance(val, (int, float)):
                        return val != 0
                    val_str = str(val).lower().strip()
                    return val_str in ("true", "1", "yes", "y", "on", "checked")

                match_type_lower = action.match_type.lower().strip()
                resolved_exp = self._resolve_text(exp_val, "If Condition")

                if isinstance(var_val, list):
                    if match_type_lower == "is empty":
                        condition_met = (len(var_val) == 0)
                    elif match_type_lower == "is not empty":
                        condition_met = (len(var_val) > 0)
                    elif match_type_lower == "contains":
                        str_items = [str(x).strip().lower() for x in var_val]
                        condition_met = (resolved_exp.strip().lower() in str_items)
                    elif match_type_lower == "does not contain":
                        str_items = [str(x).strip().lower() for x in var_val]
                        condition_met = (resolved_exp.strip().lower() not in str_items)
                elif match_type_lower in ("is true", "is false"):
                    v_bool = to_bool(var_val)
                    condition_met = v_bool if match_type_lower == "is true" else not v_bool
                elif is_bool_repr(var_val) and is_bool_repr(resolved_exp):
                    # Boolean comparison
                    v_bool = to_bool(var_val)
                    e_bool = to_bool(resolved_exp)
                    if match_type_lower in ("==", "equals"):
                        condition_met = (v_bool == e_bool)
                    elif match_type_lower in ("!=", "not equals"):
                        condition_met = (v_bool != e_bool)
                else:
                    # Try to parse both values as numeric if they can be converted and represent clean numbers
                    numeric_var = None
                    numeric_exp = None
                    
                    import re
                    CLEAN_NUM_RE = re.compile(r'^\s*[\$\€\£\¥]?\s*-?[\d,.\s]+[KMBTQkmbtq]?\s*$')
                    
                    try:
                        # 1. Parse variable value
                        if type(var_val) in (int, float):
                            numeric_var = float(var_val)
                        elif CLEAN_NUM_RE.match(str(var_val)):
                            from core.number_parser import parse_number
                            parsed = parse_number(str(var_val))
                            if parsed is not None:
                                numeric_var = parsed
                                
                        # 2. Parse expected value
                        resolved_exp_strip = resolved_exp.strip()
                        if CLEAN_NUM_RE.match(resolved_exp_strip):
                            from core.number_parser import parse_number
                            parsed_exp = parse_number(resolved_exp_strip)
                            if parsed_exp is not None:
                                numeric_exp = parsed_exp
                    except (ValueError, TypeError):
                        pass

                    if numeric_var is not None and numeric_exp is not None:
                        # Perform numeric math comparisons!
                        if match_type_lower in ("==", "equals"): condition_met = numeric_var == numeric_exp
                        elif match_type_lower in ("!=", "not equals"): condition_met = numeric_var != numeric_exp
                        elif match_type_lower in (">", "greater than"): condition_met = numeric_var > numeric_exp
                        elif match_type_lower in ("<", "less than"): condition_met = numeric_var < numeric_exp
                        elif match_type_lower in (">=", "greater or equal"): condition_met = numeric_var >= numeric_exp
                        elif match_type_lower in ("<=", "less or equal"): condition_met = numeric_var <= numeric_exp
                        else:
                            # Fallback if operator is not numeric (e.g. contains)
                            var_str = str(var_val).lower()
                            exp_str = resolved_exp.lower()
                            if match_type_lower == "contains": condition_met = exp_str in var_str
                            elif match_type_lower == "does not contain": condition_met = exp_str not in var_str
                            elif match_type_lower == "regex":
                                condition_met = bool(re.search(exp_val, str(var_val)))
                    else:
                        # Fallback to standard string comparison
                        var_str = str(var_val).lower()
                        exp_str = resolved_exp.lower()
                        if match_type_lower == "contains": condition_met = exp_str in var_str
                        elif match_type_lower == "does not contain": condition_met = exp_str not in var_str
                        elif match_type_lower == "equals": condition_met = exp_str == var_str
                        elif match_type_lower == "not equals": condition_met = exp_str != var_str
                        elif match_type_lower == "regex":
                            import re
                            condition_met = bool(re.search(exp_val, str(var_val)))
            elif action.condition_type == "image_found":
                img = capture_window(action.window_title, action.capture_mode)
                if img:
                    if action.crop_w > 0 and action.crop_h > 0:
                        img = img.crop((action.crop_x, action.crop_y, action.crop_x + action.crop_w, action.crop_y + action.crop_h))
                    found, _, _ = run_template_match(img, action.template_b64, action.threshold)
                    condition_met = found
            elif action.condition_type == "ocr_matches":
                img = capture_window(action.window_title, action.capture_mode)
                if img:
                    if action.crop_w > 0 and action.crop_h > 0:
                        img = img.crop((action.crop_x, action.crop_y, action.crop_x + action.crop_w, action.crop_y + action.crop_h))
                    proc = preprocess_image(img)
                    text = run_ocr(proc)
                    if action.match_type == "regex":
                        import re
                        condition_met = bool(re.search(action.expected_text, text))
                    else:
                        condition_met = (action.expected_text.lower() in text.lower())

            self.log_message.emit(f"[Logic] If '{action.condition_type}' evaluated to: {condition_met}", "logic")
            if not condition_met:
                return "__skip_to_endif__"

        elif isinstance(action, GotoAction):
            self.log_message.emit(f"[Logic] Goto label '{action.target_label}'", "logic")
            return action.target_label

        elif isinstance(action, LabelAction):
            self.log_message.emit(f"[Logic] Label '{action.label_name}' reached", "logic")

        elif isinstance(action, GroupAction):
            self.log_message.emit(f"[Logic] Enter Group '{action.group_name}'", "info")

        elif isinstance(action, EndGroupAction):
            pass
        
        elif isinstance(action, EndIfAction):
            pass

        elif isinstance(action, LoopAction):
            # Find loop state in loop stack
            state = None
            for s in self._loop_stack:
                if s["index"] == i:
                    state = s
                    break
                    
            if state is None:
                # Entering loop for the first time
                if action.loop_mode == "count":
                    count_resolved = self._resolve_int(action.loop_count, "Loop Count", "Loop")
                    if count_resolved <= 0:
                        self.log_message.emit(f"[Loop] Skipping count loop ({count_resolved} times)", "logic")
                        return "__skip_to_endloop__"
                    
                    state = {"index": i, "mode": "count", "current": 0, "total": count_resolved}
                    self._loop_stack.append(state)
                    
                    # Expose iterator variables
                    iter_var = action.iterator_name.strip('{}')
                    self._set_variable(f"{iter_var}_INDEX", 0, "number", force=True)
                    self._set_variable(iter_var, 0, "number", force=True)
                    
                    self.log_message.emit(f"[Loop] Starting numerical loop ({count_resolved} iterations)", "logic")
                else:
                    # Loop over List
                    list_var = action.list_variable.strip('{}')
                    raw_val = self.variables.get(list_var, [])
                    
                    # Safe parse items
                    import json
                    items = []
                    if isinstance(raw_val, list):
                        items = raw_val
                    elif isinstance(raw_val, str) and raw_val.strip():
                        try:
                            items = json.loads(raw_val)
                            if not isinstance(items, list):
                                items = [items]
                        except:
                            items = [x.strip() for x in raw_val.split('\n') if x.strip()]
                            
                    if not items:
                        self.log_message.emit(f"[Loop] List '{list_var}' is empty. Skipping loop.", "warning")
                        return "__skip_to_endloop__"
                        
                    state = {"index": i, "mode": "list", "current": 0, "items": items}
                    self._loop_stack.append(state)
                    
                    iter_var = action.iterator_name.strip('{}')
                    self._set_variable(f"{iter_var}_INDEX", 0, "number", force=True)
                    
                    # Bind first item
                    first_item = items[0]
                    if isinstance(first_item, dict) and "x" in first_item and "y" in first_item:
                        self._set_variable(f"{iter_var}_X", first_item["x"], "number", force=True)
                        self._set_variable(f"{iter_var}_Y", first_item["y"], "number", force=True)
                    else:
                        self._set_variable(iter_var, str(first_item), "text", force=True)
                        
                    self.log_message.emit(f"[Loop] Starting list loop over '{list_var}' ({len(items)} items)", "logic")
            else:
                # Continuing existing loop
                state["current"] += 1
                iter_var = action.iterator_name.strip('{}')
                
                if state["mode"] == "count":
                    if state["current"] >= state["total"]:
                        self._loop_stack.remove(state)
                        self.log_message.emit(f"[Loop] Numerical loop completed", "logic")
                        return "__skip_to_endloop__"
                        
                    self._set_variable(f"{iter_var}_INDEX", state["current"], "number", force=True)
                    self._set_variable(iter_var, state["current"], "number", force=True)
                else:
                    if state["current"] >= len(state["items"]):
                        self._loop_stack.remove(state)
                        self.log_message.emit(f"[Loop] List loop completed", "logic")
                        return "__skip_to_endloop__"
                        
                    self._set_variable(f"{iter_var}_INDEX", state["current"], "number", force=True)
                    current_item = state["items"][state["current"]]
                    
                    if isinstance(current_item, dict) and "x" in current_item and "y" in current_item:
                        self._set_variable(f"{iter_var}_X", current_item["x"], "number", force=True)
                        self._set_variable(f"{iter_var}_Y", current_item["y"], "number", force=True)
                    else:
                        self._set_variable(iter_var, str(current_item), "text", force=True)
                        
                self.log_message.emit(f"[Loop] Iteration {state['current']} started", "logic")

        elif isinstance(action, EndLoopAction):
            self.log_message.emit(f"[Loop] Reached Loop End", "logic")
            return "__jump_to_loop__"
