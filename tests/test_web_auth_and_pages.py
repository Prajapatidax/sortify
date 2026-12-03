"""
Sortify v3.0.0 - Web Authentication, Legal Pages & Email Service Test Suite
Validates:
- Custom 404 Error Page serving
- Legal & Policy Page endpoints (/privacy, /terms, /refund, /verify, /reset-password)
- Local Authentication (Sign Up, Sign In, Sign Out)
- Continue with Google OAuth handling
- 6-Digit Email OTP generation and verification
- Password reset token verification
- Email confirmation token verification
- Google SMTP EmailService dispatch and template rendering
"""

import sys
import uuid
import unittest
import hashlib
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from core.database import DatabaseManager
from core.cloud.email_service import EmailService


class TestWebAuthAndPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = DatabaseManager()

    def test_01_user_registration_and_duplicate_rejection(self):
        """Verify user registration and rejection of duplicate emails."""
        uid = uuid.uuid4().hex[:8]
        email = f"test_user_signup_{uid}@sortify.io"
        pw_hash = hashlib.sha256("SecretPassword123".encode("utf-8")).hexdigest()

        # First registration should succeed
        ok, user, err = self.db.create_cloud_user(email, pw_hash, "Test User")
        self.assertTrue(ok)
        self.assertIsNotNone(user)
        self.assertEqual(user["email"], email)

        # Duplicate registration with same email should fail
        ok2, user2, err2 = self.db.create_cloud_user(email, pw_hash, "Duplicate User")
        self.assertFalse(ok2)
        self.assertIn("already exists", err2.lower())

    def test_02_password_authentication(self):
        """Verify password matching and rejection of wrong password."""
        uid = uuid.uuid4().hex[:8]
        email = f"test_user_auth_{uid}@sortify.io"
        correct_pw_hash = hashlib.sha256("CorrectPassword88".encode("utf-8")).hexdigest()
        wrong_pw_hash = hashlib.sha256("WrongPassword99".encode("utf-8")).hexdigest()

        self.db.create_cloud_user(email, correct_pw_hash, "Auth Tester")

        # Correct password
        user = self.db.authenticate_cloud_user(email, correct_pw_hash)
        self.assertIsNotNone(user)
        self.assertEqual(user["email"], email)

        # Wrong password
        failed_user = self.db.authenticate_cloud_user(email, wrong_pw_hash)
        self.assertIsNone(failed_user)

    def test_03_google_oauth_user_creation(self):
        """Verify 'Continue with Google' user auto-provisioning and verified status."""
        uid = uuid.uuid4().hex[:8]
        email = f"google_user_{uid}@gmail.com"
        user = self.db.create_or_get_google_user(email, "Google Tester")
        self.assertIsNotNone(user)
        self.assertEqual(user["email"], email)
        # Google authenticated users should have verified email
        self.assertIsNotNone(user.get("email_confirmed_at"))

    def test_04_email_otp_flow(self):
        """Verify 6-digit OTP code generation, validation, and single-use expiry."""
        uid = uuid.uuid4().hex[:8]
        email = f"otp_user_{uid}@sortify.io"
        otp = self.db.generate_otp(email, purpose="login")
        self.assertEqual(len(otp), 6)
        self.assertTrue(otp.isdigit())

        # Wrong OTP should fail
        ok_wrong, msg_wrong, _ = self.db.verify_otp(email, "000000", purpose="login")
        self.assertFalse(ok_wrong)

        # Valid OTP should succeed
        ok, msg, user = self.db.verify_otp(email, otp, purpose="login")
        self.assertTrue(ok)
        self.assertIsNotNone(user)
        self.assertEqual(user["email"], email)

        # Re-using the same OTP should fail (single-use guarantee)
        ok_reuse, _, _ = self.db.verify_otp(email, otp, purpose="login")
        self.assertFalse(ok_reuse)

    def test_05_password_reset_token_flow(self):
        """Verify password reset token generation, password updating, and token retirement."""
        uid = uuid.uuid4().hex[:8]
        email = f"reset_user_{uid}@sortify.io"
        old_pw_hash = hashlib.sha256("OldPassword123".encode("utf-8")).hexdigest()
        new_pw_hash = hashlib.sha256("NewSuperSecurePassword456".encode("utf-8")).hexdigest()

        self.db.create_cloud_user(email, old_pw_hash, "Reset User")

        reset_info = self.db.create_password_reset_token(email)
        self.assertIsNotNone(reset_info)
        token = reset_info["token"]
        self.assertTrue(len(token) > 10)

        # Reset password
        ok, msg = self.db.verify_and_reset_password(token, new_pw_hash)
        self.assertTrue(ok)

        # Verify old password no longer works
        old_auth = self.db.authenticate_cloud_user(email, old_pw_hash)
        self.assertIsNone(old_auth)

        # Verify new password works cleanly
        new_auth = self.db.authenticate_cloud_user(email, new_pw_hash)
        self.assertIsNotNone(new_auth)

        # Re-using the reset token must be blocked
        ok_reuse, _ = self.db.verify_and_reset_password(token, new_pw_hash)
        self.assertFalse(ok_reuse)

    def test_06_email_verification_token_flow(self):
        """Verify email verification token marking account confirmed."""
        uid = uuid.uuid4().hex[:8]
        email = f"verify_user_{uid}@sortify.io"
        pw_hash = hashlib.sha256("Password123".encode("utf-8")).hexdigest()

        ok_create, user, _ = self.db.create_cloud_user(email, pw_hash, "Unverified User")
        self.assertTrue(ok_create)
        self.assertIsNotNone(user)
        self.assertIsNone(user.get("email_confirmed_at"))

        token = self.db.create_email_verification_token(user["id"], email)
        self.assertTrue(len(token) > 10)

        ok, msg, confirmed_user = self.db.verify_email_token(token)
        self.assertTrue(ok)
        self.assertIsNotNone(confirmed_user.get("email_confirmed_at"))

    def test_07_email_service_templates_and_dispatch(self):
        """Verify EmailService renders all Google One email templates without error."""
        # 1. Verification email
        ok1, msg1 = EmailService.send_verification_email("tester@example.com", "token123", "654321")
        self.assertTrue(ok1)

        # 2. Login OTP email
        ok2, msg2 = EmailService.send_login_otp_email("tester@example.com", "123456")
        self.assertTrue(ok2)

        # 3. Password reset email
        ok3, msg3 = EmailService.send_password_reset_email("tester@example.com", "token456", "987654")
        self.assertTrue(ok3)

    def test_08_static_pages_exist(self):
        """Verify all requested HTML pages exist in web/public with proper Google One tokens."""
        public_dir = Path(__file__).parent.parent / "web" / "public"
        required_pages = [
            "404.html",
            "privacy.html",
            "terms.html",
            "refund.html",
            "verify.html",
            "reset-password.html",
            "pricing.html",
            "login.html",
            "signup.html",
            "forgot-password.html",
            "index.html",
            "styles.css",
            "app.js"
        ]
        for page_name in required_pages:
            file_path = public_dir / page_name
            self.assertTrue(file_path.exists(), f"Missing required web page: {page_name}")
            content = file_path.read_text(encoding="utf-8")
            if page_name.endswith(".html"):
                self.assertIn("google-accent-bar", content, f"{page_name} is missing signature Google accent bar")
                self.assertIn("SORTIFY", content, f"{page_name} is missing brand header")

    def test_09_auth_pages_elements(self):
        """Verify the dedicated auth pages contain proper inputs, action buttons, and links."""
        public_dir = Path(__file__).parent.parent / "web" / "public"

        # 1. Login page checks
        login_content = (public_dir / "login.html").read_text(encoding="utf-8")
        self.assertIn('id="loginEmail"', login_content)
        self.assertIn('id="loginPassword"', login_content)
        self.assertIn('id="btnGoogleSignIn"', login_content)
        self.assertIn('href="/forgot-password"', login_content)
        self.assertIn('href="/signup"', login_content)

        # 2. Signup page checks
        signup_content = (public_dir / "signup.html").read_text(encoding="utf-8")
        self.assertIn('id="regName"', signup_content)
        self.assertIn('id="regEmail"', signup_content)
        self.assertIn('id="regPassword"', signup_content)
        self.assertIn('id="regConfirmPassword"', signup_content)
        self.assertIn('id="btnGoogleSignUp"', signup_content)
        self.assertIn('href="/login"', signup_content)

        # 3. Forgot Password page checks
        forgot_content = (public_dir / "forgot-password.html").read_text(encoding="utf-8")
        self.assertIn('id="forgotEmail"', forgot_content)
        self.assertIn('id="btnSubmitForgot"', forgot_content)
        self.assertIn('href="/reset-password', forgot_content)

        # 4. Reset Password page checks
        reset_content = (public_dir / "reset-password.html").read_text(encoding="utf-8")
        self.assertIn('id="newPassword"', reset_content)
        self.assertIn('id="confirmPassword"', reset_content)
        self.assertIn('id="btnSubmitReset"', reset_content)

        # 5. OTP / Verification page checks
        verify_content = (public_dir / "verify.html").read_text(encoding="utf-8")
        self.assertIn('id="otpEmailInput"', verify_content)
        self.assertIn('id="otpCodeInput"', verify_content)
        self.assertIn('id="btnSubmitOtp"', verify_content)
        self.assertIn('id="btnResendOtp"', verify_content)


if __name__ == "__main__":
    unittest.main()
