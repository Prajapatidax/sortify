"""
Sortify v3.0.0 - Cloud Configuration & Secure Environment Loader
Loads Supabase URL, keys, Razorpay credentials, and storage limit constants.
Email verification and authentication are handled entirely by Supabase Auth.
Maintains strict separation between public browser configuration and private backend-only secrets.
"""

import os
import re
from pathlib import Path
from typing import Optional, Dict, Any
from config import BASE_DIR

# Candidate paths for .env (checks web/.env first, then root .env)
ENV_CANDIDATE_PATHS = [
    BASE_DIR / "web" / ".env",
    BASE_DIR / ".env"
]


def normalize_supabase_url(raw_url: str) -> str:
    """
    Intelligently normalizes Supabase URL from various user input formats:
    - postgresql://postgres:pass@db.ref.supabase.co:5432/postgres -> https://ref.supabase.co
    - db.ref.supabase.co -> https://ref.supabase.co
    - ref.supabase.co -> https://ref.supabase.co
    - ref (20-char project id) -> https://ref.supabase.co
    - https://ref.supabase.co/ -> https://ref.supabase.co
    """
    if not raw_url:
        return ""

    url = raw_url.strip().strip("'\"")

    # Check for postgres URI or db.<ref>.supabase.co or <ref>.supabase.co
    db_match = re.search(r'(?:db\.)?([a-z0-9_-]+)\.supabase\.co', url, re.IGNORECASE)
    if db_match:
        ref = db_match.group(1)
        if ref.lower() == "db":
            sub_match = re.search(r'db\.([a-z0-9_-]+)\.supabase\.co', url, re.IGNORECASE)
            if sub_match:
                ref = sub_match.group(1)
        return f"https://{ref}.supabase.co"

    # If user provided raw project ref
    if re.match(r'^[a-z0-9_-]{15,30}$', url, re.IGNORECASE):
        return f"https://{url}.supabase.co"

    if not url.startswith("http://") and not url.startswith("https://"):
        url = f"https://{url}"

    return url.rstrip("/")


def mask_secret(value: Optional[str], show_prefix: int = 4) -> str:
    """Masks sensitive strings for safe logging (e.g., rzp_**** or ********)."""
    if not value:
        return "<NOT_SET>"
    if len(value) <= show_prefix:
        return "*" * len(value)
    return value[:show_prefix] + "*" * (len(value) - show_prefix)


def _load_env_file():
    """Loads environment variables from web/.env or root .env."""
    for env_path in ENV_CANDIDATE_PATHS:
        if env_path.exists():
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith("#") or "=" not in line:
                            continue
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip("'\"")
                        if k and k not in os.environ:
                            os.environ[k] = v
            except Exception:
                pass


_load_env_file()


