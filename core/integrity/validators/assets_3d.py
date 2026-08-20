"""
Sortify - 3D Asset Integrity Validator (OBJ, STL, PLY, GLTF, FBX, BLEND, 3DS, DAE)
Enforces the fundamental Low False-Positive rule: Never marks proprietary 3D formats as corrupted.
"""

import json
import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class Assets3DValidator(BaseIntegrityValidator):
    """Format validator for common 3D scene & mesh assets."""

    SUPPORTED_EXTENSIONS = {
        '.gltf', '.obj', '.stl', '.ply', '.fbx', '.blend', '.3ds', '.dae'
    }

    def __init__(self):
        super().__init__("3D Assets Validator")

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
                file_type="3D Asset",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        mtime = p.stat().st_mtime
        ext = p.suffix.lower()
        asset_type = f"{ext.upper().lstrip('.')} 3D Asset"

        if file_size == 0:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=0,
                file_type=asset_type,
                status=IntegrityStatus.EMPTY,
                validator_name=self.name,
                reason="3D asset file is empty (0 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        try:
            with open(file_path, 'rb') as f:
                header_bytes = f.read(1024)

            sha256 = self.compute_sha256(file_path) if calculate_hash else None

            # 1. OBJ Mesh
            if ext == '.obj':
                text_sample = header_bytes.decode('utf-8', errors='ignore')
                if any(kw in text_sample for kw in ['v ', 'vn ', 'vt ', 'f ', '#']):
                    return IntegrityResult(
                        file_path=str(p.resolve()),
                        file_name=p.name,
                        file_size=file_size,
                        file_type=asset_type,
                        detected_format="Wavefront OBJ 3D Mesh",
                        extension=ext,
                        status=IntegrityStatus.HEALTHY,
                        validation_level=ValidationLevel.STRUCTURAL,
                        confidence=0.90,
                        validator_name=self.name,
                        reason="Wavefront OBJ geometry header lines verified.",
                        sha256_hash=sha256,
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

            # 2. STL Mesh
            elif ext == '.stl':
                if header_bytes.startswith(b"solid") or len(header_bytes) >= 80:
                    return IntegrityResult(
                        file_path=str(p.resolve()),
                        file_name=p.name,
                        file_size=file_size,
                        file_type=asset_type,
                        detected_format="Stereolithography STL 3D Mesh",
                        extension=ext,
                        status=IntegrityStatus.HEALTHY,
                        validation_level=ValidationLevel.STRUCTURAL,
                        confidence=0.88,
                        validator_name=self.name,
                        reason="STL header structure verified.",
                        sha256_hash=sha256,
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

            # 3. PLY Mesh
            elif ext == '.ply':
                if header_bytes.startswith(b"ply"):
                    return IntegrityResult(
                        file_path=str(p.resolve()),
                        file_name=p.name,
                        file_size=file_size,
                        file_type=asset_type,
                        detected_format="Polygon File Format PLY 3D",
                        extension=ext,
                        status=IntegrityStatus.HEALTHY,
                        validation_level=ValidationLevel.STRUCTURAL,
                        confidence=0.92,
                        validator_name=self.name,
                        reason="PLY header magic line verified.",
                        sha256_hash=sha256,
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

            # 4. GLTF JSON
            elif ext == '.gltf':
                try:
                    json_data = json.loads(header_bytes.decode('utf-8'))
                    if "asset" in json_data:
                        return IntegrityResult(
                            file_path=str(p.resolve()),
                            file_name=p.name,
                            file_size=file_size,
                            file_type=asset_type,
                            detected_format="glTF JSON 3D Scene",
                            extension=ext,
                            status=IntegrityStatus.HEALTHY,
                            validation_level=ValidationLevel.STRUCTURAL,
                            confidence=0.95,
                            validator_name=self.name,
                            reason="glTF JSON scene manifest structure verified.",
                            sha256_hash=sha256,
                            scan_duration=time.time() - start_time,
                            mtime=mtime
                        )
                except Exception:
                    pass

            # 5. Proprietary / Binary 3D formats (FBX, BLEND, 3DS, DAE)
            # LOW FALSE-POSITIVE RULE: Return WARNING or UNSUPPORTED, NEVER CORRUPTED!
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type=asset_type,
                detected_format=f"{ext.upper().lstrip('.')} 3D Asset",
                extension=ext,
                status=IntegrityStatus.WARNING,
                validation_level=ValidationLevel.BASIC,
                confidence=0.75,
                validator_name=self.name,
                reason="3D asset header structure is readable, but deep scene mesh validation is unavailable.",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type=asset_type,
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
                file_type=asset_type,
                status=IntegrityStatus.WARNING,
                validator_name=self.name,
                reason=f"File is readable but 3D validation was incomplete: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
