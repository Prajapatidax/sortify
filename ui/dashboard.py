"""
Sortify - Overview Dashboard View
"""

import shutil
from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QLabel,
    QPushButton, QProgressBar, QListWidget
)
from PySide6.QtCore import Qt, Signal
from core.utils import format_bytes
from core.database import DatabaseManager


class StatCard(QFrame):
    """Reusable Statistical Metric Card Component styled with Google One rounded aesthetics."""

    def __init__(self, title: str, value: str, icon: str, color: str = "#1a73e8", parent=None):
        super().__init__(parent)
        self.setProperty("class", "card")
        self.setStyleSheet(f"""
            QFrame {{
                border-radius: 16px;
            }}
        """)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)
        
        icon_label = QLabel(icon)
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setFixedSize(48, 48)
        icon_label.setStyleSheet(f"""
            font-size: 24px;
            background-color: {color}1a;
            color: {color};
            border-radius: 14px;
            border: 1px solid {color}33;
        """)
        
        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        
        lbl_title = QLabel(title)
        lbl_title.setObjectName("MutedText")
        lbl_title.setStyleSheet("font-size: 12px; font-weight: 600;")
        
        self.lbl_val = QLabel(value)
        self.lbl_val.setObjectName("CardValue")
        self.lbl_val.setStyleSheet("font-size: 20px; font-weight: 800; letter-spacing: -0.3px;")
        
        text_layout.addWidget(lbl_title)
        text_layout.addWidget(self.lbl_val)
        
        layout.addWidget(icon_label)
        layout.addLayout(text_layout)
        layout.addStretch()

    def set_value(self, value: str):
        self.lbl_val.setText(value)


