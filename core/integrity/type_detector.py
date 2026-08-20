"""
Sortify - Multi-Signal File Type & Signature Detector
Combines Extension, MIME Type, Magic Byte Signatures, File Structure, and Filename Patterns.
"""

import mimetypes
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from core.integrity.signatures import detect_signature
from core.integrity.formats import FORMAT_REGISTRY, get_format_info


@dataclass
class FileTypeInfo:
    extension: str
    mime_type: str
    detected_format: str
    category: str
    confidence: float
    detection_method: str
    is_extension_mismatch: bool = False
    mismatch_warning: Optional[str] = None


class FileTypeDetector:
    """Multi-signal file type detector combining Extension, Magic Signatures, and MIME Types."""

    def __init__(self):
        mimetypes.init()

    def detect(self, file_path: str) -> FileTypeInfo:
        p = Path(file_path)
        ext = p.suffix.lower()

        # 1. Guess MIME Type
        guessed_mime, _ = mimetypes.guess_type(file_path)
        mime_type = guessed_mime or "application/octet-stream"

        # 2. Lookup Format Info from Central Registry
        fmt_info = get_format_info(ext)
        if fmt_info:
            detected_format = fmt_info.display_name
            category = fmt_info.category
            confidence = 0.85
            detection_method = "EXTENSION_REGISTRY"
        else:
            detected_format = f"{ext.upper().lstrip('.')} File" if ext else "Unknown Binary File"
            category = "Other"
            confidence = 0.50
            detection_method = "FALLBACK"

        # 3. Check Magic Signature
        sig_result = detect_signature(file_path)
        is_mismatch = False
        mismatch_warning = None

        if sig_result:
            sig_key, sig_name = sig_result

            # Check for Extension Mismatch
            expected_ext_keys = {
                'png': {'.png'},
                'jpeg': {'.jpg', '.jpeg'},
                'pdf': {'.pdf'},
                'zip': {'.zip', '.jar', '.epub', '.docx', '.xlsx', '.pptx', '.odt', '.ods', '.odp'},
                'glb': {'.glb'},
                'webp': {'.webp'},
                'wav': {'.wav'},
                'avi': {'.avi'},
                'mp3': {'.mp3'},
                'flac': {'.flac'},
                'ogg': {'.ogg'},
                'wasm': {'.wasm'},
                'sqlite': {'.db', '.sqlite', '.sqlite3'},
                'pe': {'.exe', '.dll', '.sys', '.msi'},
                'iso': {'.iso'},
                'svg': {'.svg'},
            }

            expected = expected_ext_keys.get(sig_key)
            if expected and ext not in expected:
                is_mismatch = True
                confidence = 0.85
                detection_method = "MAGIC_BYTES_MISMATCH"
                mismatch_warning = f"Extension mismatch: File extension is '{ext}' but binary signature indicates {sig_name}."
                detected_format = f"{sig_name} (Extension Mismatch: {ext})"
            else:
                detected_format = sig_name
                confidence = 0.98
                detection_method = "MAGIC_BYTES"

        return FileTypeInfo(
            extension=ext,
            mime_type=mime_type,
            detected_format=detected_format,
            category=category,
            confidence=confidence,
            detection_method=detection_method,
            is_extension_mismatch=is_mismatch,
            mismatch_warning=mismatch_warning
        )
