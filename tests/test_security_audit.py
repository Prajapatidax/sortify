"""
Sortify v3.0.0 - Comprehensive Cloud & Credential Security Audit Test Suite
Verifies strict isolation of backend secrets (Razorpay Secret, Supabase Service Role Key).
Audits frontend assets, API public configurations, log masking, .gitignore rules, and desktop views.
"""

import os
import sys
import unittest
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(BASE_DIR))

from core.cloud.config import CloudConfig, mask_secret


class TestSecurityAudit(unittest.TestCase):

    def test_01_public_api_config_whitelist(self):
        """Verify that GET /api/config returns ONLY safe public parameters."""
        public_config = CloudConfig.get_public_config()
        
        # Allowed Whitelist
        allowed_keys = {
            "supabase_url",
            "supabase_anon_key",
            "storage_bucket",
            "razorpay_key_id",
            "google_client_id",
            "base_price_inr",
            "daily_extension_rate",
            "max_storage_days",
            "storage_plans"
        }

        # Assert no unexpected keys exist
        self.assertEqual(set(public_config.keys()), allowed_keys)

        # Assert private secrets are NEVER present
        forbidden_substrings = ["secret", "service_role", "password", "smtp", "private"]
        for k in public_config.keys():
            for forbidden in forbidden_substrings:
                self.assertNotIn(forbidden, k.lower(), f"Forbidden security key '{k}' found in public config!")

    def test_02_secret_masking_utility(self):
        """Verify that secret masking prevents credential leakage in logs."""
        # Standard prefix masking
        masked_rzp = mask_secret("rzp_test_1234567890", 8)
        self.assertTrue(masked_rzp.startswith("rzp_test"))
        self.assertTrue(masked_rzp.endswith("**********"))
        self.assertNotIn("1234567890", masked_rzp)

        # Full zero-prefix password masking
        masked_pass = mask_secret("super_secret_test_key_value", 0)
        self.assertEqual(masked_pass, "*" * len("super_secret_test_key_value"))
        self.assertNotIn("super_secret", masked_pass)

        # Masked diagnostics output
        diag = CloudConfig.get_masked_diagnostics()
        self.assertIn("RAZORPAY_KEY_SECRET", diag)
        self.assertIn("SUPABASE_SERVICE_ROLE_KEY", diag)
        self.assertNotIn("sortify_razorpay_secret_test_key", str(diag))

    def test_03_frontend_static_files_security_audit(self):
        """Scan all frontend files to verify zero embedded private keys or secrets."""
        public_dir = BASE_DIR / "web" / "public"
        self.assertTrue(public_dir.exists(), "web/public directory must exist.")

        forbidden_patterns = [
            "RAZORPAY_KEY_SECRET",
            "SUPABASE_SERVICE_ROLE_KEY",
            "service_role",
            "rzp_live_secret",
            "rzp_test_secret"
        ]

        for file_path in public_dir.glob("*"):
            if file_path.is_file() and file_path.suffix in [".html", ".js", ".css"]:
                content = file_path.read_text(encoding="utf-8")
                for pattern in forbidden_patterns:
                    self.assertNotIn(
                        pattern, content,
                        f"Security violation! Private credential pattern '{pattern}' found in frontend file: {file_path.name}"
                    )

    def test_04_desktop_ui_security_audit(self):
        """Scan desktop UI files to ensure zero embedded passwords or payment secrets."""
        ui_dir = BASE_DIR / "ui"
        self.assertTrue(ui_dir.exists(), "ui directory must exist.")

        forbidden_patterns = [
            "RAZORPAY_KEY_SECRET",
            "SUPABASE_SERVICE_ROLE_KEY",
            "service_role"
        ]

        for file_path in ui_dir.glob("*.py"):
            content = file_path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                self.assertNotIn(
                    pattern, content,
                    f"Security violation! Private credential pattern '{pattern}' found in desktop UI file: {file_path.name}"
                )

    def test_05_gitignore_security_rules(self):
        """Verify that .gitignore properly excludes all .env files containing production secrets."""
        gitignore_path = BASE_DIR / ".gitignore"
        self.assertTrue(gitignore_path.exists(), ".gitignore must exist.")

        content = gitignore_path.read_text(encoding="utf-8")
        self.assertIn(".env", content, ".gitignore must ignore .env files!")
        self.assertIn("*.db", content, ".gitignore must ignore database files!")


def run_all_tests():
    suite = unittest.TestLoader().loadTestsFromTestCase(TestSecurityAudit)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