class CloudConfig:
    """Centralized configuration for Sortify Cloud & Razorpay features."""

    # =========================================================================
    # PUBLIC CONFIGURATION (Safe to send to browser client)
    # =========================================================================
    SUPABASE_URL: str = normalize_supabase_url(os.getenv("SUPABASE_URL", ""))
    SUPABASE_ANON_KEY: str = os.getenv("SUPABASE_ANON_KEY", "")
    STORAGE_BUCKET: str = os.getenv("SUPABASE_STORAGE_BUCKET", "sortify-files")
    RAZORPAY_KEY_ID: str = os.getenv("RAZORPAY_KEY_ID", "rzp_test_sortify_default")
    GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "")

    MAX_UPLOAD_SIZE_BYTES: int = int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(5 * 1024 * 1024 * 1024)))
    MAX_STORAGE_DAYS: int = int(os.getenv("MAX_STORAGE_DAYS", "30"))
    BASE_PRICE_INR: float = float(os.getenv("BASE_PRICE_INR", "19.0"))
    DAILY_EXTENSION_PERCENTAGE: float = float(os.getenv("DAILY_EXTENSION_PERCENTAGE", "0.05"))
    BACKEND_SERVICE_URL: Optional[str] = os.getenv("BACKEND_SERVICE_URL", None)

    # Standard Binary Storage Unit: 1 GB = 1,073,741,824 bytes (1 GiB)
    STORAGE_PLANS: list = [
        {
            "id": "1gb",
            "name": "Starter Plan",
            "capacity_gb": 1,
            "capacity_bytes": 1 * 1024 * 1024 * 1024,
            "price_inr": 19,
            "currency": "INR",
            "retention_days": 30,
            "badge": "Mini"
        },
        {
            "id": "2gb",
            "name": "Standard Plan",
            "capacity_gb": 2,
            "capacity_bytes": 2 * 1024 * 1024 * 1024,
            "price_inr": 29,
            "currency": "INR",
            "retention_days": 30,
            "badge": "Popular"
        },
        {
            "id": "5gb",
            "name": "Plus Plan",
            "capacity_gb": 5,
            "capacity_bytes": 5 * 1024 * 1024 * 1024,
            "price_inr": 69,
            "currency": "INR",
            "retention_days": 30,
            "badge": "Most Popular"
        },
        {
            "id": "15gb",
            "name": "Pro Plan",
            "capacity_gb": 15,
            "capacity_bytes": 15 * 1024 * 1024 * 1024,
            "price_inr": 149,
            "currency": "INR",
            "retention_days": 30,
            "badge": "Best Value"
        },
        {
            "id": "35gb",
            "name": "Studio Plan",
            "capacity_gb": 35,
            "capacity_bytes": 35 * 1024 * 1024 * 1024,
            "price_inr": 249,
            "currency": "INR",
            "retention_days": 30,
            "badge": "Heavy Duty"
        },
        {
            "id": "75gb",
            "name": "Enterprise Plan",
            "capacity_gb": 75,
            "capacity_bytes": 75 * 1024 * 1024 * 1024,
            "price_inr": 399,
            "currency": "INR",
            "retention_days": 30,
            "badge": "Max Capacity"
        }
    ]

    # =========================================================================
    # PRIVATE BACKEND-ONLY SECRETS (NEVER expose to browser JS or desktop app)
    # =========================================================================
    SUPABASE_SERVICE_ROLE_KEY: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    RAZORPAY_KEY_SECRET: str = os.getenv("RAZORPAY_KEY_SECRET", "sortify_razorpay_secret_test_key")

    @classmethod
    def is_configured(cls) -> bool:
        """Returns True if minimum Supabase configuration is set."""
        return bool(cls.SUPABASE_URL and cls.SUPABASE_ANON_KEY and not cls.SUPABASE_URL.startswith("https://your-project"))

    @classmethod
    def get_storage_plans(cls) -> list:
        """Returns the list of all available storage pricing tiers."""
        return cls.STORAGE_PLANS

    @classmethod
    def get_plan_by_id(cls, plan_id: str) -> Optional[dict]:
        """Retrieves plan dictionary by plan identifier."""
        if not plan_id:
            return None
        clean_id = plan_id.strip().lower()
        for plan in cls.STORAGE_PLANS:
            if plan["id"].lower() == clean_id:
                return plan
        return None

    @classmethod
    def get_recommended_plan(cls, file_size_bytes: int) -> dict:
        """Determines the most cost-effective tier capable of holding the given file size."""
        if file_size_bytes <= 0:
            return cls.STORAGE_PLANS[0]
        for plan in cls.STORAGE_PLANS:
            if file_size_bytes <= plan["capacity_bytes"]:
                return plan
        # If larger than largest tier, return largest tier
        return cls.STORAGE_PLANS[-1]

    @classmethod
    def get_public_config(cls) -> Dict[str, Any]:
        """
        Returns ONLY public parameters intended for browser frontend.
        Strictly excludes any private backend secrets.
        """
        return {
            "supabase_url": cls.SUPABASE_URL,
            "supabase_anon_key": cls.SUPABASE_ANON_KEY,
            "storage_bucket": cls.STORAGE_BUCKET,
            "razorpay_key_id": cls.RAZORPAY_KEY_ID,
            "google_client_id": cls.GOOGLE_CLIENT_ID,
            "base_price_inr": cls.BASE_PRICE_INR,
            "daily_extension_rate": cls.DAILY_EXTENSION_PERCENTAGE,
            "max_storage_days": cls.MAX_STORAGE_DAYS,
            "storage_plans": cls.STORAGE_PLANS
        }

    @classmethod
    def get_masked_diagnostics(cls) -> Dict[str, str]:
        """Returns safe masked summary for diagnostic logging without leaking secrets."""
        return {
            "SUPABASE_URL": cls.SUPABASE_URL or "<NOT_CONFIGURED>",
            "SUPABASE_ANON_KEY": mask_secret(cls.SUPABASE_ANON_KEY, 8),
            "SUPABASE_SERVICE_ROLE_KEY": mask_secret(cls.SUPABASE_SERVICE_ROLE_KEY, 4),
            "RAZORPAY_KEY_ID": mask_secret(cls.RAZORPAY_KEY_ID, 8),
            "RAZORPAY_KEY_SECRET": mask_secret(cls.RAZORPAY_KEY_SECRET, 4)
        }

    @classmethod
    def reload(cls):
        """Reloads settings from .env file."""
        _load_env_file()
        cls.SUPABASE_URL = normalize_supabase_url(os.getenv("SUPABASE_URL", ""))
        cls.SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")
        cls.STORAGE_BUCKET = os.getenv("SUPABASE_STORAGE_BUCKET", "sortify-files")
        cls.RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID", "rzp_test_sortify_default")
        cls.RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET", "sortify_razorpay_secret_test_key")
        cls.SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        cls.MAX_UPLOAD_SIZE_BYTES = int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(50 * 1024 * 1024 * 1024)))
        cls.MAX_STORAGE_DAYS = int(os.getenv("MAX_STORAGE_DAYS", "30"))
        cls.BASE_PRICE_INR = float(os.getenv("BASE_PRICE_INR", "100.0"))
        cls.DAILY_EXTENSION_PERCENTAGE = float(os.getenv("DAILY_EXTENSION_PERCENTAGE", "0.10"))
        cls.BACKEND_SERVICE_URL = os.getenv("BACKEND_SERVICE_URL", None)
