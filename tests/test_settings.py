"""
Sortify v2.0.5 - Settings Manager Test Suite
Tests JSON settings load/save, default fallback key lookups, and graceful recovery from corrupted settings files.
"""

import sys
import shutil
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from config import APP_VERSION
from core.settings import SettingsManager


def run_settings_tests():
    print("==================================================")
    print(f"   STARTING SORTIFY {APP_VERSION} SETTINGS TESTS    ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_settings_test_"))
    settings_file = temp_dir / "test_settings.json"
    print(f"Temporary settings file: {settings_file}\n")

    try:
        settings_mgr = SettingsManager(filepath=settings_file)

        # ----------------------------------------------------
        # 1. Test Default Fallback Values
        # ----------------------------------------------------
        print("[TEST 1] Testing Default Fallback Values...")
        assert settings_mgr.get("theme") == "Dark", "Expected default theme 'Dark'"
        assert settings_mgr.get("notifications") is True, "Expected default notifications True"
        assert settings_mgr.get("non_existent_key", "default_val") == "default_val", "Expected fallback default"
        print("  - Default settings keys & fallbacks: PASS")

        # ----------------------------------------------------
        # 2. Test Set & Persist Settings
        # ----------------------------------------------------
        print("\n[TEST 2] Testing Setting Value Persistence...")
        settings_mgr.set("theme", "Light")
        settings_mgr.set("safe_overwrite", False)

        # Reload from disk
        new_mgr = SettingsManager(filepath=settings_file)
        assert new_mgr.get("theme") == "Light", "Expected persisted theme 'Light'"
        assert new_mgr.get("safe_overwrite") is False, "Expected persisted safe_overwrite False"
        print("  - Settings saved to disk & reloaded successfully: PASS")

        # ----------------------------------------------------
        # 3. Test Corrupted Settings JSON Recovery
        # ----------------------------------------------------
        print("\n[TEST 3] Testing Corrupted JSON File Recovery...")
        settings_file.write_text("INVALID_CORRUPTED_JSON{{{", encoding="utf-8")

        corrupt_mgr = SettingsManager(filepath=settings_file)
        assert corrupt_mgr.get("theme") == "Dark", "Expected safe fallback theme 'Dark' on corrupted file"
        print("  - Corrupted settings JSON file recovery: PASS")

        print("\n==================================================")
        print(f"  ALL SORTIFY {APP_VERSION} SETTINGS TESTS PASSED CLEANLY! ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_settings_tests()
