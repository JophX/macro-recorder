"""Global settings persistence."""

import os
import json
from config import get_settings_path

DEFAULT_SETTINGS = {
    "tesseract_path": r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    "tessdata_path": r"C:\Program Files\Tesseract-OCR\tessdata",
    "default_capture_mode": "gdi"
}

class SettingsManager:
    _settings = None

    @classmethod
    def load(cls) -> dict:
        if cls._settings is None:
            path = get_settings_path()
            if os.path.exists(path):
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        cls._settings = {**DEFAULT_SETTINGS, **data}
                except Exception:
                    cls._settings = DEFAULT_SETTINGS.copy()
            else:
                cls._settings = DEFAULT_SETTINGS.copy()
        return cls._settings

    @classmethod
    def save(cls, new_settings: dict):
        cls._settings = new_settings
        path = get_settings_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(cls._settings, f, indent=4)
        except Exception as e:
            print(f"Failed to save settings: {e}")

    @classmethod
    def get(cls, key: str, default=None):
        return cls.load().get(key, default)
