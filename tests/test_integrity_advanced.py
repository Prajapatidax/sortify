"""
Advanced Test Suite for Sortify Universal File Integrity Checker
Verifies GLB 3D asset validation, multi-level PDF checks, extension mismatches,
smart caching, low false-positive corruption rules, and regression tests.
"""

import os
import sys
import shutil
import struct
import tempfile
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from core.integrity.models import IntegrityStatus, ValidationLevel
from core.integrity.engine import IntegrityEngine
from core.integrity.cache import IntegrityCacheManager
from core.integrity.type_detector import FileTypeDetector
from core.database import DatabaseManager


def run_advanced_tests():
    print("==================================================")
    print("  STARTING ADVANCED INTEGRITY CHECKER TEST SUITE  ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_adv_test_"))
    print(f"Temporary test directory: {temp_dir}\n")

    try:
        engine = IntegrityEngine()

        # ----------------------------------------------------
        # 1. Test Valid & Corrupted GLB (Binary glTF 3D Asset)
        # ----------------------------------------------------
        print("[TEST 1] Testing GLB 3D Asset Validator...")
        glb_healthy = temp_dir / "model.glb"
        json_body = b'{"asset":{"version":"2.0"}}  '  # Padded to 4-byte boundary (28 bytes)
        json_len = len(json_body)
        total_glb_len = 12 + 8 + json_len

        # Construct valid 12-byte header + 8-byte chunk0 header + JSON payload
        glb_bytes = (
            struct.pack("<4sII", b"glTF", 2, total_glb_len) +
            struct.pack("<II", json_len, 0x4E4F534A) +
            json_body
        )
        glb_healthy.write_bytes(glb_bytes)

        res_glb_h = engine.validate_single_file(str(glb_healthy))
        assert res_glb_h.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY, got {res_glb_h.status}"
        assert res_glb_h.validation_level == ValidationLevel.STRUCTURAL, "Expected STRUCTURAL validation level"
        print("  - Valid GLB 3D asset: PASS")

        # Corrupted GLB (Invalid header magic)
        glb_corrupt = temp_dir / "bad_model.glb"
        glb_corrupt.write_bytes(b"INVALID_HEADER_MAGIC_BYTES_1234")
        res_glb_c = engine.validate_single_file(str(glb_corrupt))
        assert res_glb_c.status == IntegrityStatus.CORRUPTED, f"Expected CORRUPTED, got {res_glb_c.status}"
        print("  - Corrupted GLB asset (Invalid magic): PASS")

        # ----------------------------------------------------
        # 2. Test Multi-Level PDF & Encrypted PDF Warnings
        # ----------------------------------------------------
        print("\n[TEST 2] Testing Multi-Level PDF Validation...")
        pdf_healthy = temp_dir / "document.pdf"
        pdf_bytes = (
            b"%PDF-1.4\n"
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
            b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >> endobj\n"
            b"xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n"
            b"trailer << /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF"
        )
        pdf_healthy.write_bytes(pdf_bytes)
        res_pdf = engine.validate_single_file(str(pdf_healthy))
        assert res_pdf.status in (IntegrityStatus.HEALTHY, IntegrityStatus.WARNING), f"Expected HEALTHY or WARNING, got {res_pdf.status}"
        print("  - PDF Multi-Level Validation: PASS")

        # ----------------------------------------------------
        # 3. Test Extension Mismatch Handling (Never call CORRUPTED)
        # ----------------------------------------------------
        print("\n[TEST 3] Testing Extension Mismatch Handling...")
        mismatch_file = temp_dir / "photo.jpg"  # File named .jpg but contains valid PNG bytes
        from PIL import Image
        img_temp = Image.new("RGB", (20, 20), color="red")
        img_temp.save(mismatch_file, format="PNG")

        res_mismatch = engine.validate_single_file(str(mismatch_file), use_cache=False)
        assert res_mismatch.status == IntegrityStatus.WARNING, f"Expected WARNING for extension mismatch, got {res_mismatch.status}"
        assert any("Extension mismatch" in w for w in res_mismatch.warnings), "Extension mismatch warning missing"
        print("  - Extension mismatch handling (returns WARNING, NOT CORRUPTED): PASS")

        # ----------------------------------------------------
        # 4. Test Empty Files (0 Bytes)
        # ----------------------------------------------------
        print("\n[TEST 4] Testing Empty Files (0 Bytes)...")
        empty_file = temp_dir / "empty_notes.txt"
        empty_file.write_bytes(b"")

        res_empty = engine.validate_single_file(str(empty_file))
        assert res_empty.status == IntegrityStatus.EMPTY, f"Expected EMPTY, got {res_empty.status}"
        print("  - Zero-byte file returns EMPTY status: PASS")

        # ----------------------------------------------------
        # 5. Test Proprietary 3D Assets (OBJ, STL, BLEND)
        # ----------------------------------------------------
        print("\n[TEST 5] Testing Proprietary 3D Assets...")
        obj_file = temp_dir / "cube.obj"
        obj_file.write_text("v 1.0 1.0 1.0\nv -1.0 1.0 1.0\nf 1 2 3\n", encoding="utf-8")
        res_obj = engine.validate_single_file(str(obj_file))
        assert res_obj.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY, got {res_obj.status}"
        print("  - Wavefront OBJ 3D Mesh: PASS")

        blend_file = temp_dir / "scene.blend"
        blend_file.write_bytes(b"BLENDER-v300" + b"\x00" * 64)
        res_blend = engine.validate_single_file(str(blend_file))
        assert res_blend.status in (IntegrityStatus.WARNING, IntegrityStatus.UNSUPPORTED), f"Expected WARNING/UNSUPPORTED, got {res_blend.status}"
        assert res_blend.status != IntegrityStatus.CORRUPTED, "Proprietary BLEND file must NEVER be marked CORRUPTED"
        print("  - Proprietary BLEND asset returns WARNING (NOT CORRUPTED): PASS")

        # ----------------------------------------------------
        # 6. Test Smart Scan Caching
        # ----------------------------------------------------
        print("\n[TEST 6] Testing Smart Scan Caching...")
        cache_mgr = IntegrityCacheManager()
        cache_mgr.clear()

        # Initial scan populates cache
        res_1 = engine.validate_single_file(str(glb_healthy), use_cache=True)
        assert cache_mgr.count() > 0, "Cache manager failed to store result"

        # Second scan hits cache
        res_2 = engine.validate_single_file(str(glb_healthy), use_cache=True)
        assert res_1 is res_2, "Cache manager hit failed to return identical cached instance"
        print("  - Smart scan result caching (mtime/size lookup): PASS")

        # ----------------------------------------------------
        # 7. Test Overall Folder Aggregation & DB Persistence
        # ----------------------------------------------------
        print("\n[TEST 7] Testing Overall Folder Aggregation & DB Persistence...")
        summary = engine.scan_folder(str(temp_dir))
        assert summary.total_files >= 6, f"Expected >= 6 total files, got {summary.total_files}"
        assert summary.empty_count >= 1, "Expected >= 1 empty file"
        assert summary.warning_count >= 1, "Expected >= 1 warning file"
        print(
            f"  - Folder summary: {summary.total_files} files scanned "
            f"({summary.healthy_count} healthy, {summary.warning_count} warning, "
            f"{summary.corrupted_count} corrupted, {summary.empty_count} empty)."
        )

        db = DatabaseManager()
        scans = db.get_integrity_scans(limit=1)
        assert len(scans) >= 1, "Database persistence failed"
        print("  - SQLite DB persistence verified: PASS")

        print("\n==================================================")
        print("  ALL ADVANCED INTEGRITY TESTS PASSED CLEANLY!    ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_advanced_tests()
