"""
Sortify - Generic Binary & Unmapped File Validator (.bin, .dat, .raw, .ldb)
Ensures readable binary files return WARNING status rather than falling back to false UNSUPPORTED or CORRUPTED.
"""

import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel
from core.integrity.signatures import detect_signature


class GenericBinaryValidator(BaseIntegrityValidator):
    """Format validator for unmapped binary files, data blobs, and leveldb storage."""

    SUPPORTED_EXTENSIONS = {'.bin', '.dat', '.raw', '.ldb'}

    def __init__(self):
        super().__init__("Generic Binary Validator")

    def supports(self, file_path: str) -> bool:
        return Path(file_path).suffix.lower() in self.SUPPORTED_EXTENSIONS

    def validate(self, file_path: str, calculate_hash: bool = False) -> IntegrityResult:
        start_time = time.time()
        p = Path(file_path)

        if not p.exists():
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=0,
                file_type="Binary Data",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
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
                file_type="Binary Data",
                status=IntegrityStatus.EMPTY,
                validator_name=self.name,
                reason="Binary file is empty (0 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        # Readability & Magic Signature Check
        try:
            with open(file_path, 'rb') as f:
                header = f.read(1024)

            sig_res = detect_signature(file_path)
            if sig_res:
                _, sig_name = sig_res
                display_fmt = sig_name
            else:
                display_fmt = f"{ext.upper().lstrip('.')} Binary File" if ext else "Binary File"

            sha256 = self.compute_sha256(file_path) if calculate_hash else None

            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="Binary Data",
                detected_format=display_fmt,
                extension=ext,
                status=IntegrityStatus.WARNING,
                validation_level=ValidationLevel.BASIC,
                confidence=0.75,
                validator_name=self.name,
                reason=f"Readable binary file ({display_fmt}). Format-specific deep validation unavailable.",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="Binary Data",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="Permission denied or file locked.",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
        except Exception as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="Binary Data",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason=f"Binary file read error: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
