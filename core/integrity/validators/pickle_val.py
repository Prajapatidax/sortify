"""
Sortify - Python Pickle Security Inspector Validator
Validates Python pickle opcode stream using pickletools without deserializing untrusted objects.
"""

import pickletools
import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class PickleValidator(BaseIntegrityValidator):
    """Security-safe format inspector for Python pickle (.pkl, .pickle) data files."""

    SUPPORTED_EXTENSIONS = {'.pkl', '.pickle'}

    def __init__(self):
        super().__init__("Pickle Security Inspector")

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
                file_type="Python Pickle Data",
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
                file_type="Python Pickle Data",
                status=IntegrityStatus.EMPTY,
                validator_name=self.name,
                reason="Pickle file is empty (0 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        # Security-Safe Opcode Stream Walk (No pickle.load execution!)
        try:
            opcode_count = 0
            with open(file_path, 'rb') as f:
                for opcode, arg, pos in pickletools.genops(f):
                    opcode_count += 1
                    if opcode_count >= 50:  # Inspect first 50 opcodes for structure
                        break

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            details = {"opcodes_inspected": opcode_count, "deserialization": "SKIPPED_FOR_SECURITY"}

            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="Python Pickle Data",
                detected_format="Python Pickle",
                extension=ext,
                status=IntegrityStatus.WARNING,
                validation_level=ValidationLevel.BASIC,
                confidence=0.85,
                validator_name=self.name,
                reason="Pickle opcode stream verified. Object deserialization was intentionally skipped for security.",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime,
                details=details
            )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="Python Pickle Data",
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
                file_type="Python Pickle Data",
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason=f"Invalid or corrupted pickle opcode stream: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
