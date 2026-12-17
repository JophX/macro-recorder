"""OCR engine and image preprocessing pipeline."""

import re
from typing import Optional
from PIL import Image, ImageEnhance, ImageFilter

try:
    import pytesseract
except ImportError:
    pytesseract = None

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None
    np = None

HSV_PRESETS = {
    'none': None,
    'white': ((0, 0, 180), (180, 50, 255)),
    'yellow': ((20, 100, 100), (40, 255, 255)),
    'cyan': ((85, 80, 120), (100, 255, 255)),
    'green': ((40, 80, 100), (80, 255, 255)),
    'orange': ((8, 120, 120), (22, 255, 255)),
    'gold': ((14, 110, 100), (26, 255, 255)),
    'red': ((0, 120, 100), (10, 255, 255)),
}

def set_tesseract_path(path: str):
    if pytesseract:
        pytesseract.pytesseract.tesseract_cmd = path

from core.settings_manager import SettingsManager

def get_tessdata_path():
    return SettingsManager.get("tessdata_path", r'C:\Program Files\Tesseract-OCR\tessdata')

set_tesseract_path(SettingsManager.get("tesseract_path", r'C:\Program Files\Tesseract-OCR\tesseract.exe'))

def preprocess_image(img: Image.Image, aggressive: bool = False, color_target: str = 'none') -> Image.Image:
    """Preprocess image for better OCR results."""
    if color_target != 'none' and cv2 is not None and np is not None:
        preset = None
        if color_target.startswith("custom:"):
            try:
                parts = color_target.split(":")[1].split(",")
                if len(parts) == 6:
                    hmin, smin, vmin, hmax, smax, vmax = map(int, parts)
                    preset = ((hmin, smin, vmin), (hmax, smax, vmax))
            except Exception as e:
                print(f"Error parsing custom HSV mask: {e}")
        else:
            preset = HSV_PRESETS.get(color_target)

        if preset:
            arr = np.array(img.convert('RGB'))
            hsv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV)
            lo, hi = (np.array(x, dtype=np.uint8) for x in preset)
            mask = cv2.inRange(hsv, lo, hi)
            gray = cv2.bitwise_and(arr, arr, mask=mask)
            gray = cv2.cvtColor(gray, cv2.COLOR_BGR2GRAY)
            img = Image.fromarray(gray)
        else:
            img = img.convert('L')
    else:
        img = img.convert('L')
        
    # Upscale 2x
    img = img.resize((img.width * 2, img.height * 2), Image.LANCZOS)
    # Contrast 2.5x
    img = ImageEnhance.Contrast(img).enhance(2.5)
    # Sharpen
    img = img.filter(ImageFilter.SHARPEN)
    
    # Binarize
    if aggressive:
        img = img.point(lambda p: 255 if p > 140 else 0)
        
    return img

def run_ocr_with_coords(pil_img: Image.Image, scan_mode: str = 'MultiList', target_text: str = "", match_type: str = "contains") -> tuple[str, int, int]:
    """Run Tesseract OCR, optionally returning the coordinates of a specific word."""
    if pytesseract is None:
        raise RuntimeError("pytesseract library is not installed! Please run: pip install pytesseract")
        
    import os
    if not os.path.exists(pytesseract.pytesseract.tesseract_cmd):
        raise RuntimeError(f"Tesseract executable not found at: {pytesseract.pytesseract.tesseract_cmd}\nPlease install Tesseract-OCR for Windows.")
        
    try:
        os.environ['TESSDATA_PREFIX'] = get_tessdata_path()
        cfg = '--psm 6'
        if scan_mode == 'Numbers':
            cfg = '--psm 7 -c tessedit_char_whitelist=0123456789,. KMBTQSPONDUVGkmbq'
        elif scan_mode == 'Text':
            cfg = '--psm 7'
            
        if not target_text:
            return pytesseract.image_to_string(pil_img, config=cfg).strip(), -1, -1
            
        from pytesseract import Output
        data = pytesseract.image_to_data(pil_img, config=cfg, output_type=Output.DICT)
        full_text_parts = []
        match_x, match_y = -1, -1
        target_lower = target_text.lower()
        
        for i in range(len(data['text'])):
            word = data['text'][i].strip()
            if word:
                full_text_parts.append(word)
                if match_x == -1:
                    is_match = False
                    if match_type == "exact":
                        is_match = (target_lower == word.lower())
                    elif match_type == "regex":
                        is_match = bool(re.search(target_text, word))
                    else: # contains
                        is_match = (target_lower in word.lower())
                        
                    if is_match:
                        # Center of the bounding box
                        match_x = data['left'][i] + (data['width'][i] // 2)
                        match_y = data['top'][i] + (data['height'][i] // 2)
                    
        return " ".join(full_text_parts), match_x, match_y
    except Exception as e:
        raise RuntimeError(f"Tesseract OCR failed during execution:\n{e}")

def run_ocr(pil_img: Image.Image, scan_mode: str = 'MultiList') -> str:
    """Run Tesseract OCR on a PIL image with the specified scan mode."""
    text, _, _ = run_ocr_with_coords(pil_img, scan_mode, "")
    return text
