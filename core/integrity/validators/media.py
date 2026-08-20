"""
Sortify - Audio & Video Container Integrity Validator
Validates media container headers (RIFF, ftyp, OggS, fLaC, MP3 sync frames).
Returns WARNING status when container header passes but deep decoding is unperformed.
"""

import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus


class MediaValidator(BaseIntegrityValidator):
    """Format validator for Audio & Video container formats."""

    SUPPORTED_EXTENSIONS = {
        '.mp4', '.mkv', '.avi', '.mov', '.wmv', '.flv', '.webm',
        '.mp3', '.wav', '.flac', '.ogg', '.aac', '.m4a'
    }

    def __init__(self):
        super().__init__("Media Container Validator")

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
                file_type="Media File",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        ext = p.suffix.lower()
        media_type = f"{ext.upper().lstrip('.')} Media"

        if file_size < 32:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type=media_type,
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason="Media file is truncated (header smaller than 32 bytes).",
                scan_duration=time.time() - start_time
            )

        try:
            with open(file_path, 'rb') as f:
                header = f.read(1024)

            header_valid = False
            reason_msg = "Basic container header structure verified."

            # MP4 / M4A / MOV
            if ext in ('.mp4', '.m4a', '.mov'):
                if b"ftyp" in header[:64] or b"moov" in header[:1024]:
                    header_valid = True
                else:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type=media_type,
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Missing mandatory 'ftyp' or 'moov' MP4/MOV container atoms.",
                        scan_duration=time.time() - start_time
                    )

            # WAV / AVI
            elif ext in ('.wav', '.avi'):
                if header.startswith(b"RIFF") and (b"WAVE" in header[:16] or b"AVI " in header[:16]):
                    header_valid = True
                else:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type=media_type,
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Missing 'RIFF/WAVE/AVI' container header.",
                        scan_duration=time.time() - start_time
                    )

            # FLAC
            elif ext == '.flac':
                if header.startswith(b"fLaC"):
                    header_valid = True
                else:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type=media_type,
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Missing 'fLaC' stream marker.",
                        scan_duration=time.time() - start_time
                    )

            # OGG
            elif ext == '.ogg':
                if header.startswith(b"OggS"):
                    header_valid = True
                else:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type=media_type,
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Missing 'OggS' container header.",
                        scan_duration=time.time() - start_time
                    )

            # MP3
            elif ext == '.mp3':
                if header.startswith(b"ID3") or b"\xff\xfb" in header or b"\xff\xfa" in header or b"\xff\xf2" in header:
                    header_valid = True
                else:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type=media_type,
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Missing ID3 tag or MP3 frame sync bytes.",
                        scan_duration=time.time() - start_time
                    )

            else:
                header_valid = True

            sha256 = self.compute_sha256(file_path) if calculate_hash else None

            # As mandated by Rule 12: Return WARNING status when full decoding is unperformed
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type=media_type,
                status=IntegrityStatus.WARNING,
                validator_name=self.name,
                reason="Basic container header check passed, but full media stream decoding was not performed.",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time
            )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type=media_type,
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="Permission denied or file locked.",
                scan_duration=time.time() - start_time
            )
        except Exception as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type=media_type,
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason=f"Media container check failed: {e}",
                scan_duration=time.time() - start_time
            )
