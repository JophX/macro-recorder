"""Image finding and window capture utilities using OpenCV and Win32."""

import base64
import io
import time
from typing import Tuple, Optional
import ctypes

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None
    np = None

try:
    import win32gui
    import win32ui
    import win32con
    import win32api
except ImportError:
    win32gui = None

from PIL import Image

_dxcam_camera = None

def _init_dxgi():
    global _dxcam_camera
    if _dxcam_camera is not None: return True
    try:
        import dxcam
        _dxcam_camera = dxcam.create(output_color='RGB')
        return True
    except ImportError:
        pass
    try:
        import bettercam
        _dxcam_camera = bettercam.create(output_color='RGB')
        return True
    except ImportError:
        return False

def _find_hwnd(title_sub: str) -> Optional[int]:
    """Find a window handle by matching its title.
    
    Priority levels:
    1. Exact match (case-sensitive)
    2. Exact match (case-insensitive)
    3. Substring match (top-most in Z-order)
    """
    if not win32gui or not title_sub:
        return None
        
    visible_windows = []
    def cb(h, _):
        if win32gui.IsWindowVisible(h):
            visible_windows.append((h, win32gui.GetWindowText(h)))
        return True
    win32gui.EnumWindows(cb, None)

    # 1. Search for an exact, case-sensitive match first
    for h, title in visible_windows:
        if title == title_sub:
            return h

    # 2. Search for an exact, case-insensitive match next
    for h, title in visible_windows:
        if title.lower() == title_sub.lower():
            return h

    # 3. Fall back to substring matching (returning the top-most matched in Z-order)
    for h, title in visible_windows:
        if title_sub.lower() in title.lower():
            return h

    return None

def _capture_gdi(hwnd: int) -> Optional[Image.Image]:
    """Capture a window using GDI (PrintWindow), works in background."""
    if not win32gui: return None
    
    l, t, r, b = win32gui.GetWindowRect(hwnd)
    w, h = r - l, b - t
    if w <= 0 or h <= 0: return None
    
    hdc = win32gui.GetWindowDC(hwnd)
    mdc = win32ui.CreateDCFromHandle(hdc)
    cdc = mdc.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(mdc, w, h)
    cdc.SelectObject(bmp)
    
    # PW_RENDERFULLCONTENT = 2
    ctypes.windll.user32.PrintWindow(hwnd, cdc.GetSafeHdc(), 2)
    
    info = bmp.GetInfo()
    bits = bmp.GetBitmapBits(True)
    img = Image.frombuffer('RGB', (info['bmWidth'], info['bmHeight']),
                           bits, 'raw', 'BGRX', 0, 1)
                           
    win32gui.DeleteObject(bmp.GetHandle())
    cdc.DeleteDC()
    mdc.DeleteDC()
    win32gui.ReleaseDC(hwnd, hdc)
    return img

def _capture_dxgi(hwnd: int) -> Optional[Image.Image]:
    """Capture a window using DXGI (requires window to be foreground/visible)."""
    global _dxcam_camera
    if not win32gui or _dxcam_camera is None: return None
    
    l, t, r, b = win32gui.GetWindowRect(hwnd)
    if r - l <= 0 or b - t <= 0: return None
    
    try:
        frame = _dxcam_camera.grab(region=(l, t, r, b))
        return Image.fromarray(frame) if frame is not None else None
    except Exception:
        return None

def capture_window(title_sub: str, backend: str = 'gdi') -> Optional[Image.Image]:
    """Capture a screenshot of a specific window, or the whole screen if empty."""
    if not title_sub:
        from PIL import ImageGrab
        return ImageGrab.grab(all_screens=True)
        
    hwnd = _find_hwnd(title_sub)
    if not hwnd: return None
    
    if backend == 'dxgi':
        _init_dxgi()
        return _capture_dxgi(hwnd)
    if backend == 'auto':
        if _init_dxgi():
            img = _capture_dxgi(hwnd)
            if img is not None: return img
    return _capture_gdi(hwnd)

