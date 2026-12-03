"""
Sortify v3.0.0 - Cloud Storage Portal Launcher (PySide6)
Provides a clean, single-click launcher for the Sortify Cloud Web Portal
with built-in Terms and Conditions and a sleek, modern visual presentation.
"""

from pathlib import Path
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QGridLayout, QMessageBox, QSizePolicy, QScrollArea
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor

from config import CLOUD_LOG_PATH
from core.cloud_server_manager import CloudServerManager, CloudServerLauncherWorker
from core.utils import logger


class FeatureCard(QFrame):
    """Modern, beautifully styled feature showcase card with circular icon badge."""

    def __init__(self, icon: str, title: str, description: str, badge_bg: str, badge_fg: str, parent=None):
        super().__init__(parent)
        self.setProperty("class", "card")
        self.setStyleSheet(f"""
            QFrame {{
                border-radius: 16px;
                padding: 4px;
            }}
        """)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.setMinimumHeight(115)
        self._init_ui(icon, title, description, badge_bg, badge_fg)

    def _init_ui(self, icon: str, title: str, description: str, badge_bg: str, badge_fg: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        # Header with circular icon container
        header = QHBoxLayout()
        header.setSpacing(12)

        lbl_icon_container = QLabel(icon)
        lbl_icon_container.setAlignment(Qt.AlignCenter)
        lbl_icon_container.setFixedSize(40, 40)
        lbl_icon_container.setStyleSheet(f"""
            background-color: {badge_bg};
            color: {badge_fg};
            font-size: 18px;
            border-radius: 12px;
            border: 1px solid {badge_fg}33;
        """)

        lbl_title = QLabel(title)
        lbl_title.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {badge_fg};")

        header.addWidget(lbl_icon_container)
        header.addWidget(lbl_title)
        header.addStretch()
        layout.addLayout(header)

        lbl_desc = QLabel(description)
        lbl_desc.setWordWrap(True)
        lbl_desc.setObjectName("MutedText")
        lbl_desc.setStyleSheet("font-size: 12px; line-height: 1.5;")
        layout.addWidget(lbl_desc)


class CloudPage(QWidget):
    """PySide6 Desktop View for Sortify Cloud Storage with Clean One-Click Browser Launch."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.server_mgr = CloudServerManager.get_instance()
        self.launcher_worker = None
        self._init_ui()

    def _init_ui(self):
        # Outer scroll area for responsive layout
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        container = QWidget()
        main_layout = QVBoxLayout(container)
        main_layout.setContentsMargins(28, 24, 28, 24)
        main_layout.setSpacing(20)

        # 1. Header Row (Clean Title without distracting technical badges)
        header_row = QHBoxLayout()
        lbl_title = QLabel("☁️ Temporary Cloud Storage")
        lbl_title.setObjectName("HeaderTitle")
        header_row.addWidget(lbl_title)
        header_row.addStretch()
        main_layout.addLayout(header_row)

        # 2. Main Hero Action Banner (One-Click Launch styled with Google One)
        hero_banner = QFrame()
        hero_banner.setProperty("class", "card")
        hero_banner.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #1a73e8, stop:1 #4285f4);
                border-radius: 20px;
                padding: 26px;
                border: none;
            }
        """)
        hero_layout = QVBoxLayout(hero_banner)
        hero_layout.setSpacing(14)

        lbl_hero_title = QLabel("Sortify Cloud — Temporary Storage Web Portal")
        lbl_hero_title.setStyleSheet("font-size: 22px; font-weight: 800; color: #ffffff;")
        hero_layout.addWidget(lbl_hero_title)

        lbl_hero_sub = QLabel(
            "Pay first securely with Razorpay to unlock your 30-day cloud storage plan, then upload individual files "
            "or entire folders as ZIP archives with automatic encryption, integrity verification, and instant download/extraction from anywhere."
        )
        lbl_hero_sub.setWordWrap(True)
        lbl_hero_sub.setStyleSheet("font-size: 13px; color: #e8f0fe; line-height: 1.5;")
        hero_layout.addWidget(lbl_hero_sub)

        # Launch Button & Live Status
        btn_row = QHBoxLayout()
        btn_row.setSpacing(16)
        self.btn_open_portal = QPushButton("🚀 Open Sortify Cloud in Browser")
        self.btn_open_portal.setCursor(Qt.PointingHandCursor)
        self.btn_open_portal.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #1a73e8;
                font-size: 14px;
                font-weight: 700;
                padding: 12px 28px;
                border-radius: 20px;
                border: none;
            }
            QPushButton:hover {
                background-color: #f1f3f4;
                color: #1557b0;
            }
            QPushButton:disabled {
                background-color: #e2e8f0;
                color: #94a3b8;
            }
        """)
        self.btn_open_portal.clicked.connect(self._launch_cloud_portal)

        self.lbl_launch_status = QLabel("")
        self.lbl_launch_status.setStyleSheet("color: #ffffff; font-weight: 600; font-size: 13px;")

        btn_row.addWidget(self.btn_open_portal)
        btn_row.addWidget(self.lbl_launch_status)
        btn_row.addStretch()
        hero_layout.addLayout(btn_row)

        main_layout.addWidget(hero_banner)

        # 3. 2x2 Feature Highlights (Google Palette: Green, Blue, Yellow, Red)
        grid = QGridLayout()
        grid.setSpacing(16)

        card_zip = FeatureCard(
            icon="📦",
            title="Folder → ZIP Preservation",
            description="Upload entire folders in your browser. Complete nested directories, relative paths (MyProject/src/...), and Unicode filenames are preserved into ZIP archives.",
            badge_bg="#e6f4ea",
            badge_fg="#137333"
        )
        card_retention = FeatureCard(
            icon="⏳",
            title="30-Day Temporary Retention",
            description="Select your desired storage duration from 1 to 30 days. Files are automatically and permanently deleted by server cleanup workers upon expiration.",
            badge_bg="#e8f0fe",
            badge_fg="#1a73e8"
        )
        card_razorpay = FeatureCard(
            icon="💳",
            title="Pay First via Razorpay",
            description="Pay securely first via Razorpay to unlock your storage tier. Verified server-side with cryptographic HMAC-SHA256 signatures before file upload starts.",
            badge_bg="#fef7e0",
            badge_fg="#b06000"
        )
        card_private = FeatureCard(
            icon="🔒",
            title="100% Private Cloud Storage",
            description="Protected by native secure token authentication, user-isolated directories, and SQLite metadata. Files are accessible only to their authenticated owner.",
            badge_bg="#fce8e6",
            badge_fg="#c5221f"
        )

        grid.addWidget(card_zip, 0, 0)
        grid.addWidget(card_retention, 0, 1)
        grid.addWidget(card_razorpay, 1, 0)
        grid.addWidget(card_private, 1, 1)
        main_layout.addLayout(grid)

        # 4. Terms & Conditions and Service Policy Card
        terms_card = QFrame()
        terms_card.setProperty("class", "card")
        terms_card.setStyleSheet("border-radius: 16px; padding: 22px;")
        terms_layout = QVBoxLayout(terms_card)
        terms_layout.setSpacing(12)

        lbl_terms_header = QLabel("📜 Terms of Service & Privacy Policy")
        lbl_terms_header.setStyleSheet("font-size: 15px; font-weight: 700; color: #1a73e8;")
        terms_layout.addWidget(lbl_terms_header)

        terms_text = (
            "<ol style='margin: 0; padding-left: 20px; line-height: 1.65; font-size: 12px; color: #5f6368;'>"
            "<li><b>Temporary Retention & Auto-Deletion:</b> All uploaded files and folder ZIP archives are stored temporarily for 30 days. Once expired, files are automatically and permanently purged from cloud storage.</li>"
            "<li><b>Local Privacy Guarantee:</b> All Sortify desktop file management features (Organize, Duplicate Finder, Integrity Checks, Access Scanner, Search, Undo) remain 100% free, private, and fully offline without requiring an account.</li>"
            "<li><b>Transparent Tiered Pricing & Razorpay:</b> Flexible tiers starting at ₹19 (1 GB Starter), ₹29 (2 GB Standard), ₹69 (5 GB Plus), ₹149 (15 GB Pro), ₹249 (35 GB Studio), and ₹399 (75 GB Enterprise). Payments are securely processed via Razorpay with server-side HMAC-SHA256 signature verification.</li>"
            "<li><b>Data Protection & Security:</b> Files are stored in private isolated storage directories protected by user authentication tokens, accessible only by your authenticated account.</li>"
            "<li><b>User Responsibility:</b> Users agree not to upload malicious binaries, unlawful material, or unauthorized copyrighted files.</li>"
            "</ol>"
        )
        lbl_terms_content = QLabel(terms_text)
        lbl_terms_content.setWordWrap(True)
        lbl_terms_content.setTextFormat(Qt.RichText)
        terms_layout.addWidget(lbl_terms_content)

        main_layout.addWidget(terms_card)

        # 5. Local Separation Guarantee Footer
        lbl_footer = QLabel(
            "🛡️ <b>Local Separation Guarantee:</b> All Sortify desktop operations function 100% offline without registration or internet connectivity."
        )
        lbl_footer.setWordWrap(True)
        lbl_footer.setObjectName("MutedText")
        lbl_footer.setStyleSheet("font-size: 11px; padding: 4px;")
        main_layout.addWidget(lbl_footer)

        main_layout.addStretch()

        # Set scroll container widget properly
        scroll.setWidget(container)

        # Layout for page wrapper
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.addWidget(scroll)

    # --------------------------------------------------------------------------
    # Automatic Server Launch & Async Handler
    # --------------------------------------------------------------------------

    def _launch_cloud_portal(self):
        """Starts the cloud web server lazily and automatically opens the browser."""
        if self.launcher_worker and self.launcher_worker.isRunning():
            logger.info("Cloud server launcher worker already in progress. Ignoring duplicate click.")
            return

        self.btn_open_portal.setEnabled(False)
        self.lbl_launch_status.setText("⏳ Starting Sortify Cloud server...")

        self.launcher_worker = CloudServerLauncherWorker(self)
        self.launcher_worker.status_changed.connect(self._on_worker_status_changed)
        self.launcher_worker.server_ready.connect(self._on_server_ready)
        self.launcher_worker.startup_failed.connect(self._on_startup_failed)
        self.launcher_worker.start()

    def _on_worker_status_changed(self, state_name: str, message: str):
        """Updates GUI feedback as server starts up."""
        self.lbl_launch_status.setText(f"⏳ {message}")

    def _on_server_ready(self, url: str):
        """Invoked when server is responding and browser has been launched."""
        self.btn_open_portal.setEnabled(True)
        self.lbl_launch_status.setText("✅ Sortify Cloud is open in your browser!")

    def _on_startup_failed(self, error_msg: str):
        """Handles server startup failure gracefully."""
        self.btn_open_portal.setEnabled(True)
        self.lbl_launch_status.setText("❌ Server launch failed")

        QMessageBox.critical(
            self,
            "Sortify Cloud Startup Error",
            f"Could not start the local Sortify Cloud web server:\n\n{error_msg}\n\n"
            f"Detailed diagnostic logs are available at:\n{CLOUD_LOG_PATH}"
        )

    def _load_cloud_files(self):
        """No-op for tab switch."""
        pass
