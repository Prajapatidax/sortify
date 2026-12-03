"""
Sortify v3.0.0 - Supabase PostgREST Database Service
Executes CRUD queries on profiles, cloud_files, payments, and storage_entitlements
using the authenticated user's JWT token to enforce Row Level Security (RLS).
"""

import requests
from typing import Optional, List, Dict, Any, Tuple
from core.cloud.config import CloudConfig
from core.cloud.models import CloudFile, CloudFileStatus, StorageEntitlement, PaymentRecord, PaymentStatus
from core.utils import logger


class CloudDatabaseService:
    """PostgREST REST Client enforcing user Row Level Security."""

    def __init__(self, auth_service):
        self.auth = auth_service

    def _get_headers(self, write: bool = False) -> Dict[str, str]:
        """Constructs authenticated PostgREST headers."""
        token = self.auth.get_access_token()
        headers = {
            "apikey": CloudConfig.SUPABASE_ANON_KEY,
            "Content-Type": "application/json"
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if write:
            headers["Prefer"] = "return=representation"
        return headers

    def list_user_files(
        self,
        status_filter: Optional[str] = None,
        search_query: Optional[str] = None
    ) -> Tuple[bool, str, List[CloudFile]]:
        """
        Fetches all active cloud files belonging to the authenticated user.
        """
        if not self.auth.is_authenticated():
            return False, "User is not authenticated", []

        user_id = self.auth.get_user_id()
        url = f"{CloudConfig.SUPABASE_URL}/rest/v1/cloud_files?user_id=eq.{user_id}&deleted_at=is.null&order=uploaded_at.desc"

        if status_filter and status_filter.upper() != "ALL":
            url += f"&status=eq.{status_filter.upper()}"

        if search_query and search_query.strip():
            q = search_query.strip()
            url += f"&original_name=ilike.*{q}*"

        try:
            resp = requests.get(url, headers=self._get_headers(), timeout=15)
            if resp.status_code == 200:
                rows = resp.json()
                files = [CloudFile.from_dict(row) for row in rows]
                return True, "", files

            data = resp.json() if resp.text else {}
            msg = data.get("message") or f"Failed to fetch cloud files (HTTP {resp.status_code})"
            return False, msg, []

        except Exception as e:
            logger.error(f"Error listing cloud files from database: {e}")
            return False, f"Network error loading cloud files: {e}", []

    def get_cloud_file_by_id(self, file_id: str) -> Optional[CloudFile]:
        """Retrieves a single cloud file record by UUID."""
        if not self.auth.is_authenticated():
            return None

        url = f"{CloudConfig.SUPABASE_URL}/rest/v1/cloud_files?id=eq.{file_id}&select=*"
        try:
            resp = requests.get(url, headers=self._get_headers(), timeout=10)
            if resp.status_code == 200:
                rows = resp.json()
                if rows:
                    return CloudFile.from_dict(rows[0])
            return None
        except Exception:
            return None

    def insert_cloud_file(self, cloud_file: CloudFile) -> Tuple[bool, str, Optional[CloudFile]]:
        """
        Inserts a new cloud file record into public.cloud_files table.
        """
        if not self.auth.is_authenticated():
            return False, "User is not authenticated", None

        url = f"{CloudConfig.SUPABASE_URL}/rest/v1/cloud_files"
        payload = cloud_file.to_dict()

        try:
            resp = requests.post(url, headers=self._get_headers(write=True), json=payload, timeout=15)
            if resp.status_code in (200, 201):
                rows = resp.json()
                if rows:
                    created = CloudFile.from_dict(rows[0])
                    return True, "", created
                return True, "", cloud_file

            data = resp.json() if resp.text else {}
            msg = data.get("message") or f"Database insert failed (HTTP {resp.status_code})"
            return False, msg, None

        except Exception as e:
            logger.error(f"Error inserting cloud file record: {e}")
            return False, f"Network error saving file metadata: {e}", None

    def update_cloud_file(self, file_id: str, updates: Dict[str, Any]) -> Tuple[bool, str]:
        """Updates specific fields on a cloud file record."""
        if not self.auth.is_authenticated():
            return False, "User is not authenticated"

        url = f"{CloudConfig.SUPABASE_URL}/rest/v1/cloud_files?id=eq.{file_id}"
        try:
            resp = requests.patch(url, headers=self._get_headers(write=True), json=updates, timeout=10)
            if resp.status_code in (200, 204):
                return True, ""
            data = resp.json() if resp.text else {}
            return False, data.get("message", f"Update failed (HTTP {resp.status_code})")
        except Exception as e:
            return False, f"Network error updating file record: {e}"

    def soft_delete_cloud_file(self, file_id: str) -> Tuple[bool, str]:
        """Marks a cloud file record as DELETED with timestamp."""
        from datetime import datetime, timezone
        now_iso = datetime.now(timezone.utc).isoformat()
        return self.update_cloud_file(file_id, {
            "deleted_at": now_iso,
            "status": CloudFileStatus.DELETED.value
        })

    # ==============================================================================
    # Payments Management (Razorpay)
    # ==============================================================================

    def insert_payment(self, payment: PaymentRecord) -> Tuple[bool, str, Optional[PaymentRecord]]:
        """Inserts a Razorpay payment transaction record."""
        if not self.auth.is_authenticated():
            return False, "User is not authenticated", None

        url = f"{CloudConfig.SUPABASE_URL}/rest/v1/payments"
        payload = payment.to_dict()

        try:
            resp = requests.post(url, headers=self._get_headers(write=True), json=payload, timeout=15)
            if resp.status_code in (200, 201):
                rows = resp.json()
                if rows:
                    return True, "", PaymentRecord.from_dict(rows[0])
                return True, "", payment
            data = resp.json() if resp.text else {}
            return False, data.get("message", f"Payment record creation failed ({resp.status_code})"), None
        except Exception as e:
            logger.error(f"Error inserting payment record: {e}")
            return False, str(e), None

    def update_payment(self, payment_id: str, updates: Dict[str, Any]) -> Tuple[bool, str]:
        """Updates payment transaction status and payment ID."""
        if not self.auth.is_authenticated():
            return False, "User is not authenticated"

        url = f"{CloudConfig.SUPABASE_URL}/rest/v1/payments?id=eq.{payment_id}"
        try:
            resp = requests.patch(url, headers=self._get_headers(write=True), json=updates, timeout=10)
            return resp.status_code in (200, 204), ""
        except Exception as e:
            return False, str(e)

    def get_payment_by_order_id(self, razorpay_order_id: str) -> Optional[PaymentRecord]:
        """Looks up a payment record by Razorpay Order ID."""
        if not self.auth.is_authenticated():
            return None

        url = f"{CloudConfig.SUPABASE_URL}/rest/v1/payments?razorpay_order_id=eq.{razorpay_order_id}&select=*"
        try:
            resp = requests.get(url, headers=self._get_headers(), timeout=10)
            if resp.status_code == 200:
                rows = resp.json()
                if rows:
                    return PaymentRecord.from_dict(rows[0])
            return None
        except Exception:
            return None

    # ==============================================================================
    # Storage Entitlements Management
    # ==============================================================================

    def insert_storage_entitlement(self, entitlement: StorageEntitlement) -> Tuple[bool, str, Optional[StorageEntitlement]]:
        """Inserts a billing storage entitlement record."""
        if not self.auth.is_authenticated():
            return False, "User is not authenticated", None

        url = f"{CloudConfig.SUPABASE_URL}/rest/v1/storage_entitlements"
        payload = entitlement.to_dict()

        try:
            resp = requests.post(url, headers=self._get_headers(write=True), json=payload, timeout=10)
            if resp.status_code in (200, 201):
                rows = resp.json()
                if rows:
                    return True, "", StorageEntitlement.from_dict(rows[0])
                return True, "", entitlement
            return False, f"Entitlement record failed (HTTP {resp.status_code})", None
        except Exception as e:
            return False, str(e), None

    def update_storage_entitlement(self, entitlement_id: str, updates: Dict[str, Any]) -> Tuple[bool, str]:
        """Updates storage entitlement status or cloud_file_id."""
        if not self.auth.is_authenticated():
            return False, "User is not authenticated"

        url = f"{CloudConfig.SUPABASE_URL}/rest/v1/storage_entitlements?id=eq.{entitlement_id}"
        try:
            resp = requests.patch(url, headers=self._get_headers(write=True), json=updates, timeout=10)
            return resp.status_code in (200, 204), ""
        except Exception as e:
            return False, str(e)

    def get_unuploaded_paid_entitlements(self) -> List[StorageEntitlement]:
        """Fetches paid entitlements whose upload was interrupted or failed."""
        if not self.auth.is_authenticated():
            return []

        user_id = self.auth.get_user_id()
        url = f"{CloudConfig.SUPABASE_URL}/rest/v1/storage_entitlements?user_id=eq.{user_id}&status=eq.PAID&cloud_file_id=is.null"
        try:
            resp = requests.get(url, headers=self._get_headers(), timeout=10)
            if resp.status_code == 200:
                rows = resp.json()
                return [StorageEntitlement.from_dict(r) for r in rows]
            return []
        except Exception:
            return []

    def get_storage_stats(self) -> Tuple[int, int, int]:
        """
        Calculates aggregate storage stats for the active user:
        Returns: (total_storage_bytes, active_files_count, expiring_soon_count)
        """
        ok, _, files = self.list_user_files()
        if not ok:
            return 0, 0, 0

        total_bytes = 0
        active_count = 0
        expiring_soon_count = 0

        for f in files:
            if f.status in (CloudFileStatus.ACTIVE, CloudFileStatus.EXPIRING_SOON):
                total_bytes += f.file_size
                active_count += 1
                if f.status == CloudFileStatus.EXPIRING_SOON or f.hours_until_expiration <= 24.0:
                    expiring_soon_count += 1

        return total_bytes, active_count, expiring_soon_count
