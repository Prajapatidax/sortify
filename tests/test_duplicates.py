"""
Sortify v2.0.5 - Duplicate File Finder Test Suite
Tests 2-pass size pre-filtering, 64KB chunked SHA-256 cryptographic hashing,
duplicate grouping, and non-duplicate verification.
"""

import os
import sys
import shutil
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from config import APP_VERSION
from core.duplicates import find_duplicates


def run_duplicate_tests():
    print("==================================================")
    print(f"  STARTING SORTIFY {APP_VERSION} DUPLICATE FINDER TESTS  ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_dup_test_"))
    print(f"Temporary test directory: {temp_dir}\n")

    try:
        # Create two identical files and one unique file
        identical_content = b"SORTIFY_DUPLICATE_TEST_BYTES_" * 1024
        unique_content = b"SORTIFY_UNIQUE_FILE_BYTES_DIFFERENT"

        file1 = temp_dir / "original.bin"
        file2 = temp_dir / "copy_of_original.bin"
        file3 = temp_dir / "unique_file.bin"

        file1.write_bytes(identical_content)
        file2.write_bytes(identical_content)
        file3.write_bytes(unique_content)

        # ----------------------------------------------------
        # 1. Test 2-Pass SHA-256 Duplicate Detection
        # ----------------------------------------------------
        print("[TEST 1] Testing 2-Pass SHA-256 Duplicate Hashing...")
        dup_groups = find_duplicates(str(temp_dir))

        assert len(dup_groups) == 1, f"Expected 1 duplicate group, got {len(dup_groups)}"
        group = dup_groups[0]
        assert len(group.files) == 2, f"Expected 2 duplicate files in group, got {len(group.files)}"

        group_paths = {str(Path(f.path).resolve()) for f in group.files}
        assert str(file1.resolve()) in group_paths, "Expected file1 in duplicate group"
        assert str(file2.resolve()) in group_paths, "Expected file2 in duplicate group"
        assert str(file3.resolve()) not in group_paths, "Unique file must NOT be in duplicate group"
        print("  - SHA-256 cryptographic duplicate detection: PASS")
        print("  - Unique files correctly excluded: PASS")

        # ----------------------------------------------------
        # 2. Test Non-Duplicate Files With Same Size But Different Content
        # ----------------------------------------------------
        print("\n[TEST 2] Testing Files With Same Size But Different Content...")
        size_same_dir = temp_dir / "same_size_diff_content"
        size_same_dir.mkdir()

        content_a = b"AAAA" * 100
        content_b = b"BBBB" * 100  # Same size (400 bytes), different content

        (size_same_dir / "file_a.txt").write_bytes(content_a)
        (size_same_dir / "file_b.txt").write_bytes(content_b)

        no_dups = find_duplicates(str(size_same_dir))
        assert len(no_dups) == 0, f"Expected 0 duplicate groups for different content, got {len(no_dups)}"
        print("  - Same file size with different content correctly rejected: PASS")

        print("\n==================================================")
        print(f" ALL SORTIFY {APP_VERSION} DUPLICATE TESTS PASSED CLEANLY! ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_duplicate_tests()
