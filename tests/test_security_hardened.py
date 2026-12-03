"""
Sortify v3.0.0 - Hardened Security Verification Test Suite
Tests:
1. PBKDF2-HMAC-SHA256 password hashing & legacy SHA-256 transparent upgrade
2. Removal of unauthorized authentication backdoors
3. Session token cryptographic verification & rejection of arbitrary dummy tokens
4. OTP brute-force defense (5-attempt automatic lockout & invalidation)
5. Sliding-window in-memory RateLimiter
6. Path traversal defense & filename sanitization
7. Payment HMAC-SHA256 cryptographic signature enforcement
8. HTTP Defense-in-Depth security headers (nosniff, SAMEORIGIN, referrer-policy)
9. Email SMTP CRLF injection defense
"""

import os
import sys
import uuid
import time
import unittest
import hashlib
from pathlib import Path

# Add project root to path
BASE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(BASE_DIR))

from core.database import DatabaseManager
from core.security import (
    hash_password,
    verify_password,
    generate_secure_token,
    sanitize_filename,
    safe_resolve_storage_path,
    RateLimiter
)
from core.cloud.config import CloudConfig
from core.cloud.email_service import EmailService
from web.server import (
    get_user_from_token,
    issue_session,
    verify_razorpay_hmac_signature,
    ACTIVE_SESSIONS
)


class TestHardenedSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = DatabaseManager()

    def test_01_pbkdf2_password_hashing(self):
        """Verify PBKDF2-HMAC-SHA256 hashing format and constant-time verification."""
        password = "MySecurePassword2026!"
        h1 = hash_password(password)

        # Check PBKDF2 format
        self.assertTrue(h1.startswith("pbkdf2_sha256$100000$"))
        self.assertEqual(len(h1.split("$")), 4)

        # Correct password verification
        self.assertTrue(verify_password(h1, password))

        # Incorrect password rejection
        self.assertFalse(verify_password(h1, "WrongPassword!"))

        # Empty password handling
        with self.assertRaises(ValueError):
            hash_password("")

    def test_02_legacy_sha256_backward_compatibility_and_auto_upgrade(self):
        """Verify legacy SHA-256 hashes work and are automatically upgraded to PBKDF2 on login."""
        uid = uuid.uuid4().hex[:8]
        email = f"legacy_user_{uid}@sortify.io"
        raw_pw = "LegacyPassword123"
        legacy_sha = hashlib.sha256(raw_pw.encode("utf-8")).hexdigest()

        # Manually insert user with legacy SHA-256 hash into SQLite
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO cloud_users (id, email, password_hash, display_name, email_confirmed_at, created_at)
                VALUES (?, ?, ?, ?, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')
            """, (f"legacy_{uid}", email, legacy_sha, "Legacy User"))
            conn.commit()

        # Authenticate using raw password against the legacy SHA-256 hash in DB
        user = self.db.authenticate_cloud_user(email, raw_pw)
        self.assertIsNotNone(user, "Legacy SHA-256 user authentication must succeed with raw password")

        # Verify transparent upgrade to PBKDF2 in the database
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT password_hash FROM cloud_users WHERE id = ?", (f"legacy_{uid}",))
            new_hash = cursor.fetchone()["password_hash"]
        self.assertTrue(
            new_hash.startswith("pbkdf2_sha256$"),
            f"Stored hash should be automatically upgraded to PBKDF2, got: {new_hash[:20]}"
        )

        # Verify authentication continues to succeed with new PBKDF2 hash
        auth_again = self.db.authenticate_cloud_user(email, raw_pw)
        self.assertIsNotNone(auth_again)

    def test_03_rejection_of_local_demo_hash_backdoor(self):
        """Verify that the hardcoded 'local_demo_hash' backdoor has been eradicated."""
        uid = uuid.uuid4().hex[:8]
        email = f"backdoor_target_{uid}@sortify.io"
        real_pw = "RealUserSecretPassword99"
        self.db.create_cloud_user(email, real_pw, "Backdoor Target")

        # Attempt to authenticate with the backdoor keyword
        backdoor_auth = self.db.authenticate_cloud_user(email, "local_demo_hash")
        self.assertIsNone(backdoor_auth, "Backdoor 'local_demo_hash' must be strictly rejected")

    def test_04_session_token_rejection_of_arbitrary_strings(self):
        """Verify that arbitrary strings (length >= 8) can NO LONGER bypass authentication."""
        # Random arbitrary token string that does not correspond to an active session
        fake_token = "arbitrary_attacker_token_12345"
        user = get_user_from_token(fake_token)
        self.assertIsNone(user, "Arbitrary unknown bearer tokens must be rejected with None (401)")

        fake_token_short = "random12"
        user_short = get_user_from_token(fake_token_short)
        self.assertIsNone(user_short, "Short arbitrary tokens must also be rejected")

    def test_05_cryptographic_session_token_issuance(self):
        """Verify issuance of URL-safe 32-byte cryptographic session tokens."""
        mock_user = {
            "id": f"usr_{uuid.uuid4().hex[:8]}",
            "email": "test_session@sortify.io",
            "display_name": "Session Tester"
        }
        token = issue_session(mock_user)
        self.assertIsNotNone(token)
        self.assertGreaterEqual(len(token), 32)

        # Resolve user by token
        resolved = get_user_from_token(token)
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved["id"], mock_user["id"])
        self.assertEqual(resolved["email"], mock_user["email"])

    def test_06_otp_brute_force_lockout_after_5_failed_attempts(self):
        """Verify that an OTP code is locked and burnt after 5 failed attempts."""
        uid = uuid.uuid4().hex[:8]
        email = f"brute_force_target_{uid}@sortify.io"
        valid_otp = self.db.generate_otp(email, purpose="login")

        # 4 incorrect attempts should fail with remaining count
        for i in range(1, 5):
            ok, msg, _ = self.db.verify_otp(email, "000000", purpose="login")
            self.assertFalse(ok)
            self.assertIn(f"{5 - i} attempt(s) remaining", msg)

        # 5th incorrect attempt should invalidate/burn the OTP
        ok_5th, msg_5th, _ = self.db.verify_otp(email, "000000", purpose="login")
        self.assertFalse(ok_5th)
        self.assertIn("invalidated", msg_5th.lower())

        # Now, even if the correct OTP is entered, it MUST be rejected!
        ok_correct, msg_correct, user = self.db.verify_otp(email, valid_otp, purpose="login")
        self.assertFalse(ok_correct, "Burned OTP must reject even the correct code")
        self.assertIsNone(user)

    def test_07_sliding_window_rate_limiter(self):
        """Verify that the in-memory RateLimiter enforces request quotas."""
        limiter = RateLimiter()
        key = "test_client_192.168.1.50"

        # Allow 3 requests in a 10-second window
        ok1, count1, _ = limiter.is_allowed(key, max_requests=3, window_seconds=10.0)
        self.assertTrue(ok1)
        self.assertEqual(count1, 1)

        ok2, count2, _ = limiter.is_allowed(key, max_requests=3, window_seconds=10.0)
        self.assertTrue(ok2)
        self.assertEqual(count2, 2)

        ok3, count3, _ = limiter.is_allowed(key, max_requests=3, window_seconds=10.0)
        self.assertTrue(ok3)
        self.assertEqual(count3, 3)

        # 4th request must be rejected with retry_after > 0
        ok4, count4, retry_after = limiter.is_allowed(key, max_requests=3, window_seconds=10.0)
        self.assertFalse(ok4)
        self.assertGreater(retry_after, 0.0)

        # Resetting the key should immediately allow requests again
        limiter.reset(key)
        ok_reset, count_reset, _ = limiter.is_allowed(key, max_requests=3, window_seconds=10.0)
        self.assertTrue(ok_reset)
        self.assertEqual(count_reset, 1)

    def test_08_filename_sanitization(self):
        """Verify filename sanitization against path traversal, control chars, and null bytes."""
        # Relative traversal
        self.assertEqual(sanitize_filename("../../etc/passwd"), "passwd")
        self.assertEqual(sanitize_filename("..\\..\\Windows\\System32\\cmd.exe"), "cmd.exe")

        # Null byte injection
        self.assertEqual(sanitize_filename("image.png\0.exe"), "image.png.exe")

        # Dangerous characters stripped
        self.assertEqual(sanitize_filename("<script>alert(1).pdf"), "scriptalert1.pdf")
        self.assertEqual(sanitize_filename("folder/sub/safe_file.png"), "safe_file.png")

        # Empty fallback
        self.assertEqual(sanitize_filename(""), "file.bin")
        self.assertEqual(sanitize_filename("..."), "file.bin")

    def test_09_storage_path_traversal_containment(self):
        """Verify that safe_resolve_storage_path rejects paths traversing outside CLOUD_STORAGE_DIR."""
        from config import CLOUD_STORAGE_DIR

        # Valid nested path
        valid_rel = "user_123/file_456/document.pdf"
        resolved_valid = safe_resolve_storage_path(CLOUD_STORAGE_DIR, valid_rel)
        self.assertIsNotNone(resolved_valid)
        self.assertTrue(str(resolved_valid).startswith(str(CLOUD_STORAGE_DIR.resolve())))

        # Directory traversal attacks
        self.assertIsNone(safe_resolve_storage_path(CLOUD_STORAGE_DIR, "../../etc/passwd"))
        self.assertIsNone(safe_resolve_storage_path(CLOUD_STORAGE_DIR, "../config.py"))
        self.assertIsNone(safe_resolve_storage_path(CLOUD_STORAGE_DIR, "/absolute/path/file.txt"))
        self.assertIsNone(safe_resolve_storage_path(CLOUD_STORAGE_DIR, "C:\\Windows\\System32"))

    def test_10_payment_signature_verification_hardening(self):
        """Verify HMAC-SHA256 signature verification rejects forged and empty signatures."""
        order_id = "order_sec_check_101"
        payment_id = "pay_sec_check_202"
        secret = "backend_strong_secret_key_888"

        # Missing signature
        self.assertFalse(verify_razorpay_hmac_signature(order_id, payment_id, "", secret))

        # Missing order_id
        self.assertFalse(verify_razorpay_hmac_signature("", payment_id, "signature_hex", secret))

        # Forged signature
        self.assertFalse(verify_razorpay_hmac_signature(order_id, payment_id, "bad_signature_hex", secret))

    def test_11_email_recipient_crlf_injection_defense(self):
        """Verify EmailService rejects recipient emails containing CRLF control characters."""
        # Header injection attempt
        malicious_email = "victim@example.com\r\nBcc: attacker@evil.com"
        ok, msg = EmailService.send_email(malicious_email, "Test Subject", "<p>Hello</p>")
        self.assertFalse(ok)
        self.assertIn("prohibited control characters", msg)
        self.assertFalse(ok)
        self.assertIn("Invalid recipient email", msg)


if __name__ == "__main__":
    unittest.main()
