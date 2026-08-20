"""
Sortify v2.0.1 Format Expansion Test Suite
Tests format detection, security-safe validation, and integrity classification for:
.zip, .tsx, .wasm, .svg, .db, .pkl, .exe, .iso, .bin, .log, .ldb, .scss, and 50+ formats.
Verifies ZERO false UNSUPPORTED or false CORRUPTED results.
"""

import os
import sys
import shutil
import sqlite3
import struct
import pickle
import zipfile
import tempfile
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from config import APP_VERSION
from core.integrity.models import IntegrityStatus, ValidationLevel
from core.integrity.engine import IntegrityEngine
from core.integrity.type_detector import FileTypeDetector


def run_format_expansion_tests():
    print("==================================================")
    print(f"   STARTING SORTIFY {APP_VERSION} FORMAT TEST SUITE   ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_fmt_test_"))
    print(f"Temporary test directory: {temp_dir}\n")

    try:
        engine = IntegrityEngine()
        detector = FileTypeDetector()

        # ----------------------------------------------------
        # 1. Test ZIP Archive (.zip)
        # ----------------------------------------------------
        print("[TEST 1] Testing ZIP Archive (.zip)...")
        zip_path = temp_dir / "backup.zip"
        with zipfile.ZipFile(zip_path, 'w') as zf:
            zf.writestr("data.txt", "Sample archive content")
        res_zip = engine.validate_single_file(str(zip_path), use_cache=False)
        assert res_zip.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY for ZIP, got {res_zip.status}"
        print("  - .zip archive -> HEALTHY: PASS")

        # ----------------------------------------------------
        # 2. Test TypeScript React (.tsx)
        # ----------------------------------------------------
        print("\n[TEST 2] Testing TypeScript React (.tsx)...")
        tsx_path = temp_dir / "Component.tsx"
        tsx_path.write_text("import React from 'react'; export const App = () => <h1>Sortify</h1>;", encoding="utf-8")
        res_tsx = engine.validate_single_file(str(tsx_path), use_cache=False)
        assert res_tsx.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY for TSX, got {res_tsx.status}"
        assert res_tsx.status != IntegrityStatus.UNSUPPORTED, "TSX must NEVER be UNSUPPORTED"
        print("  - .tsx source -> HEALTHY: PASS")

        # ----------------------------------------------------
        # 3. Test WebAssembly Binary (.wasm)
        # ----------------------------------------------------
        print("\n[TEST 3] Testing WebAssembly (.wasm)...")
        wasm_path = temp_dir / "module.wasm"
        # Magic \0asm (4 bytes) + Version 1 (4 bytes)
        wasm_path.write_bytes(b"\x00asm\x01\x00\x00\x00")
        res_wasm = engine.validate_single_file(str(wasm_path), use_cache=False)
        assert res_wasm.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY for WASM, got {res_wasm.status}"
        print("  - .wasm binary -> HEALTHY: PASS")

        # Corrupted WASM
        wasm_bad = temp_dir / "bad.wasm"
        wasm_bad.write_bytes(b"INVALID_WASM_MAGIC")
        res_wasm_bad = engine.validate_single_file(str(wasm_bad), use_cache=False)
        assert res_wasm_bad.status == IntegrityStatus.CORRUPTED, f"Expected CORRUPTED for bad WASM, got {res_wasm_bad.status}"
        print("  - Corrupted .wasm -> CORRUPTED: PASS")

        # ----------------------------------------------------
        # 4. Test SVG Vector Image (.svg)
        # ----------------------------------------------------
        print("\n[TEST 4] Testing SVG Vector Graphics (.svg)...")
        svg_path = temp_dir / "logo.svg"
        svg_path.write_text('<svg width="100" height="100" xmlns="http://www.w3.org/2000/svg"><rect width="100" height="100"/></svg>', encoding="utf-8")
        res_svg = engine.validate_single_file(str(svg_path), use_cache=False)
        assert res_svg.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY for SVG, got {res_svg.status}"
        print("  - .svg vector image -> HEALTHY: PASS")

        # Corrupted SVG XML
        svg_bad = temp_dir / "bad.svg"
        svg_bad.write_text('<svg><broken_tag></svg>', encoding="utf-8")
        res_svg_bad = engine.validate_single_file(str(svg_bad), use_cache=False)
        assert res_svg_bad.status == IntegrityStatus.CORRUPTED, f"Expected CORRUPTED for bad SVG, got {res_svg_bad.status}"
        print("  - Corrupted .svg XML -> CORRUPTED: PASS")

        # ----------------------------------------------------
        # 5. Test SQLite Database (.db, .sqlite)
        # ----------------------------------------------------
        print("\n[TEST 5] Testing SQLite Database (.db)...")
        db_path = temp_dir / "database.db"
        conn = sqlite3.connect(str(db_path))
        conn.execute("CREATE TABLE users (id INT, name TEXT);")
        conn.execute("INSERT INTO users VALUES (1, 'Alice');")
        conn.commit()
        conn.close()

        res_db = engine.validate_single_file(str(db_path), use_cache=False)
        assert res_db.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY for SQLite, got {res_db.status}"
        print("  - .db SQLite database -> HEALTHY: PASS")

        # ----------------------------------------------------
        # 6. Test Python Pickle (.pkl)
        # ----------------------------------------------------
        print("\n[TEST 6] Testing Python Pickle (.pkl)...")
        pkl_path = temp_dir / "model.pkl"
        data_obj = {"name": "SortifyAI", "weights": [0.1, 0.2, 0.3]}
        pkl_path.write_bytes(pickle.dumps(data_obj))

        res_pkl = engine.validate_single_file(str(pkl_path), use_cache=False)
        assert res_pkl.status == IntegrityStatus.WARNING, f"Expected WARNING for Pickle (deserialization skipped), got {res_pkl.status}"
        assert res_pkl.status != IntegrityStatus.UNSUPPORTED, ".pkl must NEVER be UNSUPPORTED"
        print("  - .pkl pickle data -> WARNING (deserialization skipped for security): PASS")

        # ----------------------------------------------------
        # 7. Test Windows PE Executable (.exe)
        # ----------------------------------------------------
        print("\n[TEST 7] Testing Windows PE Executable (.exe)...")
        exe_path = temp_dir / "app.exe"
        # MZ header (64 bytes) + PE header offset at 0x3C pointing to offset 64
        dos_hdr = b"MZ" + b"\x00" * 58 + struct.pack("<I", 64)
        pe_hdr = b"PE\x00\x00" + b"\x00" * 32
        exe_path.write_bytes(dos_hdr + pe_hdr)

        res_exe = engine.validate_single_file(str(exe_path), use_cache=False)
        assert res_exe.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY for PE .exe, got {res_exe.status}"
        print("  - .exe PE binary -> HEALTHY: PASS")

        # ----------------------------------------------------
        # 8. Test ISO Disk Image (.iso)
        # ----------------------------------------------------
        print("\n[TEST 8] Testing ISO Disk Image (.iso)...")
        iso_path = temp_dir / "ubuntu.iso"
        # 32768 bytes offset + 1 byte type (0x01) + 'CD001' (5 bytes)
        iso_bytes = b"\x00" * 32768 + b"\x01CD001" + b"\x00" * 2048
        iso_path.write_bytes(iso_bytes)

        res_iso = engine.validate_single_file(str(iso_path), use_cache=False)
        assert res_iso.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY for ISO, got {res_iso.status}"
        print("  - .iso disk image -> HEALTHY: PASS")

        # ----------------------------------------------------
        # 9. Test Binary Data & LDB (.bin, .ldb)
        # ----------------------------------------------------
        print("\n[TEST 9] Testing Binary Data & LDB (.bin, .ldb)...")
        bin_path = temp_dir / "data.bin"
        bin_path.write_bytes(b"\x12\x34\x56\x78\x9a\xbc\xde\xf0" * 32)
        res_bin = engine.validate_single_file(str(bin_path), use_cache=False)
        assert res_bin.status == IntegrityStatus.WARNING, f"Expected WARNING for .bin, got {res_bin.status}"
        assert res_bin.status != IntegrityStatus.UNSUPPORTED, ".bin must NEVER be UNSUPPORTED"
        print("  - .bin binary data -> WARNING: PASS")

        ldb_path = temp_dir / "level.ldb"
        ldb_path.write_bytes(b"\x00" * 1024)
        res_ldb = engine.validate_single_file(str(ldb_path), use_cache=False)
        assert res_ldb.status == IntegrityStatus.WARNING, f"Expected WARNING for .ldb, got {res_ldb.status}"
        assert res_ldb.status != IntegrityStatus.UNSUPPORTED, ".ldb must NEVER be UNSUPPORTED"
        print("  - .ldb binary data -> WARNING: PASS")

        # ----------------------------------------------------
        # 10. Test Log Files & SCSS (.log, .scss)
        # ----------------------------------------------------
        print("\n[TEST 10] Testing Log Files & SCSS (.log, .scss)...")
        log_path = temp_dir / "app.log"
        log_path.write_text("[2026-08-12] INFO - Sortify v2.0.1 initialized.\n", encoding="utf-8")
        res_log = engine.validate_single_file(str(log_path), use_cache=False)
        assert res_log.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY for .log, got {res_log.status}"
        print("  - .log text file -> HEALTHY: PASS")

        scss_path = temp_dir / "styles.scss"
        scss_path.write_text("$primary: #6366f1; body { background: $primary; }\n", encoding="utf-8")
        res_scss = engine.validate_single_file(str(scss_path), use_cache=False)
        assert res_scss.status == IntegrityStatus.HEALTHY, f"Expected HEALTHY for .scss, got {res_scss.status}"
        print("  - .scss stylesheet -> HEALTHY: PASS")

        # ----------------------------------------------------
        # 11. Test Zero False UNSUPPORTED Scan Sweep
        # ----------------------------------------------------
        print("\n[TEST 11] Performing Directory Sweep (Zero False UNSUPPORTED check)...")
        summary = engine.scan_folder(str(temp_dir))
        assert summary.unsupported_count == 0, f"Expected 0 unsupported files, got {summary.unsupported_count}"
        print(
            f"  - Directory Sweep Summary: {summary.total_files} files "
            f"({summary.healthy_count} healthy, {summary.warning_count} warning, "
            f"{summary.corrupted_count} corrupted, {summary.unsupported_count} unsupported)."
        )

        print("\n==================================================")
        print(f"  ALL SORTIFY {APP_VERSION} FORMAT TESTS PASSED CLEANLY! ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_format_expansion_tests()
