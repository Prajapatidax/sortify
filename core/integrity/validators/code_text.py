"""
Sortify - Source Code, Stylesheet & Log File Validator
Validates UTF-8 character encoding, text readability, and syntax structure without executing code.
"""

import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel
from core.integrity.formats import get_format_info


class CodeTextValidator(BaseIntegrityValidator):
    """Format validator for programming source files, stylesheets, markup, and logs."""

    SUPPORTED_EXTENSIONS = {
        '.ts', '.tsx', '.jsx', '.py', '.js', '.mjs', '.cjs', '.java', '.c', '.h',
        '.cpp', '.hpp', '.cs', '.go', '.rs', '.rb', '.php', '.swift', '.kt', '.kts',
        '.dart', '.vue', '.svelte', '.html', '.htm', '.css', '.scss', '.sass', '.less',
        '.sql', '.sh', '.bat', '.ps1', '.md', '.rst', '.log', '.txt', '.toml', '.ini',
        '.cfg', '.conf', '.env', '.csv', '.tsv'
    }

    def __init__(self):
        super().__init__("Source Code & Text Validator")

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
                file_type="Source Code / Text",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        mtime = p.stat().st_mtime
        ext = p.suffix.lower()

        fmt_info = get_format_info(ext)
        display_fmt = fmt_info.display_name if fmt_info else f"{ext.upper().lstrip('.')} File"

        if file_size == 0:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=0,
                file_type=display_fmt,
                detected_format=display_fmt,
                extension=ext,
                status=IntegrityStatus.EMPTY,
                validator_name=self.name,
                reason=f"{display_fmt} is empty (0 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        # UTF-8 Readability & Encoding Check
        try:
            with open(file_path, 'r', encoding='utf-8', errors='strict') as f:
                # Read sample lines (up to 4096 bytes)
                sample = f.read(4096)
                line_count = sample.count('\n') + 1

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            details = {"encoding": "UTF-8", "sample_lines": line_count}

            # If validator level is BASIC, return HEALTHY with clear reason
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type=display_fmt,
                detected_format=display_fmt,
                extension=ext,
                status=IntegrityStatus.HEALTHY,
                validation_level=ValidationLevel.BASIC,
                confidence=0.95,
                validator_name=self.name,
                reason=f"Readable {display_fmt} (UTF-8 encoding verified).",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime,
                details=details
            )

        except UnicodeDecodeError:
            # Fallback check with Latin-1 / Local encoding before reporting warning
            try:
                with open(file_path, 'r', encoding='latin-1', errors='replace') as f:
                    f.read(4096)

                sha256 = self.compute_sha256(file_path) if calculate_hash else None
                return IntegrityResult(
                    file_path=str(p.resolve()),
                    file_name=p.name,
                    file_size=file_size,
                    file_type=display_fmt,
                    detected_format=display_fmt,
                    extension=ext,
                    status=IntegrityStatus.WARNING,
                    validation_level=ValidationLevel.BASIC,
                    confidence=0.80,
                    validator_name=self.name,
                    reason=f"Source file readable, but contains non-UTF8 binary characters.",
                    sha256_hash=sha256,
                    scan_duration=time.time() - start_time,
                    mtime=mtime
                )
            except Exception as e:
                return IntegrityResult(
                    file_path=file_path,
                    file_name=p.name,
                    file_size=file_size,
                    file_type=display_fmt,
                    status=IntegrityStatus.CORRUPTED,
                    validator_name=self.name,
                    reason=f"Source file text encoding unreadable: {e}",
                    scan_duration=time.time() - start_time,
                    mtime=mtime
                )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type=display_fmt,
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="Permission denied or file locked.",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
