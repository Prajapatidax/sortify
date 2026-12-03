"""
Sortify - Header Toolbar with Quick Search & Theme Switcher
"""

from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy
)
from PySide6.QtCore import Qt, Signal

class HeaderToolbar(QFrame):
    """Header bar with page titles, global quick search, and theme switcher."""

    theme_toggled = Signal()       # Emitted when theme button clicked
    quick_search = Signal(str)     # Emitted when user types search query

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("HeaderToolbar")
        self.current_theme = "Dark"
        self._init_ui()

    def _init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 10, 20, 10)
        layout.setSpacing(16)

        # Page Title
        self.title_label = QLabel("Dashboard")
        self.title_label.setObjectName("HeaderTitle")
        layout.addWidget(self.title_label)

        layout.addStretch()

        # Global Quick Search Input (Google Drive style floating search pill)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Quick search files...")
        self.search_input.setFixedWidth(280)
        self.search_input.textChanged.connect(self.quick_search.emit)
        layout.addWidget(self.search_input)

        # Theme Switcher Button (Google Pill Button)
        self.theme_btn = QPushButton("🌙 Dark Mode")
        self.theme_btn.setCursor(Qt.PointingHandCursor)
        self.theme_btn.clicked.connect(self._on_theme_toggle)
        layout.addWidget(self.theme_btn)

    def set_title(self, title: str):
        self.title_label.setText(title)

    def _on_theme_toggle(self):
        if self.current_theme == "Dark":
            self.current_theme = "Light"
            self.theme_btn.setText("☀️ Light Mode")
        else:
            self.current_theme = "Dark"
            self.theme_btn.setText("🌙 Dark Mode")
        self.theme_toggled.emit()
