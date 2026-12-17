"""Global Settings Dialog."""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QPushButton, QHBoxLayout, QComboBox, QFileDialog
)
from core.settings_manager import SettingsManager

class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Application Settings")
        self.setMinimumWidth(500)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        # Tesseract Path
        tess_layout = QHBoxLayout()
        self.input_tess_path = QLineEdit(SettingsManager.get("tesseract_path"))
        btn_browse_tess = QPushButton("Browse...")
        btn_browse_tess.clicked.connect(self._browse_tesseract)
        tess_layout.addWidget(self.input_tess_path)
        tess_layout.addWidget(btn_browse_tess)
        form.addRow("Tesseract Path (.exe):", tess_layout)

        # Tessdata Path
        tessdata_layout = QHBoxLayout()
        self.input_tessdata_path = QLineEdit(SettingsManager.get("tessdata_path"))
        btn_browse_tessdata = QPushButton("Browse...")
        btn_browse_tessdata.clicked.connect(self._browse_tessdata)
        tessdata_layout.addWidget(self.input_tessdata_path)
        tessdata_layout.addWidget(btn_browse_tessdata)
        form.addRow("Tessdata Directory:", tessdata_layout)

        # Default Capture Mode
        self.combo_capture = QComboBox()
        self.combo_capture.addItems(["gdi", "dxgi", "auto"])
        self.combo_capture.setCurrentText(SettingsManager.get("default_capture_mode"))
        form.addRow("Default Capture Mode:", self.combo_capture)

        layout.addLayout(form)
        layout.addStretch()

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("Save")
        btn_save.setProperty("class", "primary")
        btn_save.clicked.connect(self._save_settings)
        btn_layout.addWidget(btn_cancel)
        btn_layout.addWidget(btn_save)
        layout.addLayout(btn_layout)

    def _browse_tesseract(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select tesseract.exe", "", "Executables (*.exe);;All Files (*)")
        if path:
            self.input_tess_path.setText(path)

    def _browse_tessdata(self):
        path = QFileDialog.getExistingDirectory(self, "Select tessdata folder")
        if path:
            self.input_tessdata_path.setText(path)

    def _save_settings(self):
        settings = SettingsManager.load()
        settings["tesseract_path"] = self.input_tess_path.text().strip()
        settings["tessdata_path"] = self.input_tessdata_path.text().strip()
        settings["default_capture_mode"] = self.combo_capture.currentText()
        SettingsManager.save(settings)
        self.accept()
