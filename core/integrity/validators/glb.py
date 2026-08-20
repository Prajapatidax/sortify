"""
Sortify - GLB / Binary glTF 3D Asset Integrity Validator
Validates 12-byte header, chunk lengths, JSON scene manifest, and BIN chunk boundaries.
"""

import json
import struct
import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class GLBValidator(BaseIntegrityValidator):
    """Format validator for GLB (Binary glTF 3D Asset) files."""

    def __init__(self):
        super().__init__("GLB 3D Asset Validator")

    def supports(self, file_path: str) -> bool:
        ext = Path(file_path).suffix.lower()
        if ext == '.glb':
            return True
        try:
            with open(file_path, 'rb') as f:
                header = f.read(4)
                return header == b"glTF"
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
                file_type="GLB 3D Asset",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        mtime = p.stat().st_mtime

        if file_size < 12:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="GLB 3D Asset",
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason="GLB file is truncated (header smaller than 12 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        try:
            with open(file_path, 'rb') as f:
                # 1. Read 12-byte GLB Header
                header_data = f.read(12)
                magic, version, declared_length = struct.unpack("<4sII", header_data)

                if magic != b"glTF":
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="GLB 3D Asset",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Invalid GLB header: Magic signature is not 'glTF'.",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

                if declared_length != file_size:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="GLB 3D Asset",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason=f"GLB length mismatch: Header specifies {declared_length} bytes, actual file size is {file_size} bytes.",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

                # 2. Read Chunk 0 (JSON Chunk)
                chunk0_header = f.read(8)
                if len(chunk0_header) < 8:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="GLB 3D Asset",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="GLB file truncated before JSON chunk header.",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

                chunk0_len, chunk0_type = struct.unpack("<II", chunk0_header)
                if chunk0_type != 0x4E4F534A:  # ASCII 'JSON'
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="GLB 3D Asset",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="First GLB chunk type is not JSON (0x4E4F534A).",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

                json_bytes = f.read(chunk0_len)
                if len(json_bytes) < chunk0_len:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="GLB 3D Asset",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Truncated JSON chunk data in GLB asset.",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

                # Parse JSON scene manifest
                try:
                    json_data = json.loads(json_bytes.decode('utf-8'))
                except Exception as e:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="GLB 3D Asset",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason=f"Invalid JSON syntax inside GLB chunk 0: {e}",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

                gltf_ver = json_data.get("asset", {}).get("version", "2.0")

                # 3. Read Optional Chunk 1 (BIN Chunk)
                has_bin = False
                if f.tell() < file_size:
                    chunk1_header = f.read(8)
                    if len(chunk1_header) == 8:
                        chunk1_len, chunk1_type = struct.unpack("<II", chunk1_header)
                        if chunk1_type == 0x004E4942:  # ASCII 'BIN\0'
                            has_bin = True
                            if f.tell() + chunk1_len > file_size:
                                return IntegrityResult(
                                    file_path=file_path,
                                    file_name=p.name,
                                    file_size=file_size,
                                    file_type="GLB 3D Asset",
                                    status=IntegrityStatus.CORRUPTED,
                                    validator_name=self.name,
                                    reason="GLB BIN chunk boundary extends past end of file.",
                                    scan_duration=time.time() - start_time,
                                    mtime=mtime
                                )

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            details = {
                "glTF_version": gltf_ver,
                "has_binary_chunk": has_bin,
                "json_chunk_size": chunk0_len,
                "header": "glTF v" + str(version)
            }

            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="GLB / Binary glTF 3D Asset",
                detected_format="GLB / Binary glTF 3D",
                extension=p.suffix.lower(),
                status=IntegrityStatus.HEALTHY,
                validation_level=ValidationLevel.STRUCTURAL,
                confidence=0.98,
                validator_name=self.name,
                reason="GLB header magic, version, JSON chunk manifest, and BIN chunk boundaries verified.",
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
                file_type="GLB 3D Asset",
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
                file_type="GLB 3D Asset",
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason=f"GLB structural parsing error: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
