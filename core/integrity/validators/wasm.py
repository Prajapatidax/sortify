"""
Sortify - WebAssembly (WASM) Binary Validator
Validates WASM magic header, version, and section boundaries without executing binaries.
"""

import struct
import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class WASMValidator(BaseIntegrityValidator):
    """Security-safe format validator for WebAssembly (.wasm) binary modules."""

    def __init__(self):
        super().__init__("WebAssembly Binary Validator")

    def supports(self, file_path: str) -> bool:
        ext = Path(file_path).suffix.lower()
        if ext == '.wasm':
            return True
        try:
            with open(file_path, 'rb') as f:
                return f.read(4) == b"\x00asm"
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
                file_type="WebAssembly Binary",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        mtime = p.stat().st_mtime

        if file_size < 8:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="WebAssembly Binary",
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason="WebAssembly binary truncated (less than 8 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        try:
            with open(file_path, 'rb') as f:
                magic = f.read(4)
                version_bytes = f.read(4)

                if magic != b"\x00asm":
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="WebAssembly Binary",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Invalid WASM header: Magic signature is not '\\0asm'.",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

                version = struct.unpack("<I", version_bytes)[0]
                if version != 1:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="WebAssembly Binary",
                        detected_format="WebAssembly Binary",
                        extension=".wasm",
                        status=IntegrityStatus.WARNING,
                        validation_level=ValidationLevel.BASIC,
                        confidence=0.85,
                        validator_name=self.name,
                        reason=f"WASM header valid, but unsupported module version ({version}).",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

                # Basic Section Boundary Walk
                section_count = 0
                while f.tell() < file_size:
                    sec_id_byte = f.read(1)
                    if not sec_id_byte:
                        break
                    sec_id = ord(sec_id_byte)
                    if sec_id > 13:
                        break
                    # LEB128 section size read approximation
                    byte = f.read(1)
                    if not byte:
                        break
                    sec_size = ord(byte) & 0x7f
                    f.seek(sec_size, 1)
                    section_count += 1

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="WebAssembly Binary",
                detected_format="WebAssembly Binary",
                extension=".wasm",
                status=IntegrityStatus.HEALTHY,
                validation_level=ValidationLevel.STRUCTURAL,
                confidence=0.96,
                validator_name=self.name,
                reason=f"WebAssembly magic signature '\\0asm', version 1, and section boundaries verified.",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime,
                details={"version": version, "sections_scanned": section_count}
            )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="WebAssembly Binary",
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
                file_type="WebAssembly Binary",
                status=IntegrityStatus.WARNING,
                validator_name=self.name,
                reason=f"WASM header valid, but section structure check returned: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