class DashboardPage(QWidget):
    """Main Application Overview Dashboard View."""

    navigate_request = Signal(int)  # Emit target page index for navigation shortcuts

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self.refresh_dashboard()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(20)

        # Header Welcome Banner (Google One Signature Gradient Card)
        banner = QFrame()
        banner.setProperty("class", "card")
        banner.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1a73e8, stop:1 #4285f4);
                border-radius: 18px;
                border: none;
            }
        """)
        banner_layout = QHBoxLayout(banner)
        banner_layout.setContentsMargins(28, 22, 28, 22)
        
        b_text_box = QVBoxLayout()
        b_title = QLabel("Welcome to Sortify File Engine")
        b_title.setStyleSheet("font-size: 20px; font-weight: 800; color: #ffffff;")
        b_sub = QLabel("Smart, instant & offline file organization powered by high-performance rules and AI plugins.")
        b_sub.setStyleSheet("font-size: 13px; color: #e8f0fe;")
        b_text_box.addWidget(b_title)
        b_text_box.addWidget(b_sub)
        
        btn_organize_now = QPushButton("🚀 Start Organizing")
        btn_organize_now.setCursor(Qt.PointingHandCursor)
        btn_organize_now.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #1a73e8;
                font-weight: 700;
                font-size: 13px;
                padding: 10px 24px;
                border-radius: 18px;
                border: none;
            }
            QPushButton:hover {
                background-color: #f1f3f4;
                color: #1557b0;
            }
        """)
        btn_organize_now.clicked.connect(lambda: self.navigate_request.emit(1))
        
        banner_layout.addLayout(b_text_box)
        banner_layout.addStretch()
        banner_layout.addWidget(btn_organize_now)
        
        main_layout.addWidget(banner)

        # Grid of Stats Cards (Google 4-Color Palette: Blue, Green, Yellow, Red)
        grid = QGridLayout()
        grid.setSpacing(16)

        self.card_total = StatCard("Total Organized", "0 Files", "📁", "#1a73e8")
        self.card_images = StatCard("Images", "0 Files", "🖼️", "#fbbc04")
        self.card_videos = StatCard("Videos", "0 Files", "🎥", "#ea4335")
        self.card_docs = StatCard("Documents", "0 Files", "📄", "#34a853")
        self.card_code = StatCard("Programming", "0 Files", "💻", "#1a73e8")
        self.card_archives = StatCard("Archives", "0 Files", "📦", "#ea4335")

        grid.addWidget(self.card_total, 0, 0)
        grid.addWidget(self.card_images, 0, 1)
        grid.addWidget(self.card_videos, 0, 2)
        grid.addWidget(self.card_docs, 1, 0)
        grid.addWidget(self.card_code, 1, 1)
        grid.addWidget(self.card_archives, 1, 2)

        main_layout.addLayout(grid)

        # Lower Split Pane (Recent Activity + Storage Meter)
        lower_layout = QHBoxLayout()
        lower_layout.setSpacing(16)

        # Recent Activity Card
        activity_card = QFrame()
        activity_card.setProperty("class", "card")
        act_layout = QVBoxLayout(activity_card)
        act_layout.setContentsMargins(18, 18, 18, 18)
        
        act_title = QLabel("Recent Activity")
        act_title.setObjectName("SectionTitle")
        
        self.activity_list = QListWidget()
        act_layout.addWidget(act_title)
        act_layout.addWidget(self.activity_list)
        
        lower_layout.addWidget(activity_card, 2)

        # Disk Storage Card
        storage_card = QFrame()
        storage_card.setProperty("class", "card")
        st_layout = QVBoxLayout(storage_card)
        st_layout.setContentsMargins(18, 18, 18, 18)
        
        st_title = QLabel("Storage Metrics")
        st_title.setObjectName("SectionTitle")
        
        st_sub = QLabel("Primary System Drive")
        st_sub.setObjectName("MutedText")
        
        self.storage_progress = QProgressBar()
        self.storage_progress.setTextVisible(True)
        self.storage_progress.setStyleSheet(
            "QProgressBar { height: 16px; border-radius: 8px; text-align: center; font-weight: 700; } "
            "QProgressBar::chunk { background-color: #1a73e8; border-radius: 8px; }"
        )
        
        self.st_info = QLabel("Calculating storage...")
        self.st_info.setObjectName("MutedText")

        btn_scan_dups = QPushButton("🔍 Scan Duplicates")
        btn_scan_dups.setCursor(Qt.PointingHandCursor)
        btn_scan_dups.clicked.connect(lambda: self.navigate_request.emit(6))

        st_layout.addWidget(st_title)
        st_layout.addWidget(st_sub)
        st_layout.addWidget(self.storage_progress)
        st_layout.addWidget(self.st_info)
        st_layout.addStretch()
        st_layout.addWidget(btn_scan_dups)

        lower_layout.addWidget(storage_card, 1)

        main_layout.addLayout(lower_layout)

    def refresh_dashboard(self):
        """Loads live statistics, storage info, and recent activity from SQLite."""
        db = DatabaseManager()
        stats = db.get_total_statistics()

        total = stats.get("total_organized", 0)
        cat_counts = stats.get("category_counts", {})

        self.card_total.set_value(f"{total} Files")
        self.card_images.set_value(f"{cat_counts.get('Images', 0)} Files")
        self.card_videos.set_value(f"{cat_counts.get('Videos', 0)} Files")
        self.card_docs.set_value(f"{cat_counts.get('Documents', 0)} Files")
        self.card_code.set_value(f"{cat_counts.get('Programming', 0)} Files")
        self.card_archives.set_value(f"{cat_counts.get('Archives', 0)} Files")

        # Storage Metrics
        try:
            total_b, used_b, free_b = shutil.disk_usage(Path.home())
            pct = int((used_b / total_b) * 100)
            self.storage_progress.setValue(pct)
            self.st_info.setText(f"Used: {format_bytes(used_b)} | Free: {format_bytes(free_b)}")
        except Exception:
            self.st_info.setText("Storage stats unavailable")

        # Recent Activity List
        self.activity_list.clear()
        history = db.get_history(limit=10, include_undone=True)
        if not history:
            self.activity_list.addItem("Ready for file operations. Select a folder in 'File Organizer'.")
        else:
            for item in history:
                status_mark = "↩️ [Undone]" if item.get("is_undone") else "✅"
                src_name = Path(item["source_path"]).name
                op_str = f"{status_mark} {item['operation_type'].capitalize()}: '{src_name}' ➔ {item['category']}/{item['subcategory']}"
                self.activity_list.addItem(op_str)
