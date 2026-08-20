"""
Sortify - SVG Vector Graphic Validator
Validates SVG XML syntax and root element tags without depending on Pillow.
"""

import time
import xml.etree.ElementTree as ET
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class SVGValidator(BaseIntegrityValidator):
    """Format validator for SVG vector graphic images."""

    def __init__(self):
        super().__init__("SVG Vector Graphic Validator")

    def supports(self, file_path: str) -> bool:
        return Path(file_path).suffix.lower() == '.svg'

    def validate(self, file_path: str, calculate_hash: bool = False) -> IntegrityResult:
        start_time = time.time()
        p = Path(file_path)

        if not p.exists():
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=0,
                file_type="SVG Vector Graphic",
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
                file_type="SVG Vector Graphic",
                status=IntegrityStatus.EMPTY,
                validator_name=self.name,
                reason="SVG file is empty (0 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        try:
            tree = ET.parse(file_path)
            root = tree.getroot()

            tag_lower = root.tag.lower()
            if 'svg' not in tag_lower:
                return IntegrityResult(
                    file_path=file_path,
                    file_name=p.name,
                    file_size=file_size,
                    file_type="SVG Vector Graphic",
                    status=IntegrityStatus.CORRUPTED,
                    validator_name=self.name,
                    reason=f"Root XML element is '<{root.tag}>', expected '<svg>'.",
                    scan_duration=time.time() - start_time,
                    mtime=mtime
                )

            width = root.attrib.get('width', 'Auto')
            height = root.attrib.get('height', 'Auto')
            viewbox = root.attrib.get('viewBox', '')

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            details = {"width": width, "height": height, "viewBox": viewbox}

            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="SVG Vector Graphic",
                detected_format="SVG Vector Graphic",
                extension=".svg",
                status=IntegrityStatus.HEALTHY,
                validation_level=ValidationLevel.STRUCTURAL,
                confidence=0.98,
                validator_name=self.name,
                reason="XML syntax and SVG root element structure verified.",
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
                file_type="SVG Vector Graphic",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="Permission denied or file locked.",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
        except ET.ParseError as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="SVG Vector Graphic",
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason=f"Invalid SVG XML syntax: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
        except Exception as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="SVG Vector Graphic",
                status=IntegrityStatus.WARNING,
                validator_name=self.name,
                reason=f"File readable, but SVG XML validation returned: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
