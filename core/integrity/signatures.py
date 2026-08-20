"""
Sortify - Binary File Signature & Magic Bytes Registry
"""

from typing import Dict, Optional, Tuple


MAGIC_SIGNATURES: Dict[str, Tuple[bytes, int, str]] = {
    # format_key: (magic_bytes, byte_offset, display_name)
    "wasm": (b"\x00asm", 0, "WebAssembly Binary"),
    "sqlite": (b"SQLite format 3\x00", 0, "SQLite Database"),
    "pe": (b"MZ", 0, "Windows PE Executable"),
    "iso": (b"CD001", 32768, "ISO 9660 Disk Image"),
    "png": (b"\x89PNG\r\n\x1a\n", 0, "PNG Image"),
    "jpeg": (b"\xff\xd8\xff", 0, "JPEG Image"),
    "pdf": (b"%PDF-", 0, "PDF Document"),
    "zip": (b"PK\x03\x04", 0, "ZIP Archive"),
    "gzip": (b"\x1f\x8b", 0, "GZIP Compressed File"),
    "glb": (b"glTF", 0, "GLB / Binary glTF 3D Asset"),
    "riff": (b"RIFF", 0, "RIFF Container"),
    "flac": (b"fLaC", 0, "FLAC Audio"),
    "ogg": (b"OggS", 0, "OGG Container"),
    "bmp": (b"BM", 0, "BMP Image"),
    "gif87": (b"GIF87a", 0, "GIF Image"),
    "gif89": (b"GIF89a", 0, "GIF Image"),
    "tiff_le": (b"II*\x00", 0, "TIFF Image"),
    "tiff_be": (b"MM\x00*", 0, "TIFF Image"),
    "7z": (b"7z\xbc\xaf\x27\x1c", 0, "7-Zip Archive"),
    "rar": (b"Rar!\x1a\x07", 0, "RAR Archive"),
}


def detect_signature(file_path: str, max_read: int = 65536) -> Optional[Tuple[str, str]]:
    """
    Reads the file header and matches against known magic signatures.
    Returns: (format_key, display_name) or None
    """
    try:
        with open(file_path, 'rb') as f:
            header = f.read(max_read)

        if not header:
            return None

        # Check explicit signatures
        for key, (signature, offset, name) in MAGIC_SIGNATURES.items():
            if len(header) >= offset + len(signature):
                if header[offset:offset + len(signature)] == signature:
                    # Special check for WEBP vs AVI/WAV (both start with RIFF)
                    if key == "riff":
                        if len(header) >= 12 and header[8:12] == b"WEBP":
                            return ("webp", "WEBP Image")
                        elif len(header) >= 12 and header[8:12] == b"WAVE":
                            return ("wav", "WAVE Audio")
                        elif len(header) >= 12 and header[8:12] == b"AVI ":
                            return ("avi", "AVI Video")
                    return (key, name)

        # Check MP3 ID3 / sync frame
        if header.startswith(b"ID3") or b"\xff\xfb" in header[:64] or b"\xff\xfa" in header[:64]:
            return ("mp3", "MP3 Audio")

        # Check SVG XML root
        if b"<svg" in header[:2048] and (b"http://www.w3.org/2000/svg" in header[:4096] or b"xmlns" in header[:4096]):
            return ("svg", "SVG Vector Graphics")

        return None
    except Exception:
        return None
