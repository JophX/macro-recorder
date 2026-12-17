"""Action data models for all macro action types."""

from dataclasses import dataclass, field
from typing import Optional, List, Tuple
import time
import copy

from config import ActionType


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
    if secs > 0 or (not parts and remaining_ms == 0):
        parts.append(f"{secs}s")
    if remaining_ms > 0 and hours == 0:
        parts.append(f"{remaining_ms}ms")

    return " ".join(parts) if parts else "0ms"


@dataclass
class Action:
    """Base action class. All action types inherit from this."""
    action_type: str = ""
    timestamp: float = 0.0
    enabled: bool = True
    label: str = ""
    comment: str = ""

    def __post_init__(self):
        if self.timestamp == 0.0:
            self.timestamp = time.time()

    def get_description(self) -> str:
        """Human-readable description for display in the action list."""
        return self.action_type

    def to_dict(self) -> dict:
        """Serialize to dictionary for JSON storage."""
        return {
            "action_type": self.action_type,
            "timestamp": self.timestamp,
            "enabled": self.enabled,
            "label": self.label,
            "comment": self.comment,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Action":
        """Deserialize from dictionary. Routes to the correct subclass."""
        action_type = data.get("action_type", "")
        subclass_map = {
            ActionType.WAIT_HOTKEY: WaitKeyAction,
            "check_key_state": CheckKeyStateAction,
            ActionType.STRING_OPERATION: StringOperationAction,
            ActionType.MOUSE_CLICK: MouseClickAction,
            ActionType.MOUSE_MOVE: MouseMoveAction,
            ActionType.MOUSE_SCROLL: ScrollAction,
            ActionType.KEY_PRESS: KeyPressAction,
            ActionType.TEXT_OUTPUT: TextAction,
            ActionType.WAIT_TIME: WaitAction,
            ActionType.WINDOW_FOCUS: WindowFocusAction,
            ActionType.BEEP: BeepAction,
            "find_image": FindImageAction,
            "ocr": OCRAction,
            "find_pixel": FindPixelAction,
            "variable_set": VariableAction,
            "if_condition": IfAction,
            "end_if": EndIfAction,
            "goto": GotoAction,
            "label": LabelAction,
            "group_start": GroupAction,
            "group_end": EndGroupAction,
            "loop_start": LoopAction,
            "loop_end": EndLoopAction,
        }
        target_cls = subclass_map.get(action_type, cls)
        valid_fields = {f for f in target_cls.__dataclass_fields__}
        filtered = {k: v for k, v in data.items() if k in valid_fields}
        return target_cls(**filtered)

    def clone(self) -> "Action":
        return copy.deepcopy(self)


# ── Mouse Actions ──────────────────────────────────────────────────────────

@dataclass
class MouseClickAction(Action):
    """A mouse click (left, right, middle) at a screen position."""
    action_type: str = ActionType.MOUSE_CLICK
    x: str = ""
    y: str = ""
    button: str = "left"           # left, right, middle
    click_type: str = "single"     # single, double, triple
    modifiers: List[str] = field(default_factory=list)  # ctrl, alt, shift

    def get_description(self) -> str:
        mods = "+".join(self.modifiers) + "+" if self.modifiers else ""
        if self.click_type in ("down", "up"):
            action_word = "Down" if self.click_type == "down" else "Up"
            btn = self.button.capitalize()
            coord = f"({self.x}, {self.y})" if self.x and self.y else "(current pos)"
            return f"{mods}{btn} Button {action_word} at {coord}"
        click = {"single": "", "double": "Double ", "triple": "Triple "}.get(self.click_type, "")
        btn = self.button.capitalize()
        coord = f"({self.x}, {self.y})" if self.x and self.y else "(current pos)"
        return f"{mods}{click}{btn} click at {coord}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "x": self.x, "y": self.y,
            "button": self.button,
            "click_type": self.click_type,
            "modifiers": self.modifiers,
        })
        return d


@dataclass
class MouseMoveAction(Action):
    """Mouse movement — stores a path of (x, y, time_offset) points."""
    action_type: str = ActionType.MOUSE_MOVE
    path: List[Tuple[int, int, float]] = field(default_factory=list)
    duration: str = "0.0"  # Now string to allow "{DURATION}"
    x: str = ""            # Target X (overrides path if set)
    y: str = ""            # Target Y (overrides path if set)

    def get_description(self) -> str:
        if self.x and self.y:
            return f"Move directly to ({self.x}, {self.y})"
        if self.path:
            start = self.path[0]
            end = self.path[-1]
            return f"Move ({start[0]},{start[1]}) → ({end[0]},{end[1]}) [{len(self.path)} pts]"
        return "Mouse move (empty)"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({"path": self.path, "duration": str(self.duration), "x": self.x, "y": self.y})
        return d


