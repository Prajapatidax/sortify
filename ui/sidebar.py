"""
Sortify - Modern Windows 11 Navigation Sidebar
"""

from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSpacerItem, QSizePolicy
)
from PySide6.QtCore import Qt, Signal
from config import APP_NAME, APP_VERSION

class Sidebar(QFrame):
    """Navigation Sidebar with Fluent Design Styling."""

    page_changed = Signal(int)  # Signal emitted with target page index

    NAV_ITEMS = [
        ("Dashboard", 0, "📊"),
        ("Organize Files", 1, "📂"),
        ("Search", 2, "🔍"),
        ("Integrity Check", 3, "🛡️"),
        ("Access Check", 4, "🔒"),
        ("Cloud Storage (Web)", 5, "☁️"),
        ("Duplicates", 6, "👯"),
        ("History", 7, "📜"),
        ("Statistics", 8, "📈"),
        ("Settings", 9, "⚙️"),
        ("About", 10, "ℹ️"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SidebarFrame")
        self.setFixedWidth(220)
        self.buttons = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 16, 12, 16)
        layout.setSpacing(6)

        # Brand Header
        brand_layout = QHBoxLayout()
        brand_layout.setContentsMargins(8, 0, 8, 12)
        
        logo_label = QLabel("✨")
        logo_label.setStyleSheet("font-size: 22px;")
        
        title_box = QVBoxLayout()
        title_label = QLabel(APP_NAME)
        title_label.setStyleSheet("font-size: 16px; font-weight: 800; color: #1a73e8; letter-spacing: -0.5px;")
        
        ver_label = QLabel(f"v{APP_VERSION}")
        ver_label.setObjectName("MutedText")
        ver_label.setStyleSheet("font-size: 10px; font-weight: 600;")
        
        title_box.addWidget(title_label)
        title_box.addWidget(ver_label)
        
        brand_layout.addWidget(logo_label)
        brand_layout.addLayout(title_box)
        brand_layout.addStretch()
        
        layout.addLayout(brand_layout)

        # Navigation Category Divider Label
        section_label = QLabel("MAIN MENU")
        section_label.setObjectName("MutedText")
        section_label.setStyleSheet("font-size: 10px; font-weight: 700; padding-left: 12px; margin-top: 8px; letter-spacing: 0.8px;")
        layout.addWidget(section_label)

        # Navigation Buttons
        for name, index, icon in self.NAV_ITEMS:
            btn = QPushButton(f"{icon}  {name}")
            btn.setObjectName("NavButton")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked=False, idx=index: self._on_nav_clicked(idx))
            self.buttons.append(btn)
            layout.addWidget(btn)

        layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding))

        # Bottom System Info Badge
        status_card = QFrame()
        status_card.setProperty("class", "card")
        status_card.setStyleSheet("padding: 10px 14px; border-radius: 14px;")
        sc_layout = QVBoxLayout(status_card)
        sc_layout.setContentsMargins(4, 4, 4, 4)
        
        sys_status = QLabel("🟢 Offline & Secure")
        sys_status.setStyleSheet("font-size: 11px; font-weight: 700; color: #34a853;")
        sc_layout.addWidget(sys_status)
        
        layout.addWidget(status_card)

        # Set default active index
        self.set_active_page(0)

    def _on_nav_clicked(self, page_index: int):
        self.set_active_page(page_index)
        self.page_changed.emit(page_index)

    def set_active_page(self, index: int):
        for i, btn in enumerate(self.buttons):
            is_active = (i == index)
            btn.setProperty("active", "true" if is_active else "false")
            btn.setChecked(is_active)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
