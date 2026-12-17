import time
from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import Qt, QRect, QPoint, QTimer
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QFont, QPolygon, QLinearGradient

from ui.theme import Colors
from core.actions import (
    MouseClickAction, MouseMoveAction, ScrollAction, KeyPressAction,
    TextAction, WaitAction, WindowFocusAction, FindImageAction,
    OCRAction, FindPixelAction, VariableAction
)

class ActionVisualizerOverlay(QWidget):
    """
    A fullscreen stay-on-top click-through HUD overlay that visualizes 
    recorded macro actions exactly where they occur on the screen.
    """

    def __init__(self, parent=None):
        # Window stays on top, tool window (no taskbar icon), and transparent to mouse clicks!
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | 
            Qt.WindowType.WindowStaysOnTopHint | 
            Qt.WindowType.Tool | 
            Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        self.action = None
        self.step_num = 0
        self.prev_action = None
        
        # Animating properties
        self.opacity = 0.0
        self.pulse_phase = 0.0
        self.start_time = 0.0
        self.fading_out = False
        
        # Redraw timer for pulsing visuals (60 fps)
        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._on_tick)
        
    def show_action(self, action, step_num, prev_action=None):
        self.action = action
        self.step_num = step_num
        self.prev_action = prev_action
        
        # Match the virtual screen geometry dynamically (multi-monitor safe!)
        screen_geo = QApplication.primaryScreen().virtualGeometry()
        self.setGeometry(screen_geo)
        
        # Reset visual animation states
        self.opacity = 0.0
        self.pulse_phase = 0.0
        self.start_time = time.time()
        self.fading_out = False
        self.show()
        self.raise_()
        
        if not self.timer.isActive():
            self.timer.start()

    def hide_overlay(self):
        self.action = None
        self.step_num = 0
        self.prev_action = None
        self.hide()
        self.timer.stop()

    def _on_tick(self):
        # Check if 2 seconds have passed since start
        if not self.fading_out and time.time() - self.start_time >= 2.0:
            self.fading_out = True
            
        # Update animations
        if self.fading_out:
            self.opacity = max(0.0, self.opacity - 0.05) # Graceful fade-out
            if self.opacity <= 0.0:
                self.hide_overlay()
                return
        else:
            if self.opacity < 1.0:
                self.opacity = min(1.0, self.opacity + 0.15) # Quick fade-in
        
        self.pulse_phase += 0.08
        if self.pulse_phase > 6.28:
            self.pulse_phase = 0.0
            
        self.update()

    def paintEvent(self, event):
        if not self.action:
            return
            
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(self.opacity)
        
        # Calculate active screen window offset (if action targets a specific window)
        win_offset_x, win_offset_y = 0, 0
        window_title = getattr(self.action, "window_title", None)
        if window_title:
            import win32gui
            from core.image_finder import _find_hwnd
            hwnd = _find_hwnd(window_title)
            if hwnd:
                try:
                    rect = win32gui.GetWindowRect(hwnd)
                    win_offset_x = rect[0]
                    win_offset_y = rect[1]
                except: pass

        # ── 1. Draw Selected Action Visuals based on Type ──
        if isinstance(self.action, MouseClickAction):
            self._draw_click_visuals(painter, win_offset_x, win_offset_y)
            
        elif isinstance(self.action, MouseMoveAction):
            self._draw_move_visuals(painter, win_offset_x, win_offset_y)
            
        elif isinstance(self.action, ScrollAction):
            self._draw_scroll_visuals(painter, win_offset_x, win_offset_y)
            
        elif isinstance(self.action, (KeyPressAction, TextAction)):
            self._draw_keyboard_visuals(painter)
            
        elif isinstance(self.action, (FindImageAction, OCRAction, FindPixelAction)):
            self._draw_vision_visuals(painter, win_offset_x, win_offset_y)
            
        elif isinstance(self.action, WaitAction):
            self._draw_wait_visuals(painter)

        # ── 2. Draw Vector Flight Line from Previous Action ──
        self._draw_flight_line(painter, win_offset_x, win_offset_y)

        # ── 3. Draw Beautiful Action HUD Banner (Top Center) ──
        self._draw_hud_banner(painter)
        
        painter.end()

    def _draw_hud_banner(self, painter):
        # Banner properties
        width = 480
        height = 42
        rect = self.rect()
        x = (rect.width() - width) // 2
        y = 25  # 25px offset from top
        
        # Linear Gradient background
        gradient = QLinearGradient(x, y, x + width, y + height)
        gradient.setColorAt(0.0, QColor(13, 17, 23, 230))
        gradient.setColorAt(1.0, QColor(22, 27, 34, 220))
        
        painter.setBrush(QBrush(gradient))
        painter.setPen(QPen(QColor(Colors.ACCENT_BLUE), 1.5, Qt.PenStyle.SolidLine))
        painter.drawRoundedRect(x, y, width, height, 8, 8)
        
        # Draw step pill tag
        step_w = 60
        step_rect = QRect(x + 10, y + 8, step_w, height - 16)
        painter.setBrush(QBrush(QColor(Colors.SELECTED_BG)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(step_rect, 4, 4)
        
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        painter.setPen(QColor(Colors.ACCENT_BLUE))
        painter.drawText(step_rect, Qt.AlignmentFlag.AlignCenter, f"STEP {self.step_num}")
        
        # Draw Human-readable action description
        desc_rect = QRect(x + 80, y, width - 90, height)
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Normal))
        painter.setPen(QColor(Colors.TEXT_PRIMARY))
        
        # Get elegant display text
        type_str = self.action.action_type.replace("_", " ").upper()
        desc = self.action.get_description()
        display_text = f"★ {type_str}: {desc}" if desc else f"★ {type_str}"
        if len(display_text) > 42:
            display_text = display_text[:40] + "..."
            
        painter.drawText(desc_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, display_text)

    def _draw_click_visuals(self, painter, win_x, win_y):
        try:
            x = int(float(self.action.x)) + win_x
            y = int(float(self.action.y)) + win_y
        except: return
        
        # Pulse radii (concentric growing rings)
        pulse = abs(self.pulse_phase % 3.14 - 1.57) # Oscillates between 0 and 1.57
        r1 = 14 + pulse * 10
        r2 = 6
        
        # Translucent green glow rings
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(Colors.ACCENT_GREEN), 2.5, Qt.PenStyle.SolidLine))
        painter.drawEllipse(QPoint(x, y), r1, r1)
        
        painter.setBrush(QBrush(QColor(Colors.ACCENT_GREEN)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPoint(x, y), r2, r2)
        
        # Outer dotted radar pulse
        painter.setPen(QPen(QColor(Colors.ACCENT_GREEN), 1, Qt.PenStyle.DashLine))
        painter.drawEllipse(QPoint(x, y), r1 + 10, r1 + 10)
        
        # Label indicator
        self._draw_label_tag(painter, x + 15, y - 25, f"MOUSE CLICK ({x}, {y})", Colors.ACCENT_GREEN)

    def _draw_move_visuals(self, painter, win_x, win_y):
        # 1. Path drawing (recorded high-fidelity mouse trails)
        if getattr(self.action, "path", None) and len(self.action.path) > 1:
            pen = QPen(QColor(Colors.ACCENT_CYAN), 2.5, Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            
            # Connect trail segment coordinates
            for i in range(len(self.action.path) - 1):
                pt1 = self.action.path[i]
                pt2 = self.action.path[i + 1]
                painter.drawLine(pt1[0] + win_x, pt1[1] + win_y, pt2[0] + win_x, pt2[1] + win_y)
                
            # Draw trail direction arrowheads along the path
            mid = len(self.action.path) // 2
            if mid > 0:
                p_start = self.action.path[mid - 1]
                p_end = self.action.path[mid]
                dx = p_end[0] - p_start[0]
                dy = p_end[1] - p_start[1]
                import math
                angle = math.atan2(dy, dx)
                
                arrow_x = p_end[0] + win_x
                arrow_y = p_end[1] + win_y
                
                # Draw small beautiful arrow head
                arrow_size = 10
                pt_arrow_1 = QPoint(
                    arrow_x - arrow_size * math.cos(angle - 0.4),
                    arrow_y - arrow_size * math.sin(angle - 0.4)
                )
                pt_arrow_2 = QPoint(
                    arrow_x - arrow_size * math.cos(angle + 0.4),
                    arrow_y - arrow_size * math.sin(angle + 0.4)
                )
                poly = QPolygon([QPoint(arrow_x, arrow_y), pt_arrow_1, pt_arrow_2])
                painter.setBrush(QBrush(QColor(Colors.ACCENT_CYAN)))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawPolygon(poly)
                
            # Draw start and end targets
            start_x, start_y = self.action.path[0][0] + win_x, self.action.path[0][1] + win_y
            end_x, end_y = self.action.path[-1][0] + win_x, self.action.path[-1][1] + win_y
            
            painter.setBrush(QBrush(QColor(Colors.ACCENT_CYAN)))
            painter.drawEllipse(QPoint(start_x, start_y), 4, 4)
            painter.drawEllipse(QPoint(end_x, end_y), 6, 6)
            
            self._draw_label_tag(painter, end_x + 15, end_y - 25, f"PATH END ({end_x}, {end_y})", Colors.ACCENT_CYAN)
            
        else:
            # Simple X, Y movement drawing
            try:
                x = int(float(self.action.x)) + win_x
                y = int(float(self.action.y)) + win_y
            except: return
            
            r = 10 + abs(self.pulse_phase % 3.14 - 1.57) * 4
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(Colors.ACCENT_CYAN), 2, Qt.PenStyle.SolidLine))
            painter.drawEllipse(QPoint(x, y), r, r)
            painter.drawEllipse(QPoint(x, y), 3, 3)
            
            self._draw_label_tag(painter, x + 15, y - 25, f"MOVE TO ({x}, {y})", Colors.ACCENT_CYAN)

    def _draw_scroll_visuals(self, painter, win_x, win_y):
        try:
            x = int(float(self.action.x)) + win_x
            y = int(float(self.action.y)) + win_y
            dy = int(float(self.action.dy))
        except: return
        
        r = 16
        painter.setBrush(QBrush(QColor(13, 17, 23, 200)))
        painter.setPen(QPen(QColor(Colors.ACCENT_ORANGE), 2))
        painter.drawEllipse(QPoint(x, y), r, r)
        
        # Scroll Arrow geometry
        painter.setBrush(QBrush(QColor(Colors.ACCENT_ORANGE)))
        painter.setPen(Qt.PenStyle.NoPen)
        
        arrow_y = y + (5 if dy < 0 else -5)
        offset = 5 if dy < 0 else -5
        
        poly = QPolygon([
            QPoint(x, arrow_y + offset),
            QPoint(x - 5, arrow_y),
            QPoint(x + 5, arrow_y)
        ])
        painter.drawPolygon(poly)
        
        self._draw_label_tag(painter, x + 18, y - 25, f"SCROLL (DY: {dy})", Colors.ACCENT_ORANGE)

    def _draw_keyboard_visuals(self, painter):
        # Keyboard visuals are drawn in the bottom center of the screen
        width = 380
        height = 60
        rect = self.rect()
        x = (rect.width() - width) // 2
        y = rect.height() - 110
        
        painter.setBrush(QBrush(QColor(13, 17, 23, 220)))
        painter.setPen(QPen(QColor(Colors.ACCENT_PURPLE), 1.5))
        painter.drawRoundedRect(x, y, width, height, 10, 10)
        
        # Draw Key tag label inside card
        tag = "TEXT INPUT" if isinstance(self.action, TextAction) else "KEY PRESS"
        tag_rect = QRect(x + 15, y + 15, 90, 30)
        painter.setBrush(QBrush(QColor(Colors.SELECTED_BG)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(tag_rect, 4, 4)
        
        painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        painter.setPen(QColor(Colors.ACCENT_PURPLE))
        painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, tag)
        
        # Draw text contents
        val_rect = QRect(x + 120, y, width - 135, height)
        painter.setFont(QFont("Consolas", 12, QFont.Weight.Bold))
        painter.setPen(QColor(Colors.TEXT_PRIMARY))
        
        text_val = self.action.text if isinstance(self.action, TextAction) else self.action.key
        if len(text_val) > 18:
            text_val = text_val[:16] + "..."
        painter.drawText(val_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"'{text_val}'")

    def _draw_vision_visuals(self, painter, win_x, win_y):
        crop_x = getattr(self.action, "crop_x", 0)
        crop_y = getattr(self.action, "crop_y", 0)
        crop_w = getattr(self.action, "crop_w", 0)
        crop_h = getattr(self.action, "crop_h", 0)
        
        if crop_w <= 0 or crop_h <= 0:
            return
            
        abs_x = crop_x + win_x
        abs_y = crop_y + win_y
        
        # 1. Bounding frame grid (draw double outline border)
        frame_pen = QPen(QColor(Colors.ACCENT_CYAN), 2, Qt.PenStyle.SolidLine)
        painter.setPen(frame_pen)
        
        fill_color = QColor(Colors.ACCENT_CYAN)
        fill_color.setAlpha(15)
        painter.setBrush(QBrush(fill_color)) # low alpha scan area fill
        painter.drawRect(abs_x, abs_y, crop_w, crop_h)
        
        # Draw grid lines inside scan area for cool futuristic matrix look
        grid_pen = QPen(QColor(Colors.ACCENT_CYAN), 1, Qt.PenStyle.DotLine)
        painter.setPen(grid_pen)
        div = 3
        for col in range(1, div):
            cx = abs_x + (crop_w * col) // div
            painter.drawLine(cx, abs_y, cx, abs_y + crop_h)
        for row in range(1, div):
            cy = abs_y + (crop_h * row) // div
            painter.drawLine(abs_x, cy, abs_x + crop_w, cy)
            
        # Draw scan tag label
        tag = self.action.action_type.replace("_", " ").upper()
        self._draw_label_tag(painter, abs_x, abs_y - 28, f"🔍 {tag} REGION", Colors.ACCENT_CYAN)

    def _draw_wait_visuals(self, painter):
        # Hourglass display
        width = 240
        height = 42
        rect = self.rect()
        x = (rect.width() - width) // 2
        y = rect.height() - 170
        
        painter.setBrush(QBrush(QColor(13, 17, 23, 210)))
        painter.setPen(QPen(QColor(Colors.ACCENT_ORANGE), 1.5))
        painter.drawRoundedRect(x, y, width, height, 6, 6)
        
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Normal))
        painter.setPen(QColor(Colors.TEXT_PRIMARY))
        
        duration = getattr(self.action, "duration_ms", "0")
        painter.drawText(QRect(x, y, width, height), Qt.AlignmentFlag.AlignCenter, f"⌛ WAIT FOR {duration} ms")

    def _draw_flight_line(self, painter, win_x, win_y):
        # Draws a gorgeous vector dash line from the previous action coordinate to the current coordinates!
        if not self.prev_action:
            return
            
        # Get start position
        start_x, start_y = None, None
        try:
            start_x = int(float(getattr(self.prev_action, "x", None)))
            start_y = int(float(getattr(self.prev_action, "y", None)))
        except:
            # If path exists, use the endpoint of the path
            path = getattr(self.prev_action, "path", None)
            if path:
                start_x, start_y = path[-1][0], path[-1][1]
                
        # Get end position
        end_x, end_y = None, None
        try:
            end_x = int(float(getattr(self.action, "x", None)))
            end_y = int(float(getattr(self.action, "y", None)))
        except:
            path = getattr(self.action, "path", None)
            if path:
                end_x, end_y = path[0][0], path[0][1]
                
        if start_x is None or start_y is None or end_x is None or end_y is None:
            return
            
        # Resolve offset offsets
        start_x += win_x
        start_y += win_y
        end_x += win_x
        end_y += win_y
        
        # Draw dotted indicator flight path line
        pen = QPen(QColor(230, 237, 243, 100), 1.5, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawLine(start_x, start_y, end_x, end_y)
        
        # Draw dot on previous point to close visual loop
        painter.setBrush(QBrush(QColor(Colors.TEXT_MUTED)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPoint(start_x, start_y), 3, 3)

    def _draw_label_tag(self, painter, x, y, text, hex_color):
        painter.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        metrics = painter.fontMetrics()
        w = metrics.horizontalAdvance(text) + 16
        h = 22
        
        tag_rect = QRect(x, y, w, h)
        painter.setBrush(QBrush(QColor(13, 17, 23, 220)))
        painter.setPen(QPen(QColor(hex_color), 1.2))
        painter.drawRoundedRect(tag_rect, 4, 4)
        
        painter.setPen(QColor(Colors.TEXT_PRIMARY))
        painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, text)
