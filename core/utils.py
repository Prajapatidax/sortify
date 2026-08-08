"""
Sortify - Utilities, Security Helpers, and Logging Setup
"""

import logging
import os
import sys
from pathlib import Path
from typing import Tuple
from config import LOGS_DIR, EXTENSION_MAP

# Global Logger instance
logger = logging.getLogger("Sortify")

def setup_logger() -> logging.Logger:
    """Configures application logging to file and standard stdout."""
    logger.setLevel(logging.DEBUG)
    
    # Avoid duplicate handlers if setup_logger is called multiple times
    if logger.hasHandlers():
        return logger

    # Log format
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s:%(filename)s:%(lineno)d] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # File Handler
    log_file = LOGS_DIR / "application.log"
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # Console Stream Handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    logger.info("Sortify logger initialized successfully.")
    return logger


def format_bytes(bytes_count: int) -> str:
    """Formats bytes into human readable string (KB, MB, GB, TB)."""
    if bytes_count < 0:
        return "0 B"
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_count < 1024.0:
            return f"{bytes_count:.2f} {unit}"
        bytes_count /= 1024.0
    return f"{bytes_count:.2f} PB"


def get_file_category(file_path: str) -> Tuple[str, str]:
    """
    Determines Category and Subcategory from file extension.
    Returns ('Others', 'Unknown') if unrecognized.
    """
    ext = Path(file_path).suffix.lower()
    if not ext:
        return ("Others", "Unknown")
    
    category_tuple = EXTENSION_MAP.get(ext)
    if category_tuple:
        return category_tuple
    
    return ("Others", ext.lstrip('.').upper() or "Unknown")


def validate_path_safety(base_dir: str, target_path: str) -> bool:
    """
    Security check: Prevents path traversal vulnerabilities.
    Ensures target_path stays strictly within base_dir boundary.
    """
    try:
        base = Path(base_dir).resolve()
        target = Path(target_path).resolve()
        return base in target.parents or base == target
    except Exception as e:
        logger.error(f"Path validation failed for '{target_path}': {e}")
        return False


def is_system_or_hidden(file_path: str) -> bool:
    """Checks if a file/folder is hidden or a system file."""
    path = Path(file_path)
    # UNIX style dotfile or Windows hidden file attribute
    if path.name.startswith('.'):
        return True
    if os.name == 'nt':
        try:
            import ctypes
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
            # FILE_ATTRIBUTE_HIDDEN (0x2) or FILE_ATTRIBUTE_SYSTEM (0x4)
            if attrs != -1 and (attrs & 2 or attrs & 4):
                return True
        except Exception:
            pass
    return False
