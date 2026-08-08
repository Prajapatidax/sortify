"""
Sortify - Configuration & Global Constants
"""

import os
from pathlib import Path

# App Metadata
APP_NAME = "Sortify"
APP_VERSION = "1.0.0"
APP_AUTHOR = "Sortify Engineering Team"
APP_DESCRIPTION = "AI-Powered Smart File Organizer for Desktop"

# Paths Configuration
BASE_DIR = Path(__file__).parent.resolve()
LOGS_DIR = BASE_DIR / "logs"
HISTORY_DIR = BASE_DIR / "history"
ASSETS_DIR = BASE_DIR / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
THEMES_DIR = ASSETS_DIR / "themes"
RESOURCES_DIR = BASE_DIR / "resources"
DB_PATH = BASE_DIR / "database.db"
SETTINGS_PATH = BASE_DIR / "settings.json"

# Create required directories automatically
for directory in [LOGS_DIR, HISTORY_DIR, ASSETS_DIR, ICONS_DIR, THEMES_DIR, RESOURCES_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# Comprehensive File Category Mappings
FILE_CATEGORIES = {
    "Programming": {
        "Python": [".py", ".pyw", ".ipynb", ".pyc"],
        "Java": [".java", ".class", ".jar"],
        "C": [".c", ".h"],
        "C++": [".cpp", ".hpp", ".cc", ".cxx", ".hxx"],
        "C#": [".cs"],
        "HTML": [".html", ".htm", ".xhtml"],
        "CSS": [".css", ".scss", ".sass", ".less"],
        "JavaScript": [".js", ".jsx", ".mjs", ".cjs"],
        "TypeScript": [".ts", ".tsx"],
        "PHP": [".php", ".phtml"],
        "React": [".jsx", ".tsx"],
        "Vue": [".vue"],
        "Go": [".go"],
        "Rust": [".rs"],
        "Swift": [".swift"],
        "Kotlin": [".kt", ".kts"],
        "Dart": [".dart"],
    },
    "Images": {
        "PNG": [".png"],
        "JPG": [".jpg", ".jpeg"],
        "GIF": [".gif"],
        "WEBP": [".webp"],
        "SVG": [".svg"],
        "BMP": [".bmp"],
        "ICO": [".ico"],
        "TIFF": [".tif", ".tiff"],
        "RAW": [".cr2", ".nef", ".arw", ".dng", ".orf", ".rw2"],
    },
    "Videos": {
        "MP4": [".mp4", ".m4v"],
        "AVI": [".avi"],
        "MOV": [".mov"],
        "MKV": [".mkv"],
        "WMV": [".wmv"],
        "FLV": [".flv"],
        "WebM": [".webm"],
    },
    "Audio": {
        "MP3": [".mp3"],
        "AAC": [".aac"],
        "WAV": [".wav"],
        "FLAC": [".flac"],
        "OGG": [".ogg"],
        "M4A": [".m4a"],
    },
    "Documents": {
        "PDF": [".pdf"],
        "DOCX": [".docx", ".doc"],
        "TXT": [".txt"],
        "RTF": [".rtf"],
        "ODT": [".odt"],
    },
    "Spreadsheets": {
        "Excel": [".xlsx", ".xls", ".xlsm"],
        "CSV": [".csv"],
        "ODS": [".ods"],
    },
    "Presentations": {
        "PowerPoint": [".pptx", ".ppt"],
        "ODP": [".odp"],
    },
    "Archives": {
        "ZIP": [".zip"],
        "RAR": [".rar"],
        "7Z": [".7z"],
        "TAR": [".tar"],
        "GZ": [".gz", ".tgz"],
    },
    "Executables": {
        "EXE": [".exe"],
        "MSI": [".msi"],
        "APK": [".apk"],
        "ISO": [".iso"],
    },
    "Fonts": {
        "TTF": [".ttf"],
        "OTF": [".otf"],
        "WOFF": [".woff", ".woff2"],
    },
    "Development": {
        "JSON": [".json"],
        "XML": [".xml"],
        "YAML": [".yaml", ".yml"],
        "SQL": [".sql"],
        "ENV": [".env"],
        "LOG": [".log"],
        "Markdown": [".md", ".markdown"],
    },
}

# Reverse mapping for fast ext -> (Category, Subcategory) lookup
EXTENSION_MAP = {}
for category, subcats in FILE_CATEGORIES.items():
    for subcat, exts in subcats.items():
        for ext in exts:
            EXTENSION_MAP[ext.lower()] = (category, subcat)

# Default Settings Configuration
DEFAULT_SETTINGS = {
    "theme": "Dark",                  # "Dark", "Light", "System"
    "default_destination": "",        # Path to target organized folder
    "operation_mode": "Move",         # "Move" or "Copy"
    "auto_monitor": False,            # Enable watchdog on launch
    "language": "English",
    "notifications": True,
    "startup": False,                 # Run on Windows startup
    "animations": True,
    "auto_update_check": False,
    "ignore_hidden": True,            # Ignore hidden files & directories
    "safe_overwrite": True,           # Rename duplicate target files: file (1).png
}

# Theme Color Definitions (Windows 11 Fluent HSL Aesthetics)
DARK_PALETTE = {
    "bg_main": "#18181b",             # Zinc 900
    "bg_sidebar": "#0f0f11",          # Darker Zinc
    "bg_card": "#27272a",             # Zinc 800
    "bg_card_hover": "#3f3f46",       # Zinc 700
    "bg_input": "#27272a",
    "text_main": "#f4f4f5",           # Zinc 100
    "text_muted": "#a1a1aa",          # Zinc 400
    "text_dim": "#71717a",            # Zinc 500
    "accent": "#6366f1",              # Indigo 500
    "accent_hover": "#4f46e5",        # Indigo 600
    "accent_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #6366f1, stop:1 #8b5cf6)",
    "border": "#3f3f46",
    "border_subtle": "#27272a",
    "success": "#10b981",
    "warning": "#f59e0b",
    "danger": "#ef4444",
    "info": "#06b6d4",
}

LIGHT_PALETTE = {
    "bg_main": "#f8fafc",            # Slate 50
    "bg_sidebar": "#ffffff",         # Pure White
    "bg_card": "#ffffff",            # White Card
    "bg_card_hover": "#f1f5f9",      # Slate 100
    "bg_input": "#f1f5f9",
    "text_main": "#0f172a",          # Slate 900
    "text_muted": "#64748b",         # Slate 500
    "text_dim": "#94a3b8",           # Slate 400
    "accent": "#4f46e5",             # Indigo 600
    "accent_hover": "#4338ca",       # Indigo 700
    "accent_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #4f46e5, stop:1 #7c3aed)",
    "border": "#e2e8f0",
    "border_subtle": "#f1f5f9",
    "success": "#059669",
    "warning": "#d97706",
    "danger": "#dc2626",
    "info": "#0891b2",
}
