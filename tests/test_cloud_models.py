"""
Sortify v3.0.0 - Cloud Models & Status Transition Test Suite
Tests serialization, deserialization, status resolution, and expiration countdowns.
"""

import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

from config import APP_VERSION
from core.cloud.models import (
    CloudFile, CloudFileStatus, UserProfile, StorageEntitlement, PricingQuote
)


def run_cloud_models_tests():
    print("==================================================")
    print(f"  STARTING SORTIFY {APP_VERSION} CLOUD MODELS TESTS   ")
    print("==================================================")

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    future_exp_iso = (now + timedelta(days=5)).isoformat()
    expiring_soon_iso = (now + timedelta(hours=12)).isoformat()
    past_exp_iso = (now - timedelta(hours=2)).isoformat()

    # ----------------------------------------------------
    # 1. Test CloudFile Creation & Serialization
    # ----------------------------------------------------
    print("[TEST 1] Testing CloudFile Serialization & Deserialization...")
    cf = CloudFile(
        id="test-uuid-1234",
        user_id="user-uuid-5678",
        original_name="MyProject.zip",
        stored_name="abc123_MyProject.zip",
        storage_path="user-uuid-5678/test-uuid-1234/abc123_MyProject.zip",
        file_size=1048576,
        mime_type="application/zip",
        is_zip=True,
        file_count=12,
        folder_name="MyProject",
        uploaded_at=now_iso,
        expires_at=future_exp_iso,
        status=CloudFileStatus.ACTIVE,
        sha256="abcdef123456"
    )

    data_dict = cf.to_dict()
    assert data_dict["user_id"] == "user-uuid-5678"
    assert data_dict["is_zip"] is True
    assert data_dict["file_count"] == 12

    restored = CloudFile.from_dict(data_dict)
    assert restored.id == "test-uuid-1234"
    assert restored.original_name == "MyProject.zip"
    assert restored.is_zip is True
    assert restored.status == CloudFileStatus.ACTIVE
    print("  - CloudFile to_dict / from_dict: PASS")

    # ----------------------------------------------------
    # 2. Test Dynamic Expiration & Status Detection
    # ----------------------------------------------------
    print("\n[TEST 2] Testing Expiration Countdowns & Status Resolution...")
    # Active file (> 24 hours left)
    active_file = CloudFile(
        id="1", user_id="u1", original_name="f1", stored_name="s1", storage_path="p1",
        file_size=100, expires_at=future_exp_iso, status=CloudFileStatus.ACTIVE
    )
    assert active_file.is_expired is False
    assert active_file.days_until_expiration >= 4

    # Expiring soon file (< 24 hours left)
    soon_raw = {
        "id": "2", "user_id": "u1", "original_name": "f2", "stored_name": "s2",
        "storage_path": "p2", "file_size": 100, "expires_at": expiring_soon_iso, "status": "ACTIVE"
    }
    soon_file = CloudFile.from_dict(soon_raw)
    assert soon_file.status == CloudFileStatus.EXPIRING_SOON
    assert soon_file.hours_until_expiration <= 13.0

    # Expired file (in the past)
    expired_raw = {
        "id": "3", "user_id": "u1", "original_name": "f3", "stored_name": "s3",
        "storage_path": "p3", "file_size": 100, "expires_at": past_exp_iso, "status": "ACTIVE"
    }
    expired_file = CloudFile.from_dict(expired_raw)
    assert expired_file.is_expired is True
    assert expired_file.status == CloudFileStatus.EXPIRED
    print("  - Expiration calculations and dynamic status transitions: PASS")

    # ----------------------------------------------------
    # 3. Test UserProfile & Entitlement Models
    # ----------------------------------------------------
    print("\n[TEST 3] Testing UserProfile & StorageEntitlement Models...")
    prof = UserProfile(id="u1", email="dev@sortify.io", display_name="Sortify Developer")
    assert prof.email == "dev@sortify.io"

    ent = StorageEntitlement(
        id="e1", user_id="u1", cloud_file_id="1", amount_paid=160.0,
        currency="INR", started_at=now_iso, expires_at=future_exp_iso, max_days=30
    )
    assert ent.amount_paid == 160.0
    print("  - UserProfile and StorageEntitlement models: PASS")

    print("\n==================================================")
    print(f"  ALL SORTIFY {APP_VERSION} CLOUD MODELS TESTS PASSED!  ")
    print("==================================================")


if __name__ == "__main__":
    run_cloud_models_tests()
