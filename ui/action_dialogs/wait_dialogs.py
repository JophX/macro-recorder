"""Dialogs for configuring wait actions."""

from PySide6.QtWidgets import QFormLayout
from ui.action_dialogs.base_dialog import BaseActionDialog
from ui.action_dialogs.time_widgets import DurationInput
from core.actions import WaitAction


class WaitDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Wait Time")

        form = QFormLayout()
        
        self.duration_input = DurationInput(
            initial_ms=1000,
            show_hours=True,
            existing_vars=existing_vars,
            min_ms=0,
            max_ms=86400000  # 24 hours max
        )
        form.addRow("Duration:", self.duration_input)

        self.content_layout.addLayout(form)

    def load_action(self, action: WaitAction):
        super().load_action(action)
        self.duration_input.set_value(str(action.duration_ms))

    def save_action(self, action: WaitAction):
        super().save_action(action)
        action.duration_ms = self.duration_input.value()
