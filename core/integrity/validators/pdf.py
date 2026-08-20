"""
Sortify - PDF Document Integrity Validator
Multi-level PDF validation ensuring encrypted files, partial updates, and unusual objects return WARNING rather than false CORRUPTED.
"""

import time
from pathlib import Path
import pypdf

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class PDFValidator(BaseIntegrityValidator):
    """Format validator for PDF documents using multi-level inspection."""

    def __init__(self):
        super().__init__("PDF Multi-Level Validator")

    def supports(self, file_path: str) -> bool:
        return Path(file_path).suffix.lower() == '.pdf'

    def validate(self, file_path: str, calculate_hash: bool = False) -> IntegrityResult:
        start_time = time.time()
        p = Path(file_path)

        if not p.exists():
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=0,
                file_type="PDF Document",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        mtime = p.stat().st_mtime

        if file_size == 0:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=0,
                file_type="PDF Document",
                status=IntegrityStatus.EMPTY,
                validator_name=self.name,
                reason="PDF file is empty (0 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        # Level 1: Magic Header Check
        try:
            with open(file_path, 'rb') as f:
                header = f.read(1024)
                if b"%PDF-" not in header:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="PDF Document",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Missing mandatory '%PDF-' magic header signature.",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )
        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="PDF Document",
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
                file_type="PDF Document",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason=f"File accessibility error: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        # Level 3 & 4: Deep Structure & Catalog Parsing
        try:
            reader = pypdf.PdfReader(file_path, strict=False)
            page_count = len(reader.pages)
            is_encrypted = reader.is_encrypted

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            details = {"pages": page_count, "is_encrypted": is_encrypted}

            if is_encrypted:
                return IntegrityResult(
                    file_path=str(p.resolve()),
                    file_name=p.name,
                    file_size=file_size,
                    file_type="PDF Document",
                    detected_format="PDF (Encrypted)",
                    extension=".pdf",
                    status=IntegrityStatus.WARNING,
                    validation_level=ValidationLevel.STRUCTURAL,
                    confidence=0.85,
                    validator_name=self.name,
                    reason=f"PDF header valid, but document is password encrypted ({page_count} pages).",
                    sha256_hash=sha256,
                    scan_duration=time.time() - start_time,
                    mtime=mtime,
                    details=details
                )

            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="PDF Document",
                detected_format="PDF Document",
                extension=".pdf",
                status=IntegrityStatus.HEALTHY,
                validation_level=ValidationLevel.STRUCTURAL,
                confidence=0.98,
                validator_name=self.name,
                reason=f"PDF document catalog and page structure verified ({page_count} pages).",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime,
                details=details
            )

        except Exception as e:
            # Low False-Positive Rule: If PDF header is valid but pypdf parser failed on complex/unusual PDF structures, return WARNING instead of CORRUPTED!
            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="PDF Document",
                detected_format="PDF Document",
                extension=".pdf",
                status=IntegrityStatus.WARNING,
                validation_level=ValidationLevel.BASIC,
                confidence=0.75,
                validator_name=self.name,
                reason=f"PDF header is valid, but full catalog structure was partially parsed by pypdf: {e}",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
