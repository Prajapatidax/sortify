"""
Sortify - Settings Management System
"""

import json
import threading
from pathlib import Path
from typing import Any, Dict
from config import SETTINGS_PATH, DEFAULT_SETTINGS
from core.utils import logger

class SettingsManager:
    """Thread-safe Settings Manager using JSON persistence."""
    
    _instance = None
    _lock = threading.RLock()

    def __new__(cls, filepath: Optional[Path] = None):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(SettingsManager, cls).__new__(cls)
                cls._instance.filepath = filepath or SETTINGS_PATH
                cls._instance._init_settings()
            elif filepath is not None:
                cls._instance.filepath = filepath
                cls._instance._init_settings()
            return cls._instance

    def _init_settings(self):
        self.settings: Dict[str, Any] = DEFAULT_SETTINGS.copy()
        self.load()

    def load(self) -> None:
        """Loads settings from settings.json or initializes with defaults."""
        with self._lock:
            target_path = getattr(self, 'filepath', SETTINGS_PATH)
            if not target_path.exists():
                logger.info(f"{target_path.name} not found. Initializing default settings.")
                self.save()
                return

            try:
                with open(target_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # Merge with default settings to handle any missing keys
                    self.settings = {**DEFAULT_SETTINGS, **data}
                logger.info(f"Settings loaded successfully from {target_path.name}.")
            except Exception as e:
                logger.error(f"Error loading {target_path.name}, resetting to defaults: {e}")
                self.settings = DEFAULT_SETTINGS.copy()
                self.save()

    def save(self) -> None:
        """Saves current settings dict to settings.json."""
        with self._lock:
            target_path = getattr(self, 'filepath', SETTINGS_PATH)
            try:
                with open(target_path, "w", encoding="utf-8") as f:
                    json.dump(self.settings, f, indent=4)
                logger.info(f"Settings saved successfully to {target_path.name}.")
            except Exception as e:
                logger.error(f"Failed to save settings.json: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """Gets a setting value by key."""
        return self.settings.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """Sets a setting value and saves to disk."""
        self.settings[key] = value
        self.save()

    def get_all(self) -> Dict[str, Any]:
        """Returns a copy of all current settings."""
        return self.settings.copy()
