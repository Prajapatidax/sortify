"""
Sortify v2.0.5 - Core Utilities Test Suite
Tests path safety traversal checks, byte size formatting, system/hidden file filtering,
and logger initialization.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from config import APP_VERSION
from core.utils import format_bytes, is_system_or_hidden, validate_path_safety, setup_logger


def run_utils_tests():
    print("==================================================")
    print(f"    STARTING SORTIFY {APP_VERSION} UTILS TESTS    ")
    print("==================================================")

    # ----------------------------------------------------
    # 1. Test Byte Size Formatter
    # ----------------------------------------------------
    print("[TEST 1] Testing Byte Size Formatter...")
    assert format_bytes(0) == "0.00 B"
    assert format_bytes(512) == "512.00 B"
    assert format_bytes(1024) == "1.00 KB"
    assert format_bytes(1048576) == "1.00 MB"
    assert format_bytes(1073741824) == "1.00 GB"
    print("  - format_bytes output conversions: PASS")

    # ----------------------------------------------------
    # 2. Test System & Hidden File Detector
    # ----------------------------------------------------
    print("\n[TEST 2] Testing System & Hidden File Filtering...")
    assert is_system_or_hidden(".DS_Store") is True
    assert is_system_or_hidden(".thumbs.db") is True
    assert is_system_or_hidden(".git") is True
    assert is_system_or_hidden("normal_document.pdf") is False
    print("  - System and hidden file filtering: PASS")

    # ----------------------------------------------------
    # 3. Test Path Safety Traversal Check
    # ----------------------------------------------------
    print("\n[TEST 3] Testing Path Safety Traversal Validation...")
    base_dir = Path("C:/Users/Test/Downloads").resolve()
    safe_target = base_dir / "Images" / "photo.jpg"
    unsafe_target = Path("C:/Windows/System32/cmd.exe")

    assert validate_path_safety(str(base_dir), str(safe_target)) is True
    assert validate_path_safety(str(base_dir), str(unsafe_target)) is False
    print("  - validate_path_safety traversal protection: PASS")

    # ----------------------------------------------------
    # 4. Test Logger Setup
    # ----------------------------------------------------
    print("\n[TEST 4] Testing Logger Initialization...")
    logger_inst = setup_logger()
    assert logger_inst is not None, "Expected logger instance"
    print("  - Logger initialization: PASS")

    print("\n==================================================")
    print(f"   ALL SORTIFY {APP_VERSION} UTILS TESTS PASSED CLEANLY!  ")
    print("==================================================")


if __name__ == "__main__":
    run_utils_tests()
