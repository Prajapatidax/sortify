"""
Sortify - Core Models & Data Structures
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import List, Optional, Dict, Any

class OperationType(Enum):
    MOVE = "move"
    COPY = "copy"

class FileCategory(Enum):
    PROGRAMMING = "Programming"
    IMAGES = "Images"
    VIDEOS = "Videos"
    AUDIO = "Audio"
    DOCUMENTS = "Documents"
    SPREADSHEETS = "Spreadsheets"
    PRESENTATIONS = "Presentations"
    ARCHIVES = "Archives"
    EXECUTABLES = "Executables"
    FONTS = "Fonts"
    DEVELOPMENT = "Development"
    OTHERS = "Others"

@dataclass
class FileInfo:
    """Represents a scanned or targeted file."""
    path: str
    filename: str
    extension: str
    category: str
    subcategory: str
    size: int
    created_at: float
    modified_at: float
    destination_path: Optional[str] = None
    sha256_hash: Optional[str] = None
    is_duplicate: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def extension_clean(self) -> str:
        return self.extension.lower().lstrip('.')

@dataclass
class OrganizationOperation:
    """Represents a completed file movement/copy operation for history and undo."""
    id: Optional[int]
    timestamp: str
    source_path: str
    dest_path: str
    operation_type: str  # 'move' or 'copy'
    category: str
    subcategory: str
    file_size: int
    is_undone: bool = False

@dataclass
class WatchedFolderInfo:
    """Represents a folder currently monitored by Watchdog."""
    id: Optional[int]
    folder_path: str
    is_recursive: bool = True
    is_active: bool = True
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

@dataclass
class SearchFilter:
    """Search query parameters."""
    query: str = ""
    category: Optional[str] = None
    subcategory: Optional[str] = None
    extension: Optional[str] = None
    min_size: Optional[int] = None
    max_size: Optional[int] = None
    fuzzy_search: bool = True

@dataclass
class DuplicateGroup:
    """Group of files sharing the exact same SHA256 hash."""
    sha256_hash: str
    file_size: int
    files: List[FileInfo] = field(default_factory=list)