def b64_to_pil(b64_str: str) -> Optional[Image.Image]:
    """Decode a base64 PNG string to a PIL Image."""
    try:
        data = base64.b64decode(b64_str)
        return Image.open(io.BytesIO(data)).convert('RGB')
    except Exception:
        return None

def run_template_match(search_img: Image.Image, tmpl_b64: str, threshold: float = 0.80) -> Tuple[bool, float, Optional[Tuple[int, int]]]:
    """
    Search for a template image inside a larger image.
    Returns (found, confidence, (center_x, center_y))
    """
    if cv2 is None or np is None:
        raise RuntimeError("OpenCV/NumPy is not installed! Image finding requires these libraries.\nPlease run: pip install opencv-python-headless")
        
    if not tmpl_b64:
        return False, 0.0, None
        
    try:
        tmpl_pil = b64_to_pil(tmpl_b64)
        if tmpl_pil is None:
            return False, 0.0, None
            
        search_np = np.array(search_img.convert('L'))
        tmpl_np = np.array(tmpl_pil.convert('L'))
        
        # Template must be smaller than search image
        if tmpl_np.shape[0] > search_np.shape[0] or tmpl_np.shape[1] > search_np.shape[1]:
            return False, 0.0, None
            
        result = cv2.matchTemplate(search_np, tmpl_np, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        
        if max_val >= threshold:
            cx = max_loc[0] + tmpl_np.shape[1] // 2
            cy = max_loc[1] + tmpl_np.shape[0] // 2
            return True, float(max_val), (cx, cy)
            
        return False, float(max_val), None
    except Exception:
        return False, 0.0, None

def send_background_click(title_sub: str, x: int, y: int, button: str = 'left', double: bool = False):
    """Send a click directly to a background window via Win32 API."""
    hwnd = _find_hwnd(title_sub)
    if not hwnd or not win32gui: return
    
    # x,y are relative to the client area
    # Convert window coords to client coords
    # But since we capture the Window Rect, the coordinates might be relative to the Window Rect, not Client Rect.
    # We will assume x, y are relative to the top-left of the Window Rect.
    
    # We construct lParam using x, y
    lparam = win32api.MAKELONG(x, y)
    
    if button == 'left':
        down = win32con.WM_LBUTTONDOWN
        up = win32con.WM_LBUTTONUP
    elif button == 'right':
        down = win32con.WM_RBUTTONDOWN
        up = win32con.WM_RBUTTONUP
    else:
        return
        
    win32api.SendMessage(hwnd, down, 1, lparam)
    time.sleep(0.05)
    win32api.SendMessage(hwnd, up, 0, lparam)
    
    if double:
        time.sleep(0.05)
        win32api.SendMessage(hwnd, down, 1, lparam)
        time.sleep(0.05)
        win32api.SendMessage(hwnd, up, 0, lparam)

def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """Convert hex color #RRGGBB to RGB tuple."""
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

def run_pixel_match(search_img: Image.Image, target_hex: str, tolerance: int = 0) -> Tuple[bool, Optional[Tuple[int, int]]]:
    """
    Check if any pixel in the search image matches the target color within the tolerance.
    Returns (found, (x, y) of first match)
    """
    if np is None:
        raise RuntimeError("NumPy is not installed! Pixel finding requires it.\nPlease run: pip install numpy")
        
    if not target_hex:
        return False, None
        
    try:
        target_rgb = hex_to_rgb(target_hex)
        img_np = np.array(search_img.convert('RGB'))
        
        # Calculate Euclidean distance for all pixels
        # diff = img_np - target_rgb
        # dist = np.sqrt(np.sum(diff**2, axis=-1))
        # Or faster: max absolute difference per channel (Chebyshev distance)
        # Using Chebyshev distance is usually more intuitive for color tolerance
        diff = np.abs(img_np.astype(int) - np.array(target_rgb).astype(int))
        max_diff = np.max(diff, axis=-1)
        
        matches = np.argwhere(max_diff <= tolerance)
        if len(matches) > 0:
            return True, (int(matches[0][1]), int(matches[0][0]))
        return False, None
    except Exception:
        return False, None
