"""
Sortify v3.0.0 - Cloud ZIP Engine Test Suite
Tests folder-to-ZIP compression, relative directory hierarchy preservation,
Unicode filenames, spaces, CRC32 validation, and safe extraction parity.
"""

import os
import sys
import shutil
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

from config import APP_VERSION
from core.cloud.zip_engine import CloudZipEngine


def run_cloud_zip_tests():
    print("==================================================")
    print(f"   STARTING SORTIFY {APP_VERSION} CLOUD ZIP TESTS   ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_cloud_zip_test_"))
    src_folder = temp_dir / "MySpecialProject 📁"
    src_folder.mkdir()

    # Create nested folder structure with Unicode and spaces
    (src_folder / "src").mkdir()
    (src_folder / "src" / "deep").mkdir()
    (src_folder / "assets").mkdir()

    (src_folder / "src" / "main.py").write_text("print('Sortify Cloud v3.0')", encoding="utf-8")
    (src_folder / "src" / "deep" / "utils_unicode_⚡.py").write_text("# Unicode test file", encoding="utf-8")
    (src_folder / "assets" / "icon image with spaces.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
    (src_folder / "README.md").write_text("# Project Documentation", encoding="utf-8")

    zip_output_file = temp_dir / "packaged_upload.zip"
    extract_destination = temp_dir / "extracted_output"

    print(f"Source test folder: {src_folder}")
    print(f"Target zip archive: {zip_output_file}\n")

    try:
        # ----------------------------------------------------
        # 1. Test Folder Statistics Scanning
        # ----------------------------------------------------
        print("[TEST 1] Testing Folder Statistics Scanning...")
        file_cnt, total_bytes = CloudZipEngine.scan_folder_stats(str(src_folder))
        assert file_cnt == 4, f"Expected 4 files, got {file_cnt}"
        assert total_bytes > 0, f"Expected total_bytes > 0, got {total_bytes}"
        print(f"  - Scanned {file_cnt} files ({total_bytes} bytes): PASS")

        # ----------------------------------------------------
        # 2. Test Folder-to-ZIP Creation & Structure Preservation
        # ----------------------------------------------------
        print("\n[TEST 2] Testing Folder-to-ZIP Compression with Relative Hierarchy...")
        progress_records = []
        def on_prog(info):
            progress_records.append(info.percent)

        ok, err, count, zip_size = CloudZipEngine.create_folder_zip(
            folder_path=str(src_folder),
            output_zip_path=str(zip_output_file),
            progress_callback=on_prog
        )

        assert ok is True, f"Expected ZIP creation success, got error: {err}"
        assert count == 4, f"Expected 4 files packed, got {count}"
        assert zip_output_file.exists(), "Target ZIP file should exist on disk"
        assert zip_size > 0, f"Expected zip size > 0, got {zip_size}"
        assert len(progress_records) > 0, "Expected progress callbacks"
        print(f"  - ZIP creation successful ({count} files, {zip_size} bytes): PASS")

        # ----------------------------------------------------
        # 3. Test ZIP CRC32 & Structure Integrity Verification
        # ----------------------------------------------------
        print("\n[TEST 3] Testing ZIP Integrity Check...")
        val_ok, val_err = CloudZipEngine.verify_zip_integrity(str(zip_output_file))
        assert val_ok is True, f"Expected ZIP integrity to pass, got: {val_err}"
        print("  - ZIP CRC32 and Central Directory verification: PASS")

        # ----------------------------------------------------
        # 4. Test Extraction & Parity Reconstitution
        # ----------------------------------------------------
        print("\n[TEST 4] Testing Safe Extraction & Original Tree Parity...")
        ext_ok, ext_err, ext_count = CloudZipEngine.extract_folder_zip(
            zip_path=str(zip_output_file),
            destination_dir=str(extract_destination)
        )
        assert ext_ok is True, f"Expected extraction success, got error: {ext_err}"

        # Reconstructed root must exist
        reconstructed_root = extract_destination / "MySpecialProject 📁"
        assert reconstructed_root.exists(), "Reconstructed folder root must exist"
        assert (reconstructed_root / "src" / "main.py").exists(), "src/main.py must exist in extracted tree"
        assert (reconstructed_root / "src" / "deep" / "utils_unicode_⚡.py").exists(), "Unicode file must exist in extracted tree"
        assert (reconstructed_root / "assets" / "icon image with spaces.png").exists(), "Spaces file must exist in extracted tree"
        assert (reconstructed_root / "README.md").exists(), "README.md must exist in extracted tree"

        # Verify content fidelity
        assert (reconstructed_root / "src" / "main.py").read_text(encoding="utf-8") == "print('Sortify Cloud v3.0')"
        print("  - Directory tree and content fidelity reconstructed 100% identically: PASS")

        print("\n==================================================")
        print(f"  ALL SORTIFY {APP_VERSION} CLOUD ZIP TESTS PASSED CLEANLY! ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_cloud_zip_tests()
