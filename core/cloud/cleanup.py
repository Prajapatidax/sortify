"""
Sortify v3.0.0 - Cloud Expiration & Cleanup Engine
Idempotent background job that identifies expired temporary files,
removes physical objects from Supabase Storage, and marks database records as deleted.
"""

from datetime import datetime, timezone
from typing import Tuple, List, Dict, Any
from core.cloud.models import CloudFile, CloudFileStatus
from core.utils import logger


class CloudExpirationWorker:
    """Idempotent expiration processor for server/background jobs."""

    @classmethod
    def clean_expired_files(cls, cloud_manager, user_files: List[CloudFile] = None) -> Tuple[int, int, List[str]]:
        """
        Scans for expired files, removes Storage objects, and updates status to DELETED.
        Returns: (total_expired_found, total_deleted_successfully, error_messages)
        """
        now = datetime.now(timezone.utc)
        errors = []
        expired_count = 0
        cleaned_count = 0

        files_to_check = user_files
        if files_to_check is None:
            ok, err, files_to_check = cloud_manager.db.list_user_files(status_filter="ALL")
            if not ok:
                return 0, 0, [err]

        for f in files_to_check:
            if f.status == CloudFileStatus.DELETED or f.deleted_at:
                continue

            # Check expiration timestamp against server/UTC time
            try:
                exp_dt = datetime.fromisoformat(f.expires_at.replace("Z", "+00:00"))
            except Exception:
                continue

            if exp_dt < now:
                expired_count += 1
                logger.info(f"File '{f.original_name}' (ID: {f.id}) has expired. Cleaning up...")

                # 1. Remove storage object
                if f.storage_path:
                    del_ok, del_err = cloud_manager.storage.delete_file(f.storage_path)
                    if not del_ok and "not found" not in str(del_err).lower():
                        logger.warning(f"Storage deletion returned warning for '{f.storage_path}': {del_err}")

                # 2. Update database record
                up_ok, up_err = cloud_manager.db.soft_delete_cloud_file(f.id)
                if up_ok:
                    cleaned_count += 1
                else:
                    errors.append(f"Failed to update database for expired file #{f.id}: {up_err}")

        logger.info(f"Expiration cleanup finished: {cleaned_count}/{expired_count} expired files cleaned.")
        return expired_count, cleaned_count, errors
