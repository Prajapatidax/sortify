"""
Sortify - Main Application Entry Point
"""

import sys
from PySide6.QtWidgets import QApplication

from config import APP_NAME, APP_VERSION
from core.utils import setup_logger, logger
from core.database import DatabaseManager
from core.settings import SettingsManager
from core.plugins import PluginManager
from ui.main_window import MainWindow

def main():
    # Initialize Core Systems
    setup_logger()
    logger.info(f"Launching {APP_NAME} v{APP_VERSION} Desktop Application...")

    try:
        db = DatabaseManager()
        settings = SettingsManager()
        plugin_mgr = PluginManager()

        app = QApplication(sys.argv)
        app.setApplicationName(APP_NAME)
        app.setOrganizationName("SortifyEngine")

        # Create & Render Main Window
        window = MainWindow()
        window.show()

        logger.info(f"{APP_NAME} v{APP_VERSION} started successfully.")
        sys.exit(app.exec())
    except Exception as e:
        logger.critical(f"Unhandled exception during application startup: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
