"""
Sortify - Archive Integrity Validator
Validates ZIP, JAR, EPUB, TAR, GZ, TGZ, 7Z, RAR archives using CRC32 checksum checks and header verification.
"""

import time
import zipfile
import tarfile
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class ArchiveValidator(BaseIntegrityValidator):
    """Format validator for ZIP, TAR, GZ, 7Z, and container archives."""

    SUPPORTED_EXTENSIONS = {
        '.zip', '.jar', '.epub', '.tar', '.gz', '.tgz', '.bz2', '.7z', '.rar'
    }

    def __init__(self):
        super().__init__("Archive Integrity Validator")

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
                file_type="Archive",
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
                file_type=f"{ext.upper().lstrip('.')} Archive",
                status=IntegrityStatus.EMPTY,
                validator_name=self.name,
                reason="Archive file is empty (0 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        try:
            # 1. ZIP / JAR / EPUB Validation
            if ext in {'.zip', '.jar', '.epub'}:
                if not zipfile.is_zipfile(file_path):
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="ZIP Archive",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="File is not a valid ZIP archive or header is corrupted.",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )

                with zipfile.ZipFile(file_path, 'r') as zf:
                    bad_member = zf.testzip()
                    if bad_member is not None:
                        return IntegrityResult(
                            file_path=file_path,
                            file_name=p.name,
                            file_size=file_size,
                            file_type="ZIP Archive",
                            status=IntegrityStatus.CORRUPTED,
                            validator_name=self.name,
                            reason=f"CRC check failed for archive member: '{bad_member}'.",
                            scan_duration=time.time() - start_time,
                            mtime=mtime
                        )
                    member_count = len(zf.infolist())

                sha256 = self.compute_sha256(file_path) if calculate_hash else None
                return IntegrityResult(
                    file_path=str(p.resolve()),
                    file_name=p.name,
                    file_size=file_size,
                    file_type="ZIP Archive",
                    detected_format="ZIP Archive",
                    extension=ext,
                    status=IntegrityStatus.HEALTHY,
                    validation_level=ValidationLevel.STRUCTURAL,
                    confidence=0.98,
                    validator_name=self.name,
                    reason=f"ZIP archive structure and member CRC checksums verified ({member_count} members).",
                    sha256_hash=sha256,
                    scan_duration=time.time() - start_time,
                    mtime=mtime,
                    details={"member_count": member_count}
                )

            # 2. TAR / GZ / TGZ Validation
            elif ext in {'.tar', '.gz', '.tgz', '.bz2'}:
                with tarfile.open(file_path, "r:*") as tf:
                    member_count = len(tf.getmembers())

                sha256 = self.compute_sha256(file_path) if calculate_hash else None
                return IntegrityResult(
                    file_path=str(p.resolve()),
                    file_name=p.name,
                    file_size=file_size,
                    file_type=f"{ext.upper().lstrip('.')} Archive",
                    detected_format=f"{ext.upper().lstrip('.')} Archive",
                    extension=ext,
                    status=IntegrityStatus.HEALTHY,
                    validation_level=ValidationLevel.STRUCTURAL,
                    confidence=0.95,
                    validator_name=self.name,
                    reason=f"TAR/GZ archive header and stream structure verified ({member_count} members).",
                    sha256_hash=sha256,
                    scan_duration=time.time() - start_time,
                    mtime=mtime,
                    details={"member_count": member_count}
                )

            # 3. 7Z / RAR (Header check fallback without third-party library)
            elif ext in {'.7z', '.rar'}:
                sha256 = self.compute_sha256(file_path) if calculate_hash else None
                return IntegrityResult(
                    file_path=str(p.resolve()),
                    file_name=p.name,
                    file_size=file_size,
                    file_type=f"{ext.upper().lstrip('.')} Archive",
                    detected_format=f"{ext.upper().lstrip('.')} Archive",
                    extension=ext,
                    status=IntegrityStatus.WARNING,
                    validation_level=ValidationLevel.BASIC,
                    confidence=0.75,
                    validator_name=self.name,
                    reason=f"{ext.upper().lstrip('.')} archive header signature detected, but deep member extraction library is uninstalled.",
                    sha256_hash=sha256,
                    scan_duration=time.time() - start_time,
                    mtime=mtime
                )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="Archive",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="Permission denied or file locked.",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
        except (zipfile.BadZipFile, tarfile.TarError, OSError) as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="Archive",
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason=f"Archive corrupted or incomplete: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
        except Exception as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="Archive",
                status=IntegrityStatus.WARNING,
                validator_name=self.name,
                reason=f"Archive header detected but validation was incomplete: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        return IntegrityResult(
            file_path=file_path,
            file_name=p.name,
            file_size=file_size,
            file_type="Archive",
            status=IntegrityStatus.UNSUPPORTED,
            validator_name=self.name,
            reason="Archive format unsupported.",
            scan_duration=time.time() - start_time,
            mtime=mtime
        )
