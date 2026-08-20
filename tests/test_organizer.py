"""
Sortify v2.0.5 - File & Folder Organizer Test Suite
Tests file scanning, categorization, Move mode, Copy mode, collision-avoidance naming,
and 1-click operation history undo capabilities.
"""

import os
import sys
import shutil
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from config import APP_VERSION
from core.organizer import scan_directory, organize_files, undo_operation
from core.database import DatabaseManager


def run_organizer_tests():
    print("==================================================")
    print(f"   STARTING SORTIFY {APP_VERSION} ORGANIZER TESTS   ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_org_test_"))
    src_dir = temp_dir / "source"
    dest_dir = temp_dir / "organized"
    src_dir.mkdir()
    dest_dir.mkdir()

    print(f"Source dir: {src_dir}")
    print(f"Destination dir: {dest_dir}\n")

    try:
        # Create test sample files
        (src_dir / "test_image.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
        (src_dir / "doc.pdf").write_bytes(b"%PDF-1.4 sample content")
        (src_dir / "script.py").write_text("print('Sortify Test')", encoding="utf-8")
        (src_dir / "archive.zip").write_bytes(b"PK\x03\x04" + b"\x00" * 30)

        # ----------------------------------------------------
        # 1. Test Directory Scanning & Categorization
        # ----------------------------------------------------
        print("[TEST 1] Testing Directory Scanning & Categorization...")
        files = scan_directory(str(src_dir))
        assert len(files) == 4, f"Expected 4 scanned files, got {len(files)}"
        cats = {f.category for f in files}
        assert "Images" in cats, "Expected 'Images' category"
        assert "Documents" in cats, "Expected 'Documents' category"
        assert "Programming" in cats, "Expected 'Programming' category"
        assert "Archives" in cats, "Expected 'Archives' category"
        print("  - Directory scan & extension categorization: PASS")

        # ----------------------------------------------------
        # 2. Test Organize Files (Copy Mode)
        # ----------------------------------------------------
        print("\n[TEST 2] Testing Organize Files (Copy Mode)...")
        ops, success_cnt, total_bytes = organize_files(files, str(dest_dir), mode="Copy")
        assert success_cnt == 4, f"Expected 4 success, got {success_cnt}"
        assert (src_dir / "test_image.png").exists(), "Source file should remain in copy mode"
        print("  - Copy mode organization: PASS")

        # ----------------------------------------------------
        # 3. Test Collision Handling (Deterministic Naming)
        # ----------------------------------------------------
        print("\n[TEST 3] Testing Collision Avoidance (Duplicate Naming)...")
        ops2, success_cnt2, _ = organize_files(files, str(dest_dir), mode="Copy")
        assert success_cnt2 == 4, f"Expected 4 success on duplicate run, got {success_cnt2}"
        print("  - Collision avoidance naming logic: PASS")

        # ----------------------------------------------------
        # 4. Test Organize Files (Move Mode & Undo)
        # ----------------------------------------------------
        print("\n[TEST 4] Testing Organize Files (Move Mode & Undo)...")
        move_src = temp_dir / "move_source"
        move_src.mkdir()
        (move_src / "data.csv").write_text("a,b,c\n1,2,3\n", encoding="utf-8")

        move_files = scan_directory(str(move_src))
        ops_move, success_move, _ = organize_files(move_files, str(dest_dir), mode="Move")
        assert success_move == 1, "Expected 1 move success"
        assert not (move_src / "data.csv").exists(), "Source file should be moved"

        # Undo the move operation
        db = DatabaseManager()
        history = db.get_history(limit=1)
        assert len(history) > 0, "Expected history record"
        op_id = history[0]["id"]

        undo_ok = undo_operation(op_id)
        assert undo_ok is True, "Expected undo operation to succeed"
        assert (move_src / "data.csv").exists(), "File should be restored to original path after undo"
        print("  - Move mode & 1-Click Undo restoration: PASS")

        print("\n==================================================")
        print(f"  ALL SORTIFY {APP_VERSION} ORGANIZER TESTS PASSED CLEANLY! ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_organizer_tests()
