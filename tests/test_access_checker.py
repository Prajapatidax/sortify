"""
Sortify v2.0.4 Access Checker Test Suite
Tests file read/write access inspection, Windows read-only attributes,
directory writeability detection, recursive folder scanning, and SQLite database persistence.

CRITICAL RULE VERIFIED:
Proves that inspecting writeability NEVER modifies target user file content.
SHA-256 hash before test == SHA-256 hash after test.
"""

import os
import sys
import stat
import hashlib
import tempfile
import shutil
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from config import APP_VERSION
from core.access.models import AccessStatus
from core.access.checker import AccessChecker
from core.database import DatabaseManager


def compute_sha256(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def run_access_checker_tests():
    print("==================================================")
    print(f"   STARTING SORTIFY {APP_VERSION} ACCESS CHECKER TESTS   ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_access_test_"))
    print(f"Temporary test directory: {temp_dir}\n")

    try:
        checker = AccessChecker()

        # ----------------------------------------------------
        # 1. Normal Readable & Writable File (READ_WRITE) + Hash Invariance Test
        # ----------------------------------------------------
        print("[TEST 1] Testing Normal Readable & Writable File + SHA-256 Invariance...")
        normal_file = temp_dir / "document.txt"
        initial_content = b"Sortify v2.0.4 Non-Destructive Access Checker Content"
        normal_file.write_bytes(initial_content)

        hash_before = compute_sha256(str(normal_file))

        res_normal = checker.check_single_file(str(normal_file))

        hash_after = compute_sha256(str(normal_file))

        assert res_normal.readable is True, "Expected readable=True"
        assert res_normal.writable is True, "Expected writable=True"
        assert res_normal.status == AccessStatus.READ_WRITE, f"Expected READ_WRITE, got {res_normal.status}"
        assert hash_before == hash_after, f"CRITICAL FAILURE: Target file was modified! Hash before={hash_before}, Hash after={hash_after}"
        print("  - Readable & Writable file -> READ_WRITE status: PASS")
        print("  - NON-DESTRUCTIVE GUARANTEE: Target file SHA-256 completely UNCHANGED: PASS")

        # ----------------------------------------------------
        # 2. Windows / POSIX Read-Only File (READ_ONLY)
        # ----------------------------------------------------
        print("\n[TEST 2] Testing Read-Only File Attribute...")
        readonly_file = temp_dir / "protected.config"
        readonly_file.write_text("READONLY_CONFIG_DATA", encoding="utf-8")

        # Remove write permissions (read-only attribute)
        os.chmod(str(readonly_file), stat.S_IREAD)

        res_ro = checker.check_single_file(str(readonly_file))

        # Restore write permissions so temp_dir can be cleaned up later
        os.chmod(str(readonly_file), stat.S_IREAD | stat.S_IWRITE)

        assert res_ro.readable is True, "Expected readable=True for read-only file"
        assert res_ro.writable is False, "Expected writable=False for read-only file"
        assert res_ro.status == AccessStatus.READ_ONLY, f"Expected READ_ONLY, got {res_ro.status}"
        print("  - Read-Only file attribute -> READ_ONLY status: PASS")

        # ----------------------------------------------------
        # 3. Missing / Non-Existent File (INACCESSIBLE)
        # ----------------------------------------------------
        print("\n[TEST 3] Testing Missing / Non-Existent File...")
        missing_path = temp_dir / "non_existent_file.dat"
        res_missing = checker.check_single_file(str(missing_path))

        assert res_missing.readable is False, "Expected readable=False for missing file"
        assert res_missing.writable is False, "Expected writable=False for missing file"
        assert res_missing.status == AccessStatus.INACCESSIBLE, f"Expected INACCESSIBLE, got {res_missing.status}"
        print("  - Missing file -> INACCESSIBLE status: PASS")

        # ----------------------------------------------------
        # 4. Directory Writeability Detection
        # ----------------------------------------------------
        print("\n[TEST 4] Testing Directory Create / Writeability...")
        dir_writable = checker.inspector.check_directory_writeability(str(temp_dir))
        assert dir_writable is True, "Expected temp_dir to allow directory creation"
        print("  - Directory create/writeability detection: PASS")

        # ----------------------------------------------------
        # 5. Recursive Folder Scan & Database Persistence
        # ----------------------------------------------------
        print("\n[TEST 5] Testing Recursive Folder Scan & SQLite DB Persistence...")
        sub_folder = temp_dir / "sub_assets"
        sub_folder.mkdir()
        (sub_folder / "image.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
        (sub_folder / "script.py").write_text("print('Hello')", encoding="utf-8")

        summary = checker.scan_folder(str(temp_dir))
        assert summary.total_files >= 3, f"Expected >= 3 total files, got {summary.total_files}"
        assert summary.readable_count >= 3, "Expected readable_count >= 3"
        assert summary.read_write_count >= 2, "Expected read_write_count >= 2"
        assert summary.scan_id is not None, "Expected valid scan_id saved in SQLite database"
        print(
            f"  - Folder Access Scan Summary: {summary.total_files} files checked "
            f"({summary.read_write_count} Read/Write, {summary.read_only_count} Read Only, "
            f"{summary.inaccessible_count} Inaccessible)."
        )

        db = DatabaseManager()
        scans = db.get_access_scans(limit=1)
        assert len(scans) > 0, "Expected at least 1 access scan record in database"
        print("  - SQLite database access scan record verified: PASS")

        print("\n==================================================")
        print(f"  ALL SORTIFY {APP_VERSION} ACCESS CHECKER TESTS PASSED CLEANLY! ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_access_checker_tests()
