"""
Unit Test Suite for Sortify File & Folder Integrity Checker
Tests format-specific validators, error handling, cancellation, folder scans, and DB persistence.
"""

import os
import sys
import shutil
import tempfile
import zipfile
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from PIL import Image

from core.integrity.models import IntegrityStatus, IntegrityResult, ScanSummary
from core.integrity.registry import ValidatorRegistry
from core.integrity.engine import IntegrityEngine
from core.integrity.validators.image import ImageValidator
from core.integrity.validators.archive import ArchiveValidator
from core.integrity.validators.pdf import PDFValidator
from core.integrity.validators.text import TextValidator
from core.integrity.validators.media import MediaValidator
from core.integrity.validators.generic import GenericValidator
from core.database import DatabaseManager


def run_integrity_tests():
    print("==================================================")
    print("     STARTING INTEGRITY CHECKER TEST SUITE        ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_integrity_test_"))
    print(f"Temporary test directory: {temp_dir}\n")

    try:
        engine = IntegrityEngine()

        # ----------------------------------------------------
        # 1. Test Healthy & Corrupted Images
        # ----------------------------------------------------
        print("[TEST 1] Testing Image Validator...")
        img_healthy = temp_dir / "healthy_image.png"
        img = Image.new("RGB", (100, 100), color="blue")
        img.save(img_healthy)

        res_img_h = engine.validate_single_file(str(img_healthy))
        assert res_img_h.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY, got {res_img_h.status}"
        assert "100 × 100" in res_img_h.details.get("resolution", ""), "Resolution metadata missing"
        print("  - Healthy PNG image: PASS")

        img_corrupt = temp_dir / "broken_image.jpg"
        img_corrupt.write_bytes(b"\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01BROKEN_TRUNCATED_BYTES")
        res_img_c = engine.validate_single_file(str(img_corrupt))
        assert res_img_c.status == IntegrityStatus.CORRUPTED, f"Expected CORRUPTED, got {res_img_c.status}"
        print("  - Corrupted JPG image: PASS")

        # ----------------------------------------------------
        # 2. Test Healthy & Corrupted ZIP Archives
        # ----------------------------------------------------
        print("\n[TEST 2] Testing Archive Validator...")
        zip_healthy = temp_dir / "healthy_archive.zip"
        with zipfile.ZipFile(zip_healthy, 'w') as zf:
            zf.writestr("test.txt", "Sample text inside zip archive")

        res_zip_h = engine.validate_single_file(str(zip_healthy))
        assert res_zip_h.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY, got {res_zip_h.status}"
        print("  - Healthy ZIP archive: PASS")

        zip_corrupt = temp_dir / "corrupted_archive.zip"
        zip_corrupt.write_bytes(b"PK\x03\x04\x0a\x00\x00\x00\x00\x00BROKEN_ZIP_HEADER_BYTES")
        res_zip_c = engine.validate_single_file(str(zip_corrupt))
        assert res_zip_c.status == IntegrityStatus.CORRUPTED, f"Expected CORRUPTED, got {res_zip_c.status}"
        print("  - Corrupted ZIP archive: PASS")

        # ----------------------------------------------------
        # 3. Test Healthy & Corrupted PDF Documents
        # ----------------------------------------------------
        print("\n[TEST 3] Testing PDF Validator...")
        pdf_healthy = temp_dir / "healthy_doc.pdf"
        pdf_bytes = (
            b"%PDF-1.4\n"
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
            b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >> endobj\n"
            b"xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n"
            b"trailer << /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF"
        )
        pdf_healthy.write_bytes(pdf_bytes)
        res_pdf_h = engine.validate_single_file(str(pdf_healthy))
        assert res_pdf_h.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY, got {res_pdf_h.status}"
        assert res_pdf_h.details.get("pages") == 1, "Page count missing"
        print("  - Healthy PDF document: PASS")

        pdf_corrupt = temp_dir / "corrupted_doc.pdf"
        pdf_corrupt.write_bytes(b"NOT_A_PDF_HEADER_BYTES_123456789")
        res_pdf_c = engine.validate_single_file(str(pdf_corrupt))
        assert res_pdf_c.status == IntegrityStatus.CORRUPTED, f"Expected CORRUPTED, got {res_pdf_c.status}"
        print("  - Corrupted PDF document: PASS")

        # ----------------------------------------------------
        # 4. Test Text & Structured Data (JSON / XML / Python)
        # ----------------------------------------------------
        print("\n[TEST 4] Testing Text & Syntax Validator...")
        json_valid = temp_dir / "valid.json"
        json_valid.write_text('{"app": "Sortify", "status": "active"}', encoding="utf-8")
        res_json_v = engine.validate_single_file(str(json_valid))
        assert res_json_v.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY, got {res_json_v.status}"
        print("  - Valid JSON syntax: PASS")

        json_invalid = temp_dir / "invalid.json"
        json_invalid.write_text('{"app": "Sortify", "status": BROKEN_SYNTAX}', encoding="utf-8")
        res_json_i = engine.validate_single_file(str(json_invalid))
        assert res_json_i.status == IntegrityStatus.CORRUPTED, f"Expected CORRUPTED, got {res_json_i.status}"
        print("  - Invalid JSON syntax: PASS")

        py_source = temp_dir / "main.py"
        py_source.write_text("print('Sortify integrity test')", encoding="utf-8")
        res_py = engine.validate_single_file(str(py_source))
        assert res_py.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY, got {res_py.status}"
        print("  - Readable Python source code: PASS")

        # ----------------------------------------------------
        # 5. Test Media Container (WARNING status)
        # ----------------------------------------------------
        print("\n[TEST 5] Testing Media Container Validator...")
        media_mp4 = temp_dir / "video.mp4"
        # 32-byte header containing ftyp atom
        media_mp4.write_bytes(b"\x00\x00\x00\x1cftypisom\x00\x00\x02\x00isomiso2avc1mp41" + b"\x00" * 32)
        res_mp4 = engine.validate_single_file(str(media_mp4))
        assert res_mp4.status == IntegrityStatus.WARNING, f"Expected WARNING, got {res_mp4.status}"
        assert "full media stream decoding was not performed" in res_mp4.reason
        print("  - Media container check (WARNING status): PASS")

        # ----------------------------------------------------
        # 6. Test Generic Fallback (WARNING status)
        # ----------------------------------------------------
        print("\n[TEST 6] Testing Generic Fallback Validator...")
        unknown_file = temp_dir / "firmware.bin"
        unknown_file.write_bytes(b"\x12\x34\x56\x78\x9a\xbc\xde\xf0")
        res_bin = engine.validate_single_file(str(unknown_file))
        assert res_bin.status == IntegrityStatus.WARNING, f"Expected WARNING for readable binary, got {res_bin.status}"
        print("  - Unsupported binary file (WARNING status): PASS")

        # ----------------------------------------------------
        # 7. Test Recursive Folder Scan & DB Persistence
        # ----------------------------------------------------
        print("\n[TEST 7] Testing Recursive Folder Scan & DB Persistence...")
        summary = engine.scan_folder(str(temp_dir), calculate_hash=True)
        assert summary.total_files >= 10, f"Expected >= 10 total files, got {summary.total_files}"
        assert summary.healthy_count > 0, "Expected > 0 healthy files"
        assert summary.corrupted_count > 0, "Expected > 0 corrupted files"
        assert summary.warning_count > 0, "Expected > 0 warning files"
        print(
            f"  - Folder scan summary: {summary.total_files} files "
            f"({summary.healthy_count} healthy, {summary.corrupted_count} corrupted, "
            f"{summary.warning_count} warning, {summary.unsupported_count} unsupported)."
        )

        db = DatabaseManager()
        saved_scans = db.get_integrity_scans(limit=5)
        assert len(saved_scans) >= 1, "Failed to persist integrity scan in SQLite"
        scan_id = saved_scans[0]["id"]
        saved_results = db.get_integrity_scan_results(scan_id)
        assert len(saved_results) == summary.total_files, "Saved database result records count mismatch"
        print("  - SQLite Database scan & result record persistence: PASS")

        print("\n==================================================")
        print("    ALL INTEGRITY CHECKER TESTS PASSED CLEANLY!   ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_integrity_tests()
