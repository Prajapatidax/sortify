"""
Sortify v3.0.0 - Conditional Authentication & Zero-Friction Local Mode Test Suite
Verifies that local features function 100% without registration,
and cloud uploads enforce verified authentication.
"""

import sys
import tempfile
import shutil
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

from config import APP_VERSION
from core.models import SearchFilter
from core.organizer import scan_directory
from core.search import search_files
from core.duplicates import find_duplicates
from core.access.checker import AccessChecker
from core.integrity.engine import IntegrityEngine
from core.cloud.client import CloudManager


def run_conditional_auth_tests():
    print("==================================================")
    print(f" STARTING SORTIFY {APP_VERSION} CONDITIONAL AUTH TESTS ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_cond_auth_test_"))
    src_dir = temp_dir / "src_folder"
    src_dir.mkdir()
    dst_dir = temp_dir / "dst_folder"
    dst_dir.mkdir()

    test_file = src_dir / "sample_doc.pdf"
    test_file.write_bytes(b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n")

    try:
        # ----------------------------------------------------
        # 1. Local Mode Functions Completely Without Account
        # ----------------------------------------------------
        print("[TEST 1] Testing Local Operations Without Login / Registration...")

        # 1a. Local File Organization
        scan_res = scan_directory(str(src_dir))
        assert len(scan_res) == 1, "Organizer should scan local directory with 0 auth"
        print("  - Local File Organization (0 Auth Required): PASS")

        # 1b. Local Search
        sf = SearchFilter(query="sample")
        search_res = search_files(str(src_dir), search_filter=sf)
        assert len(search_res) == 1, "Search should work locally with 0 auth"
        print("  - Local File Search (0 Auth Required): PASS")

        # 1c. Local Duplicate Detection
        dup_res = find_duplicates(str(src_dir))
        assert isinstance(dup_res, list), "Duplicate finder should work locally with 0 auth"
        print("  - Local Duplicate Detection (0 Auth Required): PASS")

        # 1d. Local Integrity Check
        int_engine = IntegrityEngine()
        int_res = int_engine.validate_single_file(str(test_file))
        assert int_res.status.name in ("HEALTHY", "WARNING"), "Integrity checker should work locally with 0 auth"
        print("  - Local Integrity Check (0 Auth Required): PASS")

        # 1e. Local Access Check
        acc_checker = AccessChecker()
        acc_res = acc_checker.check_single_file(str(test_file))
        assert acc_res.status.name == "READ_WRITE", "Access checker should work locally with 0 auth"
        print("  - Local Access Check (0 Auth Required): PASS")

        # ----------------------------------------------------
        # 2. Cloud Upload Requires Authentication
        # ----------------------------------------------------
        print("\n[TEST 2] Testing Cloud Upload Blocks Unauthenticated Users...")
        cloud_mgr = CloudManager()

        # Mock unauthenticated auth state
        mock_auth_unauth = MagicMock()
        mock_auth_unauth.is_authenticated.return_value = False
        mock_auth_unauth.is_email_verified.return_value = False
        cloud_mgr.auth = mock_auth_unauth

        ok, err, _ = cloud_mgr.upload_single_file_workflow(str(test_file), storage_days=7)
        assert ok is False, "Unauthenticated cloud upload must be blocked"
        assert "sign in" in err.lower()
        print("  - Unauthenticated cloud upload rejected safely: PASS")

        # ----------------------------------------------------
        # 3. Cloud Upload Requires Email Verification
        # ----------------------------------------------------
        print("\n[TEST 3] Testing Cloud Upload Blocks Unverified Users...")
        mock_auth_unverified = MagicMock()
        mock_auth_unverified.is_authenticated.return_value = True
        mock_auth_unverified.is_email_verified.return_value = False
        mock_auth_unverified.get_user_id.return_value = "user_uuid_123"
        cloud_mgr.auth = mock_auth_unverified

        ok_unver, err_unver, _ = cloud_mgr.upload_single_file_workflow(str(test_file), storage_days=7)
        assert ok_unver is False, "Unverified user cloud upload must be blocked"
        assert "verify your email" in err_unver.lower()
        print("  - Unverified email cloud upload rejected safely: PASS")

        print("\n==================================================")
        print(f" ALL SORTIFY {APP_VERSION} CONDITIONAL AUTH TESTS PASSED! ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_conditional_auth_tests()
