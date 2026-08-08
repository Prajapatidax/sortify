"""
Sortify - Background Folder Watchdog Service
Monitors specified directories in real-time and automatically organizes incoming files.
"""

import time
from pathlib import Path
from typing import List, Optional
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent

from core.models import FileInfo
from core.organizer import scan_directory, organize_files
from core.utils import get_file_category, is_system_or_hidden, logger
from core.database import DatabaseManager


class AutoOrganizeHandler(FileSystemEventHandler):
    """Event handler for Watchdog file creation events."""

    def __init__(self, target_dest_dir: Optional[str] = None):
        super().__init__()
        self.target_dest_dir = target_dest_dir

    def on_created(self, event):
        if event.is_directory:
            return

        file_path = event.src_path
        if is_system_or_hidden(file_path):
            return

        # Small delay to allow file copy/download completion
        time.sleep(1.0)

        p = Path(file_path)
        if not p.exists():
            return

        try:
            stat = p.stat()
            category, subcategory = get_file_category(file_path)
            info = FileInfo(
                path=str(p),
                filename=p.name,
                extension=p.suffix.lower(),
                category=category,
                subcategory=subcategory,
                size=stat.st_size,
                created_at=stat.st_ctime,
                modified_at=stat.st_mtime
            )

            target_dir = self.target_dest_dir or str(p.parent)
            organize_files([info], target_dir, mode="Move", safe_overwrite=True)
            logger.info(f"Watchdog automatically organized new file: '{p.name}'")
        except Exception as e:
            logger.error(f"Watchdog failed to process incoming file '{file_path}': {e}")


class WatchdogService:
    """Manages active Watchdog observer instances."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(WatchdogService, cls).__new__(cls)
            cls._instance.observer: Optional[Observer] = None
            cls._instance.is_running: bool = False
        return cls._instance

    def start_monitoring(self, folder_paths: List[str]):
        """Starts Watchdog observers for given folder paths."""
        self.stop_monitoring()

        self.observer = Observer()
        handler = AutoOrganizeHandler()
        active_count = 0

        for path_str in folder_paths:
            p = Path(path_str)
            if p.exists() and p.is_dir():
                self.observer.schedule(handler, str(p), recursive=False)
                active_count += 1
                logger.info(f"Watchdog monitoring scheduled for folder: '{path_str}'")

        if active_count > 0:
            self.observer.start()
            self.is_running = True
            logger.info(f"Watchdog service started on {active_count} folders.")

    def stop_monitoring(self):
        """Stops active Watchdog observer."""
        if self.observer and self.is_running:
            try:
                self.observer.stop()
                self.observer.join(timeout=2.0)
                logger.info("Watchdog service stopped.")
            except Exception as e:
                logger.error(f"Error stopping Watchdog observer: {e}")
            finally:
                self.is_running = False
                self.observer = None