@dataclass
class ScrollAction(Action):
    """Mouse scroll wheel event."""
    action_type: str = ActionType.MOUSE_SCROLL
    x: int = 0
    y: int = 0
    dx: str = "0"   # Now strings for variables
    dy: str = "0"

    def get_description(self) -> str:
        return f"Scroll at ({self.x}, {self.y})"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({"x": self.x, "y": self.y, "dx": str(self.dx), "dy": str(self.dy)})
        return d


# ── Keyboard Actions ───────────────────────────────────────────────────────

@dataclass
class KeyPressAction(Action):
    """A single key press (and optional release)."""
    action_type: str = ActionType.KEY_PRESS
    key: str = ""                  # key name or character
    key_code: Optional[int] = None # virtual key code
    press_type: str = "press"      # press, release, tap (press+release)
    modifiers: List[str] = field(default_factory=list)

    def get_description(self) -> str:
        mods = "+".join(self.modifiers) + "+" if self.modifiers else ""
        key_display = self.key if len(self.key) <= 10 else self.key[:10] + "…"
        action = {"press": "↓", "release": "↑", "tap": "↕"}.get(self.press_type, "")
        return f"{action} {mods}{key_display}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "key": self.key, "key_code": self.key_code,
            "press_type": self.press_type, "modifiers": self.modifiers,
        })
        return d


@dataclass
class TextAction(Action):
    """Type a block of text."""
    action_type: str = ActionType.TEXT_OUTPUT
    text: str = ""
    typing_mode: str = "instant"   # instant, key_by_key, human_like
    delay_ms: int = 50             # delay between keys for key_by_key/human_like

    def get_description(self) -> str:
        preview = self.text[:40].replace("\n", "↵")
        if len(self.text) > 40:
            preview += "…"
        return f'Type "{preview}"'

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "text": self.text,
            "typing_mode": self.typing_mode,
            "delay_ms": self.delay_ms,
        })
        return d


# ── Wait Actions ───────────────────────────────────────────────────────────

@dataclass
class WaitAction(Action):
    """Wait for a specified duration."""
    action_type: str = ActionType.WAIT_TIME
    duration_ms: str = "1000"  # Now string to allow "{DELAY_VAR}"

    def get_description(self) -> str:
        return f"Wait {format_duration_ms(self.duration_ms)}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({"duration_ms": str(self.duration_ms)})
        return d


# ── Control Actions ────────────────────────────────────────────────────────

@dataclass
class WindowFocusAction(Action):
    """Record a window focus change."""
    action_type: str = ActionType.WINDOW_FOCUS
    window_title: str = ""
    window_class: str = ""
    window_x: int = 0
    window_y: int = 0
    window_width: int = 0
    window_height: int = 0

    def get_description(self) -> str:
        title = self.window_title[:35]
        if len(self.window_title) > 35:
            title += "…"
        return f'Focus: "{title}"'

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "window_title": self.window_title,
            "window_class": self.window_class,
            "window_x": self.window_x, "window_y": self.window_y,
            "window_width": self.window_width, "window_height": self.window_height,
        })
        return d

@dataclass
class FindImageAction(Action):
    action_type: str = "find_image"
    template_b64: str = ""
    threshold: float = 0.8
    window_title: str = ""
    crop_x: int = 0
    crop_y: int = 0
    crop_w: int = 0
    crop_h: int = 0
    capture_mode: str = "gdi"
    target_variable: str = "" # e.g. IMAGE_FOUND (True/False)
    out_x_var: str = ""
    out_y_var: str = ""

    def get_description(self) -> str:
        var_text = f" -> {{{self.target_variable}}}" if self.target_variable else ""
        return f"Find Image: >{self.threshold*100}%{var_text}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "template_b64": self.template_b64, "threshold": self.threshold,
            "window_title": self.window_title, "crop_x": self.crop_x,
            "crop_y": self.crop_y, "crop_w": self.crop_w, "crop_h": self.crop_h,
            "capture_mode": self.capture_mode, "target_variable": self.target_variable,
            "out_x_var": self.out_x_var, "out_y_var": self.out_y_var
        })
        return d



