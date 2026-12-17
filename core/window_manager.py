"""Window manager — get/set active window info using Win32 API."""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from typing import Optional

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


@dataclass
class WindowInfo:
    """Information about a window."""
    hwnd: int = 0
    title: str = ""
    class_name: str = ""
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0


def get_foreground_window() -> Optional[WindowInfo]:
    """Get info about the currently focused window."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None

    # Get title
    length = user32.GetWindowTextLengthW(hwnd)
    if length > 0:
        buff = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buff, length + 1)
        title = buff.value
    else:
        title = ""

    # Get class name
    class_buff = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, class_buff, 256)
    class_name = class_buff.value

    # Get position and size
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    x = rect.left
    y = rect.top
    width = rect.right - rect.left
    height = rect.bottom - rect.top

    return WindowInfo(
        hwnd=hwnd, title=title, class_name=class_name,
        x=x, y=y, width=width, height=height
    )


def set_foreground_window(title: str = "", class_name: str = "", hwnd: int = 0) -> bool:
    """Bring a window to the foreground by title, class name, or hwnd."""
    target_hwnd = hwnd

    if not target_hwnd and title:
        target_hwnd = user32.FindWindowW(None, title)
        if not target_hwnd:
            from core.image_finder import _find_hwnd
            target_hwnd = _find_hwnd(title)

    if not target_hwnd and class_name:
        target_hwnd = user32.FindWindowW(class_name, None)

    if not target_hwnd:
        return False

    # Show window if minimized
    user32.ShowWindow(target_hwnd, 9)  # SW_RESTORE
    # Set foreground
    user32.SetForegroundWindow(target_hwnd)
    return True


def set_window_position(hwnd: int, x: int, y: int, width: int, height: int) -> bool:
    """Move and resize a window."""
    SWP_NOZORDER = 0x0004
    SWP_SHOWWINDOW = 0x0040
    return bool(user32.SetWindowPos(hwnd, 0, x, y, width, height, SWP_NOZORDER | SWP_SHOWWINDOW))


def is_our_window(hwnd: int, our_title: str = "Macro Recorder") -> bool:
    """Check if a window handle belongs to our application."""
    length = user32.GetWindowTextLengthW(hwnd)
    if length > 0:
        buff = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buff, length + 1)
        return our_title in buff.value
    return False

def get_open_windows() -> list[str]:
    """Get a list of all visible windows with a title."""
    def enum_cb(hwnd, results):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buff = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buff, length + 1)
                title = buff.value
                if title not in results:
                    results.append(title)
        return True
    
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, ctypes.py_object)
    results = []
    user32.EnumWindows(WNDENUMPROC(enum_cb), ctypes.py_object(results))
    return sorted(results)
