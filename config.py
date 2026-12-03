"""
Sortify - Configuration & Global Constants
"""

import os
from pathlib import Path

# App Metadata
APP_NAME = "Sortify"
APP_VERSION = "3.0.0"
APP_AUTHOR = "Sortify Engineering Team"
APP_DESCRIPTION = "AI-Powered Smart File Organizer for Desktop"

# Cloud Web Portal Host & Port
_raw_host = os.getenv("CLOUD_SERVER_HOST", "127.0.0.1")
if "://" in _raw_host:
    from urllib.parse import urlparse
    CLOUD_SERVER_HOST = urlparse(_raw_host).hostname or "127.0.0.1"
else:
    CLOUD_SERVER_HOST = _raw_host.split(":")[0] if ":" in _raw_host else _raw_host
CLOUD_SERVER_PORT = int(os.getenv("CLOUD_SERVER_PORT", "5000"))
CLOUD_PORTAL_URL = os.getenv("CLOUD_PORTAL_URL", f"http://{CLOUD_SERVER_HOST}:{CLOUD_SERVER_PORT}")

# Paths Configuration
BASE_DIR = Path(__file__).parent.resolve()
LOGS_DIR = BASE_DIR / "logs"
CLOUD_LOG_PATH = LOGS_DIR / "cloud_server.log"
HISTORY_DIR = BASE_DIR / "history"
ASSETS_DIR = BASE_DIR / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
THEMES_DIR = ASSETS_DIR / "themes"
RESOURCES_DIR = BASE_DIR / "resources"
DB_PATH = BASE_DIR / "database.db"
CLOUD_STORAGE_DIR = BASE_DIR / "cloud_storage"
SETTINGS_PATH = BASE_DIR / "settings.json"

# Create required directories automatically
for directory in [LOGS_DIR, HISTORY_DIR, ASSETS_DIR, ICONS_DIR, THEMES_DIR, RESOURCES_DIR, CLOUD_STORAGE_DIR]:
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

# Theme Color Definitions (Google One / Material 3 Design System)
DARK_PALETTE = {
    "bg_main": "#121212",             # Material 3 Dark Surface
    "bg_sidebar": "#1e1e1e",          # Material 3 Dark Container
    "bg_card": "#1e1e1e",             # Google One Dark Card
    "bg_card_hover": "#2d3135",       # Google One Dark Card Hover
    "bg_input": "#2d3135",            # Google Dark Input Pill
    "text_main": "#e8eaed",           # Google One Text Primary
    "text_muted": "#9aa0a6",          # Google One Text Secondary
    "text_dim": "#80868b",            # Google One Text Muted
    "accent": "#8ab4f8",              # Google Blue (Dark mode)
    "accent_hover": "#aecbfa",        # Google Blue Lighter
    "accent_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8ab4f8, stop:0.35 #f28b82, stop:0.65 #fdd663, stop:1 #81c995)",
    "sidebar_active": "rgba(138, 180, 248, 0.15)",
    "border": "#3c4043",              # Google Dark Border
    "border_subtle": "#2d3135",
    "success": "#81c995",             # Google Green Dark
    "warning": "#fdd663",             # Google Yellow Dark
    "danger": "#f28b82",              # Google Red Dark
    "info": "#8ab4f8",                # Google Blue Dark
}

LIGHT_PALETTE = {
    "bg_main": "#f8fafd",             # Google One Light Surface
    "bg_sidebar": "#ffffff",          # Pure White Sidebar
    "bg_card": "#ffffff",             # White Card
    "bg_card_hover": "#f1f3f4",       # Google Hover State
    "bg_input": "#f1f3f4",            # Google Drive Pill Input
    "text_main": "#202124",           # Google Text Primary
    "text_muted": "#5f6368",          # Google Text Secondary
    "text_dim": "#80868b",            # Google Text Muted
    "accent": "#1a73e8",              # Google Blue
    "accent_hover": "#1557b0",        # Google Blue Darker
    "accent_gradient": "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4285f4, stop:0.35 #ea4335, stop:0.65 #fbbc04, stop:1 #34a853)",
    "sidebar_active": "#e8f0fe",       # Google Active Pill Light
    "border": "#dadce0",              # Google Border Light
    "border_subtle": "#f1f3f4",
    "success": "#34a853",             # Google Green
    "warning": "#fbbc04",             # Google Yellow
    "danger": "#ea4335",              # Google Red
    "info": "#4285f4",                # Google Blue
}


