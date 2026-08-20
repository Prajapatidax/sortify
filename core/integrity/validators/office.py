"""
Sortify - Office Package Integrity Validator
Validates DOCX, XLSX, PPTX, ODT, ODS, ODP package structure and internal XML manifest requirements.
"""

import time
import zipfile
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus


class OfficeValidator(BaseIntegrityValidator):
    """Format validator for OpenXML & OpenDocument Office packages."""

    SUPPORTED_EXTENSIONS = {
        '.docx', '.xlsx', '.pptx', '.odt', '.ods', '.odp'
    }

    REQUIRED_MANIFESTS = {
        '.docx': ['[Content_Types].xml', 'word/document.xml'],
        '.xlsx': ['[Content_Types].xml', 'xl/workbook.xml'],
        '.pptx': ['[Content_Types].xml', 'ppt/presentation.xml'],
        '.odt': ['META-INF/manifest.xml', 'content.xml'],
        '.ods': ['META-INF/manifest.xml', 'content.xml'],
        '.odp': ['META-INF/manifest.xml', 'content.xml'],
    }

    def __init__(self):
        super().__init__("Office Package Validator")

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
                file_type="Office Document",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        ext = p.suffix.lower()
        doc_type = ext.lstrip('.').upper() + " Document"

        if file_size == 0:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=0,
                file_type=doc_type,
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason="Office file is empty (0 bytes).",
                scan_duration=time.time() - start_time
            )

        try:
            if not zipfile.is_zipfile(file_path):
                return IntegrityResult(
                    file_path=file_path,
                    file_name=p.name,
                    file_size=file_size,
                    file_type=doc_type,
                    status=IntegrityStatus.CORRUPTED,
                    validator_name=self.name,
                    reason="File is not a valid ZIP OpenXML/ODF package container.",
                    scan_duration=time.time() - start_time
                )

            with zipfile.ZipFile(file_path, 'r') as zf:
                bad_member = zf.testzip()
                if bad_member is not None:
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type=doc_type,
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason=f"CRC check failed for package component: '{bad_member}'.",
                        scan_duration=time.time() - start_time
                    )

                namelist = set(zf.namelist())
                req_files = self.REQUIRED_MANIFESTS.get(ext, ['[Content_Types].xml'])

                for req_file in req_files:
                    if req_file not in namelist:
                        return IntegrityResult(
                            file_path=file_path,
                            file_name=p.name,
                            file_size=file_size,
                            file_type=doc_type,
                            status=IntegrityStatus.CORRUPTED,
                            validator_name=self.name,
                            reason=f"Corrupted Office package: Missing required component '{req_file}'.",
                            scan_duration=time.time() - start_time
                        )

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type=doc_type,
                status=IntegrityStatus.HEALTHY,
                validator_name=self.name,
                reason="Office OpenXML/ODF package structure and internal XML components verified.",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time
            )

        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type=doc_type,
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
                file_type=doc_type,
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason=f"Office package validation failed: {e}",
                scan_duration=time.time() - start_time
            )
