"""
Sortify - Main Application Window
"""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget, QStatusBar, QLabel
)
from PySide6.QtCore import Qt
from config import APP_NAME
from core.settings import SettingsManager
from core.database import DatabaseManager
from core.watchdog_engine import WatchdogService
from core.utils import logger
from ui.sidebar import Sidebar
from ui.toolbar import HeaderToolbar
from ui.theme import ThemeEngine
from ui.dashboard import DashboardPage
from ui.integrity_page import IntegrityPage
from ui.access_page import AccessPage
from ui.pages import (
    OrganizePage, SearchPage, DuplicatePage, HistoryPage,
    StatisticsPage, SettingsPage, AboutPage
)

class MainWindow(QMainWindow):
    """Main Window Container for Sortify Desktop Application."""

    def __init__(self):
        super().__init__()
        self.settings_mgr = SettingsManager()
        self.current_theme = self.settings_mgr.get("theme", "Dark")
        
        self.setWindowTitle(f"{APP_NAME} - Smart File Organizer")
        self.resize(1200, 800)
        self.setMinimumSize(950, 650)
        
        self._init_ui()
        self._apply_theme(self.current_theme)
        self._init_watchdog()
        logger.info("MainWindow initialized successfully.")

    def _init_ui(self):
        # Main Central Container
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Left Navigation Sidebar
        self.sidebar = Sidebar()
        self.sidebar.page_changed.connect(self._on_page_changed)
        main_layout.addWidget(self.sidebar)

        # Right Content Container
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # 2. Header Toolbar
        self.toolbar = HeaderToolbar()
        self.toolbar.theme_toggled.connect(self._toggle_theme)
        right_layout.addWidget(self.toolbar)

        # 3. Pages Container (QStackedWidget)
        self.page_stack = QStackedWidget()
        
        self.dashboard_page = DashboardPage()
        self.dashboard_page.navigate_request.connect(self._navigate_to_page)

        self.organize_page = OrganizePage()
        self.search_page = SearchPage()
        self.integrity_page = IntegrityPage()
        self.access_page = AccessPage()
        self.duplicate_page = DuplicatePage()
        self.history_page = HistoryPage()
        self.statistics_page = StatisticsPage()
        self.settings_page = SettingsPage()
        self.settings_page.theme_changed.connect(self._apply_theme)
        self.about_page = AboutPage()

        # Add pages matching navigation indices:
        # 0: Dashboard, 1: Organize, 2: Search, 3: Integrity Check, 4: Access Check, 5: Duplicates, 6: History, 7: Statistics, 8: Settings, 9: About
        self.page_stack.addWidget(self.dashboard_page)
        self.page_stack.addWidget(self.organize_page)
        self.page_stack.addWidget(self.search_page)
        self.page_stack.addWidget(self.integrity_page)
        self.page_stack.addWidget(self.access_page)
        self.page_stack.addWidget(self.duplicate_page)
        self.page_stack.addWidget(self.history_page)
        self.page_stack.addWidget(self.statistics_page)
        self.page_stack.addWidget(self.settings_page)
        self.page_stack.addWidget(self.about_page)

        right_layout.addWidget(self.page_stack)

        # 4. Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("Ready")
        self.status_bar.addWidget(self.status_label)

        main_layout.addWidget(right_container)

    def _init_watchdog(self):
        """Initializes background Watchdog monitoring if enabled in settings."""
        if self.settings_mgr.get("auto_monitor", False):
            db = DatabaseManager()
            watched = db.get_watched_folders()
            paths = [item["folder_path"] for item in watched]
            if paths:
                WatchdogService().start_monitoring(paths)

    def _on_page_changed(self, index: int):
        self.page_stack.setCurrentIndex(index)
        page_titles = [
            "Dashboard", "File Organizer", "Search Engine",
            "Integrity Check", "Access Check", "Duplicate Finder", "Operation History",
            "Statistics", "Settings", "About Sortify"
        ]
        if 0 <= index < len(page_titles):
            self.toolbar.set_title(page_titles[index])
            self.status_label.setText(f"View: {page_titles[index]}")

        # Dynamic refresh of views on tab switch
        if index == 0:
            self.dashboard_page.refresh_dashboard()
        elif index == 6:
            self.history_page.load_history()
        elif index == 7:
            self.statistics_page.load_statistics()

    def _navigate_to_page(self, index: int):
        self.sidebar.set_active_page(index)
        self._on_page_changed(index)

    def _toggle_theme(self):
        new_mode = "Light" if self.current_theme == "Dark" else "Dark"
        self.settings_mgr.set("theme", new_mode)
        self._apply_theme(new_mode)

    def _apply_theme(self, mode: str):
        self.current_theme = mode
        stylesheet = ThemeEngine.get_stylesheet(mode)
        self.setStyleSheet(stylesheet)
        self.toolbar.current_theme = mode
        self.toolbar.theme_btn.setText("☀️ Light Mode" if mode == "Light" else "🌙 Dark Mode")
        logger.info(f"Theme updated to: {mode}")
