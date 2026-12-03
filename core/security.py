"""
Sortify v3.0.0 - Core Security & Hardening Infrastructure
Provides centralized cryptographic utilities, secure password hashing (PBKDF2-HMAC-SHA256),
timing-attack resistant token verification, rate limiting, and path traversal defenses.
"""

import os
import re
import time
import hmac
import hashlib
import secrets
import threading
from pathlib import Path, PurePath
from typing import Optional, Tuple, Dict, List, Any


# ==============================================================================
# Cryptographic Password Hashing (PBKDF2-HMAC-SHA256 + Legacy Support)
# ==============================================================================

PBKDF2_ITERATIONS = 100_000
PBKDF2_ALGORITHM = "sha256"


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """
    Computes a cryptographic hash using PBKDF2-HMAC-SHA256 with 100,000 iterations.
    Format: pbkdf2_sha256$<iterations>$<hex_salt>$<hex_hash>
    """
    if not password:
        raise ValueError("Password cannot be empty")
    
    salt_hex = salt or secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt_hex.encode("utf-8"),
        PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt_hex}${key.hex()}"


def verify_password(stored_hash: str, candidate_password_or_hash: str) -> bool:
    """
    Constant-time comparison for password verification.
    Supports modern PBKDF2 hashes and legacy SHA-256 for backward compatibility.
    """
    if not stored_hash or not candidate_password_or_hash:
        return False

    # 1. Modern PBKDF2-HMAC-SHA256 format
    if stored_hash.startswith("pbkdf2_sha256$"):
        try:
            parts = stored_hash.split("$")
            if len(parts) == 4:
                _, iters_str, salt_hex, expected_hex = parts
                iters = int(iters_str)
                derived = hashlib.pbkdf2_hmac(
                    PBKDF2_ALGORITHM,
                    candidate_password_or_hash.encode("utf-8"),
                    salt_hex.encode("utf-8"),
                    iters
                ).hex()
                return hmac.compare_digest(derived, expected_hex)
        except Exception:
            return False

    # 2. Legacy single-round SHA-256 (64 hex characters)
    # Check if candidate is raw password or pre-hashed SHA-256
    candidate_legacy_hash = hashlib.sha256(candidate_password_or_hash.encode("utf-8")).hexdigest()
    if hmac.compare_digest(stored_hash, candidate_password_or_hash):
        return True
    if hmac.compare_digest(stored_hash, candidate_legacy_hash):
        return True

    return False


def generate_secure_token(nbytes: int = 32) -> str:
    """Generates a cryptographically random, URL-safe session or security token."""
    return secrets.token_urlsafe(nbytes)


# ==============================================================================
# Path Traversal & Filename Sanitization
# ==============================================================================

def sanitize_filename(filename: str, fallback: str = "file.bin") -> str:
    """
    Strips directory separators, relative traversal sequences, and control characters.
    Guarantees the returned name is a safe single file name.
    """
    if not filename:
        return fallback

    # Extract pure file name component across Unix and Windows separators
    clean_name = str(filename).replace("\\", "/").split("/")[-1]

    # Remove any null bytes
    clean_name = clean_name.replace("\0", "")

    # Retain only alphanumeric, dots, dashes, underscores, and spaces
    filtered = "".join(c for c in clean_name if c.isalnum() or c in "._- ")
    filtered = filtered.strip(". ")  # Strip leading/trailing dots and spaces

    return filtered or fallback


def safe_resolve_storage_path(base_dir: Path, relative_path: str) -> Optional[Path]:
    """
    Validates that resolving relative_path against base_dir stays strictly inside base_dir.
    Guards against directory traversal (e.g., ../../etc/passwd or absolute paths).
    """
    if not relative_path:
        return None

    # Disallow explicit traversal indicators
    if ".." in relative_path or relative_path.startswith("/") or relative_path.startswith("\\"):
        return None

    try:
        clean = relative_path.lstrip("/\\")
        base = base_dir.resolve()
        target = (base / clean).resolve()

        # Check containment
        target.relative_to(base)
        return target
    except (ValueError, Exception):
        return None


# ==============================================================================
# In-Memory Sliding Window Rate Limiter
# ==============================================================================

class RateLimiter:
    """
    Thread-safe in-memory rate limiter using sliding timestamp windows.
    Protects sensitive endpoints (OTP sending, OTP verification, password reset, login)
    against high-volume brute force and DoS attacks.
    """

    def __init__(self):
        self._lock = threading.RLock()
        # { key: [timestamp1, timestamp2, ...] }
        self._records: Dict[str, List[float]] = {}
        self._last_cleanup = time.time()

    def is_allowed(self, key: str, max_requests: int, window_seconds: float) -> Tuple[bool, int, float]:
        """
        Determines whether a request is allowed under the rate limit.
        Returns: (allowed: bool, current_count: int, retry_after_seconds: float)
        """
        now = time.time()
        with self._lock:
            # Periodic cleanup of expired records every 60 seconds
            if now - self._last_cleanup > 60:
                self._cleanup(now)

            timestamps = self._records.get(key, [])
            # Filter timestamps within current sliding window
            cutoff = now - window_seconds
            timestamps = [ts for ts in timestamps if ts > cutoff]

            if len(timestamps) >= max_requests:
                # Calculate remaining time until the oldest request in the window expires
                oldest = timestamps[0]
                retry_after = max(1.0, round((oldest + window_seconds) - now, 1))
                self._records[key] = timestamps
                return False, len(timestamps), retry_after

            # Allow request and record timestamp
            timestamps.append(now)
            self._records[key] = timestamps
            return True, len(timestamps), 0.0

    def reset(self, key: str):
        """Clears rate limit record for a specific key (e.g. upon successful authentication)."""
        with self._lock:
            self._records.pop(key, None)

    def _cleanup(self, now: float):
        """Purges keys older than 1 hour to prevent memory leaks."""
        self._last_cleanup = now
        cutoff = now - 3600
        keys_to_delete = []
        for key, timestamps in self._records.items():
            valid_ts = [ts for ts in timestamps if ts > cutoff]
            if not valid_ts:
                keys_to_delete.append(key)
            else:
                self._records[key] = valid_ts
        for k in keys_to_delete:
            del self._records[k]


# Global rate limiter instance
GLOBAL_RATE_LIMITER = RateLimiter()
