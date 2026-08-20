"""
Sortify - Image Integrity Validator
Validates PNG, JPG, JPEG, GIF, WEBP, BMP, TIFF image structures using Pillow verification and decoding checks.
"""

import time
from pathlib import Path
from PIL import Image

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class ImageValidator(BaseIntegrityValidator):
    """Format validator for raster & vector image formats using Pillow."""

    SUPPORTED_EXTENSIONS = {
        '.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.tif', '.tiff', '.ico'
    }

    def __init__(self):
        super().__init__("Pillow Image Validator")

    def supports(self, file_path: str) -> bool:
        ext = Path(file_path).suffix.lower()
        return ext in self.SUPPORTED_EXTENSIONS

    def validate(self, file_path: str, calculate_hash: bool = False) -> IntegrityResult:
        start_time = time.time()
        p = Path(file_path)

        if not p.exists():
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=0,
                file_type="Image",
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
                file_type=f"{ext.upper().lstrip('.')} Image",
                status=IntegrityStatus.EMPTY,
                validator_name=self.name,
                reason="Image file is empty (0 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        try:
            # 1. Structural Verification Pass
            with Image.open(file_path) as im:
                img_format = im.format or ext.upper().lstrip('.')
                img_mode = im.mode
                width, height = im.size
                im.verify()

            # 2. Decode Pass (Re-open to attempt actual pixel decode)
            with Image.open(file_path) as im:
                im.load()

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            details = {
                "format": img_format,
                "mode": img_mode,
                "width": width,
                "height": height,
                "resolution": f"{width} × {height}"
            }

            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type=f"{img_format} Image",
                detected_format=f"{img_format} Image",
                extension=ext,
                status=IntegrityStatus.HEALTHY,
                validation_level=ValidationLevel.DEEP,
                confidence=0.99,
                validator_name=self.name,
                reason="Image structure and pixel decode verified.",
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
                file_type=f"{ext.upper().lstrip('.')} Image",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="Permission denied or file locked.",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
        except (SyntaxError, ValueError, OSError) as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type=f"{ext.upper().lstrip('.')} Image",
                status=IntegrityStatus.CORRUPTED,
                validation_level=ValidationLevel.DEEP,
                confidence=0.95,
                validator_name=self.name,
                reason=f"Corrupted image data or header: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
        except Exception as e:
            # Return WARNING if Pillow encounters an unsupported image feature
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type=f"{ext.upper().lstrip('.')} Image",
                status=IntegrityStatus.WARNING,
                validation_level=ValidationLevel.BASIC,
                confidence=0.75,
                validator_name=self.name,
                reason=f"Image structure appears present but deep Pillow verification returned: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
