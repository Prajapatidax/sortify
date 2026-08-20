"""
Sortify - File & Folder Access Checker Engine
Orchestrates platform-specific non-destructive access inspection, folder scans,
symlink handling, progress callbacks, cancellation checks, and database audit persistence.
"""

import os
import platform
import time
from pathlib import Path
from typing import List, Optional, Callable

from core.access.models import AccessResult, AccessStatus, AccessSummary
from core.access.windows import WindowsAccessInspector
from core.access.unix import UnixAccessInspector
from core.database import DatabaseManager
from core.utils import is_system_or_hidden, logger


SYSTEM_DIR_NAMES = {
    'windows', 'program files', 'program files (x86)', '$recycle.bin',
    'system volume information', '.git', '.venv', 'venv', 'node_modules', '__pycache__'
}


class AccessChecker:
    """Core execution engine for File Read & Write Access Checking."""

    def __init__(self):
        if platform.system() == "Windows":
            self.inspector = WindowsAccessInspector()
        else:
            self.inspector = UnixAccessInspector()

    def is_system_directory(self, dir_path: str) -> bool:
        """Checks if a directory path is a protected system directory."""
        path = Path(dir_path)
        for part in path.parts:
            if part.lower() in SYSTEM_DIR_NAMES:
                return True
        return False

    def check_single_file(self, file_path: str) -> AccessResult:
        """
        Inspects read and write access for a single file.
        Target user files are NEVER modified.
        """
        p = Path(file_path)

        if not p.exists():
            # Check for broken symlink
            if p.is_symlink():
                return AccessResult(
                    path=file_path,
                    file_name=p.name,
                    file_size=0,
                    readable=False,
                    writable=False,
                    directory_writable=False,
                    status=AccessStatus.INACCESSIBLE,
                    reason="Broken symbolic link target missing"
                )
            return AccessResult(
                path=file_path,
                file_name=p.name,
                file_size=0,
                readable=False,
                writable=False,
                directory_writable=False,
                status=AccessStatus.INACCESSIBLE,
                reason="File does not exist or path broken"
            )

        try:
            stat_info = p.stat()
            size = stat_info.st_size
            mtime = stat_info.st_mtime
        except Exception as e:
            return AccessResult(
                path=file_path,
                file_name=p.name,
                file_size=0,
                readable=False,
                writable=False,
                directory_writable=False,
                status=AccessStatus.INACCESSIBLE,
                reason=f"File stat error: {e}"
            )

        readable, writable, dir_writable, reason = self.inspector.inspect_file(file_path)

        # Determine AccessStatus
        if readable and writable:
            status = AccessStatus.READ_WRITE
        elif readable and not writable:
            status = AccessStatus.READ_ONLY
        elif not readable and writable:
            status = AccessStatus.WRITABLE
        elif readable:
            status = AccessStatus.READABLE
        elif not readable and not writable:
            status = AccessStatus.INACCESSIBLE
        else:
            status = AccessStatus.UNKNOWN

        return AccessResult(
            path=str(p.resolve()),
            file_name=p.name,
            file_size=size,
            readable=readable,
            writable=writable,
            directory_writable=dir_writable,
            status=status,
            reason=reason,
            mtime=mtime
        )

    def scan_folder(
        self,
        folder_path: str,
        follow_symlinks: bool = False,
        cancel_check: Optional[Callable[[], bool]] = None,
        progress_callback: Optional[Callable[[int, int, str, float], None]] = None
    ) -> AccessSummary:
        """
        Recursively scans all files in a folder directory.
        """
        root_path = Path(folder_path).resolve()
        scanned_paths: List[str] = []

        if not root_path.exists() or not root_path.is_dir():
            logger.error(f"Target access scan directory invalid: '{folder_path}'")
            return AccessSummary(scan_id=None, target_path=folder_path)

        # Collect candidate files
        for root, dirs, files in os.walk(str(root_path), followlinks=follow_symlinks):
            dirs[:] = [
                d for d in dirs
                if not self.is_system_directory(os.path.join(root, d))
                and not is_system_or_hidden(os.path.join(root, d))
            ]

            for file_name in files:
                full_path = os.path.join(root, file_name)
                if not follow_symlinks and os.path.islink(full_path):
                    continue
                if is_system_or_hidden(full_path):
                    continue
                scanned_paths.append(full_path)

        return self.scan_file_list(
            scanned_paths,
            target_path=str(root_path),
            cancel_check=cancel_check,
            progress_callback=progress_callback
        )

    def scan_file_list(
        self,
        file_paths: List[str],
        target_path: str = "Selected Files",
        cancel_check: Optional[Callable[[], bool]] = None,
        progress_callback: Optional[Callable[[int, int, str, float], None]] = None
    ) -> AccessSummary:
        """
        Scans an explicit list of file paths.
        """
        start_time = time.time()
        total_files = len(file_paths)
        results: List[AccessResult] = []

        readable_cnt = 0
        writable_cnt = 0
        read_write_cnt = 0
        read_only_cnt = 0
        inaccessible_cnt = 0
        unknown_cnt = 0
        total_bytes = 0

        for idx, file_path in enumerate(file_paths, 1):
            if cancel_check and cancel_check():
                logger.info("Access scan cancelled by user.")
                break

            try:
                res = self.check_single_file(file_path)
                results.append(res)
                total_bytes += res.file_size

                if res.readable:
                    readable_cnt += 1
                if res.writable:
                    writable_cnt += 1

                if res.status == AccessStatus.READ_WRITE:
                    read_write_cnt += 1
                elif res.status == AccessStatus.READ_ONLY:
                    read_only_cnt += 1
                elif res.status == AccessStatus.INACCESSIBLE:
                    inaccessible_cnt += 1
                elif res.status == AccessStatus.UNKNOWN:
                    unknown_cnt += 1

            except Exception as e:
                logger.error(f"Unexpected error inspecting access for '{file_path}': {e}")
                res = AccessResult(
                    path=file_path,
                    file_name=Path(file_path).name,
                    file_size=0,
                    readable=False,
                    writable=False,
                    directory_writable=False,
                    status=AccessStatus.INACCESSIBLE,
                    reason=f"Scan error: {e}"
                )
                results.append(res)
                inaccessible_cnt += 1

            if progress_callback:
                pct = (idx / max(total_files, 1)) * 100
                progress_callback(idx, total_files, Path(file_path).name, pct)

        duration = time.time() - start_time

        summary = AccessSummary(
            scan_id=None,
            target_path=target_path,
            total_files=len(results),
            readable_count=readable_cnt,
            writable_count=writable_cnt,
            read_write_count=read_write_cnt,
            read_only_count=read_only_cnt,
            inaccessible_count=inaccessible_cnt,
            unknown_count=unknown_cnt,
            total_bytes=total_bytes,
            duration=duration,
            results=results
        )

        # Save to SQLite DB
        try:
            db = DatabaseManager()
            scan_id = db.save_access_scan(summary)
            summary.scan_id = scan_id
        except Exception as e:
            logger.error(f"Failed to persist access scan to database: {e}")

        logger.info(
            f"Access scan completed for '{target_path}': {summary.total_files} files scanned "
            f"({read_write_cnt} Read/Write, {read_only_cnt} Read Only, {inaccessible_cnt} Inaccessible)."
        )

        return summary
