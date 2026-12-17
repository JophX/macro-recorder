"""Trigger Manager Dialog."""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, 
    QSplitter, QWidget, QFormLayout, QLineEdit, QComboBox, QDoubleSpinBox, 
    QCheckBox, QLabel, QMessageBox
)
from PySide6.QtCore import Qt
from core.triggers import TriggerConfig
from ui.action_dialogs.window_combo import WindowComboWidget
from ui.action_dialogs.overlay import RegionSelectorDialog, pil_to_qpixmap
from core.image_finder import capture_window

class TriggerManagerDialog(QDialog):
    def __init__(self, parent=None, triggers=None):
        super().__init__(parent)
        self.setWindowTitle("Background Triggers Manager")
        self.resize(750, 500)
        self.triggers = [t.to_dict() for t in triggers] if triggers else []
        self.current_idx = -1
        
        layout = QVBoxLayout(self)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter)
        
        # Left Panel: List
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        self.list_widget = QListWidget()
        self.list_widget.currentRowChanged.connect(self._on_select)
        left_layout.addWidget(self.list_widget)
        
        btn_layout = QHBoxLayout()
        btn_add = QPushButton("＋ Add")
        btn_add.clicked.connect(self._add_trigger)
        btn_del = QPushButton("✕ Delete")
        btn_del.clicked.connect(self._del_trigger)
        btn_layout.addWidget(btn_add)
        btn_layout.addWidget(btn_del)
        left_layout.addLayout(btn_layout)
        
        splitter.addWidget(left_panel)
        
        # Right Panel: Editor
        self.right_panel = QWidget()
        form = QFormLayout(self.right_panel)
        
        self.chk_enabled = QCheckBox("Enabled")
        form.addRow("", self.chk_enabled)
        
        self.inp_name = QLineEdit()
        form.addRow("Trigger Name:", self.inp_name)
        
        self.combo_type = QComboBox()
        self.combo_type.addItems(["image", "pixel", "ocr"])
        form.addRow("Condition Type:", self.combo_type)
        
        self.window_combo = WindowComboWidget()
        form.addRow("Target Window:", self.window_combo)
        
        reg_layout = QHBoxLayout()
        self.btn_region = QPushButton("Pick Region/Target...")
        self.btn_region.clicked.connect(self._pick_region)
        self.lbl_region = QLabel("No region selected")
        reg_layout.addWidget(self.btn_region)
        reg_layout.addWidget(self.lbl_region)
        form.addRow("Region & Target:", reg_layout)
        
        self.inp_target = QLineEdit()
        self.inp_target.setPlaceholderText("OCR Text / Pixel Hex / Base64 Image")
        form.addRow("Target Data:", self.inp_target)
        
        self.spin_freq = QDoubleSpinBox()
        self.spin_freq.setRange(0.1, 60.0)
        self.spin_freq.setSuffix(" sec")
        form.addRow("Scan Frequency:", self.spin_freq)
        
        self.spin_cd = QDoubleSpinBox()
        self.spin_cd.setRange(0.0, 3600.0)
        self.spin_cd.setSuffix(" sec")
        form.addRow("Cooldown:", self.spin_cd)
        
        self.combo_action = QComboBox()
        self.combo_action.addItems(["goto_label", "beep"])
        form.addRow("Action on Trigger:", self.combo_action)
        
        self.inp_action_target = QLineEdit()
        self.inp_action_target.setPlaceholderText("Heal_Label")
        form.addRow("Action Target:", self.inp_action_target)
        
        # Save edits to dictionary live
        self.inp_name.textChanged.connect(lambda t: self._save_field("name", t))
        self.chk_enabled.toggled.connect(lambda t: self._save_field("enabled", t))
        self.combo_type.currentTextChanged.connect(lambda t: self._save_field("condition_type", t))
        self.window_combo.combo.currentTextChanged.connect(lambda t: self._save_field("window_title", t))
        self.inp_target.textChanged.connect(lambda t: self._save_field("target_data", t))
        self.spin_freq.valueChanged.connect(lambda t: self._save_field("frequency_sec", t))
        self.spin_cd.valueChanged.connect(lambda t: self._save_field("cooldown_sec", t))
        self.combo_action.currentTextChanged.connect(lambda t: self._save_field("action_type", t))
        self.inp_action_target.textChanged.connect(lambda t: self._save_field("action_target", t))

        splitter.addWidget(self.right_panel)
        splitter.setSizes([250, 500])
        
        # Bottom Buttons
        bot_layout = QHBoxLayout()
        bot_layout.addStretch()
        btn_ok = QPushButton("Save && Close")
        btn_ok.setProperty("class", "primary")
        btn_ok.clicked.connect(self.accept)
        bot_layout.addWidget(btn_ok)
        layout.addLayout(bot_layout)
        
        self._refresh_list()
        if self.triggers:
            self.list_widget.setCurrentRow(0)
        else:
            self.right_panel.setEnabled(False)

    def _save_field(self, key, value):
        if self.current_idx >= 0:
            self.triggers[self.current_idx][key] = value
            if key == "name":
                self.list_widget.item(self.current_idx).setText(value)

    def _add_trigger(self):
        new_trig = TriggerConfig(name=f"Trigger {len(self.triggers)+1}").to_dict()
        self.triggers.append(new_trig)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self.triggers)-1)

    def _del_trigger(self):
        if self.current_idx >= 0:
            self.triggers.pop(self.current_idx)
            self._refresh_list()

    def _refresh_list(self):
        self.list_widget.clear()
        for t in self.triggers:
            self.list_widget.addItem(t.get("name", "Unnamed"))

    def _on_select(self, idx):
        self.current_idx = idx
        if idx < 0:
            self.right_panel.setEnabled(False)
            return
            
        self.right_panel.setEnabled(True)
        t = self.triggers[idx]
        
        # Block signals while loading
        self.inp_name.blockSignals(True)
        self.inp_name.setText(t.get("name", ""))
        self.inp_name.blockSignals(False)
        
        self.chk_enabled.setChecked(t.get("enabled", True))
        self.combo_type.setCurrentText(t.get("condition_type", "image"))
        self.window_combo.set_text(t.get("window_title", ""))
        self.inp_target.setText(t.get("target_data", ""))
        self.spin_freq.setValue(t.get("frequency_sec", 1.0))
        self.spin_cd.setValue(t.get("cooldown_sec", 30.0))
        self.combo_action.setCurrentText(t.get("action_type", "goto_label"))
        self.inp_action_target.setText(t.get("action_target", ""))
        
        w, h = t.get("crop_w", 0), t.get("crop_h", 0)
        if w > 0 and h > 0:
            self.lbl_region.setText(f"Region: {w}x{h}")
        else:
            self.lbl_region.setText("Full screen")

    def _pick_region(self):
        if self.current_idx < 0: return
        win = self.window_combo.current_text()
        img = capture_window(win, "gdi")
        if not img:
            QMessageBox.warning(self, "Error", "Could not capture window.")
            return
            
        pixmap = pil_to_qpixmap(img)
        self.setWindowOpacity(0.0)
        self.selector = RegionSelectorDialog(pixmap, self)
        self.selector.selection_complete.connect(self._on_region_picked)
        self.selector.finished.connect(lambda: self.setWindowOpacity(1.0))
        self.selector.exec()

    def _on_region_picked(self, x, y, w, h, b64):
        t = self.triggers[self.current_idx]
        t["crop_x"], t["crop_y"], t["crop_w"], t["crop_h"] = x, y, w, h
        self.lbl_region.setText(f"Region: {w}x{h}")
        
        if self.combo_type.currentText() == "image":
            self.inp_target.setText(b64)
            
        self.setWindowOpacity(1.0)
