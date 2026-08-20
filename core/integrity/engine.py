"""
Sortify - File & Folder Integrity Engine
Orchestrates recursive folder scans, single file scans, multi-signal type detection, extension mismatch warnings,
smart scan caching, progress updates, safe cancellation, and database persistence.
"""

import os
import time
from pathlib import Path
from typing import List, Optional, Callable

from core.integrity.models import IntegrityResult, IntegrityStatus, ScanSummary, ValidationLevel
from core.integrity.registry import ValidatorRegistry
from core.integrity.type_detector import FileTypeDetector
from core.integrity.cache import IntegrityCacheManager
from core.database import DatabaseManager
from core.utils import is_system_or_hidden, logger


SYSTEM_DIR_NAMES = {
    'windows', 'program files', 'program files (x86)', '$recycle.bin',
    'system volume information', '.git', '.venv', 'venv', 'node_modules', '__pycache__'
}


class IntegrityEngine:
    """Core execution engine for File & Folder Integrity Checking."""

    def __init__(self):
        self.registry = ValidatorRegistry()
        self.type_detector = FileTypeDetector()
        self.cache = IntegrityCacheManager()

    def is_system_directory(self, dir_path: str) -> bool:
        """Checks if a directory path is a protected system directory."""
        path = Path(dir_path)
        for part in path.parts:
            if part.lower() in SYSTEM_DIR_NAMES:
                return True
        return False

    def validate_single_file(self, file_path: str, calculate_hash: bool = False, use_cache: bool = True) -> IntegrityResult:
        """Validates a single target file using its matching format validator with multi-signal detection and caching."""
        p = Path(file_path)

        if not p.exists():
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=0,
                file_type="Unknown",
                status=IntegrityStatus.UNREADABLE,
                validator_name="Engine",
                reason="File does not exist or target path broken."
            )

        try:
            stat = p.stat()
            size = stat.st_size
            mtime = stat.st_mtime
        except Exception as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=0,
                file_type="Unknown",
                status=IntegrityStatus.UNREADABLE,
                validator_name="Engine",
                reason=f"File stat error: {e}"
            )

        # 1. Check Smart Cache
        if use_cache:
            cached_res = self.cache.get(str(p.resolve()), size, mtime, calculate_hash)
            if cached_res:
                return cached_res

        # 2. Check for EMPTY file (0 bytes)
        if size == 0:
            detection = self.type_detector.detect(file_path)
            res = IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=0,
                file_type=detection.detected_format,
                detected_format=detection.detected_format,
                extension=p.suffix.lower(),
                mime_type=detection.mime_type,
                status=IntegrityStatus.EMPTY,
                validation_level=ValidationLevel.BASIC,
                confidence=1.0,
                validator_name="Engine Zero-Byte Checker",
                reason="File is empty (0 bytes).",
                mtime=mtime
            )
            self.cache.put(res, calculate_hash=calculate_hash)
            return res

        # 3. Detect File Type & Check Extension Mismatches
        detection = self.type_detector.detect(file_path)

        # 4. Execute Format Validator
        validator = self.registry.get_validator(file_path)
        res = validator.validate(file_path, calculate_hash=calculate_hash)

        # Enrich result with type detection findings
        res.mime_type = detection.mime_type
        res.extension = p.suffix.lower()
        if res.detected_format == "Unknown":
            res.detected_format = detection.detected_format

        # Add Warning for Extension Mismatches (without corrupting the file status)
        if detection.is_extension_mismatch and detection.mismatch_warning:
            res.warnings.append(detection.mismatch_warning)
            if res.status == IntegrityStatus.HEALTHY:
                res.status = IntegrityStatus.WARNING
                res.reason = f"{detection.mismatch_warning} {res.reason}"

        # 5. Cache Result
        self.cache.put(res, calculate_hash=calculate_hash)
        return res

    def scan_folder(
        self,
        folder_path: str,
        calculate_hash: bool = False,
        cancel_check: Optional[Callable[[], bool]] = None,
        progress_callback: Optional[Callable[[int, int, str, float], None]] = None
    ) -> ScanSummary:
        """
        Recursively scans all files in a folder directory (excluding symlinks and system folders).
        """
        root_path = Path(folder_path).resolve()
        scanned_paths: List[str] = []

        if not root_path.exists() or not root_path.is_dir():
            logger.error(f"Target scan directory invalid: '{folder_path}'")
            return ScanSummary(scan_id=None, target_path=folder_path)

        # Collect candidate files excluding symlinks & system dirs
        for root, dirs, files in os.walk(str(root_path), followlinks=False):
            dirs[:] = [
                d for d in dirs
                if not self.is_system_directory(os.path.join(root, d))
                and not is_system_or_hidden(os.path.join(root, d))
            ]

            for file_name in files:
                full_path = os.path.join(root, file_name)
                if os.path.islink(full_path) or is_system_or_hidden(full_path):
                    continue
                scanned_paths.append(full_path)

        return self.scan_file_list(
            scanned_paths,
            target_path=str(root_path),
            calculate_hash=calculate_hash,
            cancel_check=cancel_check,
            progress_callback=progress_callback
        )

    def scan_file_list(
        self,
        file_paths: List[str],
        target_path: str = "Selected Files",
        calculate_hash: bool = False,
        cancel_check: Optional[Callable[[], bool]] = None,
        progress_callback: Optional[Callable[[int, int, str, float], None]] = None
    ) -> ScanSummary:
        """
        Scans a explicit list of file paths.
        """
        start_time = time.time()
        total_files = len(file_paths)
        results: List[IntegrityResult] = []

        healthy = 0
        warning = 0
        corrupted = 0
        unreadable = 0
        unsupported = 0
        empty = 0
        total_bytes = 0

        for idx, file_path in enumerate(file_paths, 1):
            if cancel_check and cancel_check():
                logger.info("Integrity scan cancelled by user.")
                break

            try:
                res = self.validate_single_file(file_path, calculate_hash=calculate_hash)
                results.append(res)
                total_bytes += res.file_size

                if res.status == IntegrityStatus.HEALTHY:
                    healthy += 1
                elif res.status == IntegrityStatus.WARNING:
                    warning += 1
                elif res.status == IntegrityStatus.CORRUPTED:
                    corrupted += 1
                elif res.status == IntegrityStatus.UNREADABLE:
                    unreadable += 1
                elif res.status == IntegrityStatus.UNSUPPORTED:
                    unsupported += 1
                elif res.status == IntegrityStatus.EMPTY:
                    empty += 1

            except Exception as e:
                logger.error(f"Unexpected error validating '{file_path}': {e}")
                res = IntegrityResult(
                    file_path=file_path,
                    file_name=Path(file_path).name,
                    file_size=0,
                    file_type="Unknown",
                    status=IntegrityStatus.UNREADABLE,
                    validator_name="Engine Error Handler",
                    reason=f"Scan error: {e}"
                )
                results.append(res)
                unreadable += 1

            if progress_callback:
                pct = (idx / max(total_files, 1)) * 100
                progress_callback(idx, total_files, Path(file_path).name, pct)

        duration = time.time() - start_time

        summary = ScanSummary(
            scan_id=None,
            target_path=target_path,
            total_files=len(results),
            healthy_count=healthy,
            warning_count=warning,
            corrupted_count=corrupted,
            unreadable_count=unreadable,
            unsupported_count=unsupported,
            empty_count=empty,
            total_bytes=total_bytes,
            duration=duration,
            results=results
        )

        # Save to SQLite DB
        try:
            db = DatabaseManager()
            scan_id = db.save_integrity_scan(summary)
            summary.scan_id = scan_id
        except Exception as e:
            logger.error(f"Failed to persist integrity scan to database: {e}")

        logger.info(
            f"Integrity scan completed for '{target_path}': {summary.total_files} files scanned "
            f"({healthy} healthy, {warning} warning, {corrupted} corrupted, {unreadable} unreadable, {unsupported} unsupported, {empty} empty)."
        )

        return summary
