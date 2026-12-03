"""
Sortify v3.0.0 - Cloud Upload Interruption Recovery & Idempotency Test Suite
Tests recovery of paid entitlements following failed upload attempts without double charging.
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
from core.cloud.models import StorageEntitlement, CloudFile, CloudFileStatus
from core.cloud.client import CloudManager


def run_upload_recovery_tests():
    print("==================================================")
    print(f" STARTING SORTIFY {APP_VERSION} UPLOAD RECOVERY TESTS ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_recovery_test_"))
    test_file = temp_dir / "recovery_payload.zip"
    test_file.write_bytes(b"PK\x03\x04" + b"\x00" * 30)

    try:
        cloud_mgr = CloudManager()

        # Mock authenticated & verified user
        mock_auth = MagicMock()
        mock_auth.is_authenticated.return_value = True
        mock_auth.is_email_verified.return_value = True
        mock_auth.get_user_id.return_value = "user_rec_uuid_456"

        mock_db = MagicMock()
        mock_storage = MagicMock()

        cloud_mgr.auth = mock_auth
        cloud_mgr.db = mock_db
        cloud_mgr.storage = mock_storage

        # ----------------------------------------------------
        # 1. Simulate Paid Entitlement with Initial Failed Upload
        # ----------------------------------------------------
        print("[TEST 1] Testing Upload Interruption with Paid Entitlement...")
        paid_entitlement = StorageEntitlement(
            id="ent-paid-123",
            user_id="user_rec_uuid_456",
            cloud_file_id=None,
            amount_paid=160.0,
            currency="INR",
            storage_days=7,
            status="PAID"
        )

        # First attempt: Storage fails (e.g. network disconnect)
        mock_storage.upload_file.return_value = (False, "Network connection timeout")

        ok1, err1, file1 = cloud_mgr.upload_single_file_workflow(
            local_file_path=str(test_file),
            storage_days=7,
            verified_entitlement=paid_entitlement
        )

        assert ok1 is False, "Upload should report failure on network drop"
        assert "Network connection timeout" in err1
        assert paid_entitlement.status == "PAID", "Entitlement must remain PAID"
        print("  - Upload failure safely caught; entitlement retained: PASS")

        # ----------------------------------------------------
        # 2. Retry Upload Using Existing Paid Entitlement (Zero Charge)
        # ----------------------------------------------------
        print("\n[TEST 2] Testing Retry Upload Reusing Paid Entitlement...")
        # Second attempt: Network restored, storage succeeds
        mock_storage.upload_file.return_value = (True, "")
        mock_db.insert_cloud_file.return_value = (True, "", CloudFile(
            id="file-uuid-789",
            user_id="user_rec_uuid_456",
            original_name="recovery_payload.zip",
            stored_name="stored_recovery_payload.zip",
            storage_path="user_rec_uuid_456/file-uuid-789/stored_recovery_payload.zip",
            file_size=34,
            status=CloudFileStatus.ACTIVE
        ))
        mock_db.update_storage_entitlement.return_value = (True, "")

        ok2, err2, file2 = cloud_mgr.upload_single_file_workflow(
            local_file_path=str(test_file),
            storage_days=7,
            verified_entitlement=paid_entitlement
        )

        assert ok2 is True, f"Retry upload must succeed: {err2}"
        assert file2 is not None
        assert file2.id == "file-uuid-789"

        # Verify entitlement was updated to ACTIVE with generated cloud_file_id
        assert mock_db.update_storage_entitlement.call_count == 1
        args, _ = mock_db.update_storage_entitlement.call_args
        assert args[0] == "ent-paid-123"
        assert args[1]["status"] == "ACTIVE"
        assert "cloud_file_id" in args[1]
        print("  - Retry upload succeeded and updated existing entitlement without extra charge: PASS")

        print("\n==================================================")
        print(f" ALL SORTIFY {APP_VERSION} UPLOAD RECOVERY TESTS PASSED! ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_upload_recovery_tests()
