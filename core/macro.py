"""Macro container — holds a list of actions and metadata."""

from dataclasses import dataclass, field
from typing import List, Optional
import time
import json

from core.actions import Action
from core.triggers import TriggerConfig


@dataclass
class MacroMetadata:
    """Metadata about a macro file."""
    name: str = "Untitled"
    created: float = 0.0
    modified: float = 0.0
    description: str = ""

    def __post_init__(self):
        now = time.time()
        if self.created == 0.0:
            self.created = now
        if self.modified == 0.0:
            self.modified = now


class Macro:
    """A macro — an ordered list of actions with metadata and playback settings."""

    def __init__(self):
        self.metadata = MacroMetadata()
        self.actions: List[Action] = []
        self.triggers: List[TriggerConfig] = []
        self.playback_speed: float = 1.0
        self.repetitions: int = 1
        self.mouse_path_mode: str = "recorded"

    def add_action(self, action: Action, index: Optional[int] = None):
        if index is not None:
            self.actions.insert(index, action)
        else:
            self.actions.append(action)
        self.metadata.modified = time.time()

    def remove_action(self, index: int):
        if 0 <= index < len(self.actions):
            self.actions.pop(index)
            self.metadata.modified = time.time()

    def move_action(self, from_idx: int, to_idx: int):
        if from_idx == to_idx:
            return
        action = self.actions.pop(from_idx)
        self.actions.insert(to_idx, action)
        self.metadata.modified = time.time()

    def clear(self):
        self.actions.clear()
        self.metadata.modified = time.time()

    def get_duration(self) -> float:
        """Estimate total duration of the macro in seconds."""
        if not self.actions:
            return 0.0
        first_ts = self.actions[0].timestamp
        last_ts = self.actions[-1].timestamp
        return last_ts - first_ts

    def to_dict(self) -> dict:
        return {
            "metadata": {
                "name": self.metadata.name,
                "created": self.metadata.created,
                "modified": self.metadata.modified,
                "description": self.metadata.description,
            },
            "playback": {
                "speed": self.playback_speed,
                "repetitions": self.repetitions,
                "mouse_path_mode": self.mouse_path_mode,
            },
            "actions": [a.to_dict() for a in self.actions],
            "triggers": [t.to_dict() for t in self.triggers],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Macro":
        macro = cls()
        meta = data.get("metadata", {})
        macro.metadata = MacroMetadata(
            name=meta.get("name", "Untitled"),
            created=meta.get("created", 0.0),
            modified=meta.get("modified", 0.0),
            description=meta.get("description", ""),
        )
        pb = data.get("playback", {})
        macro.playback_speed = pb.get("speed", 1.0)
        macro.repetitions = pb.get("repetitions", 1)
        macro.mouse_path_mode = pb.get("mouse_path_mode", "direct")
        macro.actions = [Action.from_dict(a) for a in data.get("actions", [])]
        macro.triggers = [TriggerConfig.from_dict(t) for t in data.get("triggers", [])]
        return macro

    def save_to_file(self, path: str):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    @classmethod
    def load_from_file(cls, path: str) -> "Macro":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)
