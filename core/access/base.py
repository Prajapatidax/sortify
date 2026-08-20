"""
Sortify - Abstract Base Access Inspector
Provides common read probe helpers and interface definition.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Tuple, Optional


class BaseAccessInspector(ABC):
    """Abstract base inspector for OS-specific access and permission checks."""

    SAFE_READ_TEST_SIZE = 1024  # 1 KB safe read probe

    def safe_read_probe(self, file_path: str, file_size: int) -> Tuple[bool, Optional[str]]:
        """
        Attempts to open and read a small probe chunk from file without loading entire file into RAM.
        Returns (is_readable, error_reason).
        """
        p = Path(file_path)
        if not p.exists():
            return False, "File does not exist"

        try:
            with open(file_path, "rb") as f:
                if file_size > 0:
                    f.read(min(file_size, self.SAFE_READ_TEST_SIZE))
            return True, None
        except PermissionError:
            return False, "Permission denied"
        except FileNotFoundError:
            return False, "File not found"
        except IsADirectoryError:
            return False, "Target is a directory"
        except OSError as e:
            return False, f"OS I/O error: {e.strerror or e}"
        except Exception as e:
            return False, f"Read error: {e}"

    @abstractmethod
    def inspect_file(self, file_path: str) -> Tuple[bool, bool, bool, str]:
        """
        Inspects file read/write access.
        Returns: (readable, writable, directory_writable, reason)
        """
        pass