@dataclass
class OCRAction(Action):
    action_type: str = "ocr"
    window_title: str = ""
    crop_x: int = 0
    crop_y: int = 0
    crop_w: int = 0
    crop_h: int = 0
    capture_mode: str = "gdi"
    scan_mode: str = "MultiList"
    color_mask: str = "white"
    aggressive_bin: bool = True
    target_variable: str = ""
    target_text: str = ""
    target_match_type: str = "contains" # contains, exact, regex
    out_x_var: str = ""
    out_y_var: str = ""
    is_found_var: str = ""
    template_b64: str = ""

    def get_description(self) -> str:
        var_text = f" -> {{{self.target_variable}}}" if self.target_variable else ""
        return f"OCR Scan: {self.scan_mode}{var_text}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "window_title": self.window_title, "crop_x": self.crop_x,
            "crop_y": self.crop_y, "crop_w": self.crop_w, "crop_h": self.crop_h,
            "capture_mode": self.capture_mode, "scan_mode": self.scan_mode,
            "color_mask": self.color_mask, "aggressive_bin": self.aggressive_bin,
            "target_variable": self.target_variable, "target_text": self.target_text,
            "target_match_type": self.target_match_type,
            "out_x_var": self.out_x_var, "out_y_var": self.out_y_var,
            "is_found_var": getattr(self, "is_found_var", ""),
            "template_b64": getattr(self, "template_b64", "")
        })
        return d

@dataclass
class FindPixelAction(Action):
    action_type: str = "find_pixel"
    window_title: str = ""
    capture_mode: str = "gdi"
    crop_x: int = 0
    crop_y: int = 0
    crop_w: int = 0
    crop_h: int = 0
    target_color: str = "#FFFFFF" # HEX color
    tolerance: int = 0
    target_variable: str = ""
    out_x_var: str = ""
    out_y_var: str = ""
    
    def get_description(self) -> str:
        var_text = f" -> {{{self.target_variable}}}" if self.target_variable else ""
        return f"Find Pixel: {self.target_color}{var_text}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "window_title": self.window_title, "capture_mode": self.capture_mode,
            "crop_x": self.crop_x, "crop_y": self.crop_y, "crop_w": self.crop_w,
            "crop_h": self.crop_h, "target_color": self.target_color,
            "tolerance": self.tolerance, "target_variable": self.target_variable,
            "out_x_var": self.out_x_var, "out_y_var": self.out_y_var
        })
        return d

@dataclass
class VariableAction(Action):
    action_type: str = "variable_set"
    variable_name: str = ""
    variable_value: str = ""
    is_expression: bool = False
    var_type: str = "text"  # text, number, boolean, time, date, list
    operation: str = "set"  # set, add, subtract, multiply, divide
    
    def get_description(self) -> str:
        mode = "Expr" if getattr(self, "is_expression", False) else "Text"
        op_symbols = {"set": "=", "add": "+=", "subtract": "-=", "multiply": "*=", "divide": "/="}
        sym = op_symbols.get(self.operation, "=")
        return f"Var: {{{self.variable_name}}} {sym} {self.variable_value} ({self.var_type})"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "variable_name": self.variable_name, 
            "variable_value": self.variable_value,
            "is_expression": getattr(self, "is_expression", False),
            "var_type": getattr(self, "var_type", "text"),
            "operation": getattr(self, "operation", "set")
        })
        return d

@dataclass
class IfAction(Action):
    action_type: str = "if_condition"
    condition_type: str = "variable_matches" # variable_matches, image_found, ocr_matches, pixel_matches
    # Image/OCR/Pixel args
    template_b64: str = ""
    threshold: float = 0.8
    window_title: str = ""
    crop_x: int = 0
    crop_y: int = 0
    crop_w: int = 0
    crop_h: int = 0
    capture_mode: str = "gdi"
    target_color: str = "#FFFFFF"
    tolerance: int = 0
    # Variable/OCR args
    expected_text: str = ""
    variable_name: str = ""
    match_type: str = "contains" # contains, equals, regex
    
    def get_description(self) -> str:
        if self.condition_type == "variable_matches":
            return f"If {{{self.variable_name}}} {self.match_type} {self.expected_text}"
        return f"If {self.condition_type}..."

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "condition_type": self.condition_type, "template_b64": self.template_b64,
            "threshold": self.threshold, "window_title": self.window_title,
            "crop_x": self.crop_x, "crop_y": self.crop_y, "crop_w": self.crop_w,
            "crop_h": self.crop_h, "capture_mode": self.capture_mode,
            "target_color": self.target_color, "tolerance": self.tolerance,
            "expected_text": self.expected_text, "variable_name": self.variable_name,
            "match_type": self.match_type
        })
        return d

