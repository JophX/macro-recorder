"""Script Optimiser dialog — analyses macro patterns and suggests improvements."""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QWidget, QCheckBox, QFrame, QProgressBar,
    QMessageBox, QSizePolicy, QApplication
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QColor

from ui.theme import Colors
from core.optimiser import MacroOptimiser, OptimiserReport, Suggestion, build_ai_prompt, parse_ai_response
from core.actions import Action
from typing import List


class SuggestionWidget(QFrame):
    """A single suggestion row with checkbox, icon, title, and description."""

    toggled = Signal(str, bool)       # id, checked
    hovered = Signal(list)            # affected_rows

    CATEGORY_ICONS = {
        "jitter": "🎯",
        "noise": "🌊",
        "waits": "🧹",
        "duplicates": "🔁",
        "timing": "⏱",
        "loops": "🔄",
    }

    SEVERITY_COLORS = {
        "info": Colors.ACCENT_BLUE,
        "warning": Colors.ACCENT_ORANGE,
        "important": Colors.ACCENT_RED,
    }

    def __init__(self, suggestion: Suggestion, parent=None):
        super().__init__(parent)
        self._suggestion = suggestion
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(f"""
            SuggestionWidget {{
                background: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 6px;
                padding: 6px;
            }}
            SuggestionWidget:hover {{
                border-color: {Colors.ACCENT_BLUE};
                background: {Colors.BG_LIGHT};
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(8)

        # Checkbox
        self.checkbox = QCheckBox()
        self.checkbox.setChecked(suggestion.auto_fixable)
        self.checkbox.setToolTip("Include this optimisation")
        self.checkbox.toggled.connect(lambda checked: self.toggled.emit(suggestion.id, checked))
        layout.addWidget(self.checkbox)

        # Icon
        icon = self.CATEGORY_ICONS.get(suggestion.category, "⚙")
        icon_label = QLabel(icon)
        icon_label.setFixedWidth(22)
        icon_font = QFont()
        icon_font.setPointSize(13)
        icon_label.setFont(icon_font)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_label)

        # Text content
        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        text_layout.setContentsMargins(0, 0, 0, 0)

        # Title with severity color
        sev_color = self.SEVERITY_COLORS.get(suggestion.severity, Colors.TEXT_PRIMARY)
        title_label = QLabel(suggestion.title)
        title_label.setStyleSheet(f"""
            color: {sev_color};
            font-weight: bold;
            font-size: 10pt;
            background: transparent;
            border: none;
        """)
        text_layout.addWidget(title_label)

        # Description
        desc_label = QLabel(suggestion.description)
        desc_label.setWordWrap(True)
        desc_label.setStyleSheet(f"""
            color: {Colors.TEXT_MUTED};
            font-size: 8.5pt;
            background: transparent;
            border: none;
        """)
        text_layout.addWidget(desc_label)

        layout.addLayout(text_layout, 1)

        # Steps badge
        steps_text = f"{len(suggestion.affected_rows)} steps"
        steps_label = QLabel(steps_text)
        steps_label.setStyleSheet(f"""
            color: {Colors.TEXT_MUTED};
            font-size: 8pt;
            background: {Colors.BG_DARKEST};
            border-radius: 4px;
            padding: 2px 6px;
            border: none;
        """)
        steps_label.setFixedHeight(20)
        layout.addWidget(steps_label)

    def enterEvent(self, event):
        self.hovered.emit(self._suggestion.affected_rows)
        super().enterEvent(event)

    @property
    def suggestion_id(self) -> str:
        return self._suggestion.id

    @property
    def is_checked(self) -> bool:
        return self.checkbox.isChecked()


class OptimiserDialog(QDialog):
    """Main optimiser dialog with analysis results and AI integration."""

    def __init__(self, actions: List[Action], parent=None):
        super().__init__(parent)
        self._actions = actions
        self._report: OptimiserReport = None
        self._result_actions: List[Action] = None
        self._suggestion_widgets: List[SuggestionWidget] = []

        self.setWindowTitle("🔧 Script Optimiser")
        self.setMinimumSize(560, 480)
        self.resize(620, 560)
        self.setStyleSheet(f"""
            QDialog {{
                background: {Colors.BG_DARK};
            }}
        """)

        self._build_ui()
        self._run_analysis()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 14, 16, 14)
        main_layout.setSpacing(12)

        # ── Header ──
        header = QLabel("🔧  Script Optimiser")
        header.setStyleSheet(f"""
            color: {Colors.TEXT_PRIMARY};
            font-size: 15pt;
            font-weight: bold;
            background: transparent;
        """)
        main_layout.addWidget(header)

        # ── Stats bar ──
        self._stats_label = QLabel("Analysing...")
        self._stats_label.setStyleSheet(f"""
            color: {Colors.TEXT_SECONDARY};
            font-size: 9.5pt;
            background: transparent;
        """)
        main_layout.addWidget(self._stats_label)

        # ── Suggestions scroll area ──
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setStyleSheet(f"""
            QScrollArea {{
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 6px;
                background: {Colors.BG_DARKEST};
            }}
        """)

        self._scroll_content = QWidget()
        self._scroll_layout = QVBoxLayout(self._scroll_content)
        self._scroll_layout.setContentsMargins(8, 8, 8, 8)
        self._scroll_layout.setSpacing(6)
        self._scroll_layout.addStretch()
        self._scroll.setWidget(self._scroll_content)
        main_layout.addWidget(self._scroll, 1)

        # ── Complexity meter ──
        complexity_frame = QFrame()
        complexity_frame.setStyleSheet(f"""
            QFrame {{
                background: {Colors.BG_MEDIUM};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 6px;
                padding: 8px;
            }}
        """)
        complexity_layout = QVBoxLayout(complexity_frame)
        complexity_layout.setSpacing(6)
        complexity_layout.setContentsMargins(10, 8, 10, 8)

        ai_header = QLabel("🤖  AI Assistance")
        ai_header.setStyleSheet(f"""
            color: {Colors.TEXT_PRIMARY};
            font-weight: bold;
            font-size: 10pt;
            background: transparent;
            border: none;
        """)
        complexity_layout.addWidget(ai_header)

        # Progress bar for complexity
        bar_row = QHBoxLayout()
        bar_label = QLabel("Complexity:")
        bar_label.setStyleSheet(f"color: {Colors.TEXT_SECONDARY}; font-size: 9pt; background: transparent; border: none;")
        bar_row.addWidget(bar_label)

        self._complexity_bar = QProgressBar()
        self._complexity_bar.setRange(0, 100)
        self._complexity_bar.setFixedHeight(16)
        self._complexity_bar.setTextVisible(True)
        self._complexity_bar.setFormat("%v/100")
        self._complexity_bar.setStyleSheet(f"""
            QProgressBar {{
                background: {Colors.BG_DARKEST};
                border: 1px solid {Colors.BORDER_MEDIUM};
                border-radius: 4px;
                text-align: center;
                color: {Colors.TEXT_SECONDARY};
                font-size: 8pt;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {Colors.ACCENT_GREEN}, stop:0.5 {Colors.ACCENT_ORANGE}, stop:1 {Colors.ACCENT_RED});
                border-radius: 3px;
            }}
        """)
        bar_row.addWidget(self._complexity_bar, 1)
        complexity_layout.addLayout(bar_row)

        self._complexity_hint = QLabel("")
        self._complexity_hint.setWordWrap(True)
        self._complexity_hint.setStyleSheet(f"""
            color: {Colors.TEXT_MUTED};
            font-size: 8.5pt;
            background: transparent;
            border: none;
        """)
        complexity_layout.addWidget(self._complexity_hint)

        # AI Buttons
        ai_btn_row = QHBoxLayout()
        ai_btn_row.setSpacing(8)

        self._btn_copy_ai = QPushButton("📋  Copy for AI")
        self._btn_copy_ai.setToolTip("Copy macro data + instructions to clipboard for an AI assistant")
        self._btn_copy_ai.setFixedHeight(32)
        self._btn_copy_ai.setStyleSheet(f"""
            QPushButton {{
                background: {Colors.BG_LIGHT};
                color: {Colors.ACCENT_CYAN};
                border: 1px solid {Colors.ACCENT_CYAN};
                border-radius: 5px;
                font-weight: bold;
                font-size: 9pt;
                padding: 0 12px;
            }}
            QPushButton:hover {{
                background: {Colors.ACCENT_CYAN};
                color: {Colors.BG_DARKEST};
            }}
        """)
        self._btn_copy_ai.clicked.connect(self._on_copy_for_ai)
        ai_btn_row.addWidget(self._btn_copy_ai)

        self._btn_paste_ai = QPushButton("📋  Paste AI Results")
        self._btn_paste_ai.setToolTip("Paste optimised actions from AI clipboard response")
        self._btn_paste_ai.setFixedHeight(32)
        self._btn_paste_ai.setStyleSheet(f"""
            QPushButton {{
                background: {Colors.BG_LIGHT};
                color: {Colors.ACCENT_PURPLE};
                border: 1px solid {Colors.ACCENT_PURPLE};
                border-radius: 5px;
                font-weight: bold;
                font-size: 9pt;
                padding: 0 12px;
            }}
            QPushButton:hover {{
                background: {Colors.ACCENT_PURPLE};
                color: {Colors.BG_DARKEST};
            }}
        """)
        self._btn_paste_ai.clicked.connect(self._on_paste_ai_results)
        ai_btn_row.addWidget(self._btn_paste_ai)
        complexity_layout.addLayout(ai_btn_row)

        main_layout.addWidget(complexity_frame)

        # ── Bottom buttons ──
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch()

        self._btn_cancel = QPushButton("Cancel")
        self._btn_cancel.setFixedSize(100, 34)
        self._btn_cancel.setStyleSheet(f"""
            QPushButton {{
                background: {Colors.BG_LIGHTER};
                color: {Colors.TEXT_SECONDARY};
                border: 1px solid {Colors.BORDER_LIGHT};
                border-radius: 5px;
                font-size: 9.5pt;
            }}
            QPushButton:hover {{
                background: {Colors.BG_LIGHT};
                border-color: {Colors.TEXT_MUTED};
            }}
        """)
        self._btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self._btn_cancel)

        self._btn_apply = QPushButton("✅  Apply Selected")
        self._btn_apply.setFixedSize(150, 34)
        self._btn_apply.setStyleSheet(f"""
            QPushButton {{
                background: {Colors.ACCENT_GREEN};
                color: white;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 9.5pt;
            }}
            QPushButton:hover {{
                background: #4cc95f;
            }}
            QPushButton:disabled {{
                background: {Colors.BG_LIGHTER};
                color: {Colors.TEXT_DISABLED};
            }}
        """)
        self._btn_apply.clicked.connect(self._on_apply)
        btn_row.addWidget(self._btn_apply)

        main_layout.addLayout(btn_row)

    def _run_analysis(self):
        """Run the optimiser and populate the UI."""
        optimiser = MacroOptimiser(self._actions)
        self._report = optimiser.analyse()
        self._optimiser = optimiser

        # Update stats
        stats = self._report.stats
        sug_count = stats["suggestion_count"]
        self._stats_label.setText(
            f"📊  {stats['total_actions']} actions analysed  •  "
            f"{sug_count} suggestion{'s' if sug_count != 1 else ''} found  •  "
            f"{stats['auto_fixable']} auto-fixable"
        )

        # Populate suggestions
        # Remove stretch before adding widgets
        stretch_item = self._scroll_layout.takeAt(self._scroll_layout.count() - 1)

        if not self._report.suggestions:
            empty = QLabel("✨  No optimisations needed — your macro looks clean!")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet(f"""
                color: {Colors.ACCENT_GREEN};
                font-size: 11pt;
                padding: 30px;
                background: transparent;
            """)
            self._scroll_layout.addWidget(empty)
            self._btn_apply.setEnabled(False)
        else:
            for sug in self._report.suggestions:
                widget = SuggestionWidget(sug)
                widget.hovered.connect(self._on_suggestion_hovered)
                self._scroll_layout.addWidget(widget)
                self._suggestion_widgets.append(widget)

        self._scroll_layout.addStretch()

        # Update complexity meter
        score = self._report.complexity_score
        self._complexity_bar.setValue(score)

        if score < 30:
            self._complexity_hint.setText(
                "This macro is simple enough for all optimisations to be applied locally."
            )
        elif score < 70:
            self._complexity_hint.setText(
                "This macro has moderate complexity. Local optimisations will help, "
                "but AI could suggest structural improvements."
            )
        else:
            self._complexity_hint.setText(
                "This macro has high complexity with logic/vision actions. "
                "Consider using the AI assistant for deeper restructuring."
            )

    def _on_suggestion_hovered(self, rows: list):
        """Highlight affected rows in the parent's action list."""
        parent = self.parent()
        if parent and hasattr(parent, "action_list"):
            if rows:
                parent.action_list.highlight_row(rows[0])

    def _on_copy_for_ai(self):
        """Copy macro data + AI prompt to clipboard."""
        prompt = build_ai_prompt(self._actions)
        clipboard = QApplication.clipboard()
        clipboard.setText(prompt)

        self._btn_copy_ai.setText("✅  Copied!")
        self._btn_copy_ai.setStyleSheet(f"""
            QPushButton {{
                background: {Colors.ACCENT_GREEN};
                color: white;
                border: none;
                border-radius: 5px;
                font-weight: bold;
                font-size: 9pt;
                padding: 0 12px;
            }}
        """)

        # Reset button after 2 seconds
        from PySide6.QtCore import QTimer
        QTimer.singleShot(2000, self._reset_copy_button)

    def _reset_copy_button(self):
        self._btn_copy_ai.setText("📋  Copy for AI")
        self._btn_copy_ai.setStyleSheet(f"""
            QPushButton {{
                background: {Colors.BG_LIGHT};
                color: {Colors.ACCENT_CYAN};
                border: 1px solid {Colors.ACCENT_CYAN};
                border-radius: 5px;
                font-weight: bold;
                font-size: 9pt;
                padding: 0 12px;
            }}
            QPushButton:hover {{
                background: {Colors.ACCENT_CYAN};
                color: {Colors.BG_DARKEST};
            }}
        """)

    def _on_paste_ai_results(self):
        """Parse AI results from clipboard and preview."""
        clipboard = QApplication.clipboard()
        text = clipboard.text()

        if not text or not text.strip():
            QMessageBox.warning(self, "Empty Clipboard",
                                "The clipboard is empty. Copy the AI's response first.")
            return

        actions = parse_ai_response(text)
        if actions is None:
            QMessageBox.warning(self, "Parse Error",
                                "Could not find a valid JSON action array in the clipboard.\n\n"
                                "Make sure the AI's response contains a JSON array wrapped in "
                                "```json code fences or as a raw JSON array.")
            return

        # Preview
        old_count = len(self._actions)
        new_count = len(actions)
        result = QMessageBox.question(
            self, "Import AI Results",
            f"Parsed {new_count} actions from AI response.\n"
            f"(Original: {old_count} actions)\n\n"
            f"Replace the current macro with the AI-optimised version?\n"
            f"(You can Ctrl+Z to undo)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
        )

        if result == QMessageBox.StandardButton.Yes:
            self._result_actions = actions
            self.accept()

    def _on_apply(self):
        """Apply selected suggestions."""
        selected_ids = [w.suggestion_id for w in self._suggestion_widgets if w.is_checked]

        if not selected_ids:
            QMessageBox.information(self, "No Selection",
                                    "No optimisations selected. Check the boxes next to "
                                    "the suggestions you want to apply.")
            return

        try:
            self._result_actions = self._optimiser.apply(self._report, selected_ids)
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Optimiser Error",
                                 f"Failed to apply optimisations:\n{e}")

    def get_result(self) -> List[Action]:
        """Get the optimised action list after the dialog is accepted."""
        return self._result_actions
