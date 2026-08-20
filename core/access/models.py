"""
Sortify - File & Folder Access Checker Models & Dataclasses
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Any, Optional
from datetime import datetime


class AccessStatus(Enum):
    READ_WRITE = "read_write"
    READ_ONLY = "read_only"
    WRITABLE = "writable"
    READABLE = "readable"
    INACCESSIBLE = "inaccessible"
    UNKNOWN = "unknown"


@dataclass
class AccessResult:
    """Represents access inspection outcome for a single file."""
    path: str
    file_name: str
    file_size: int
    readable: bool = False
    writable: bool = False
    directory_writable: bool = False
    status: AccessStatus = AccessStatus.UNKNOWN
    reason: str = ""
    errors: List[str] = field(default_factory=list)
    mtime: float = 0.0
    checked_at: str = field(default_factory=lambda: datetime.now().isoformat())

    @property
    def status_value(self) -> str:
        return self.status.value

    @property
    def display_status(self) -> str:
        if self.status == AccessStatus.READ_WRITE:
            return "Read / Write"
        elif self.status == AccessStatus.READ_ONLY:
            return "Read Only"
        elif self.status == AccessStatus.WRITABLE:
            return "Writable"
        elif self.status == AccessStatus.READABLE:
            return "Readable"
        elif self.status == AccessStatus.INACCESSIBLE:
            return "Inaccessible"
        return "Unknown"


@dataclass
class AccessSummary:
    """Aggregated summary of an access scan session."""
    scan_id: Optional[int]
    target_path: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    total_files: int = 0
    readable_count: int = 0
    writable_count: int = 0
    read_write_count: int = 0
    read_only_count: int = 0
    inaccessible_count: int = 0
    unknown_count: int = 0
    total_bytes: int = 0
    duration: float = 0.0
    results: List[AccessResult] = field(default_factory=list)
