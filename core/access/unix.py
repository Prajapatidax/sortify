"""
Sortify - POSIX / Unix Access Inspector
Inspects POSIX mode bits, os.access permissions, and directory writeability for Linux & macOS.
"""

import os
import stat
import uuid
from pathlib import Path
from typing import Tuple

from core.access.base import BaseAccessInspector


class UnixAccessInspector(BaseAccessInspector):
    """POSIX (Linux / macOS) access and permission inspector."""

    def inspect_file(self, file_path: str) -> Tuple[bool, bool, bool, str]:
        p = Path(file_path)
        if not p.exists():
            return False, False, False, "File does not exist"

        try:
            file_size = p.stat().st_size
        except Exception as e:
            return False, False, False, f"File stat error: {e}"

        # 1. Readability Check
        readable = os.access(file_path, os.R_OK)
        read_reason = ""
        if readable:
            probe_ok, err_msg = self.safe_read_probe(file_path, file_size)
            if not probe_ok:
                readable = False
                read_reason = err_msg or "File read error or locked"
        else:
            read_reason = "POSIX read permission bit not set"

        # 2. Check Directory Writeability
        parent_dir = p.parent
        dir_writable = self.check_directory_writeability(str(parent_dir))

        # 3. POSIX Mode Bits & OS Write Permission Check
        is_posix_readonly = False
        readonly_reason = ""

        try:
            st_mode = p.stat().st_mode
            if not (st_mode & stat.S_IWUSR):
                is_posix_readonly = True
                readonly_reason = "POSIX write permission bit not set"
        except Exception:
            pass

        if not is_posix_readonly:
            if not os.access(file_path, os.W_OK):
                is_posix_readonly = True
                readonly_reason = "OS write permission denied"

        if is_posix_readonly:
            reason = readonly_reason or "File is read-only"
            return readable, False, dir_writable, reason

        # 4. Safe Handle Writeability Test (Non-destructive open 'r+b')
        writable = False
        write_reason = ""

        try:
            with open(file_path, "r+b"):
                writable = True
        except PermissionError:
            writable = False
            write_reason = "Permission denied to open file for writing"
        except OSError as e:
            writable = False
            write_reason = f"File locked or write blocked: {e.strerror or e}"
        except Exception as e:
            writable = False
            write_reason = f"Write check error: {e}"

        if readable and writable:
            reason = "File readable and writable"
        elif readable and not writable:
            reason = write_reason or "File is read-only or locked"
        elif not readable and writable:
            reason = "File writable but unreadable"
        else:
            reason = read_reason or write_reason or "File inaccessible"

        return readable, writable, dir_writable, reason

    def check_directory_writeability(self, dir_path: str) -> bool:
        """
        Safely checks if a directory allows creation of new files using a collision-resistant test file.
        Cleans up test file immediately.
        """
        p = Path(dir_path)
        if not p.exists() or not p.is_dir():
            return False

        if not os.access(dir_path, os.W_OK):
            return False

        temp_test_name = f".sortify_access_test_{uuid.uuid4().hex[:8]}.tmp"
        temp_file = p / temp_test_name

        try:
            with open(temp_file, "wb") as f:
                f.write(b"SORTIFY_ACCESS_TEST")
                f.flush()
            if temp_file.exists():
                temp_file.unlink(missing_ok=True)
            return True
        except Exception:
            if temp_file.exists():
                try:
                    temp_file.unlink(missing_ok=True)
                except Exception:
                    pass
            return False
