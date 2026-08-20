"""
Sortify - Windows PE Executable Validator (.exe, .dll, .sys, .msi)
Validates MZ DOS header and PE header offset boundaries without executing binaries.
"""

import struct
import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class PEValidator(BaseIntegrityValidator):
    """Security-safe format validator for Windows Portable Executable (.exe, .dll, .sys, .msi) binaries."""

    SUPPORTED_EXTENSIONS = {'.exe', '.dll', '.sys', '.msi'}

    def __init__(self):
        super().__init__("Windows PE Executable Validator")

    def supports(self, file_path: str) -> bool:
        ext = Path(file_path).suffix.lower()
        if ext in self.SUPPORTED_EXTENSIONS:
            return True
        try:
            with open(file_path, 'rb') as f:
                return f.read(2) == b"MZ"
        except Exception:
            return False

    def validate(self, file_path: str, calculate_hash: bool = False) -> IntegrityResult:
        start_time = time.time()
        p = Path(file_path)

        if not p.exists():
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=0,
                file_type="Windows Executable",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        mtime = p.stat().st_mtime
        ext = p.suffix.lower()

        if file_size < 64:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="Windows Executable",
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason="Executable binary truncated (less than 64 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        try:
            with open(file_path, 'rb') as f:
                # 1. Validate MZ DOS Header Magic
                dos_header = f.read(64)
                if not dos_header.startswith(b"MZ"):
                    # MSI installer fallback check
                    if ext == '.msi' and dos_header.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
                        sha256 = self.compute_sha256(file_path) if calculate_hash else None
                        return IntegrityResult(
                            file_path=str(p.resolve()),
                            file_name=p.name,
                            file_size=file_size,
                            file_type="Windows Installer Package",
                            detected_format="Windows Installer (MSI)",
                            extension=".msi",
                            status=IntegrityStatus.HEALTHY,
                            validation_level=ValidationLevel.STRUCTURAL,
                            confidence=0.95,
                            validator_name=self.name,
                            reason="MSI OLE Compound Document header verified.",
                            sha256_hash=sha256,
                            scan_duration=time.time() - start_time,
                            mtime=mtime
                        )

                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="Windows Executable",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Invalid DOS header: Magic signature is not 'MZ'.",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

                # 2. Read e_lfanew Offset to PE Header
                e_lfanew = struct.unpack("<I", dos_header[0x3C:0x40])[0]
                if e_lfanew + 4 <= file_size:
                    f.seek(e_lfanew)
                    pe_sig = f.read(4)
                    if pe_sig == b"PE\x00\x00":
                        sha256 = self.compute_sha256(file_path) if calculate_hash else None
                        return IntegrityResult(
                            file_path=str(p.resolve()),
                            file_name=p.name,
                            file_size=file_size,
                            file_type="Windows PE Executable",
                            detected_format="Windows PE Executable",
                            extension=ext,
                            status=IntegrityStatus.HEALTHY,
                            validation_level=ValidationLevel.STRUCTURAL,
                            confidence=0.96,
                            validator_name=self.name,
                            reason="MZ DOS header signature and PE header offset verified.",
                            sha256_hash=sha256,
                            scan_duration=time.time() - start_time,
                            mtime=mtime,
                            details={"pe_offset": e_lfanew}
                        )

            # Fallback if PE header offset is out of bounds or DOS-only executable
            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="Windows Executable",
                detected_format="Windows Executable (DOS)",
                extension=ext,
                status=IntegrityStatus.WARNING,
                validation_level=ValidationLevel.BASIC,
                confidence=0.85,
                validator_name=self.name,
                reason="MZ DOS header verified. Full PE header offset unverified.",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="Windows Executable",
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
                file_type="Windows Executable",
                status=IntegrityStatus.WARNING,
                validator_name=self.name,
                reason=f"MZ header readable, but PE structure check returned: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
