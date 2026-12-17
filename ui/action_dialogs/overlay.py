import base64
import io
from PySide6.QtWidgets import (
    QDialog, QApplication, QVBoxLayout, QHBoxLayout, QPushButton, QWidget, QLabel,
    QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QMessageBox
)
from PySide6.QtCore import Qt, QRect, Signal, QPoint, QPointF, QRectF
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QPixmap, QImage,
    QWheelEvent, QMouseEvent
)


def pil_to_qpixmap(pil_img):
    """Convert PIL Image to QPixmap."""
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    qimg = QImage.fromData(buf.getvalue())
    return QPixmap.fromImage(qimg)


class RegionSelectorDialog(QDialog):
    """
    An advanced zoomable region selector dialog that displays a captured window image
    and allows the user to click and drag to select a region.
    - Scroll wheel: Zoom in and out.
    - Right-click drag: Pan the image.
    - Left-click drag: Draw the selection box.
    Returns coordinates relative to the image.
    """
    # Signal emitted when selection is complete: (x, y, w, h, base64_image)
    selection_complete = Signal(int, int, int, int, str)

    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Region - Left-Drag to select, Scroll to Zoom, Right-Drag to Pan")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        
        # Open in a very comfortable, large size adapting to screen resolution (85% of screen)
        screen = QApplication.primaryScreen().geometry()
        max_w = int(screen.width() * 0.85)
        max_h = int(screen.height() * 0.85)
        w = min(pixmap.width() + 40, max_w)
        h = min(pixmap.height() + 80, max_h)
        self.resize(w, h)
        
        self.pixmap = pixmap
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Build view & scene
        self.view = QGraphicsView()
        self.scene = QGraphicsScene(self)
        self.view.setScene(self.scene)
        
        self.pixmap_item = self.scene.addPixmap(self.pixmap)
        self.pixmap_item.setTransformationMode(Qt.TransformationMode.FastTransformation)
        self.view.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        
        # Add overlay pixmap for the selection rectangle
        self.overlay_pixmap = QPixmap(self.pixmap.size())
        self.overlay_pixmap.fill(Qt.GlobalColor.transparent)
        self.overlay_item = self.scene.addPixmap(self.overlay_pixmap)
        
        self.view.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setStyleSheet("background-color: #0a0a14; border: none;")

        layout.addWidget(self.view)
        
        # Info bar
        self.info_label = QLabel("Left-Click and drag to select a region box  |  Scroll to Zoom  |  Right-Drag to Pan")
        self.info_label.setStyleSheet("background-color: #1e1e2e; color: #cdd6f4; padding: 8px; font-family: Consolas; font-size: 10pt;")
        layout.addWidget(self.info_label)

        self.view.setMouseTracking(True)
        self.view.viewport().setMouseTracking(True)
        
        self.view.mouseMoveEvent = self.on_view_mouse_move
        self.view.wheelEvent = self.on_view_wheel
        self.view.mousePressEvent = self.on_view_mouse_press
        self.view.mouseReleaseEvent = self.on_view_mouse_release

        self._pan = False
        self._selecting = False
        self._pan_start = QPoint()
        self.start_scene_pos = QPointF()

    def on_view_mouse_move(self, event: QMouseEvent):
        scene_pos = self.view.mapToScene(event.position().toPoint())
        
        if self._pan:
            delta = event.position().toPoint() - self._pan_start
            self.view.horizontalScrollBar().setValue(self.view.horizontalScrollBar().value() - delta.x())
            self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().value() - delta.y())
            self._pan_start = event.position().toPoint()
            
        elif self._selecting:
            # Redraw selection rectangle
            self.overlay_pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(self.overlay_pixmap)
            # Ensure borders are aliased/crisp
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            
            rect = QRectF(self.start_scene_pos, scene_pos).normalized()
            
            pen = QPen(QColor(255, 0, 0)) # Red border
            pen.setWidth(2)
            painter.setPen(pen)
            painter.setBrush(QColor(255, 0, 0, 50)) # Semi-transparent red fill
            painter.drawRect(rect)
            painter.end()
            self.overlay_item.setPixmap(self.overlay_pixmap)
            
            self.info_label.setText(f"Selecting: {int(rect.width())}x{int(rect.height())} at ({int(rect.x())}, {int(rect.y())})")
            
        QGraphicsView.mouseMoveEvent(self.view, event)

    def on_view_wheel(self, event: QWheelEvent):
        zoom_in_factor = 1.25
        zoom_out_factor = 1 / zoom_in_factor
        zoom_factor = zoom_in_factor if event.angleDelta().y() > 0 else zoom_out_factor
        self.view.scale(zoom_factor, zoom_factor)

    def on_view_mouse_press(self, event: QMouseEvent):
        scene_pos = self.view.mapToScene(event.position().toPoint())
        
        if event.button() == Qt.MouseButton.LeftButton:
            self._selecting = True
            self.start_scene_pos = scene_pos
            self.overlay_pixmap.fill(Qt.GlobalColor.transparent)
            self.overlay_item.setPixmap(self.overlay_pixmap)
            
        elif event.button() == Qt.MouseButton.RightButton:
            self._pan = True
            self._pan_start = event.position().toPoint()
            self.view.setCursor(Qt.CursorShape.ClosedHandCursor)
            
        QGraphicsView.mousePressEvent(self.view, event)

    def on_view_mouse_release(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton and self._selecting:
            self._selecting = False
            scene_pos = self.view.mapToScene(event.position().toPoint())
            
            rect = QRectF(self.start_scene_pos, scene_pos).normalized().toRect()
            # Intersect with pixmap bounds to avoid out of bounds copy
            rect = rect.intersected(QRect(0, 0, self.pixmap.width(), self.pixmap.height()))
            
            if rect.width() <= 0: rect.setWidth(1)
            if rect.height() <= 0: rect.setHeight(1)
            
            # Convert cropped image to base64
            cropped = self.pixmap.copy(rect)
            buffer = cropped.toImage()
            from PySide6.QtCore import QByteArray, QBuffer, QIODevice
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            buffer.save(buf, "PNG")
            b64_str = ba.toBase64().data().decode()
            
            self.selection_complete.emit(rect.x(), rect.y(), rect.width(), rect.height(), b64_str)
            self.accept()
            
        elif event.button() == Qt.MouseButton.RightButton:
            self._pan = False
            self.view.setCursor(Qt.CursorShape.ArrowCursor)
            
        QGraphicsView.mouseReleaseEvent(self.view, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()

    def showEvent(self, event):
        super().showEvent(event)
        self.view.fitInView(self.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)


class PointSelectorDialog(QDialog):
    """
    A basic static dialog that displays a captured image and allows the user
    to click to select a single point.
    """
    point_selected = Signal(int, int)

    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Point - Click on the screen")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint)
        self.setFixedSize(pixmap.size())
        
        self.pixmap = pixmap
        self.setCursor(Qt.CursorShape.CrossCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.pixmap)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.point_selected.emit(event.pos().x(), event.pos().y())
            self.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self.reject()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()


class ZoomedPointSelectorDialog(QDialog):
    """
    An advanced picker that displays an image and allows the user to:
    - Scroll wheel: Zoom in and out.
    - Right-click drag: Pan the image.
    - Left-click: Pick the exact pixel and get its X, Y, and Color.
    """
    # Emits (x, y, color)
    point_selected = Signal(int, int, QColor)

    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Pixel - Scroll to Zoom, Right-Drag to Pan")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        
        # Open in a very comfortable, large size adapting to screen resolution (85% of screen)
        screen = QApplication.primaryScreen().geometry()
        max_w = int(screen.width() * 0.85)
        max_h = int(screen.height() * 0.85)
        w = min(pixmap.width() + 40, max_w)
        h = min(pixmap.height() + 80, max_h)
        self.resize(w, h)
        
        self.pixmap = pixmap
        self.image = pixmap.toImage()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Build view & scene
        self.view = QGraphicsView()
        self.scene = QGraphicsScene(self)
        self.view.setScene(self.scene)
        
        self.pixmap_item = self.scene.addPixmap(self.pixmap)
        # Ensure pixels remain sharp/blocky when zoomed in so the user can easily click a specific one
        self.pixmap_item.setTransformationMode(Qt.TransformationMode.FastTransformation)
        self.view.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        
        self.view.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setStyleSheet("background-color: #0a0a14; border: none;")

        layout.addWidget(self.view)
        
        # Info bar
        self.info_label = QLabel("Hover over the image to see pixel color...")
        self.info_label.setStyleSheet("background-color: #1e1e2e; color: #cdd6f4; padding: 8px; font-family: Consolas; font-size: 10pt;")
        layout.addWidget(self.info_label)

        # Make sure mouse move events register even without clicking
        self.view.setMouseTracking(True)
        self.view.viewport().setMouseTracking(True)
        
        # Override native view handlers locally
        self.view.mouseMoveEvent = self.on_view_mouse_move
        self.view.wheelEvent = self.on_view_wheel
        self.view.mousePressEvent = self.on_view_mouse_press
        self.view.mouseReleaseEvent = self.on_view_mouse_release

        self._pan = False
        self._pan_start = QPoint()

    def on_view_mouse_move(self, event: QMouseEvent):
        # Handle panning
        if self._pan:
            delta = event.position().toPoint() - self._pan_start
            self.view.horizontalScrollBar().setValue(self.view.horizontalScrollBar().value() - delta.x())
            self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().value() - delta.y())
            self._pan_start = event.position().toPoint()
        
        # Live color extraction under cursor
        scene_pos = self.view.mapToScene(event.position().toPoint())
        x, y = int(scene_pos.x()), int(scene_pos.y())
        
        if 0 <= x < self.image.width() and 0 <= y < self.image.height():
            color = self.image.pixelColor(x, y)
            hex_c = color.name().upper()
            self.info_label.setText(f" Image: ({x}, {y})   |   RGB: ({color.red():3}, {color.green():3}, {color.blue():3})   |   Hex: {hex_c}")
            self.view.setCursor(Qt.CursorShape.CrossCursor if not self._pan else Qt.CursorShape.ClosedHandCursor)
        else:
            self.info_label.setText("Hover over the image to see pixel color...")
            self.view.setCursor(Qt.CursorShape.ArrowCursor)

        QGraphicsView.mouseMoveEvent(self.view, event)

    def on_view_wheel(self, event: QWheelEvent):
        # Handle zoom
        zoom_in_factor = 1.25
        zoom_out_factor = 1 / zoom_in_factor
        if event.angleDelta().y() > 0:
            zoom_factor = zoom_in_factor
        else:
            zoom_factor = zoom_out_factor
            
        self.view.scale(zoom_factor, zoom_factor)

    def on_view_mouse_press(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            scene_pos = self.view.mapToScene(event.position().toPoint())
            x, y = int(scene_pos.x()), int(scene_pos.y())
            if 0 <= x < self.image.width() and 0 <= y < self.image.height():
                color = self.image.pixelColor(x, y)
                self.point_selected.emit(x, y, color)
                self.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._pan = True
            self._pan_start = event.position().toPoint()
            self.view.setCursor(Qt.CursorShape.ClosedHandCursor)
        
        QGraphicsView.mousePressEvent(self.view, event)

    def on_view_mouse_release(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.RightButton:
            self._pan = False
            self.view.setCursor(Qt.CursorShape.CrossCursor)
            
        QGraphicsView.mouseReleaseEvent(self.view, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()

    def showEvent(self, event):
        super().showEvent(event)
        self.view.fitInView(self.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)


class ZoomedColorTracerDialog(QDialog):
    """
    An advanced color tracer that allows the user to:
    - Scroll wheel: Zoom in and out.
    - Right-click drag: Pan the image.
    - Left-click drag: Paint (draw brush strokes) over text/gradients to sample pixels.
    - Info bar displays sampled count.
    - Hitting Enter or clicking "Done" calculates the min/max HSV bounds.
    """
    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Trace Custom HSV Mask - Left-Drag to Paint, Scroll to Zoom, Right-Drag to Pan")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        
        screen = QApplication.primaryScreen().geometry()
        max_w = int(screen.width() * 0.85)
        max_h = int(screen.height() * 0.85)
        w = min(pixmap.width() + 40, max_w)
        h = min(pixmap.height() + 80, max_h)
        self.resize(w, h)
        
        self.pixmap = pixmap
        self.image = pixmap.toImage()
        
        # State variables
        self.sampled_pixels = set()
        self._pan = False
        self._draw = False
        self._pan_start = QPoint()
        self.prev_scene_pos = QPoint()
        
        # UI Layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # Build view & scene
        self.view = QGraphicsView()
        self.scene = QGraphicsScene(self)
        self.view.setScene(self.scene)
        
        self.pixmap_item = self.scene.addPixmap(self.pixmap)
        self.pixmap_item.setTransformationMode(Qt.TransformationMode.FastTransformation)
        self.view.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        
        # Add overlay pixmap for the drawing path
        self.overlay_pixmap = QPixmap(self.pixmap.size())
        self.overlay_pixmap.fill(Qt.GlobalColor.transparent)
        self.overlay_item = self.scene.addPixmap(self.overlay_pixmap)
        
        self.view.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.view.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.view.setStyleSheet("background-color: #0a0a14; border: none;")
        
        layout.addWidget(self.view)
        
        # Bottom controls bar
        bottom_bar = QWidget()
        bottom_bar.setStyleSheet("background-color: #1e1e2e; border-top: 1px solid #313244;")
        bar_layout = QHBoxLayout(bottom_bar)
        bar_layout.setContentsMargins(12, 6, 12, 6)
        
        self.info_label = QLabel("Left-Drag to paint pixels to sample  |  Scroll to Zoom  |  Right-Drag to Pan")
        self.info_label.setStyleSheet("color: #cdd6f4; font-family: Consolas; font-size: 10pt; border: none;")
        bar_layout.addWidget(self.info_label, 1)
        
        self.btn_done = QPushButton("Done (Enter)")
        self.btn_done.setStyleSheet("""
            QPushButton {
                background-color: #89b4fa;
                color: #11111b;
                border: none;
                border-radius: 4px;
                padding: 6px 16px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #b4befe;
            }
        """)
        self.btn_done.clicked.connect(self.accept)
        bar_layout.addWidget(self.btn_done)
        
        layout.addWidget(bottom_bar)
        
        self.view.setMouseTracking(True)
        self.view.viewport().setMouseTracking(True)
        
        self.view.mouseMoveEvent = self.on_view_mouse_move
        self.view.wheelEvent = self.on_view_wheel
        self.view.mousePressEvent = self.on_view_mouse_press
        self.view.mouseReleaseEvent = self.on_view_mouse_release
        
        # HSV bounds results
        self.hsv_bounds = None

    def on_view_mouse_move(self, event: QMouseEvent):
        scene_pos = self.view.mapToScene(event.position().toPoint())
        
        if self._pan:
            delta = event.position().toPoint() - self._pan_start
            self.view.horizontalScrollBar().setValue(self.view.horizontalScrollBar().value() - delta.x())
            self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().value() - delta.y())
            self._pan_start = event.position().toPoint()
            
        elif self._draw:
            self.paint_stroke(self.prev_scene_pos, scene_pos)
            self.sample_coordinates(self.prev_scene_pos, scene_pos)
            self.prev_scene_pos = scene_pos
            self.info_label.setText(f"Sampled {len(self.sampled_pixels)} pixels")
            
        QGraphicsView.mouseMoveEvent(self.view, event)

    def on_view_wheel(self, event: QWheelEvent):
        zoom_in_factor = 1.25
        zoom_out_factor = 1 / zoom_in_factor
        if event.angleDelta().y() > 0:
            zoom_factor = zoom_in_factor
        else:
            zoom_factor = zoom_out_factor
        self.view.scale(zoom_factor, zoom_factor)

    def on_view_mouse_press(self, event: QMouseEvent):
        scene_pos = self.view.mapToScene(event.position().toPoint())
        
        if event.button() == Qt.MouseButton.LeftButton:
            self._draw = True
            self.prev_scene_pos = scene_pos
            self.sample_coordinates(scene_pos, scene_pos)
            self.paint_stroke(scene_pos, scene_pos)
            self.info_label.setText(f"Sampled {len(self.sampled_pixels)} pixels")
            
        elif event.button() == Qt.MouseButton.RightButton:
            self._pan = True
            self._pan_start = event.position().toPoint()
            self.view.setCursor(Qt.CursorShape.ClosedHandCursor)
            
        QGraphicsView.mousePressEvent(self.view, event)

    def on_view_mouse_release(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._draw = False
        elif event.button() == Qt.MouseButton.RightButton:
            self._pan = False
            self.view.setCursor(Qt.CursorShape.ArrowCursor)
            
        QGraphicsView.mouseReleaseEvent(self.view, event)

    def paint_stroke(self, p1, p2):
        painter = QPainter(self.overlay_pixmap)
        # Explicitly disable antialiasing so the stroke is completely solid with pixel-sharp edges
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        
        # Calculate dynamic brush width based on current view zoom
        zoom = self.view.transform().m11() # horizontal scaling factor
        pen_width = max(1.0, 6.0 / zoom) # screen width stays ~6px, clamped to min 1px
        
        pen = QPen(QColor(0, 255, 255, 255)) # Fully solid opaque cyan
        pen.setWidthF(pen_width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawLine(p1, p2)
        painter.end()
        self.overlay_item.setPixmap(self.overlay_pixmap)

    def sample_coordinates(self, p1, p2):
        # Calculate dynamic brush width to precisely match visual pen width
        zoom = self.view.transform().m11()
        pen_width = max(1.0, 6.0 / zoom)
        r = pen_width / 2.0
        
        x1, y1 = int(p1.x()), int(p1.y())
        x2, y2 = int(p2.x()), int(p2.y())
        dx = x2 - x1
        dy = y2 - y1
        steps = max(abs(dx), abs(dy))
        
        def add_brush_area(sx, sy):
            if r <= 0.5:
                # 1-pixel brush: only sample the center pixel
                if 0 <= sx < self.image.width() and 0 <= sy < self.image.height():
                    self.sampled_pixels.add((sx, sy))
            else:
                # Thick brush: sample all pixels within the brush's circular area
                ir = int(r + 0.5)
                for dx_offset in range(-ir, ir + 1):
                    for dy_offset in range(-ir, ir + 1):
                        if dx_offset*dx_offset + dy_offset*dy_offset <= r*r:
                            px = sx + dx_offset
                            py = sy + dy_offset
                            if 0 <= px < self.image.width() and 0 <= py < self.image.height():
                                self.sampled_pixels.add((px, py))
                                
        if steps == 0:
            add_brush_area(x1, y1)
        else:
            for step in range(steps + 1):
                t = step / steps
                sx = int(x1 + dx * t)
                sy = int(y1 + dy * t)
                add_brush_area(sx, sy)

    def get_bounds(self):
        return self.hsv_bounds

    def accept(self):
        if not self.sampled_pixels:
            QMessageBox.warning(self, "No Pixels Sampled", "Please left-click and drag to paint over target text pixels first.")
            return
            
        h_list = []
        s_list = []
        v_list = []
        for sx, sy in self.sampled_pixels:
            color = self.image.pixelColor(sx, sy)
            h = max(0, color.hue()) // 2
            s = color.saturation()
            v = color.value()
            h_list.append(h)
            s_list.append(s)
            v_list.append(v)
            
        hmin, hmax = min(h_list), max(h_list)
        smin, smax = min(s_list), max(s_list)
        vmin, vmax = min(v_list), max(v_list)
        
        # Apply standard protective bounds padding for robust OCR matching
        # Allow smin and vmin lower bounds to scale down to 0 so white, gray, and black pixels can be successfully captured.
        hmin = max(0, hmin - 8)
        hmax = min(179, hmax + 8)
        smin = max(0, smin - 25)
        smax = min(255, smax + 25)
        vmin = max(0, vmin - 25)
        vmax = min(255, vmax + 25)
        
        self.hsv_bounds = (hmin, smin, vmin, hmax, smax, vmax)
        super().accept()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.accept()
        elif event.key() == Qt.Key.Key_Escape:
            self.reject()

    def showEvent(self, event):
        super().showEvent(event)
        self.view.fitInView(self.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)
