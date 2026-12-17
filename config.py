"""Application-wide constants and default settings."""

import os
import json

APP_NAME = "Macro Recorder"
APP_VERSION = "1.0.0"
APP_AUTHOR = "MacroRecorder"

# Default window geometry
DEFAULT_WINDOW_WIDTH = 1100
DEFAULT_WINDOW_HEIGHT = 700
MIN_WINDOW_WIDTH = 800
MIN_WINDOW_HEIGHT = 500

# Default hotkeys
DEFAULT_HOTKEYS = {
    "record": "Ctrl+Shift+R",
    "stop": "Ctrl+Shift+S",
    "play": "Ctrl+Shift+P",
    "pause": "Ctrl+Shift+P",
}

# Recording defaults
DEFAULT_RECORDING = {
    "record_mouse_paths": True,
    "min_mouse_movement": 5,        # pixels
    "mouse_sensitivity": 50,        # 0-100
    "record_keyboard": True,
    "consolidate_mouse_moves": True,
    "capture_window_focus": True,
}

# Playback defaults
DEFAULT_PLAYBACK = {
    "speed": 1.0,                   # multiplier
    "repetitions": 1,
    "mouse_path_mode": "recorded",  # recorded, direct, smooth, linear
    "filter_mouse_moves": False,
    "filter_keyboard": False,
    "filter_waits": False,
    "post_playback": "nothing",     # nothing, shutdown, standby, restart, lock, logout
}

# UI defaults
DEFAULT_UI = {
    "dark_mode": True,
    "show_line_numbers": True,
    "show_overlays": True,
    "stay_on_top": False,
    "font_size": 10,
    "minimize_to_tray": True,
}

# File paths
def get_config_dir():
    """Get the configuration directory, creating it if needed."""
    config_dir = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), APP_AUTHOR)
    os.makedirs(config_dir, exist_ok=True)
    return config_dir

def get_settings_path():
    return os.path.join(get_config_dir(), "settings.json")

def get_recent_files_path():
    return os.path.join(get_config_dir(), "recent_files.json")

# Macro file extension
MACRO_FILE_EXTENSION = ".mrj"  # Macro Recorder JSON
MACRO_FILE_FILTER = f"Macro Files (*{MACRO_FILE_EXTENSION});;All Files (*.*)"

# Action type identifiers
class ActionType:
    MOUSE_CLICK = "mouse_click"
    MOUSE_MOVE = "mouse_move"
    MOUSE_SCROLL = "mouse_scroll"
    KEY_PRESS = "key_press"
    HOTKEY = "hotkey"
    TEXT_OUTPUT = "text_output"
    WAIT_TIME = "wait_time"
    WAIT_UNTIL_TIME = "wait_until_time"
    WAIT_HOTKEY = "wait_hotkey"
    WAIT_TEXT_INPUT = "wait_text_input"
    WAIT_FILE = "wait_file"
    WAIT_PIXEL = "wait_pixel"
    WAIT_CHANGE = "wait_change"
    FIND_IMAGE = "find_image"
    FIND_TEXT = "find_text"
    CAPTURE_BITMAP = "capture_bitmap"
    CAPTURE_OCR = "capture_ocr"
    CAPTURE_BARCODE = "capture_barcode"
    CAPTURE_WEBPAGE = "capture_webpage"
    VARIABLE_SET = "variable_set"
    VARIABLE_CALC = "variable_calc"
    VARIABLE_SAVE = "variable_save"
    DATA_LIST = "data_list"
    WINDOW_FOCUS = "window_focus"
    EXECUTE_PROGRAM = "execute_program"
    EMBED_MACRO = "embed_macro"
    GOTO = "goto"
    REPEAT = "repeat"
    IF_THEN_ELSE = "if_then_else"
    NOTIFICATION = "notification"
    MESSAGE_BOX = "message_box"
    BEEP = "beep"
    BREAKPOINT = "breakpoint"
    GROUP = "group"
    COMMENT = "comment_action"
    STRING_OPERATION = "string_operation"

