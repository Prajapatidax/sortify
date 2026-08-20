"""
Sortify - ISO 9660 Disk Image Validator (.iso)
Validates ISO 9660 Primary Volume Descriptor signature (CD001) at sector 16 (offset 32768).
"""

import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class ISOValidator(BaseIntegrityValidator):
    """Format validator for ISO 9660 (.iso) disk images."""

    def __init__(self):
        super().__init__("ISO Disk Image Validator")

    def supports(self, file_path: str) -> bool:
        return Path(file_path).suffix.lower() == '.iso'

    def validate(self, file_path: str, calculate_hash: bool = False) -> IntegrityResult:
        start_time = time.time()
        p = Path(file_path)

        if not p.exists():
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=0,
                file_type="ISO Disk Image",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        mtime = p.stat().st_mtime

        if file_size < 32773:  # Sector 16 offset 32768 + 5 bytes
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="ISO Disk Image",
                status=IntegrityStatus.WARNING,
                validation_level=ValidationLevel.BASIC,
                confidence=0.75,
                validator_name=self.name,
                reason="Disk image file size is smaller than ISO 9660 sector 16 offset.",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        try:
            with open(file_path, 'rb') as f:
                # Seek to Sector 16 (0x8000 / 32768 bytes offset)
                f.seek(32768)
                sector_data = f.read(2048)

                if len(sector_data) >= 6 and sector_data[1:6] == b"CD001":
                    sha256 = self.compute_sha256(file_path) if calculate_hash else None
                    return IntegrityResult(
                        file_path=str(p.resolve()),
                        file_name=p.name,
                        file_size=file_size,
                        file_type="ISO Disk Image",
                        detected_format="ISO 9660 Disk Image",
                        extension=".iso",
                        status=IntegrityStatus.HEALTHY,
                        validation_level=ValidationLevel.STRUCTURAL,
                        confidence=0.96,
                        validator_name=self.name,
                        reason="ISO 9660 Volume Descriptor signature ('CD001') at sector 16 verified.",
                        sha256_hash=sha256,
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="ISO Disk Image",
                detected_format="ISO Disk Image",
                extension=".iso",
                status=IntegrityStatus.WARNING,
                validation_level=ValidationLevel.BASIC,
                confidence=0.80,
                validator_name=self.name,
                reason="Disk image readable, but ISO 9660 'CD001' volume descriptor signature was unverified.",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="ISO Disk Image",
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
                file_type="ISO Disk Image",
                status=IntegrityStatus.WARNING,
                validator_name=self.name,
                reason=f"Disk image file readable, but volume descriptor check returned: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