@dataclass
class EndIfAction(Action):
    action_type: str = "end_if"
    def get_description(self) -> str:
        return "End If"

@dataclass
class GotoAction(Action):
    action_type: str = "goto"
    target_label: str = ""
    def get_description(self) -> str:
        return f"Goto: {self.target_label}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({"target_label": self.target_label})
        return d

@dataclass
class LabelAction(Action):
    action_type: str = "label"
    label_name: str = "Empty"
    def get_description(self) -> str:
        return f"Label: {self.label_name}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({"label_name": self.label_name})
        return d

@dataclass
class GroupAction(Action):
    action_type: str = "group_start"
    group_name: str = "Group"
    def get_description(self) -> str:
        return f"Group: {self.group_name}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({"group_name": self.group_name})
        return d

@dataclass
class EndGroupAction(Action):
    action_type: str = "group_end"
    def get_description(self) -> str:
        return "End Group"

@dataclass
class LoopAction(Action):
    action_type: str = "loop_start"
    loop_mode: str = "count"  # count, list
    
    # Loop N Times args
    loop_count: str = "10"  # Can be variable e.g. "{COUNT}"
    
    # Loop over List args
    list_variable: str = ""  # e.g. "COIN_LIST"
    iterator_name: str = "ITEM"  # e.g. "COIN" (gives {COIN_X}, {COIN_Y}, {COIN_INDEX}, {COIN_VAL})
    
    def get_description(self) -> str:
        if self.loop_mode == "count":
            return f"Loop {self.loop_count} Times"
        return f"Loop List {{{self.list_variable}}} as {self.iterator_name}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "loop_mode": self.loop_mode,
            "loop_count": self.loop_count,
            "list_variable": self.list_variable,
            "iterator_name": self.iterator_name,
        })
        return d

@dataclass
class EndLoopAction(Action):
    action_type: str = "loop_end"
    
    def get_description(self) -> str:
        return "End Loop"

@dataclass
class BeepAction(Action):
    action_type: str = "beep"
    frequency: int = 800
    duration_ms: int = 300

    def get_description(self) -> str:
        return f"Beep ({self.frequency}Hz, {format_duration_ms(self.duration_ms)})"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({"frequency": self.frequency, "duration_ms": self.duration_ms})
        return d

@dataclass
class StringOperationAction(Action):
    action_type: str = "string_operation"
    source_text: str = ""
    operation: str = "regex_extract"  # regex_extract, replace, split, trim, upper, lower
    pattern: str = ""
    replace_with: str = ""
    target_variable: str = ""
    
    def get_description(self) -> str:
        op_labels = {
            "regex_extract": "Regex", "replace": "Replace", "split": "Split", 
            "trim": "Trim", "upper": "Upper", "lower": "Lower",
            "extract_number": "Smart Parse Number"
        }
        op = op_labels.get(self.operation, self.operation)
        return f"String Ops: {op} on '{self.source_text}' -> {{{self.target_variable}}}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "source_text": self.source_text, "operation": self.operation,
            "pattern": self.pattern, "replace_with": self.replace_with,
            "target_variable": self.target_variable
        })
        return d

@dataclass
class WaitKeyAction(Action):
    action_type: str = "wait_hotkey"
    wait_mode: str = "any" # any, specific
    target_key: str = ""
    timeout_ms: int = 0
    out_key_var: str = ""
    out_success_var: str = ""

    def get_description(self) -> str:
        target = f"'{self.target_key}'" if self.wait_mode == "specific" else "ANY key"
        time_limit = f" (Timeout: {format_duration_ms(self.timeout_ms)})" if self.timeout_ms > 0 else ""
        out_var = f" -> {{{self.out_key_var}}}" if getattr(self, "out_key_var", "") else ""
        return f"Wait for {target}{time_limit}{out_var}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "wait_mode": self.wait_mode, "target_key": self.target_key,
            "timeout_ms": self.timeout_ms, "out_key_var": self.out_key_var,
            "out_success_var": self.out_success_var
        })
        return d

@dataclass
class CheckKeyStateAction(Action):
    action_type: str = "check_key_state"
    target_key: str = ""
    out_state_var: str = ""

    def get_description(self) -> str:
        return f"Is '{self.target_key}' pressed? -> {{{self.out_state_var}}}"

    def to_dict(self) -> dict:
        d = super().to_dict()
        d.update({
            "target_key": self.target_key, "out_state_var": self.out_state_var
        })
        return d
