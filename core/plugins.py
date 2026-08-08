"""
Sortify - Extensible Plugin Interface & Plugin Manager Architecture
Designed for seamless integration of AI modules (AI image classification, OCR,
semantic search, face recognition, tagging, LLM file naming) in future phases.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional
from core.models import FileInfo
from core.utils import logger

class BasePlugin(ABC):
    """
    Abstract Base Class for all Sortify Plugins.
    Any future AI or processing module MUST inherit from BasePlugin.
    """

    def __init__(self, name: str, version: str, description: str):
        self.name = name
        self.version = version
        self.description = description
        self.is_enabled: bool = True

    @abstractmethod
    def initialize(self) -> bool:
        """Called when the plugin is initialized/loaded."""
        pass

    @abstractmethod
    def process_file(self, file_info: FileInfo) -> FileInfo:
        """
        Enriches or alters FileInfo with AI/metadata insights.
        Example: Adds tags, OCR text, AI categories, or suggested names.
        """
        pass

    @abstractmethod
    def shutdown(self) -> None:
        """Called when the plugin is unloaded or app closes."""
        pass


class PluginManager:
    """Central Plugin Registry and Dispatcher."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(PluginManager, cls).__new__(cls)
            cls._instance.plugins: Dict[str, BasePlugin] = {}
        return cls._instance

    def register_plugin(self, plugin: BasePlugin) -> bool:
        """Registers and initializes a new plugin."""
        if plugin.name in self.plugins:
            logger.warning(f"Plugin '{plugin.name}' is already registered.")
            return False

        try:
            success = plugin.initialize()
            if success:
                self.plugins[plugin.name] = plugin
                logger.info(f"Plugin '{plugin.name}' (v{plugin.version}) successfully registered and initialized.")
                return True
            else:
                logger.error(f"Plugin '{plugin.name}' failed initialization.")
                return False
        except Exception as e:
            logger.error(f"Exception while registering plugin '{plugin.name}': {e}")
            return False

    def unregister_plugin(self, plugin_name: str) -> None:
        """Unloads a registered plugin."""
        if plugin_name in self.plugins:
            try:
                self.plugins[plugin_name].shutdown()
            except Exception as e:
                logger.error(f"Error shutting down plugin '{plugin_name}': {e}")
            del self.plugins[plugin_name]
            logger.info(f"Plugin '{plugin_name}' unregistered.")

    def run_pipeline(self, file_info: FileInfo) -> FileInfo:
        """Passes a FileInfo instance through all enabled plugins sequentially."""
        current_info = file_info
        for name, plugin in self.plugins.items():
            if plugin.is_enabled:
                try:
                    current_info = plugin.process_file(current_info)
                except Exception as e:
                    logger.error(f"Plugin '{name}' failed during processing: {e}")
        return current_info

    def get_registered_plugins(self) -> List[Dict[str, Any]]:
        """Returns metadata of all registered plugins."""
        return [
            {
                "name": p.name,
                "version": p.version,
                "description": p.description,
                "enabled": p.is_enabled
            }
            for p in self.plugins.values()
        ]
