"""Data models for background triggers."""

from dataclasses import dataclass
import uuid

@dataclass
class TriggerConfig:
    id: str = ""
    name: str = "New Trigger"
    enabled: bool = True
    
    # Condition
    condition_type: str = "image"  # image, pixel, ocr
    window_title: str = ""
    crop_x: int = 0
    crop_y: int = 0
    crop_w: int = 0
    crop_h: int = 0
    
    # Target
    target_data: str = ""  # base64 for image, hex color for pixel, text for ocr
    threshold: float = 0.8  # for image
    tolerance: int = 10     # for pixel
    
    # Timing
    frequency_sec: float = 1.0
    cooldown_sec: float = 30.0
    
    # What to do when triggered
    action_type: str = "goto_label" # goto_label, beep
    action_target: str = ""

    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())

    def to_dict(self):
        return self.__dict__.copy()

    @classmethod
    def from_dict(cls, d):
        valid = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**valid)
