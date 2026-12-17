"""Global hotkey management."""

import keyboard
from PySide6.QtCore import QObject, Signal


class HotkeyManager(QObject):
    """Manages global hotkeys using the 'keyboard' library."""

    # Signals to communicate with the GUI thread
    record_pressed = Signal()
    stop_pressed = Signal()
    play_pressed = Signal()
    pause_pressed = Signal()
    step_pressed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hotkeys = {}

    def setup_default_hotkeys(self):
        """Set up the default hotkeys."""
        self.register_hotkey("Ctrl+Shift+R", self.record_pressed.emit)
        self.register_hotkey("Ctrl+Shift+S", self.stop_pressed.emit)
        self.register_hotkey("Ctrl+Shift+P", self.play_pressed.emit)
        self.register_hotkey("Ctrl+Shift+D", self.step_pressed.emit)

    def register_hotkey(self, hotkey: str, callback):
        """Register a global hotkey."""
        try:
            if hotkey in self._hotkeys:
                self.unregister_hotkey(hotkey)

            hook = keyboard.add_hotkey(hotkey, callback, suppress=False)
            self._hotkeys[hotkey] = hook
            return True
        except Exception as e:
            print(f"Failed to register hotkey {hotkey}: {e}")
            return False

    def unregister_hotkey(self, hotkey: str):
        """Unregister a specific hotkey."""
        if hotkey in self._hotkeys:
            try:
                keyboard.remove_hotkey(self._hotkeys[hotkey])
                del self._hotkeys[hotkey]
            except Exception as e:
                print(f"Failed to unregister hotkey {hotkey}: {e}")

    def cleanup(self):
        """Remove all hotkeys."""
        keyboard.unhook_all()
        self._hotkeys.clear()
