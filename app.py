"""
Sortify - Main Application Entry Point
"""

import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from config import APP_NAME
from core.utils import setup_logger, logger
from core.database import DatabaseManager
from core.settings import SettingsManager
from core.plugins import PluginManager
from ui.main_window import MainWindow

def main():
    # Initialize Core Systems
    setup_logger()
    logger.info(f"Launching {APP_NAME} Desktop Application...")

    db = DatabaseManager()
    settings = SettingsManager()
    plugin_mgr = PluginManager()

    # Enable High DPI Scaling
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("SortifyEngine")

    # Create & Render Main Window
    window = MainWindow()
    window.show()

    logger.info(f"{APP_NAME} started successfully.")
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
