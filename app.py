"""
Sortify - Main Application Entry Point
"""

import sys
import atexit
from PySide6.QtWidgets import QApplication

from config import APP_NAME, APP_VERSION
from core.utils import setup_logger, logger
from core.database import DatabaseManager
from core.settings import SettingsManager
from core.plugins import PluginManager
from core.cloud_server_manager import CloudServerManager
from ui.main_window import MainWindow

def main():
    # Initialize Core Systems
    setup_logger()
    logger.info(f"Launching {APP_NAME} v{APP_VERSION} Desktop Application...")

    # Register process shutdown cleanup
    atexit.register(lambda: CloudServerManager.get_instance().stop())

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
        exit_code = app.exec()

        # Clean shutdown of background server
        CloudServerManager.get_instance().stop()
        sys.exit(exit_code)

    except Exception as e:
        logger.critical(f"Unhandled exception during application startup: {e}", exc_info=True)
        CloudServerManager.get_instance().stop()
        sys.exit(1)

if __name__ == "__main__":
    main()
