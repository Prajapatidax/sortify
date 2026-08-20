"""
Sortify - Generic Fallback Integrity Validator
Performs basic accessibility & readability checks for unmapped binary files.
Returns WARNING status for readable files so recognized extensions are not marked UNSUPPORTED.
"""

import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class GenericValidator(BaseIntegrityValidator):
    """Fallback validator for unmapped file extensions."""

    def __init__(self):
        super().__init__("Generic Fallback Validator")

    def supports(self, file_path: str) -> bool:
        return True  # Handles any file as fallback

    def validate(self, file_path: str, calculate_hash: bool = False) -> IntegrityResult:
        start_time = time.time()
        p = Path(file_path)

        if not p.exists():
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=0,
                file_type="Unknown File",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist or target path broken.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        mtime = p.stat().st_mtime
        ext = p.suffix.lower()

        if file_size == 0:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=0,
                file_type=f"{ext.upper().lstrip('.')} File" if ext else "Empty File",
                status=IntegrityStatus.EMPTY,
                validator_name=self.name,
                reason="File is empty (0 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        try:
            # Check if readable
            with open(file_path, 'rb') as f:
                f.read(min(file_size, 4096))

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            ext_name = ext.upper().lstrip('.') or "BINARY"

            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type=f"{ext_name} File",
                detected_format=f"{ext_name} File",
                extension=ext,
                status=IntegrityStatus.WARNING,
                validation_level=ValidationLevel.BASIC,
                confidence=0.70,
                validator_name=self.name,
                reason=f"File readable ({ext_name}). Format-specific deep validation unavailable.",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="Unknown File",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="Permission denied or file locked by another process.",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
        except Exception as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="Unknown File",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason=f"Failed accessibility check: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
