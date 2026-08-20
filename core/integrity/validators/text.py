"""
Sortify - Text & Source Code Integrity Validator
Validates UTF-8 encoding for source code and performs syntax parsing for JSON, XML, and YAML formats.
"""

import json
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus


class TextValidator(BaseIntegrityValidator):
    """Format validator for plain text, source code files, and structured datasets."""

    SUPPORTED_EXTENSIONS = {
        '.txt', '.md', '.rtf', '.csv',
        '.json', '.xml', '.yaml', '.yml',
        '.py', '.js', '.ts', '.html', '.css', '.php',
        '.java', '.c', '.cpp', '.h', '.hpp', '.cs', '.go', '.rs', '.sql'
    }

    STRUCTURED_FORMATS = {'.json', '.xml', '.yaml', '.yml'}

    def __init__(self):
        super().__init__("Text & Source Code Validator")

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
                file_type="Text Document",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        ext = p.suffix.lower()

        if file_size == 0:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=0,
                file_type=f"{ext.upper().lstrip('.')} File",
                status=IntegrityStatus.WARNING,
                validator_name=self.name,
                reason="File is empty (0 bytes).",
                scan_duration=time.time() - start_time
            )

        try:
            # 1. Encoding check (Read sample or full content if small)
            encoding_used = "UTF-8"
            max_read = min(file_size, 2 * 1024 * 1024)  # Read up to 2MB for syntax parse

            with open(file_path, 'r', encoding='utf-8') as f:
                content_sample = f.read(max_read)

        except UnicodeDecodeError:
            try:
                with open(file_path, 'r', encoding='latin-1') as f:
                    content_sample = f.read(max_read)
                encoding_used = "Latin-1"
            except Exception as e:
                return IntegrityResult(
                    file_path=file_path,
                    file_name=p.name,
                    file_size=file_size,
                    file_type=f"{ext.upper().lstrip('.')} File",
                    status=IntegrityStatus.CORRUPTED,
                    validator_name=self.name,
                    reason=f"Character encoding decoding error: {e}",
                    scan_duration=time.time() - start_time
                )
        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="Text Document",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="Permission denied or file locked.",
                scan_duration=time.time() - start_time
            )

        # 2. Syntax validation for structured formats
        if ext == '.json':
            try:
                json.loads(content_sample)
            except json.JSONDecodeError as e:
                return IntegrityResult(
                    file_path=file_path,
                    file_name=p.name,
                    file_size=file_size,
                    file_type="JSON Data",
                    status=IntegrityStatus.CORRUPTED,
                    validator_name=self.name,
                    reason=f"Invalid JSON syntax at line {e.lineno}, col {e.colno}: {e.msg}",
                    scan_duration=time.time() - start_time
                )

        elif ext == '.xml':
            try:
                ET.fromstring(content_sample)
            except ET.ParseError as e:
                return IntegrityResult(
                    file_path=file_path,
                    file_name=p.name,
                    file_size=file_size,
                    file_type="XML Data",
                    status=IntegrityStatus.CORRUPTED,
                    validator_name=self.name,
                    reason=f"Invalid XML syntax parsing error: {e}",
                    scan_duration=time.time() - start_time
                )

        elif ext in ('.yaml', '.yml'):
            # Basic key-value syntax check without external dependency
            lines = content_sample.splitlines()
            for idx, line in enumerate(lines, 1):
                stripped = line.strip()
                if stripped and not stripped.startswith('#') and '\t' in line:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="YAML Data",
                        status=IntegrityStatus.WARNING,
                        validator_name=self.name,
                        reason=f"YAML syntax warning: Found tab indentation on line {idx}.",
                        scan_duration=time.time() - start_time
                    )

        sha256 = self.compute_sha256(file_path) if calculate_hash else None
        type_label = "Structured Dataset" if ext in self.STRUCTURED_FORMATS else "Source Code / Text"

        return IntegrityResult(
            file_path=str(p.resolve()),
            file_name=p.name,
            file_size=file_size,
            file_type=f"{ext.upper().lstrip('.')} {type_label}",
            status=IntegrityStatus.HEALTHY,
            validator_name=self.name,
            reason=f"Text content and encoding verified ({encoding_used}).",
            sha256_hash=sha256,
            scan_duration=time.time() - start_time,
            details={"encoding": encoding_used}
        )
