"""
Sortify - Windows OS Access Inspector
Inspects Windows FILE_ATTRIBUTE_READONLY, ACL access rights, and file handle writeability.
"""

import os
import stat
import uuid
import ctypes
from pathlib import Path
from typing import Tuple

from core.access.base import BaseAccessInspector


class WindowsAccessInspector(BaseAccessInspector):
    """Windows-specific access and permission inspector."""

    FILE_ATTRIBUTE_READONLY = 0x1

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
                read_reason = err_msg or "File read error or locked by another process"
        else:
            read_reason = "OS read permission denied (ACL)"

        # 2. Check Directory Writeability
        parent_dir = p.parent
        dir_writable = self.check_directory_writeability(str(parent_dir))

        # 3. Windows Read-Only Attribute & OS Write Permission Check
        is_win_readonly = False
        readonly_reason = ""

        # Check Win32 GetFileAttributesW
        try:
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(file_path))
            if attrs != -1 and (attrs & self.FILE_ATTRIBUTE_READONLY):
                is_win_readonly = True
                readonly_reason = "Windows read-only attribute set"
        except Exception:
            pass

        # Check C runtime mode bits
        if not is_win_readonly:
            try:
                st_mode = p.stat().st_mode
                if not (st_mode & stat.S_IWRITE):
                    is_win_readonly = True
                    readonly_reason = "File mode is read-only"
            except Exception:
                pass

        # Check OS ACL Write Permission
        if not is_win_readonly:
            if not os.access(file_path, os.W_OK):
                is_win_readonly = True
                readonly_reason = "OS write permission denied (ACL / Read-Only)"

        if is_win_readonly:
            reason = readonly_reason or "File is read-only"
            return readable, False, dir_writable, reason

        # 4. Safe Handle Writeability Test (Non-destructive open 'r+b')
        writable = False
        write_reason = ""

        try:
            # Always test 'r+b' for all files (never 'ab')
            with open(file_path, "r+b"):
                writable = True
        except PermissionError:
            writable = False
            write_reason = "Permission denied to open file for writing"
        except OSError as e:
            writable = False
            write_reason = f"File locked by another process or system: {e.strerror or e}"
        except Exception as e:
            writable = False
            write_reason = f"Write check error: {e}"

        # Combine Status Reason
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