# Action type display info: (display_name, icon_name, category)
ACTION_INFO = {
    ActionType.MOUSE_CLICK:     ("Mouse Click",       "mouse_click",     "Mouse"),
    ActionType.MOUSE_MOVE:      ("Mouse Move",        "mouse_move",      "Mouse"),
    ActionType.MOUSE_SCROLL:    ("Scroll Wheel",      "mouse_scroll",    "Mouse"),
    ActionType.KEY_PRESS:       ("Key Press",         "key_press",       "Keyboard"),
    ActionType.HOTKEY:          ("Hotkey",            "hotkey",          "Keyboard"),
    ActionType.TEXT_OUTPUT:     ("Text Output",       "text_output",     "Keyboard"),
    ActionType.WAIT_TIME:       ("Wait Time",         "wait_time",       "Wait"),
    ActionType.WAIT_UNTIL_TIME: ("Wait Until Time",   "wait_until",      "Wait"),
    ActionType.WAIT_HOTKEY:     ("Wait for Hotkey",   "wait_hotkey",     "Wait"),
    ActionType.WAIT_TEXT_INPUT: ("Wait for Text",     "wait_text",       "Wait"),
    ActionType.WAIT_FILE:       ("Wait for File",     "wait_file",       "Wait"),
    ActionType.WAIT_PIXEL:      ("Wait for Pixel",    "wait_pixel",      "Wait"),
    ActionType.WAIT_CHANGE:     ("Wait for Change",   "wait_change",     "Wait"),
    ActionType.FIND_IMAGE:      ("Find Image",        "find_image",      "Bitmap/OCR"),
    ActionType.FIND_TEXT:        ("Find Text (OCR)",   "find_text",       "Bitmap/OCR"),
    ActionType.CAPTURE_BITMAP:  ("Capture Screenshot", "capture_bitmap", "Capture"),
    ActionType.CAPTURE_OCR:     ("Capture Text (OCR)", "capture_ocr",   "Capture"),
    ActionType.VARIABLE_SET:    ("Set Variable",      "variable_set",    "Variables"),
    ActionType.VARIABLE_CALC:   ("Calculate",         "variable_calc",   "Variables"),
    ActionType.STRING_OPERATION: ("String Operation", "text_output", "Variables"),
    ActionType.WINDOW_FOCUS:    ("Window Focus",      "window_focus",    "Control"),
    ActionType.EXECUTE_PROGRAM: ("Execute Program",   "execute",         "Control"),
    ActionType.EMBED_MACRO:     ("Embed Macro",       "embed",           "Control"),
    ActionType.GOTO:            ("Goto",              "goto",            "Control"),
    ActionType.REPEAT:          ("Repeat",            "repeat",          "Control"),
    ActionType.IF_THEN_ELSE:    ("If-Then-Else",      "if_then",         "Control"),
    ActionType.NOTIFICATION:    ("Notification",      "notification",    "Debug"),
    ActionType.MESSAGE_BOX:     ("Message Box",       "message_box",     "Debug"),
    ActionType.BEEP:            ("Beep",              "beep",            "Debug"),
    ActionType.BREAKPOINT:      ("Breakpoint",        "breakpoint",      "Debug"),
    ActionType.GROUP:           ("Group",             "group",           "Control"),
    ActionType.COMMENT:         ("Comment",           "comment",         "Debug"),
    # Non-enum action types used by dataclass actions directly
    "find_image":               ("Find Image",        "find_image",      "Bitmap/OCR"),
    "ocr":                      ("OCR Scan",          "ocr",             "Bitmap/OCR"),
    "find_pixel":               ("Find Pixel",        "find_pixel",      "Bitmap/OCR"),
    "variable_set":             ("Set Variable",      "variable_set",    "Variables"),
    "string_operation":         ("String Operation",  "string_op",       "Variables"),
    "if_condition":             ("If Condition",      "if_condition",    "Control"),
    "end_if":                   ("End If",            "end_if",          "Control"),
    "goto":                     ("Goto",              "goto",            "Control"),
    "label":                    ("Label",             "label",           "Control"),
    "group_start":              ("Group Start",       "group",           "Control"),
    "group_end":                ("Group End",         "group",           "Control"),
    "loop_start":               ("Loop Start",        "loop",            "Control"),
    "loop_end":                 ("Loop End",          "loop",            "Control"),
    "check_key_state":          ("Check Key State",   "check_key",       "Keyboard"),
    "beep":                     ("Beep",              "beep",            "Debug"),
}

# ── Centralized System Variable Definitions ────────────────────────────────
# Single source of truth. Every UI/player component must import from here.
# Values: variable_type string used by the type system.
SYSTEM_VARIABLES = {
    "SYSTEM_TIME":      "time",     # Seconds since midnight (0-86399), e.g. 14:00 = 50400
    "SYSTEM_TIMESTAMP": "number",   # Raw epoch seconds (for advanced math / unique IDs)
    "SYSTEM_DATE":      "text",     # "YYYY-MM-DD"
    "SYSTEM_HOUR":      "number",   # 0-23
    "SYSTEM_MINUTE":    "number",   # 0-59
    "SYSTEM_SECOND":    "number",   # 0-59
    "LOOP_COUNT":       "number",   # Current repetition (1-based)
    "ELAPSED_TIME":     "number",   # Seconds since macro start (float)
    "ELAPSED_MS":       "number",   # Milliseconds since macro start (int)
}
