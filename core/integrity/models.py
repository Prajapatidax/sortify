"""
Sortify - File & Folder Integrity Models & Data Classes
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Any, Optional
from datetime import datetime


class IntegrityStatus(Enum):
    HEALTHY = "HEALTHY"
    WARNING = "WARNING"
    CORRUPTED = "CORRUPTED"
    UNREADABLE = "UNREADABLE"
    UNSUPPORTED = "UNSUPPORTED"
    EMPTY = "EMPTY"


class ValidationLevel(Enum):
    NONE = "NONE"
    BASIC = "BASIC"
    STRUCTURAL = "STRUCTURAL"
    DEEP = "DEEP"


@dataclass
class IntegrityResult:
    """Represents integrity evaluation outcome for a single file."""
    file_path: str
    file_name: str
    file_size: int
    file_type: str
    status: IntegrityStatus
    validator_name: str
    detected_format: str = "Unknown"
    extension: str = ""
    mime_type: str = "application/octet-stream"
    validation_level: ValidationLevel = ValidationLevel.BASIC
    confidence: float = 0.5
    reason: str = ""
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    sha256_hash: Optional[str] = None
    scan_duration: float = 0.0
    mtime: float = 0.0
    details: Dict[str, Any] = field(default_factory=dict)

    @property
    def status_value(self) -> str:
        return self.status.value

    @property
    def level_value(self) -> str:
        return self.validation_level.value


@dataclass
class ScanSummary:
    """Aggregated summary of an integrity scan session."""
    scan_id: Optional[int]
    target_path: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    total_files: int = 0
    healthy_count: int = 0
    warning_count: int = 0
    corrupted_count: int = 0
    unreadable_count: int = 0
    unsupported_count: int = 0
    empty_count: int = 0
    total_bytes: int = 0
    duration: float = 0.0
    results: List[IntegrityResult] = field(default_factory=list)
