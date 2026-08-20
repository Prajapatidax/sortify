"""
Sortify - Base Integrity Validator Interface
"""

from abc import ABC, abstractmethod
import hashlib
from pathlib import Path
from typing import Optional

from core.integrity.models import IntegrityResult, IntegrityStatus
from core.utils import logger


class BaseIntegrityValidator(ABC):
    """Abstract Base Class for all format-specific integrity validators."""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def supports(self, file_path: str) -> bool:
        """Returns True if this validator can validate the given file."""
        pass

    @abstractmethod
    def validate(self, file_path: str, calculate_hash: bool = False) -> IntegrityResult:
        """
        Validates file integrity.
        Must catch exceptions internally and return an IntegrityResult instance.
        """
        pass

    def compute_sha256(self, file_path: str, chunk_size: int = 65536) -> Optional[str]:
        """Helper method to compute SHA-256 hash safely in binary chunks."""
        sha256 = hashlib.sha256()
        try:
            with open(file_path, 'rb') as f:
                while chunk := f.read(chunk_size):
                    sha256.update(chunk)
            return sha256.hexdigest()
        except Exception as e:
            logger.error(f"Failed SHA-256 computation for '{file_path}': {e}")
            return None
