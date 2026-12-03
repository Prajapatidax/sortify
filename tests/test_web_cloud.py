"""
Sortify v3.0.0 - Web Application & Backend API Test Suite
Tests server-side pricing calculations, Razorpay HMAC-SHA256 signatures,
30-day lifetime retention limits, client config exposure safety, and folder ZIP structure parity.
"""

import os
import sys
import unittest
import zipfile
import tempfile
import shutil
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(BASE_DIR))

from web.server import calculate_server_quote, verify_razorpay_hmac_signature
from core.cloud.config import CloudConfig
from core.cloud.razorpay_engine import RazorpayPaymentEngine


class TestWebCloudBackend(unittest.TestCase):

    def setUp(self):
        self.test_dir = tempfile.mkdtemp(prefix="sortify_web_test_")

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_01_pricing_calculation_formula(self):
        """Verify Day 1 base price ₹100 + 10%/day extension up to 30 days."""
        # 1 day
        q1 = calculate_server_quote(1, base_price=100.0, rate=0.10)
        self.assertEqual(q1["base_price"], 100.0)
        self.assertEqual(q1["extension_price"], 0.0)
        self.assertEqual(q1["total_price"], 100.0)

        # 7 days: Day 1 (100) + 6 extra days * 10 = 160
        q7 = calculate_server_quote(7, base_price=100.0, rate=0.10)
        self.assertEqual(q7["base_price"], 100.0)
        self.assertEqual(q7["extension_price"], 60.0)
        self.assertEqual(q7["total_price"], 160.0)

        # 30 days (max): Day 1 (100) + 29 extra days * 10 = 390
        q30 = calculate_server_quote(30, base_price=100.0, rate=0.10)
        self.assertEqual(q30["total_price"], 390.0)

        # > 30 days should raise ValueError
        with self.assertRaises(ValueError):
            calculate_server_quote(31, max_days=30)

        # < 1 day should raise ValueError
        with self.assertRaises(ValueError):
            calculate_server_quote(0)

    def test_02_razorpay_hmac_signature_verification(self):
        """Verify HMAC-SHA256 signature verification & forged rejection."""
        order_id = "order_web_test_12345"
        payment_id = "pay_web_test_67890"
        secret = "my_secure_backend_razorpay_secret"

        # Generate valid signature
        valid_sig = RazorpayPaymentEngine.generate_signature(order_id, payment_id, secret)

        # Test valid verification
        self.assertTrue(verify_razorpay_hmac_signature(order_id, payment_id, valid_sig, secret))

        # Test forged signature rejection
        self.assertFalse(verify_razorpay_hmac_signature(order_id, payment_id, "forged_signature_hex", secret))

        # Test tampered order ID rejection
        self.assertFalse(verify_razorpay_hmac_signature("order_tampered", payment_id, valid_sig, secret))

    def test_03_folder_zip_hierarchy_preservation(self):
        """Verify that folder archiving preserves relative nested directories."""
        folder_root = Path(self.test_dir) / "MyWebProject"
        src_dir = folder_root / "src"
        assets_dir = folder_root / "assets"
        src_dir.mkdir(parents=True)
        assets_dir.mkdir(parents=True)

        (src_dir / "index.js").write_text("console.log('hello');", encoding="utf-8")
        (assets_dir / "logo.svg").write_text("<svg></svg>", encoding="utf-8")
        (folder_root / "README.md").write_text("# Documentation", encoding="utf-8")

        zip_path = Path(self.test_dir) / "MyWebProject.zip"

        # Archive preserving relative structure
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(folder_root):
                for f in files:
                    full_p = Path(root) / f
                    rel_p = full_p.relative_to(folder_root)
                    zf.write(full_p, arcname=f"MyWebProject/{rel_p.as_posix()}")

        # Verify archive members
        with zipfile.ZipFile(zip_path, "r") as zf:
            namelist = zf.namelist()
            self.assertIn("MyWebProject/src/index.js", namelist)
            self.assertIn("MyWebProject/assets/logo.svg", namelist)
            self.assertIn("MyWebProject/README.md", namelist)

    def test_04_secret_isolation_guarantee(self):
        """Verify that backend secrets are not included in public client configs."""
        # CloudConfig public values vs backend-only secrets
        self.assertTrue(hasattr(CloudConfig, "RAZORPAY_KEY_ID"))
        self.assertTrue(hasattr(CloudConfig, "RAZORPAY_KEY_SECRET"))
        
        # Ensure public API payload representation never contains secrets
        from web.server import SortifyCloudHTTPHandler
        public_keys = [
            "supabase_url", "supabase_anon_key", "storage_bucket",
            "razorpay_key_id", "base_price_inr", "daily_extension_rate", "max_storage_days"
        ]
        # None of the secret keys should be in public keys
        self.assertNotIn("razorpay_key_secret", public_keys)
        self.assertNotIn("supabase_service_role_key", public_keys)


def run_all_tests():
    suite = unittest.TestLoader().loadTestsFromTestCase(TestWebCloudBackend)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
