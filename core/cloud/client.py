"""
Sortify v3.0.0 - Central Cloud Manager Singleton
Coordinating Auth, Razorpay Payments, Storage, PostgREST Database, Billing, and Folder ZIP Packaging.
"""

import os
import uuid
import threading
import tempfile
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any, Tuple, Callable

from core.cloud.config import CloudConfig
from core.cloud.models import (
    CloudFile, CloudFileStatus, UserProfile, StorageEntitlement,
    PricingQuote, ZipProgressInfo, UploadProgressInfo, PaymentRecord,
    PaymentStatus, RazorpayOrderInfo
)
from core.cloud.auth import SupabaseAuthService
from core.cloud.storage import SupabaseStorageService
from core.cloud.database import CloudDatabaseService
from core.cloud.zip_engine import CloudZipEngine
from core.cloud.billing import CloudBillingEngine
from core.cloud.cleanup import CloudExpirationWorker
from core.cloud.razorpay_engine import RazorpayPaymentEngine
from core.utils import logger


class CloudManager:
    """Central singleton orchestrator for Sortify Cloud operations."""

    _instance = None
    _lock = threading.RLock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(CloudManager, cls).__new__(cls)
                cls._instance._init_services()
            return cls._instance

    def _init_services(self):
        """Initializes all sub-services."""
        self.auth = SupabaseAuthService()
        self.storage = SupabaseStorageService(self.auth)
        self.db = CloudDatabaseService(self.auth)
        self.zip_engine = CloudZipEngine()
        self.billing = CloudBillingEngine()
        self.cleanup_worker = CloudExpirationWorker()
        self.payment_engine = RazorpayPaymentEngine()

    def is_configured(self) -> bool:
        """Returns True if Supabase credentials are configured."""
        return CloudConfig.is_configured()

    def is_authenticated(self) -> bool:
        """Returns True if a user is logged in."""
        return self.auth.is_authenticated()

    def is_email_verified(self) -> bool:
        """Returns True if authenticated user's email is confirmed."""
        return self.auth.is_email_verified()

    def get_current_user_profile(self) -> Optional[UserProfile]:
        """Returns active user profile."""
        return self.auth.get_current_user_profile()

    def calculate_file_sha256(self, file_path: str, chunk_size: int = 65536) -> Optional[str]:
        """Calculates SHA-256 hash string for upload integrity."""
        try:
            h = hashlib.sha256()
            with open(file_path, "rb") as f:
                while chunk := f.read(chunk_size):
                    h.update(chunk)
            return h.hexdigest()
        except Exception:
            return None

    def get_quote_for_upload(self, days: int, file_size_bytes: int = 0) -> Tuple[bool, str, Optional[PricingQuote]]:
        """Calculates price quote for temporary storage."""
        return self.billing.calculate_quote(days=days, file_size_bytes=file_size_bytes)

    def get_quote_for_extension(self, file_id: str, additional_days: int) -> Tuple[bool, str, Optional[PricingQuote]]:
        """Calculates extension quote for an existing active cloud file."""
        cloud_file = self.db.get_cloud_file_by_id(file_id)
        if not cloud_file:
            return False, "File not found in cloud database", None
        return self.billing.calculate_extension_quote(
            current_expires_at=cloud_file.expires_at,
            original_uploaded_at=cloud_file.uploaded_at,
            additional_days=additional_days
        )

    # ==============================================================================
    # Razorpay Payment Orders & Verification
    # ==============================================================================

    def create_payment_order(
        self,
        amount_inr: float,
        storage_days: int
    ) -> Tuple[bool, str, Optional[RazorpayOrderInfo], Optional[PaymentRecord]]:
        """
        Creates a Razorpay Order and records the transaction in public.payments.
        """
        if not self.is_authenticated():
            return False, "Authentication required to create payment order", None, None

        user_id = self.auth.get_user_id()
        ok, err, order_info = self.payment_engine.create_order(
            amount_inr=amount_inr,
            user_id=user_id,
            currency="INR"
        )
        if not ok:
            return False, err, None, None

        payment_rec = PaymentRecord(
            id=None,
            user_id=user_id,
            cloud_file_id=None,
            razorpay_order_id=order_info.order_id,
            amount=amount_inr,
            currency="INR",
            status=PaymentStatus.CREATED,
            created_at=datetime.now(timezone.utc).isoformat()
        )

        db_ok, db_err, created_payment = self.db.insert_payment(payment_rec)
        if not db_ok:
            logger.warning(f"Could not persist payment record to database: {db_err}")

        return True, "", order_info, created_payment or payment_rec

    def verify_and_confirm_payment(
        self,
        order_id: str,
        payment_id: str,
        signature: str,
        storage_days: int,
        amount_inr: float
    ) -> Tuple[bool, str, Optional[StorageEntitlement]]:
        """
        Validates Razorpay payment signature server-side and creates a PAID entitlement.
        """
        if not self.is_authenticated():
            return False, "Authentication required to verify payment", None

        # 1. Cryptographic HMAC-SHA256 signature verification
        ver_ok, ver_err = self.payment_engine.verify_payment_signature(
            order_id=order_id,
            payment_id=payment_id,
            signature=signature
        )
        if not ver_ok:
            return False, f"Payment verification rejected: {ver_err}", None

        user_id = self.auth.get_user_id()
        now_utc = datetime.now(timezone.utc)
        expires_at_dt = now_utc + (now_utc - now_utc)  # placeholder; set on quote
        ok_q, _, quote = self.billing.calculate_quote(days=storage_days)
        expires_at_iso = quote.expires_at if ok_q else now_utc.isoformat()

        # 2. Update payment status in database
        pay_rec = self.db.get_payment_by_order_id(order_id)
        if pay_rec and pay_rec.id:
            self.db.update_payment(pay_rec.id, {
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature,
                "status": PaymentStatus.PAID.value,
                "paid_at": now_utc.isoformat()
            })

        # 3. Create verified StorageEntitlement
        entitlement = StorageEntitlement(
            id=None,
            user_id=user_id,
            cloud_file_id=None,
            payment_id=pay_rec.id if pay_rec else None,
            amount_paid=amount_inr,
            currency="INR",
            storage_days=storage_days,
            started_at=now_utc.isoformat(),
            expires_at=expires_at_iso,
            max_days=CloudConfig.MAX_STORAGE_DAYS,
            status="PAID"
        )

        db_ok, db_err, created_ent = self.db.insert_storage_entitlement(entitlement)
        logger.info(f"Payment confirmed for user {user_id}. Created entitlement for {storage_days} days.")
        return True, "", created_ent or entitlement

    # ==============================================================================
    # Cloud Upload Workflows (Single File & Folder ZIP)
    # ==============================================================================

    def upload_single_file_workflow(
        self,
        local_file_path: str,
        storage_days: int,
        verified_entitlement: Optional[StorageEntitlement] = None,
        progress_callback: Optional[Callable[[UploadProgressInfo], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[bool, str, Optional[CloudFile]]:
        """
        Executes verified single file upload workflow:
        1. Validates authentication & email verification
        2. Calculates SHA-256 and private storage path
        3. Uploads file to private Supabase storage
        4. Updates entitlement with cloud_file_id and activates cloud_files record
        """
        if not self.is_authenticated():
            return False, "Please sign in to upload files to Cloud Storage", None

        if not self.is_email_verified():
            return False, "Please verify your email address before uploading to Cloud Storage", None

        file_p = Path(local_file_path).resolve()
        if not file_p.exists() or not file_p.is_file():
            return False, f"File not found: {local_file_path}", None

        # Quote & Expiration calculation
        quote_ok, quote_err, quote = self.get_quote_for_upload(days=storage_days, file_size_bytes=file_p.stat().st_size)
        if not quote_ok:
            return False, quote_err, None

        user_id = self.auth.get_user_id()
        file_id = str(uuid.uuid4())
        original_name = file_p.name
        stored_name = f"{uuid.uuid4().hex[:8]}_{original_name}"
        storage_path = f"{user_id}/{file_id}/{stored_name}"

        sha256_hash = self.calculate_file_sha256(str(file_p))

        # Upload object to Supabase Storage
        up_ok, up_err = self.storage.upload_file(
            local_path=str(file_p),
            storage_path=storage_path,
            progress_callback=progress_callback,
            cancel_check=cancel_check
        )
        if not up_ok:
            return False, f"Upload to cloud storage failed: {up_err}", None

        # Save metadata to database
        cloud_file = CloudFile(
            id=file_id,
            user_id=user_id,
            original_name=original_name,
            stored_name=stored_name,
            storage_path=storage_path,
            file_size=file_p.stat().st_size,
            is_zip=False,
            file_count=1,
            folder_name=None,
            uploaded_at=datetime.now(timezone.utc).isoformat(),
            expires_at=quote.expires_at,
            status=CloudFileStatus.ACTIVE,
            sha256=sha256_hash
        )

        db_ok, db_err, created_file = self.db.insert_cloud_file(cloud_file)
        if not db_ok:
            self.storage.delete_file(storage_path)
            return False, f"Failed to record file metadata: {db_err}", None

        # Link entitlement to cloud file
        if verified_entitlement and verified_entitlement.id:
            self.db.update_storage_entitlement(verified_entitlement.id, {
                "cloud_file_id": file_id,
                "status": "ACTIVE"
            })
        else:
            # Fallback direct entitlement recording
            entitlement = StorageEntitlement(
                id=None,
                user_id=user_id,
                cloud_file_id=file_id,
                amount_paid=quote.total_price,
                currency="INR",
                storage_days=storage_days,
                started_at=datetime.now(timezone.utc).isoformat(),
                expires_at=quote.expires_at,
                max_days=CloudConfig.MAX_STORAGE_DAYS,
                status="ACTIVE"
            )
            self.db.insert_storage_entitlement(entitlement)

        logger.info(f"File '{original_name}' uploaded successfully. Expires: {quote.expires_at}")
        return True, "", created_file or cloud_file

    def upload_folder_workflow(
        self,
        folder_path: str,
        storage_days: int,
        verified_entitlement: Optional[StorageEntitlement] = None,
        zip_progress_callback: Optional[Callable[[ZipProgressInfo], None]] = None,
        upload_progress_callback: Optional[Callable[[UploadProgressInfo], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[bool, str, Optional[CloudFile]]:
        """
        Executes verified folder-to-ZIP upload workflow:
        1. Compresses folder into temporary ZIP preserving relative structure
        2. Validates ZIP integrity (CRC32 and headers)
        3. Uploads ZIP archive to private user-isolated storage
        4. Saves cloud file metadata and updates entitlement
        """
        if not self.is_authenticated():
            return False, "Please sign in to upload folders to Cloud Storage", None

        if not self.is_email_verified():
            return False, "Please verify your email address before uploading to Cloud Storage", None

        folder_p = Path(folder_path).resolve()
        if not folder_p.exists() or not folder_p.is_dir():
            return False, f"Folder not found: {folder_path}", None

        folder_name = folder_p.name
        temp_zip_name = f"{folder_name}.zip"
        temp_zip_path = Path(tempfile.gettempdir()) / f"sortify_upload_{uuid.uuid4().hex[:8]}_{temp_zip_name}"

        try:
            # 1. Package folder to ZIP
            zip_ok, zip_err, file_count, zip_size = self.zip_engine.create_folder_zip(
                folder_path=str(folder_p),
                output_zip_path=str(temp_zip_path),
                progress_callback=zip_progress_callback,
                cancel_check=cancel_check
            )
            if not zip_ok:
                return False, f"Folder ZIP compression failed: {zip_err}", None

            # 2. Quote & Expiration calculation
            quote_ok, quote_err, quote = self.get_quote_for_upload(days=storage_days, file_size_bytes=zip_size)
            if not quote_ok:
                return False, quote_err, None

            user_id = self.auth.get_user_id()
            file_id = str(uuid.uuid4())
            stored_name = f"{uuid.uuid4().hex[:8]}_{temp_zip_name}"
            storage_path = f"{user_id}/{file_id}/{stored_name}"

            sha256_hash = self.calculate_file_sha256(str(temp_zip_path))

            # 3. Upload ZIP to Supabase Storage
            up_ok, up_err = self.storage.upload_file(
                local_path=str(temp_zip_path),
                storage_path=storage_path,
                mime_type="application/zip",
                progress_callback=upload_progress_callback,
                cancel_check=cancel_check
            )
            if not up_ok:
                return False, f"Storage upload failed: {up_err}", None

            # 4. Insert metadata
            cloud_file = CloudFile(
                id=file_id,
                user_id=user_id,
                original_name=temp_zip_name,
                stored_name=stored_name,
                storage_path=storage_path,
                file_size=zip_size,
                mime_type="application/zip",
                is_zip=True,
                file_count=file_count,
                folder_name=folder_name,
                uploaded_at=datetime.now(timezone.utc).isoformat(),
                expires_at=quote.expires_at,
                status=CloudFileStatus.ACTIVE,
                sha256=sha256_hash
            )

            db_ok, db_err, created_file = self.db.insert_cloud_file(cloud_file)
            if not db_ok:
                self.storage.delete_file(storage_path)
                return False, f"Failed to record folder metadata: {db_err}", None

            # 5. Link Entitlement
            if verified_entitlement and verified_entitlement.id:
                self.db.update_storage_entitlement(verified_entitlement.id, {
                    "cloud_file_id": file_id,
                    "status": "ACTIVE"
                })
            else:
                entitlement = StorageEntitlement(
                    id=None,
                    user_id=user_id,
                    cloud_file_id=file_id,
                    amount_paid=quote.total_price,
                    currency="INR",
                    storage_days=storage_days,
                    started_at=datetime.now(timezone.utc).isoformat(),
                    expires_at=quote.expires_at,
                    max_days=CloudConfig.MAX_STORAGE_DAYS,
                    status="ACTIVE"
                )
                self.db.insert_storage_entitlement(entitlement)

            logger.info(f"Folder '{folder_name}' uploaded as '{temp_zip_name}' ({file_count} files). Expires: {quote.expires_at}")
            return True, "", created_file or cloud_file

        finally:
            if temp_zip_path.exists():
                try:
                    temp_zip_path.unlink()
                except Exception:
                    pass

    # ==============================================================================
    # Download & Storage Operations
    # ==============================================================================

    def download_file_workflow(
        self,
        cloud_file: CloudFile,
        destination_dir: str,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[bool, str, str]:
        """
        Downloads a cloud file directly to destination_dir.
        """
        if not self.is_authenticated():
            return False, "User is not authenticated", ""

        if cloud_file.status == CloudFileStatus.DELETED or cloud_file.deleted_at:
            return False, "This file has been permanently deleted and cannot be downloaded", ""

        if cloud_file.is_expired:
            return False, "This file has expired and is pending deletion", ""

        dest_dir_p = Path(destination_dir).resolve()
        dest_dir_p.mkdir(parents=True, exist_ok=True)
        dest_file_p = dest_dir_p / cloud_file.original_name

        down_ok, down_err = self.storage.download_file(
            storage_path=cloud_file.storage_path,
            local_destination_path=str(dest_file_p),
            progress_callback=progress_callback,
            cancel_check=cancel_check
        )

        if not down_ok:
            return False, down_err, ""

        return True, "", str(dest_file_p)

    def download_and_extract_workflow(
        self,
        cloud_file: CloudFile,
        destination_dir: str,
        download_progress_callback: Optional[Callable[[int, int], None]] = None,
        extract_progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[bool, str, int]:
        """
        Downloads a ZIP cloud file and extracts it to destination_dir,
        recreating the exact original folder hierarchy.
        """
        if not cloud_file.is_zip:
            ok, err, path = self.download_file_workflow(
                cloud_file, destination_dir,
                progress_callback=download_progress_callback,
                cancel_check=cancel_check
            )
            return ok, err, 1 if ok else 0

        temp_zip = Path(tempfile.gettempdir()) / f"sortify_extract_{uuid.uuid4().hex[:8]}_{cloud_file.original_name}"

        try:
            down_ok, down_err = self.storage.download_file(
                storage_path=cloud_file.storage_path,
                local_destination_path=str(temp_zip),
                progress_callback=download_progress_callback,
                cancel_check=cancel_check
            )
            if not down_ok:
                return False, f"Download failed: {down_err}", 0

            ext_ok, ext_err, count = self.zip_engine.extract_folder_zip(
                zip_path=str(temp_zip),
                destination_dir=destination_dir,
                progress_callback=extract_progress_callback,
                cancel_check=cancel_check
            )
            if not ext_ok:
                return False, f"ZIP extraction failed: {ext_err}", count

            logger.info(f"Recreated folder from '{cloud_file.original_name}' in '{destination_dir}' ({count} files extracted).")
            return True, "", count

        finally:
            if temp_zip.exists():
                try:
                    temp_zip.unlink()
                except Exception:
                    pass

    def delete_cloud_file_permanently(self, cloud_file_id: str) -> Tuple[bool, str]:
        """
        Permanently deletes a cloud file:
        1. Removes storage object from Supabase Storage bucket
        2. Sets status=DELETED and deleted_at timestamp in database
        """
        cloud_file = self.db.get_cloud_file_by_id(cloud_file_id)
        if not cloud_file:
            return False, "File not found"

        if cloud_file.storage_path:
            self.storage.delete_file(cloud_file.storage_path)

        db_ok, db_err = self.db.soft_delete_cloud_file(cloud_file_id)
        if not db_ok:
            return False, db_err

        logger.info(f"Permanently deleted cloud file #{cloud_file_id} ('{cloud_file.original_name}').")
        return True, ""

    def extend_storage_with_payment(
        self,
        cloud_file_id: str,
        additional_days: int,
        order_id: str,
        payment_id: str,
        signature: str
    ) -> Tuple[bool, str, Optional[PricingQuote]]:
        """
        Verifies Razorpay payment and extends storage expiration up to the 30-day limit.
        """
        quote_ok, quote_err, quote = self.get_quote_for_extension(cloud_file_id, additional_days)
        if not quote_ok:
            return False, quote_err, None

        # Verify signature
        ver_ok, ver_err = self.payment_engine.verify_payment_signature(
            order_id=order_id,
            payment_id=payment_id,
            signature=signature
        )
        if not ver_ok:
            return False, f"Extension payment verification failed: {ver_err}", None

        up_ok, up_err = self.db.update_cloud_file(cloud_file_id, {
            "expires_at": quote.expires_at,
            "status": CloudFileStatus.ACTIVE.value
        })
        if not up_ok:
            return False, f"Failed to update expiration: {up_err}", None

        user_id = self.auth.get_user_id()
        entitlement = StorageEntitlement(
            id=None,
            user_id=user_id,
            cloud_file_id=cloud_file_id,
            amount_paid=quote.total_price,
            currency="INR",
            storage_days=additional_days,
            started_at=datetime.now(timezone.utc).isoformat(),
            expires_at=quote.expires_at,
            max_days=CloudConfig.MAX_STORAGE_DAYS,
            status="EXTENDED"
        )
        self.db.insert_storage_entitlement(entitlement)

        logger.info(f"Extended cloud file #{cloud_file_id} by {additional_days} days via Razorpay. New expiration: {quote.expires_at}")
        return True, "", quote
