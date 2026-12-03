"""
Sortify v3.0.0 - Cloud Data Models, Razorpay Payments & Status Enums
Defines data structures for user profiles, cloud files, payments, entitlements, quotes, and progress.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Dict, Any, List


class CloudFileStatus(str, Enum):
    """Lifecycle status of a temporary cloud file."""
    UPLOADING = "UPLOADING"
    ACTIVE = "ACTIVE"
    EXPIRING_SOON = "EXPIRING_SOON"
    EXPIRED = "EXPIRED"
    DELETING = "DELETING"
    DELETED = "DELETED"
    FAILED = "FAILED"

    @classmethod
    def from_str(cls, value: str) -> "CloudFileStatus":
        try:
            return cls(value.upper())
        except (ValueError, AttributeError):
            return cls.ACTIVE


class PaymentStatus(str, Enum):
    """Lifecycle status of a Razorpay payment transaction."""
    CREATED = "CREATED"
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    PAID = "PAID"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"
    CANCELLED = "CANCELLED"

    @classmethod
    def from_str(cls, value: str) -> "PaymentStatus":
        try:
            return cls(value.upper())
        except (ValueError, AttributeError):
            return cls.PENDING


class UploadSessionStatus(str, Enum):
    """Lifecycle status of an authorized upload session."""
    READY = "READY"
    UPLOADING = "UPLOADING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"

    @classmethod
    def from_str(cls, value: str) -> "UploadSessionStatus":
        try:
            return cls(value.upper())
        except (ValueError, AttributeError):
            return cls.READY


@dataclass
class StoragePlan:
    """Represents a cloud storage capacity pricing tier."""
    id: str
    name: str
    capacity_gb: int
    capacity_bytes: int
    price_inr: float
    currency: str = "INR"
    retention_days: int = 30


@dataclass
class UploadSession:
    """Authorized upload session granted after payment verification."""
    id: str
    user_id: str
    payment_id: str
    entitlement_id: str
    capacity_bytes: int
    status: UploadSessionStatus = UploadSessionStatus.READY
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: Optional[str] = None


@dataclass
class StorageEntitlement:
    """Payment & Retention Entitlement Record."""
    id: Optional[str]
    user_id: str
    cloud_file_id: Optional[str]
    payment_id: Optional[str] = None
    plan_id: Optional[str] = None
    capacity_bytes: int = 1073741824
    amount_paid: float = 0.0
    currency: str = "INR"
    storage_days: int = 30
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    max_days: int = 30
    status: str = "ACTIVE"
    created_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "user_id": self.user_id,
            "cloud_file_id": self.cloud_file_id,
            "payment_id": self.payment_id,
            "plan_id": self.plan_id,
            "capacity_bytes": self.capacity_bytes,
            "amount_paid": self.amount_paid,
            "currency": self.currency,
            "storage_days": self.storage_days,
            "started_at": self.started_at,
            "expires_at": self.expires_at,
            "max_days": self.max_days,
            "status": self.status
        }
        if self.id:
            d["id"] = self.id
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StorageEntitlement":
        return cls(
            id=str(data.get("id", "")),
            user_id=str(data.get("user_id", "")),
            cloud_file_id=data.get("cloud_file_id"),
            payment_id=data.get("payment_id"),
            plan_id=data.get("plan_id"),
            capacity_bytes=int(data.get("capacity_bytes", 1073741824)),
            amount_paid=float(data.get("amount_paid", 0.0)),
            currency=data.get("currency", "INR"),
            storage_days=int(data.get("storage_days", 30)),
            started_at=data.get("started_at", ""),
            expires_at=data.get("expires_at", ""),
            max_days=int(data.get("max_days", 30)),
            status=data.get("status", "ACTIVE"),
            created_at=data.get("created_at")
        )


@dataclass
class UserProfile:
    """Supabase Application User Profile."""
    id: str
    email: str
    display_name: Optional[str] = None
    email_confirmed: bool = True
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    total_storage_bytes: int = 0
    active_files_count: int = 0


@dataclass
class PaymentRecord:
    """Represents a Razorpay payment transaction in PostgreSQL public.payments."""
    id: Optional[str]
    user_id: str
    cloud_file_id: Optional[str]
    razorpay_order_id: str
    razorpay_payment_id: Optional[str] = None
    razorpay_signature: Optional[str] = None
    amount: float = 0.0
    currency: str = "INR"
    status: PaymentStatus = PaymentStatus.CREATED
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    paid_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "user_id": self.user_id,
            "cloud_file_id": self.cloud_file_id,
            "razorpay_order_id": self.razorpay_order_id,
            "razorpay_payment_id": self.razorpay_payment_id,
            "razorpay_signature": self.razorpay_signature,
            "amount": self.amount,
            "currency": self.currency,
            "status": self.status.value if isinstance(self.status, PaymentStatus) else str(self.status),
            "created_at": self.created_at,
            "paid_at": self.paid_at
        }
        if self.id:
            d["id"] = self.id
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PaymentRecord":
        return cls(
            id=str(data.get("id", "")),
            user_id=str(data.get("user_id", "")),
            cloud_file_id=data.get("cloud_file_id"),
            razorpay_order_id=data.get("razorpay_order_id", ""),
            razorpay_payment_id=data.get("razorpay_payment_id"),
            razorpay_signature=data.get("razorpay_signature"),
            amount=float(data.get("amount", 0.0)),
            currency=data.get("currency", "INR"),
            status=PaymentStatus.from_str(data.get("status", "CREATED")),
            created_at=data.get("created_at", ""),
            paid_at=data.get("paid_at")
        )


@dataclass
class RazorpayOrderInfo:
    """Client-facing Razorpay order payload."""
    order_id: str
    amount_inr: float
    amount_subunits: int  # in paise (e.g. 10000 paise = ₹100.00)
    currency: str = "INR"
    key_id: str = ""
    receipt: str = ""
    is_mock: bool = False


@dataclass
class CloudFile:
    """Represents a temporary file or packaged folder in cloud storage."""
    id: str
    user_id: str
    original_name: str
    stored_name: str
    storage_path: str
    file_size: int
    mime_type: str = "application/octet-stream"
    is_zip: bool = False
    file_count: int = 1
    folder_name: Optional[str] = None
    uploaded_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    deleted_at: Optional[str] = None
    status: CloudFileStatus = CloudFileStatus.ACTIVE
    sha256: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @property
    def is_expired(self) -> bool:
        """Evaluates if the file has exceeded its expiration timestamp."""
        try:
            exp = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            return exp < datetime.now(timezone.utc)
        except Exception:
            return False

    @property
    def hours_until_expiration(self) -> float:
        """Returns floating-point hours remaining until expiration."""
        try:
            exp = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
            delta = exp - datetime.now(timezone.utc)
            return max(0.0, delta.total_seconds() / 3600.0)
        except Exception:
            return 0.0

    @property
    def days_until_expiration(self) -> int:
        """Returns integer days remaining until expiration."""
        return int(self.hours_until_expiration // 24)

    def to_dict(self) -> Dict[str, Any]:
        """Serializes model to PostgREST JSON dictionary."""
        d = {
            "user_id": self.user_id,
            "original_name": self.original_name,
            "stored_name": self.stored_name,
            "storage_path": self.storage_path,
            "file_size": self.file_size,
            "mime_type": self.mime_type,
            "is_zip": self.is_zip,
            "file_count": self.file_count,
            "folder_name": self.folder_name,
            "uploaded_at": self.uploaded_at,
            "expires_at": self.expires_at,
            "deleted_at": self.deleted_at,
            "status": self.status.value if isinstance(self.status, CloudFileStatus) else str(self.status),
            "sha256": self.sha256,
        }
        if self.id:
            d["id"] = self.id
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CloudFile":
        """Deserializes PostgREST JSON dictionary to CloudFile object."""
        status_val = data.get("status", "ACTIVE")
        status_enum = CloudFileStatus.from_str(status_val)

        file_obj = cls(
            id=str(data.get("id", "")),
            user_id=str(data.get("user_id", "")),
            original_name=data.get("original_name", "unnamed"),
            stored_name=data.get("stored_name", "unnamed"),
            storage_path=data.get("storage_path", ""),
            file_size=int(data.get("file_size", 0)),
            mime_type=data.get("mime_type", "application/octet-stream"),
            is_zip=bool(data.get("is_zip", False)),
            file_count=int(data.get("file_count", 1)),
            folder_name=data.get("folder_name"),
            uploaded_at=data.get("uploaded_at", ""),
            expires_at=data.get("expires_at", ""),
            deleted_at=data.get("deleted_at"),
            status=status_enum,
            sha256=data.get("sha256"),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )

        if file_obj.status == CloudFileStatus.ACTIVE and not file_obj.deleted_at:
            if file_obj.is_expired:
                file_obj.status = CloudFileStatus.EXPIRED
            elif file_obj.hours_until_expiration <= 24.0:
                file_obj.status = CloudFileStatus.EXPIRING_SOON

        return file_obj




@dataclass
class PricingQuote:
    """Server-side Pricing Calculation Breakdown."""
    days: int
    base_price: float
    extension_price: float
    total_price: float
    currency: str
    expires_at: str
    max_allowed_days: int = 30


@dataclass
class ZipProgressInfo:
    """Progress snapshot for background folder ZIP creation."""
    current_file: str
    files_processed: int
    total_files: int
    bytes_processed: int
    total_bytes: int
    percent: float


@dataclass
class UploadProgressInfo:
    """Progress snapshot for cloud file upload."""
    bytes_sent: int
    total_bytes: int
    percent: float
    speed_bps: float = 0.0
