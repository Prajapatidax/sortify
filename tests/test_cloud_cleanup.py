"""
Sortify v3.0.0 - Cloud Expiration Cleanup Test Suite
Tests identification of expired files, storage removal simulation, database updates, and idempotency.
"""

import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

from config import APP_VERSION
from core.cloud.models import CloudFile, CloudFileStatus
from core.cloud.cleanup import CloudExpirationWorker


def run_cloud_cleanup_tests():
    print("==================================================")
    print(f"  STARTING SORTIFY {APP_VERSION} CLOUD CLEANUP TESTS  ")
    print("==================================================")

    now = datetime.now(timezone.utc)
    active_exp = (now + timedelta(days=5)).isoformat()
    expired_exp = (now - timedelta(hours=2)).isoformat()

    # Create mock files
    file_active = CloudFile(
        id="f-active-1", user_id="u1", original_name="active.zip", stored_name="s_act.zip",
        storage_path="u1/f-active-1/s_act.zip", file_size=1024, expires_at=active_exp, status=CloudFileStatus.ACTIVE
    )

    file_expired_1 = CloudFile(
        id="f-exp-1", user_id="u1", original_name="expired1.pdf", stored_name="s_exp1.pdf",
        storage_path="u1/f-exp-1/s_exp1.pdf", file_size=2048, expires_at=expired_exp, status=CloudFileStatus.EXPIRED
    )

    file_expired_2 = CloudFile(
        id="f-exp-2", user_id="u1", original_name="expired2.zip", stored_name="s_exp2.zip",
        storage_path="u1/f-exp-2/s_exp2.zip", file_size=4096, expires_at=expired_exp, status=CloudFileStatus.EXPIRED
    )

    file_already_deleted = CloudFile(
        id="f-del-1", user_id="u1", original_name="del.txt", stored_name="s_del.txt",
        storage_path="u1/f-del-1/s_del.txt", file_size=512, expires_at=expired_exp,
        deleted_at=now.isoformat(), status=CloudFileStatus.DELETED
    )

    mock_storage = MagicMock()
    mock_storage.delete_file.return_value = (True, "")

    mock_db = MagicMock()
    mock_db.soft_delete_cloud_file.return_value = (True, "")

    mock_cloud_mgr = MagicMock()
    mock_cloud_mgr.storage = mock_storage
    mock_cloud_mgr.db = mock_db

    # ----------------------------------------------------
    # 1. Test Expiration Cleanup Sweep
    # ----------------------------------------------------
    print("[TEST 1] Testing Expiration Identification & Removal...")
    test_batch = [file_active, file_expired_1, file_expired_2, file_already_deleted]

    expired_count, cleaned_count, errors = CloudExpirationWorker.clean_expired_files(
        cloud_manager=mock_cloud_mgr,
        user_files=test_batch
    )

    assert expired_count == 2, f"Expected 2 expired files identified, got {expired_count}"
    assert cleaned_count == 2, f"Expected 2 files cleaned successfully, got {cleaned_count}"
    assert len(errors) == 0, f"Expected 0 errors, got {errors}"

    # Verify storage delete was called for the 2 expired files
    assert mock_storage.delete_file.call_count == 2
    mock_storage.delete_file.assert_any_call("u1/f-exp-1/s_exp1.pdf")
    mock_storage.delete_file.assert_any_call("u1/f-exp-2/s_exp2.zip")

    # Verify database soft delete was called
    assert mock_db.soft_delete_cloud_file.call_count == 2
    print("  - Expired files detected, storage objects unlinked, and database updated: PASS")

    # ----------------------------------------------------
    # 2. Test Idempotent Cleanup (Running Twice)
    # ----------------------------------------------------
    print("\n[TEST 2] Testing Idempotency (Running cleanup twice)...")
    # Mark files as deleted as the first run would have
    file_expired_1.deleted_at = now.isoformat()
    file_expired_1.status = CloudFileStatus.DELETED
    file_expired_2.deleted_at = now.isoformat()
    file_expired_2.status = CloudFileStatus.DELETED

    mock_storage.reset_mock()
    mock_db.reset_mock()

    exp_count_2, clean_count_2, errs_2 = CloudExpirationWorker.clean_expired_files(
        cloud_manager=mock_cloud_mgr,
        user_files=test_batch
    )

    assert exp_count_2 == 0, f"Expected 0 expired files on second run, got {exp_count_2}"
    assert clean_count_2 == 0, f"Expected 0 cleaned files on second run, got {clean_count_2}"
    assert mock_storage.delete_file.call_count == 0
    assert mock_db.soft_delete_cloud_file.call_count == 0
    print("  - Re-running cleanup job is completely idempotent: PASS")

    print("\n==================================================")
    print(f" ALL SORTIFY {APP_VERSION} CLOUD CLEANUP TESTS PASSED CLEANLY! ")
    print("==================================================")


if __name__ == "__main__":
    run_cloud_cleanup_tests()
