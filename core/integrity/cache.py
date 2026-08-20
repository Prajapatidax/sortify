"""
Sortify - Smart Integrity Result Cache Engine
Caches integrity scan results keyed by (path, size, mtime) to enable instant rescanning of unchanged files.
"""

from typing import Dict, Tuple, Optional
from core.integrity.models import IntegrityResult


class IntegrityCacheManager:
    """In-memory & session cache for file integrity results."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(IntegrityCacheManager, cls).__new__(cls)
            cls._instance._cache: Dict[Tuple[str, int, float, bool], IntegrityResult] = {}
        return cls._instance

    def _make_key(self, file_path: str, size: int, mtime: float, calculate_hash: bool) -> Tuple[str, int, float, bool]:
        return (file_path, size, mtime, calculate_hash)

    def get(self, file_path: str, size: int, mtime: float, calculate_hash: bool) -> Optional[IntegrityResult]:
        """Returns cached IntegrityResult if file size and mtime are unchanged."""
        key = self._make_key(file_path, size, mtime, calculate_hash)
        return self._cache.get(key)

    def put(self, result: IntegrityResult, calculate_hash: bool = False):
        """Caches an IntegrityResult."""
        key = self._make_key(result.file_path, result.file_size, result.mtime, calculate_hash)
        self._cache[key] = result

    def clear(self):
        """Clears all cached integrity results."""
        self._cache.clear()

    def count(self) -> int:
        return len(self._cache)
