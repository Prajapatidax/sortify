"""
Sortify - SQLite Database Validator
Checks 16-byte header signature and performs read-only integrity quick-check without modifying database files.
"""

import sqlite3
import time
from pathlib import Path

from core.integrity.base import BaseIntegrityValidator
from core.integrity.models import IntegrityResult, IntegrityStatus, ValidationLevel


class SQLiteValidator(BaseIntegrityValidator):
    """Read-only format validator for SQLite (.db, .sqlite, .sqlite3) databases."""

    SUPPORTED_EXTENSIONS = {'.db', '.sqlite', '.sqlite3'}

    def __init__(self):
        super().__init__("SQLite Database Validator")

    def supports(self, file_path: str) -> bool:
        ext = Path(file_path).suffix.lower()
        if ext in self.SUPPORTED_EXTENSIONS:
            return True
        try:
            with open(file_path, 'rb') as f:
                return f.read(16) == b"SQLite format 3\x00"
        except Exception:
            return False

    def validate(self, file_path: str, calculate_hash: bool = False) -> IntegrityResult:
        start_time = time.time()
        p = Path(file_path)

        if not p.exists():
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=0,
                file_type="SQLite Database",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="File does not exist.",
                scan_duration=time.time() - start_time
            )

        file_size = p.stat().st_size
        mtime = p.stat().st_mtime
        ext = p.suffix.lower()

        if file_size == 0:
            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=0,
                file_type="SQLite Database",
                status=IntegrityStatus.EMPTY,
                validator_name=self.name,
                reason="SQLite database file is empty (0 bytes).",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        # 1. Check 16-Byte Header Magic
        try:
            with open(file_path, 'rb') as f:
                header = f.read(16)
                if header != b"SQLite format 3\x00":
                    return IntegrityResult(
                        file_path=file_path,
                        file_name=p.name,
                        file_size=file_size,
                        file_type="SQLite Database",
                        status=IntegrityStatus.CORRUPTED,
                        validator_name=self.name,
                        reason="Invalid SQLite header signature (Expected 'SQLite format 3').",
                        scan_duration=time.time() - start_time,
                        mtime=mtime
                    )
        except PermissionError:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="SQLite Database",
                status=IntegrityStatus.UNREADABLE,
                validator_name=self.name,
                reason="Permission denied or file locked.",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )

        # 2. Read-Only Database Connection Integrity Check
        try:
            abs_path = str(p.resolve())
            uri = f"file:{abs_path}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=2.0)
            cursor = conn.cursor()
            cursor.execute("PRAGMA quick_check(1);")
            res_row = cursor.fetchone()
            check_result = res_row[0] if res_row else "ok"

            cursor.execute("SELECT count(*) FROM sqlite_master;")
            table_count_row = cursor.fetchone()
            table_count = table_count_row[0] if table_count_row else 0
            conn.close()

            if check_result.lower() != "ok":
                return IntegrityResult(
                    file_path=str(p.resolve()),
                    file_name=p.name,
                    file_size=file_size,
                    file_type="SQLite Database",
                    status=IntegrityStatus.CORRUPTED,
                    validator_name=self.name,
                    reason=f"SQLite integrity check failed: {check_result}",
                    scan_duration=time.time() - start_time,
                    mtime=mtime
                )

            sha256 = self.compute_sha256(file_path) if calculate_hash else None
            details = {"schema_objects": table_count, "quick_check": check_result}

            return IntegrityResult(
                file_path=str(p.resolve()),
                file_name=p.name,
                file_size=file_size,
                file_type="SQLite Database",
                detected_format="SQLite Database",
                extension=ext if ext in self.SUPPORTED_EXTENSIONS else ".db",
                status=IntegrityStatus.HEALTHY,
                validation_level=ValidationLevel.STRUCTURAL,
                confidence=0.99,
                validator_name=self.name,
                reason=f"SQLite header, page structure, and quick_check passed ({table_count} schema objects).",
                sha256_hash=sha256,
                scan_duration=time.time() - start_time,
                mtime=mtime,
                details=details
            )

        except sqlite3.DatabaseError as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="SQLite Database",
                status=IntegrityStatus.CORRUPTED,
                validator_name=self.name,
                reason=f"SQLite database error: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
        except Exception as e:
            return IntegrityResult(
                file_path=file_path,
                file_name=p.name,
                file_size=file_size,
                file_type="SQLite Database",
                status=IntegrityStatus.WARNING,
                validator_name=self.name,
                reason=f"SQLite header valid, but read-only check returned: {e}",
                scan_duration=time.time() - start_time,
                mtime=mtime
            )
