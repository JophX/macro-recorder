"""Dialogs for configuring computer vision and OCR actions."""

from PySide6.QtWidgets import (
    QFormLayout, QLineEdit, QComboBox, QCheckBox, QDoubleSpinBox, 
    QPushButton, QHBoxLayout, QLabel, QMessageBox, QWidget, QVBoxLayout, QSpinBox, QGroupBox, QDialog
)
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt
from ui.action_dialogs.base_dialog import BaseActionDialog, VarNameEdit, VarLineEdit
from ui.action_dialogs.window_combo import WindowComboWidget
from core.actions import FindImageAction, OCRAction, FindPixelAction
from ui.theme import Colors
from ui.action_dialogs.overlay import RegionSelectorDialog, ZoomedPointSelectorDialog, ZoomedColorTracerDialog, pil_to_qpixmap

import base64
try:
    import cv2
except ImportError:
    cv2 = None

def b64_to_pixmap(b64_str: str) -> QPixmap:
    pixmap = QPixmap()
    try:
        data = base64.b64decode(b64_str)
        pixmap.loadFromData(data)
    except:
        pass
    return pixmap

class FindImageDialog(BaseActionDialog):
    def __init__(self, parent=None, title="Find Image on Screen", existing_vars=None):
        super().__init__(parent, title=title)
        from core.settings_manager import SettingsManager
        
        if cv2 is None:
            lbl_warn = QLabel("⚠️ OpenCV is not installed. Image finding will fail during playback.\nPlease run: pip install opencv-python-headless")
            lbl_warn.setStyleSheet("color: #f85149; font-weight: bold;")
            self._main_layout.insertWidget(0, lbl_warn)

        form = QFormLayout()
        
        self.window_combo = WindowComboWidget()
        form.addRow("Window:", self.window_combo)

        self.spin_thresh = QDoubleSpinBox()
        self.spin_thresh.setRange(0.1, 1.0)
        self.spin_thresh.setSingleStep(0.05)
        self.spin_thresh.setValue(0.8)
        form.addRow("Threshold:", self.spin_thresh)
        
        self.input_var = VarNameEdit("IMAGE_FOUND", existing_vars, default_base="IMAGE_FOUND")
        form.addRow("Save result to Var:", self.input_var)
        
        coord_group = QGroupBox("Save Coordinates to Variables (Optional)")
        coord_form = QFormLayout(coord_group)
        
        coord_layout = QHBoxLayout()
        coord_layout.setSpacing(6)
        self.input_x_var = VarNameEdit("FOUND_X", existing_vars, default_base="FOUND_X")
        self.input_x_var.setMinimumWidth(120)
        self.input_y_var = VarNameEdit("FOUND_Y", existing_vars, default_base="FOUND_Y")
        self.input_y_var.setMinimumWidth(120)
        coord_layout.addWidget(QLabel("X:"))
        coord_layout.addWidget(self.input_x_var, 1)
        coord_layout.addWidget(QLabel("Y:"))
        coord_layout.addWidget(self.input_y_var, 1)
        coord_form.addRow("Save Location to:", coord_layout)
        
        form.addRow(coord_group)
        
        # Search Region Section
        reg_group = QGroupBox("Search Region (Optional)")
        reg_layout = QHBoxLayout(reg_group)
        self.btn_select_search_region = QPushButton("Select Region...")
        self.btn_select_search_region.clicked.connect(self._start_search_region_selection)
        self.btn_clear_search_region = QPushButton("Clear")
        self.btn_clear_search_region.clicked.connect(self._clear_search_region)
        
        self.lbl_search_region_preview = QLabel("Full Window")
        self.lbl_search_region_preview.setFixedSize(64, 64)
        self.lbl_search_region_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_search_region_preview.setStyleSheet(f"border: 1px dashed {Colors.BORDER_LIGHT}; color: {Colors.TEXT_SECONDARY};")
        
        self.lbl_region_info = QLabel("Full Screen")
        self.lbl_region_info.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-size: 9pt;")
        
        reg_layout.addWidget(self.btn_select_search_region)
        reg_layout.addWidget(self.btn_clear_search_region)
        reg_layout.addWidget(self.lbl_search_region_preview)
        reg_layout.addWidget(self.lbl_region_info)
        form.addRow(reg_group)
        
        # Template Image Section
        img_group = QGroupBox("Template Image to Find")
        img_layout = QHBoxLayout(img_group)
        self.btn_select_template = QPushButton("Capture Template...")
        self.btn_select_template.clicked.connect(self._start_template_selection)
        self.btn_load_file = QPushButton("Load File...")
        self.btn_load_file.clicked.connect(self._select_template_from_file)
        self.btn_clear_template = QPushButton("Clear")
        self.btn_clear_template.clicked.connect(self._clear_template)
        
        self.lbl_preview = QLabel("No image")
        self.lbl_preview.setFixedSize(64, 64)
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setStyleSheet(f"border: 1px solid {Colors.BORDER_LIGHT};")
        
        img_layout.addWidget(self.btn_select_template)
        img_layout.addWidget(self.btn_load_file)
        img_layout.addWidget(self.btn_clear_template)
        img_layout.addWidget(self.lbl_preview)
        form.addRow(img_group)

        self.btn_test_find = QPushButton("Test Find (Preview Image Match)...")
        self.btn_test_find.setToolTip("Click to capture target window and test if the template image can be found right now")
        self.btn_test_find.clicked.connect(self._test_image_match)
        form.addRow("", self.btn_test_find)

        self.btn_advanced = QPushButton("Advanced ▼")
        self.btn_advanced.setCheckable(True)
        self.btn_advanced.clicked.connect(self._toggle_advanced)
        form.addRow("", self.btn_advanced)

        self.adv_widget = QWidget()
        adv_form = QFormLayout(self.adv_widget)

        self.combo_capture = QComboBox()
        self.combo_capture.addItems(["gdi", "dxgi", "auto"])
        self.combo_capture.setCurrentText(SettingsManager.get("default_capture_mode", "gdi"))
        adv_form.addRow("Capture Mode:", self.combo_capture)

        self.adv_widget.setVisible(False)
        form.addRow(self.adv_widget)

        self.content_layout.addLayout(form)
        self._template_b64 = ""
        self._crop = (0, 0, 0, 0)
        self.overlay = None
        
        # Connect signals for live UX validation
        self.window_combo.combo.currentTextChanged.connect(self._update_validation)
        self.input_var.line_edit.textChanged.connect(self._update_validation)
        self.input_x_var.line_edit.textChanged.connect(self._update_validation)
        self.input_y_var.line_edit.textChanged.connect(self._update_validation)
        self._update_validation()
        
        # Enable Drag and Drop from File
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(('.png', '.jpg', '.jpeg', '.bmp')):
                    event.acceptProposedAction()
                    return
        super().dragEnterEvent(event)

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp')):
                self._direct_load_template_file(file_path)
                event.acceptProposedAction()
                return
        super().dropEvent(event)

    def _update_validation(self):
        """Ensure template region is selected, and describe capture scope dynamically."""
        if not self._template_b64:
            self.set_validation_message("⚠️ Please select a template image to search for", is_error=True)
            return

        window = self.window_combo.current_text().strip()
        if window:
            if self._crop[2] > 0 and self._crop[3] > 0:
                scope = f"Region ({self._crop[2]}x{self._crop[3]} at {self._crop[0]},{self._crop[1]}) inside Window '{window}'"
            else:
                scope = f"Window '{window}' (Full Area)"
        else:
            if self._crop[2] > 0 and self._crop[3] > 0:
                scope = f"Region ({self._crop[2]}x{self._crop[3]} at {self._crop[0]},{self._crop[1]}) of Full Screen"
            else:
                scope = "Full Screen"

        active_var = self.input_var.text()
        msg = f"ℹ️ Will search for the template image in {scope} and save found result to variable '{active_var}'."
        
        x_var = self.input_x_var.text()
        y_var = self.input_y_var.text()
        if x_var or y_var:
            msg += f" Coordinates will be saved to '{x_var}', '{y_var}'."
            
        self.set_validation_message(msg)

    def _toggle_advanced(self, checked):
        self.adv_widget.setVisible(checked)
        self.btn_advanced.setText("Advanced ▲" if checked else "Advanced ▼")
        self.adjustSize()

    def _start_search_region_selection(self):
        self._current_selection_mode = "search_region"
        self._show_capture_menu()

    def _start_template_selection(self):
        self._current_selection_mode = "template"
        self._show_capture_menu()

    def _show_capture_menu(self):
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.BORDER_LIGHT};
                color: {Colors.TEXT_PRIMARY};
            }}
            QMenu::item {{
                padding: 6px 20px;
            }}
            QMenu::item:selected {{
                background-color: {Colors.HOVER_BG};
                color: {Colors.ACCENT_BLUE};
            }}
        """)
        
        act_window = menu.addAction("📷 Capture from Target Window")
        act_screen = menu.addAction("🖥️ Capture from Entire Screen")
        
        if self._current_selection_mode == "template":
            act_file = menu.addAction("📁 Capture from Image File...")
        else:
            act_file = None
            
        from PySide6.QtGui import QCursor
        selected = menu.exec(QCursor.pos())
        
        if not selected:
            return
            
        if selected == act_window:
            self._select_from_window()
        elif selected == act_screen:
            self._select_from_screen()
        elif act_file and selected == act_file:
            self._select_from_file()

    def _select_from_window(self):
        window_title = self.window_combo.current_text()
        from core.image_finder import capture_window
        mode = self.combo_capture.currentText() if hasattr(self, "combo_capture") else "gdi"
        
        pil_img = capture_window(window_title, mode)
        if not pil_img:
            QMessageBox.warning(self, "Capture Failed", f"Could not capture window '{window_title}'. Is it minimized?")
            return
            
        self._launch_region_selector(pil_img)

    def _select_from_screen(self):
        from core.image_finder import capture_window
        mode = self.combo_capture.currentText() if hasattr(self, "combo_capture") else "gdi"
        
        pil_img = capture_window("", mode)
        if not pil_img:
            QMessageBox.warning(self, "Capture Failed", "Could not capture full screen.")
            return
            
        self._launch_region_selector(pil_img)

    def _select_from_file(self):
        from PySide6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Image File",
            "",
            "Image Files (*.png *.jpg *.jpeg *.bmp)"
        )
        if file_path:
            self._load_image_from_file(file_path)

    def _load_image_from_file(self, file_path: str):
        from PIL import Image
        try:
            pil_img = Image.open(file_path)
            pil_img = pil_img.convert("RGB")
            self._launch_region_selector(pil_img)
        except Exception as e:
            QMessageBox.critical(self, "Load Error", f"Failed to load image file: {e}")

    def _launch_region_selector(self, pil_img):
        pixmap = pil_to_qpixmap(pil_img)
        self.setWindowOpacity(0.0)
        self.selector = RegionSelectorDialog(pixmap, self)
        if getattr(self, "_current_selection_mode", "template") == "search_region":
            self.selector.selection_complete.connect(self._on_search_region_complete)
        else:
            self.selector.selection_complete.connect(self._on_template_complete)
        self.selector.finished.connect(lambda: self.setWindowOpacity(1.0))
        self.selector.exec()

    def _select_template_from_file(self):
        from PySide6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Image Template File",
            "",
            "Image Files (*.png *.jpg *.jpeg *.bmp)"
        )
        if file_path:
            self._direct_load_template_file(file_path)

    def _direct_load_template_file(self, file_path: str):
        from PIL import Image
        import base64
        try:
            with open(file_path, "rb") as f:
                b64_data = base64.b64encode(f.read()).decode()
            
            self._template_b64 = b64_data
            self.lbl_preview.setPixmap(b64_to_pixmap(b64_data).scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio))
            self._update_validation()
        except Exception as e:
            QMessageBox.critical(self, "Load Error", f"Failed to load image file: {e}")

    def _on_search_region_complete(self, x, y, w, h, b64):
        self._crop = (x, y, w, h)
        self.lbl_region_info.setText(f"Region: {w}x{h} at {x},{y}")
        self.lbl_search_region_preview.setPixmap(b64_to_pixmap(b64).scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio))
        self.setWindowOpacity(1.0)
        self._update_validation()

    def _on_template_complete(self, x, y, w, h, b64):
        self._template_b64 = b64
        self.lbl_preview.setPixmap(b64_to_pixmap(b64).scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio))
        self.setWindowOpacity(1.0)
        self._update_validation()

    def _on_selection_cancelled(self):
        self.setWindowOpacity(1.0)

    def _clear_search_region(self):
        self._crop = (0, 0, 0, 0)
        self.lbl_region_info.setText("Full Screen")
        self.lbl_search_region_preview.setPixmap(QPixmap())
        self.lbl_search_region_preview.setText("Full Window")
        self._update_validation()

    def _clear_template(self):
        self._template_b64 = ""
        self.lbl_preview.setPixmap(QPixmap())
        self.lbl_preview.setText("No image")
        self._update_validation()

    def load_action(self, action: FindImageAction):
        super().load_action(action)
        self.window_combo.set_text(action.window_title)
        self.combo_capture.setCurrentText(action.capture_mode)
        self.spin_thresh.setValue(action.threshold)
        self.input_var.setText(action.target_variable)
        self.input_x_var.setText(action.out_x_var)
        self.input_y_var.setText(action.out_y_var)
        self._template_b64 = action.template_b64
        self._crop = (action.crop_x, action.crop_y, action.crop_w, action.crop_h)
        if self._crop[2] > 0:
            self.lbl_region_info.setText(f"Region: {self._crop[2]}x{self._crop[3]} at {self._crop[0]},{self._crop[1]}")
            self.lbl_search_region_preview.setText("Region Set")
        else:
            self.lbl_region_info.setText("Full Screen")
            self.lbl_search_region_preview.setText("Full Window")
            
        if self._template_b64:
            self.lbl_preview.setPixmap(b64_to_pixmap(self._template_b64).scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio))
        self._update_validation()

    def save_action(self, action: FindImageAction):
        super().save_action(action)
        action.window_title = self.window_combo.current_text()
        action.capture_mode = self.combo_capture.currentText()
        action.threshold = self.spin_thresh.value()
        action.target_variable = self.input_var.text()
        action.out_x_var = self.input_x_var.text()
        action.out_y_var = self.input_y_var.text()
        action.template_b64 = self._template_b64
        action.crop_x, action.crop_y, action.crop_w, action.crop_h = self._crop

    def _test_image_match(self):
        window_title = self.window_combo.current_text()
        from core.image_finder import capture_window, run_template_match, b64_to_pil
        from ui.action_dialogs.overlay import pil_to_qpixmap
        from PySide6.QtGui import QPainter, QPen, QColor
        from PySide6.QtWidgets import QVBoxLayout, QLabel, QPushButton, QDialog
        from PySide6.QtCore import Qt
        
        if not self._template_b64:
            QMessageBox.warning(self, "No Template Image", "Please select a template region first before testing.")
            return
            
        mode = self.combo_capture.currentText() if hasattr(self, "combo_capture") else "gdi"
        pil_img = capture_window(window_title, mode)
        if not pil_img:
            QMessageBox.warning(self, "Capture Failed", f"Could not capture window '{window_title}'. Is it minimized?")
            return
            
        search_img = pil_img
        ox, oy = 0, 0
        if self._crop[2] > 0 and self._crop[3] > 0:
            ox, oy = self._crop[0], self._crop[1]
            search_img = pil_img.crop((ox, oy, ox + self._crop[2], oy + self._crop[3]))
            
        threshold = self.spin_thresh.value()
        
        try:
            found, conf, pt = run_template_match(search_img, self._template_b64, threshold)
            
            dlg = QDialog(self)
            dlg.setWindowTitle("Template Match Test")
            dlg.setWindowFlags(dlg.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            dlg.setMinimumSize(800, 600)
            
            layout = QVBoxLayout(dlg)
            layout.setContentsMargins(16, 16, 16, 16)
            layout.setSpacing(10)
            
            if found and pt:
                result_text = (
                    f"<h3><font color='#2ea44f'>✅ Image Found Successfully!</font></h3>"
                    f"<b>Match Confidence:</b> {conf*100:.1f}% (Threshold: {threshold*100:.1f}%)<br>"
                    f"<b>Matched Center (Relative to searched area):</b> ({pt[0]}, {pt[1]})<br>"
                    f"<b>Matched Center (Relative to Window Client):</b> ({ox + pt[0]}, {oy + pt[1]})"
                )
            else:
                result_text = (
                    f"<h3><font color='#cf222e'>❌ Image Not Found</font></h3>"
                    f"<b>Best Confidence Match:</b> {conf*100:.1f}% (Threshold: {threshold*100:.1f}%)"
                )
                
            lbl_info = QLabel(result_text)
            lbl_info.setWordWrap(True)
            layout.addWidget(lbl_info)
            
            pixmap = pil_to_qpixmap(search_img)
            
            if found and pt:
                tmpl_pil = b64_to_pil(self._template_b64)
                if tmpl_pil:
                    tw, th = tmpl_pil.width, tmpl_pil.height
                    bx = pt[0] - tw // 2
                    by = pt[1] - th // 2
                    
                    painter = QPainter(pixmap)
                    pen = QPen(QColor(46, 164, 79))
                    pen.setWidth(3)
                    painter.setPen(pen)
                    painter.drawRect(bx, by, tw, th)
                    
                    painter.setBrush(QColor(46, 164, 79))
                    painter.drawEllipse(pt[0] - 4, pt[1] - 4, 8, 8)
                    painter.end()
            
            lbl_img = QLabel()
            max_w, max_h = 750, 500
            if pixmap.width() > max_w or pixmap.height() > max_h:
                lbl_img.setPixmap(pixmap.scaled(max_w, max_h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            else:
                if pixmap.width() < 150 or pixmap.height() < 150:
                    lbl_img.setPixmap(pixmap.scaled(pixmap.width() * 2, pixmap.height() * 2, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation))
                else:
                    lbl_img.setPixmap(pixmap)
                    
            lbl_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_img.setStyleSheet("background-color: #1f1f1f; border: 1px solid #444444; padding: 5px;")
            layout.addWidget(lbl_img)
            
            btn_close = QPushButton("Close")
            btn_close.clicked.connect(dlg.accept)
            layout.addWidget(btn_close)
            
            dlg.exec()
            
        except Exception as e:
            QMessageBox.critical(self, "Test Error", f"Failed to test image matching: {e}")


class OCRDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="OCR Scan")
        from core.settings_manager import SettingsManager
        from ui.action_dialogs.window_combo import WindowComboWidget
        form = QFormLayout()
        
        self.window_combo = WindowComboWidget()
        form.addRow("Window:", self.window_combo)
        
        reg_layout = QHBoxLayout()
        self.btn_select_region = QPushButton("Select OCR Region...")
        self.btn_select_region.clicked.connect(self._start_selection)
        self.btn_clear_region = QPushButton("Clear")
        self.btn_clear_region.clicked.connect(self._clear_region)
        
        self.lbl_preview = QLabel("No image")
        self.lbl_preview.setFixedSize(64, 64)
        self.lbl_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview.setStyleSheet("border: 1px solid gray;")
        
        self.lbl_region = QLabel("Full Screen")
        self.lbl_region.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-size: 9pt;")
        
        reg_layout.addWidget(self.btn_select_region)
        reg_layout.addWidget(self.btn_clear_region)
        reg_layout.addWidget(self.lbl_preview)
        reg_layout.addWidget(self.lbl_region)
        form.addRow("Region:", reg_layout)

        self.combo_scan = QComboBox()
        self.combo_scan.addItems(["MultiList", "Text", "Numbers"])
        form.addRow("Scan Mode:", self.combo_scan)
        
        self.input_var = VarNameEdit("OCR_TEXT", existing_vars, default_base="OCR_TEXT")
        form.addRow("Save result to Var:", self.input_var)

        coord_group = QGroupBox("Find Specific Text & Get Coordinates (Optional)")
        coord_form = QFormLayout(coord_group)
        
        self.input_target = VarLineEdit("Word to find location for", existing_vars)
        coord_form.addRow("Target Text:", self.input_target)
        
        self.combo_target_match = QComboBox()
        self.combo_target_match.addItems(["Contains", "Exact Match", "Regex"])
        coord_form.addRow("Match Type:", self.combo_target_match)
        
        coord_layout = QHBoxLayout()
        coord_layout.setSpacing(6)
        self.input_x_var = VarNameEdit("LOC_X", existing_vars, default_base="LOC_X")
        self.input_x_var.setMinimumWidth(120)
        self.input_y_var = VarNameEdit("LOC_Y", existing_vars, default_base="LOC_Y")
        self.input_y_var.setMinimumWidth(120)
        coord_layout.addWidget(QLabel("X:"))
        coord_layout.addWidget(self.input_x_var, 1)
        coord_layout.addWidget(QLabel("Y:"))
        coord_layout.addWidget(self.input_y_var, 1)
        coord_form.addRow("Save Location to:", coord_layout)
        
        self.input_is_found_var = VarNameEdit("IS_FOUND", existing_vars, default_base="IS_FOUND")
        coord_form.addRow("Save Found (True/False) to:", self.input_is_found_var)
        
        form.addRow(coord_group)
        
        # Connect signals for live UX validation
        self.window_combo.combo.currentTextChanged.connect(self._update_ocr_validation)
        self.input_var.line_edit.textChanged.connect(self._update_ocr_validation)
        self.input_target.line_edit.textChanged.connect(self._update_ocr_validation)
        self.input_is_found_var.line_edit.textChanged.connect(self._update_ocr_validation)
        
        self.btn_advanced = QPushButton("Advanced ▼")
        self.btn_advanced.setCheckable(True)
        self.btn_advanced.clicked.connect(self._toggle_advanced)
        form.addRow("", self.btn_advanced)
        
        self.adv_widget = QWidget()
        adv_form = QFormLayout(self.adv_widget)
        
        self.combo_capture = QComboBox()
        self.combo_capture.addItems(["gdi", "dxgi", "auto"])
        self.combo_capture.setCurrentText(SettingsManager.get("default_capture_mode", "gdi"))
        adv_form.addRow("Capture Mode:", self.combo_capture)
        
        color_layout = QHBoxLayout()
        self.combo_color = QComboBox()
        self.combo_color.addItems(["none", "white", "yellow", "cyan", "green", "orange", "gold", "red"])
        self.combo_color.currentTextChanged.connect(self._on_color_changed)
        color_layout.addWidget(self.combo_color, 1)
        
        self.btn_trace_color = QPushButton("Trace Mask...")
        self.btn_trace_color.setToolTip("Click and drag a line across the target text/gradient to automatically extract its HSV color mask")
        self.btn_trace_color.clicked.connect(self._start_color_trace)
        color_layout.addWidget(self.btn_trace_color)
        
        adv_form.addRow("HSV Color Mask:", color_layout)
        
        self.chk_agg = QCheckBox("Aggressive Binarize (>140=255)")
        self.chk_agg.setChecked(True)
        adv_form.addRow("Preprocess:", self.chk_agg)
        
        self.btn_preview_mask = QPushButton("Test Mask (Preview OCR Image)...")
        self.btn_preview_mask.setToolTip("Click to capture target window, apply color mask + binarization, and preview what the OCR engine sees")
        self.btn_preview_mask.clicked.connect(self._preview_preprocessed)
        adv_form.addRow("", self.btn_preview_mask)
        
        self.adv_widget.setVisible(False)
        form.addRow(self.adv_widget)
        
        self.content_layout.addLayout(form)
        self._crop = (0, 0, 0, 0)
        self._template_b64 = ""
        self.overlay = None
        self._update_ocr_validation()
        
        # Enable Drag and Drop from File
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(('.png', '.jpg', '.jpeg', '.bmp')):
                    event.acceptProposedAction()
                    return
        super().dragEnterEvent(event)

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp')):
                self._load_image_from_file(file_path)
                event.acceptProposedAction()
                return
        super().dropEvent(event)

    def _update_ocr_validation(self):
        """Dynamically update variable placeholder and show a helpful linkage notice in real-time."""
        target = self.input_target.text().strip()
        is_found_custom = self.input_is_found_var.line_edit.text().strip()
        
        # Determine appropriate default base name based on target text
        if target:
            import re
            cleaned = re.sub(r'[^a-zA-Z0-9_]', '_', target).upper()
            cleaned = re.sub(r'_+', '_', cleaned).strip('_')
            base_name = f"FOUND_{cleaned}" if cleaned else "IS_FOUND"
        else:
            base_name = "IS_FOUND"
            
        # Update placeholder
        self.input_is_found_var.setPlaceholderText(base_name)
        
        # Resolve dynamic capture scope
        window = self.window_combo.current_text().strip()
        if window:
            if self._crop[2] > 0 and self._crop[3] > 0:
                scope = f"Region ({self._crop[2]}x{self._crop[3]} at {self._crop[0]},{self._crop[1]}) inside Window '{window}'"
            else:
                scope = f"Window '{window}' (Full Area)"
        else:
            if self._crop[2] > 0 and self._crop[3] > 0:
                scope = f"Region ({self._crop[2]}x{self._crop[3]} at {self._crop[0]},{self._crop[1]}) of Full Screen"
            else:
                scope = "Full Screen"
                
        # Resolve target variable
        raw_var = self.input_var.text()
        active_found_var = is_found_custom if is_found_custom else base_name
        
        if target:
            self.set_validation_message(
                f"ℹ️ OCR will scan {scope}, save raw text to variable '{raw_var}', "
                f"and search for '{target}' saving found state to variable '{active_found_var}'."
            )
        else:
            self.set_validation_message(
                f"ℹ️ OCR will scan {scope} and save raw text to variable '{raw_var}'."
            )

    def _start_selection(self):
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        menu.setStyleSheet(f"""
            QMenu {{
                background-color: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.BORDER_LIGHT};
                color: {Colors.TEXT_PRIMARY};
            }}
            QMenu::item {{
                padding: 6px 20px;
            }}
            QMenu::item:selected {{
                background-color: {Colors.HOVER_BG};
                color: {Colors.ACCENT_BLUE};
            }}
        """)
        
        act_window = menu.addAction("📷 Capture from Target Window")
        act_screen = menu.addAction("🖥️ Capture from Entire Screen")
        act_file = menu.addAction("📁 Load Image from File...")
        
        from PySide6.QtGui import QCursor
        selected = menu.exec(QCursor.pos())
        
        if not selected:
            return
            
        if selected == act_window:
            self._select_from_window()
        elif selected == act_screen:
            self._select_from_screen()
        elif selected == act_file:
            self._select_from_file()

    def _select_from_window(self):
        window_title = self.window_combo.current_text()
        from core.image_finder import capture_window
        mode = self.combo_capture.currentText() if hasattr(self, "combo_capture") else "gdi"
        
        pil_img = capture_window(window_title, mode)
        if not pil_img:
            QMessageBox.warning(self, "Capture Failed", f"Could not capture window '{window_title}'. Is it minimized?")
            return
            
        self._launch_region_selector(pil_img)

    def _select_from_screen(self):
        from core.image_finder import capture_window
        mode = self.combo_capture.currentText() if hasattr(self, "combo_capture") else "gdi"
        
        pil_img = capture_window("", mode)
        if not pil_img:
            QMessageBox.warning(self, "Capture Failed", "Could not capture full screen.")
            return
            
        self._launch_region_selector(pil_img)

    def _select_from_file(self):
        from PySide6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Image File",
            "",
            "Image Files (*.png *.jpg *.jpeg *.bmp)"
        )
        if file_path:
            self._load_image_from_file(file_path)

    def _load_image_from_file(self, file_path: str):
        from PIL import Image
        try:
            pil_img = Image.open(file_path)
            pil_img = pil_img.convert("RGB")
            self._launch_region_selector(pil_img)
        except Exception as e:
            QMessageBox.critical(self, "Load Error", f"Failed to load image file: {e}")

    def _launch_region_selector(self, pil_img):
        pixmap = pil_to_qpixmap(pil_img)
        self.setWindowOpacity(0.0)
        self.selector = RegionSelectorDialog(pixmap, self)
        self.selector.selection_complete.connect(self._on_selection_complete)
        self.selector.finished.connect(lambda: self.setWindowOpacity(1.0))
        self.selector.exec()

    def _on_selection_complete(self, x, y, w, h, b64):
        self._crop = (x, y, w, h)
        self._template_b64 = b64
        self.lbl_region.setText(f"Region: {w}x{h} at {x},{y}")
        self.lbl_preview.setPixmap(b64_to_pixmap(b64).scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio))
        self.setWindowOpacity(1.0)
        self._update_ocr_validation()

    def _on_selection_cancelled(self):
        self.setWindowOpacity(1.0)

    def _clear_region(self):
        self._crop = (0, 0, 0, 0)
        self._template_b64 = ""
        self.lbl_region.setText("Full Screen")
        self.lbl_preview.setPixmap(QPixmap())
        self.lbl_preview.setText("No image")
        self._update_ocr_validation()

    def _on_color_changed(self, color: str):
        if color != "none" and cv2 is None:
            QMessageBox.warning(
                self, 
                "Missing Dependency", 
                "Color Masking requires OpenCV.\n\nPlease install it via:\npip install opencv-python-headless"
            )
            self.combo_color.blockSignals(True)
            self.combo_color.setCurrentText("none")
            self.combo_color.blockSignals(False)

    def _toggle_advanced(self, checked):
        self.adv_widget.setVisible(checked)
        self.btn_advanced.setText("Advanced ▲" if checked else "Advanced ▼")
        self.adjustSize()

    def load_action(self, action: OCRAction):
        super().load_action(action)
        self.window_combo.set_text(action.window_title)
        self.combo_capture.setCurrentText(action.capture_mode)
        self.combo_scan.setCurrentText(action.scan_mode)
        
        if action.color_mask != "none" and cv2 is None:
            self.combo_color.setCurrentText("none")
        else:
            if action.color_mask.startswith("custom:"):
                # Remove any existing custom masks first so there's only ever one custom item
                for i in range(self.combo_color.count() - 1, -1, -1):
                    if self.combo_color.itemText(i).startswith("custom:"):
                        self.combo_color.removeItem(i)
                self.combo_color.addItem(action.color_mask)
            self.combo_color.setCurrentText(action.color_mask)
            
        self.chk_agg.setChecked(action.aggressive_bin)
        self.input_var.setText(action.target_variable)
        self.input_target.setText(action.target_text)
        self.input_x_var.setText(action.out_x_var)
        self.input_y_var.setText(action.out_y_var)
        self.input_is_found_var.setText(getattr(action, "is_found_var", ""))
        
        m_type = getattr(action, "target_match_type", "contains")
        idx = 0 if m_type == "contains" else 1 if m_type == "exact" else 2
        self.combo_target_match.setCurrentIndex(idx)
        
        self._crop = (action.crop_x, action.crop_y, action.crop_w, action.crop_h)
        if self._crop[2] > 0:
            self.lbl_region.setText(f"Region: {self._crop[2]}x{self._crop[3]} at {self._crop[0]},{self._crop[1]}")
        else:
            self.lbl_region.setText("Full Screen")
            
        self._template_b64 = getattr(action, "template_b64", "")
        if self._template_b64:
            self.lbl_preview.setPixmap(b64_to_pixmap(self._template_b64).scaled(64, 64, Qt.AspectRatioMode.KeepAspectRatio))
        else:
            self.lbl_preview.setPixmap(QPixmap())
            self.lbl_preview.setText("No image")
        self._update_ocr_validation()

    def save_action(self, action: OCRAction):
        super().save_action(action)
        action.window_title = self.window_combo.current_text()
        action.capture_mode = self.combo_capture.currentText()
        action.scan_mode = self.combo_scan.currentText()
        action.color_mask = self.combo_color.currentText()
        action.aggressive_bin = self.chk_agg.isChecked()
        action.target_variable = self.input_var.text()
        action.target_text = self.input_target.text()
        action.out_x_var = self.input_x_var.text()
        action.out_y_var = self.input_y_var.text()
        action.is_found_var = self.input_is_found_var.text()
        
        idx = self.combo_target_match.currentIndex()
        action.target_match_type = ["contains", "exact", "regex"][idx]
        
        action.crop_x, action.crop_y, action.crop_w, action.crop_h = self._crop
        action.template_b64 = self._template_b64

    def _start_color_trace(self):
        window_title = self.window_combo.current_text()
        from core.image_finder import capture_window
        mode = self.combo_capture.currentText() if hasattr(self, "combo_capture") else "gdi"
        
        pil_img = capture_window(window_title, mode)
        if not pil_img:
            QMessageBox.warning(self, "Capture Failed", f"Could not capture window '{window_title}'. Is it minimized?")
            return
            
        # Isolate color tracer to the selected OCR crop area if one exists
        if self._crop[2] > 0 and self._crop[3] > 0:
            pil_img = pil_img.crop((
                self._crop[0], 
                self._crop[1], 
                self._crop[0] + self._crop[2], 
                self._crop[1] + self._crop[3]
            ))
            
        pixmap = pil_to_qpixmap(pil_img)
        self.setWindowOpacity(0.0)
        
        self.tracer = ZoomedColorTracerDialog(pixmap, self)
        self.tracer.finished.connect(lambda: self.setWindowOpacity(1.0))
        
        if self.tracer.exec() == QDialog.DialogCode.Accepted:
            bounds = self.tracer.get_bounds()
            if bounds:
                hmin, smin, vmin, hmax, smax, vmax = bounds
                custom_mask = f"custom:{hmin},{smin},{vmin},{hmax},{smax},{vmax}"
                
                # Remove any existing custom mask items so only the latest one is kept
                for i in range(self.combo_color.count() - 1, -1, -1):
                    if self.combo_color.itemText(i).startswith("custom:"):
                        self.combo_color.removeItem(i)
                        
                self.combo_color.addItem(custom_mask)
                self.combo_color.setCurrentText(custom_mask)
                self.setWindowOpacity(1.0)
                
                QMessageBox.information(
                    self,
                    "Custom Mask Extracted",
                    f"Successfully analyzed gradient pixels!\n\n"
                    f"HSV Range Bounds:\n"
                    f"• Hue: {hmin} - {hmax}\n"
                    f"• Saturation: {smin} - {smax}\n"
                    f"• Value: {vmin} - {vmax}\n\n"
                    f"Saved mask: '{custom_mask}'"
                )
        else:
            self.setWindowOpacity(1.0)

    def _preview_preprocessed(self):
        window_title = self.window_combo.current_text()
        from core.image_finder import capture_window
        mode = self.combo_capture.currentText()
        
        pil_img = capture_window(window_title, mode)
        if not pil_img:
            QMessageBox.warning(self, "Capture Failed", f"Could not capture window '{window_title}'. Is it minimized?")
            return
            
        # Isolate to OCR region if set
        if self._crop[2] > 0 and self._crop[3] > 0:
            pil_img = pil_img.crop((
                self._crop[0], 
                self._crop[1], 
                self._crop[0] + self._crop[2], 
                self._crop[1] + self._crop[3]
            ))
            
        from core.ocr_engine import preprocess_image
        color_mask = self.combo_color.currentText()
        agg = self.chk_agg.isChecked()
        
        try:
            processed_pil = preprocess_image(pil_img, agg, color_mask)
            
            # Show processed image in a simple preview dialog!
            from ui.action_dialogs.overlay import pil_to_qpixmap
            
            dlg = QDialog(self)
            dlg.setWindowTitle("OCR Preprocess Preview (What Tesseract Sees)")
            dlg.setWindowFlags(dlg.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
            dlg.setMinimumSize(800, 600)
            
            dlg_layout = QVBoxLayout(dlg)
            dlg_layout.setContentsMargins(16, 16, 16, 16)
            dlg_layout.setSpacing(10)
            
            lbl_desc = QLabel("If the text below is crisp, black-and-white, and clearly readable, Tesseract OCR will succeed!")
            lbl_desc.setWordWrap(True)
            dlg_layout.addWidget(lbl_desc)
            
            # Display image
            lbl_img = QLabel()
            pix = pil_to_qpixmap(processed_pil)
            
            # Scale up small images for readability
            if pix.width() < 150 or pix.height() < 50:
                lbl_img.setPixmap(pix.scaled(pix.width() * 3, pix.height() * 3, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation))
            else:
                lbl_img.setPixmap(pix)
            lbl_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_img.setStyleSheet("background-color: #000000; border: 1px solid #444444; padding: 10px;")
            dlg_layout.addWidget(lbl_img)
            
            btn_close = QPushButton("Close")
            btn_close.clicked.connect(dlg.accept)
            dlg_layout.addWidget(btn_close)
            
            dlg.exec()
            
        except Exception as e:
            QMessageBox.critical(self, "Preview Error", f"Failed to preprocess image: {e}")


class FindPixelDialog(BaseActionDialog):
    def __init__(self, parent=None, existing_vars=None):
        super().__init__(parent, title="Find Pixel")
        form = QFormLayout()
        
        self.window_combo = WindowComboWidget()
        form.addRow("Window:", self.window_combo)
        
        reg_layout = QHBoxLayout()
        self.btn_select = QPushButton("Select Region...")
        self.btn_select.clicked.connect(self._start_selection)
        self.btn_clear_region = QPushButton("Clear")
        self.btn_clear_region.clicked.connect(self._clear_region)
        self.lbl_region = QLabel("Full Screen")
        reg_layout.addWidget(self.btn_select)
        reg_layout.addWidget(self.btn_clear_region)
        reg_layout.addWidget(self.lbl_region)
        form.addRow("Region:", reg_layout)
        
        color_layout = QHBoxLayout()
        self.input_color = VarLineEdit("#RRGGBB or {HEX_VAR}", existing_vars)
        self.btn_pick_color = QPushButton("Pick Color...")
        self.btn_pick_color.setToolTip("Click to drop a pin on the window to extract its exact color")
        self.btn_pick_color.clicked.connect(self._start_color_pick)
        color_layout.addWidget(self.input_color)
        color_layout.addWidget(self.btn_pick_color)
        form.addRow("Target Color (Hex):", color_layout)
        
        self.spin_tol = QSpinBox()
        self.spin_tol.setRange(0, 255)
        self.spin_tol.setValue(0)
        self.spin_tol.setToolTip("0 = Exact match. Higher values allow similar colors.")
        form.addRow("Tolerance:", self.spin_tol)
        
        self.input_var = VarNameEdit("PIXEL_FOUND", existing_vars, default_base="PIXEL_FOUND")
        form.addRow("Save result to Var:", self.input_var)
        
        coord_group = QGroupBox("Save Coordinates to Variables (Optional)")
        coord_form = QFormLayout(coord_group)
        
        coord_layout = QHBoxLayout()
        coord_layout.setSpacing(6)
        self.input_x_var = VarNameEdit("FOUND_X", existing_vars, default_base="FOUND_X")
        self.input_x_var.setMinimumWidth(120)
        self.input_y_var = VarNameEdit("FOUND_Y", existing_vars, default_base="FOUND_Y")
        self.input_y_var.setMinimumWidth(120)
        coord_layout.addWidget(QLabel("X:"))
        coord_layout.addWidget(self.input_x_var, 1)
        coord_layout.addWidget(QLabel("Y:"))
        coord_layout.addWidget(self.input_y_var, 1)
        coord_form.addRow("Save Location to:", coord_layout)
        
        form.addRow(coord_group)

        self.content_layout.addLayout(form)
        self._crop = (0, 0, 0, 0)
        self.overlay = None
        
        # Connect signals for live UX validation
        self.window_combo.combo.currentTextChanged.connect(self._update_validation)
        self.input_color.line_edit.textChanged.connect(self._update_validation)
        self.input_var.line_edit.textChanged.connect(self._update_validation)
        self.input_x_var.line_edit.textChanged.connect(self._update_validation)
        self.input_y_var.line_edit.textChanged.connect(self._update_validation)
        self._update_validation()

    def _update_validation(self):
        """Ensure color is specified, and show dynamic capture scope details in real-time."""
        color = self.input_color.text().strip()
        if not color:
            self.set_validation_message("⚠️ Please specify a target color to find (#FFFFFF or a variable)", is_error=True)
            return

        window = self.window_combo.current_text().strip()
        if window:
            if self._crop[2] > 0 and self._crop[3] > 0:
                scope = f"Region ({self._crop[2]}x{self._crop[3]} at {self._crop[0]},{self._crop[1]}) inside Window '{window}'"
            else:
                scope = f"Window '{window}' (Full Area)"
        else:
            if self._crop[2] > 0 and self._crop[3] > 0:
                scope = f"Region ({self._crop[2]}x{self._crop[3]} at {self._crop[0]},{self._crop[1]}) of Full Screen"
            else:
                scope = "Full Screen"

        active_var = self.input_var.text()
        msg = f"ℹ️ Will search for color '{color}' in {scope} and save found result to variable '{active_var}'."
        
        x_var = self.input_x_var.text()
        y_var = self.input_y_var.text()
        if x_var or y_var:
            msg += f" Coordinates will be saved to '{x_var}', '{y_var}'."
            
        self.set_validation_message(msg)

    def _start_selection(self):
        window_title = self.window_combo.current_text()
        from core.image_finder import capture_window
        mode = "gdi"
        
        pil_img = capture_window(window_title, mode)
        if not pil_img:
            QMessageBox.warning(self, "Capture Failed", f"Could not capture window '{window_title}'. Is it minimized?")
            return
            
        pixmap = pil_to_qpixmap(pil_img)
        self.setWindowOpacity(0.0)
        self.selector = RegionSelectorDialog(pixmap, self)
        self.selector.selection_complete.connect(self._on_selection_complete)
        self.selector.finished.connect(lambda: self.setWindowOpacity(1.0))
        self.selector.exec()

    def _start_color_pick(self):
        window_title = self.window_combo.current_text()
        from core.image_finder import capture_window
        mode = "gdi"
        
        pil_img = capture_window(window_title, mode)
        if not pil_img:
            QMessageBox.warning(self, "Capture Failed", f"Could not capture window '{window_title}'. Is it minimized?")
            return
            
        # Isolate the color picker exclusively to the active custom region if one exists
        if self._crop[2] > 0 and self._crop[3] > 0:
            pil_img = pil_img.crop((
                self._crop[0], 
                self._crop[1], 
                self._crop[0] + self._crop[2], 
                self._crop[1] + self._crop[3]
            ))
            
        pixmap = pil_to_qpixmap(pil_img)
        self.setWindowOpacity(0.0)
        
        self.selector = ZoomedPointSelectorDialog(pixmap, self)
        self.selector.point_selected.connect(self._on_color_picked)
        self.selector.finished.connect(lambda: self.setWindowOpacity(1.0))
        self.selector.exec()

    def _on_selection_complete(self, x, y, w, h, b64):
        self._crop = (x, y, w, h)
        if w < 5 and h < 5:
            self.lbl_region.setText(f"Pixel at {x},{y}")
        else:
            self.lbl_region.setText(f"Region: {w}x{h} at {x},{y}")
        self.setWindowOpacity(1.0)
        self._update_validation()

    def _on_color_picked(self, x, y, color):
        # The returned color is absolute hex, so we don't care if the user picked it from full screen or the cropped region
        self.input_color.setText(color.name().upper())
        self.setWindowOpacity(1.0)
        self._update_validation()

    def _on_selection_cancelled(self):
        self.setWindowOpacity(1.0)
        
    def _clear_region(self):
        self._crop = (0, 0, 0, 0)
        self.lbl_region.setText("Full Screen")
        self._update_validation()

    def load_action(self, action: FindPixelAction):
        super().load_action(action)
        self.window_combo.set_text(action.window_title)
        self.input_color.setText(action.target_color)
        self.spin_tol.setValue(action.tolerance)
        self.input_var.setText(action.target_variable)
        self.input_x_var.setText(action.out_x_var)
        self.input_y_var.setText(action.out_y_var)
        self._crop = (action.crop_x, action.crop_y, action.crop_w, action.crop_h)
        if self._crop[2] > 0:
            self.lbl_region.setText(f"Region: {self._crop[2]}x{self._crop[3]} at {self._crop[0]},{self._crop[1]}")
        self._update_validation()

    def save_action(self, action: FindPixelAction):
        super().save_action(action)
        action.window_title = self.window_combo.current_text()
        action.target_color = self.input_color.text()
        action.tolerance = self.spin_tol.value()
        action.target_variable = self.input_var.text()
        action.out_x_var = self.input_x_var.text()
        action.out_y_var = self.input_y_var.text()
        action.capture_mode = "gdi"
        action.crop_x, action.crop_y, action.crop_w, action.crop_h = self._crop
