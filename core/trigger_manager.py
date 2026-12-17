"""Background trigger manager engine."""

import time
import threading
from PySide6.QtCore import QObject, Signal
from core.triggers import TriggerConfig
from core.image_finder import capture_window, run_template_match, run_pixel_match
from core.ocr_engine import preprocess_image, run_ocr

class TriggerManager(QObject):
    # Emits the TriggerConfig when fired so the Player knows what to do
    trigger_fired = Signal(object) 
    log_message = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._triggers = []
        self._running = False
        self._threads = []
        self._last_fired = {}  # trigger_id -> timestamp

    def set_triggers(self, triggers: list[TriggerConfig]):
        self._triggers = triggers

    def start(self):
        if self._running: 
            return
            
        self._running = True
        self._threads = []
        self._last_fired.clear()
        
        active_triggers = [t for t in self._triggers if t.enabled]
        if not active_triggers:
            return

        self.log_message.emit(f"[Triggers] Starting {len(active_triggers)} background monitor(s)...", "info")
        
        for t in active_triggers:
            thread = threading.Thread(target=self._monitor_loop, args=(t,), daemon=True)
            thread.start()
            self._threads.append(thread)

    def stop(self):
        if self._running:
            self.log_message.emit("[Triggers] Stopping background monitors...", "info")
        self._running = False

    def _monitor_loop(self, config: TriggerConfig):
        while self._running:
            start_time = time.perf_counter()
            
            # 1. Check Cooldown
            last_time = self._last_fired.get(config.id, 0.0)
            if time.time() - last_time > config.cooldown_sec:
                
                # 2. Check Condition
                triggered = self._check_condition(config)
                
                if triggered:
                    self._last_fired[config.id] = time.time()
                    self.log_message.emit(f"[Triggers] 🔥 Fired: '{config.name}'!", "success")
                    self.trigger_fired.emit(config)

            # 3. Sleep until the next frequency tick
            elapsed = time.perf_counter() - start_time
            sleep_time = max(0.05, config.frequency_sec - elapsed)
            
            # Break sleep into chunks so it can be stopped instantly
            end_sleep = time.perf_counter() + sleep_time
            while self._running and time.perf_counter() < end_sleep:
                time.sleep(0.05)

    def _check_condition(self, config: TriggerConfig) -> bool:
        try:
            img = capture_window(config.window_title, "gdi")
            if not img: 
                return False

            if config.crop_w > 0 and config.crop_h > 0:
                img = img.crop((config.crop_x, config.crop_y, 
                                config.crop_x + config.crop_w, 
                                config.crop_y + config.crop_h))

            if config.condition_type == "image":
                found, _, _ = run_template_match(img, config.target_data, config.threshold)
                return found
                
            elif config.condition_type == "pixel":
                found, _ = run_pixel_match(img, config.target_data, config.tolerance)
                return found
                
            elif config.condition_type == "ocr":
                proc = preprocess_image(img, aggressive=True)
                text = run_ocr(proc).lower()
                target = config.target_data.lower()
                return target in text

        except Exception as e:
            self.log_message.emit(f"[Triggers] Error in '{config.name}': {e}", "error")
            return False
            
        return False
