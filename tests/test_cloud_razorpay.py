"""
Sortify v3.0.0 - Razorpay Payment & Cryptographic Signature Test Suite
Tests order generation, HMAC-SHA256 signature verification, anti-tampering guards, and forged signature rejection.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

from config import APP_VERSION
from core.cloud.razorpay_engine import RazorpayPaymentEngine
from core.cloud.models import PaymentStatus, PaymentRecord


def run_cloud_razorpay_tests():
    print("==================================================")
    print(f"  STARTING SORTIFY {APP_VERSION} RAZORPAY TESTS   ")
    print("==================================================")

    secret_key = "test_razorpay_secret_key_sortify_300"

    # ----------------------------------------------------
    # 1. Test Order Creation & Conversion to Subunits (Paise)
    # ----------------------------------------------------
    print("[TEST 1] Testing Razorpay Order Generation...")
    ok, err, order = RazorpayPaymentEngine.create_order(
        amount_inr=160.0,
        user_id="user_test_uuid_123"
    )
    assert ok is True, f"Expected order creation success, got {err}"
    assert order.order_id.startswith("order_")
    assert order.amount_inr == 160.0
    assert order.amount_subunits == 16000  # 160.00 INR = 16000 paise
    assert order.currency == "INR"
    print(f"  - Generated Order ID '{order.order_id}' (Amount: ₹{order.amount_inr:.2f} / {order.amount_subunits} paise): PASS")

    # ----------------------------------------------------
    # 2. Test Cryptographic HMAC-SHA256 Signature Verification
    # ----------------------------------------------------
    print("\n[TEST 2] Testing Cryptographic HMAC-SHA256 Signature Verification...")
    payment_id = "pay_test_789xyz"
    valid_signature = RazorpayPaymentEngine.generate_signature(
        order_id=order.order_id,
        payment_id=payment_id,
        secret_key=secret_key
    )
    assert len(valid_signature) == 64  # SHA-256 hex string

    ver_ok, ver_err = RazorpayPaymentEngine.verify_payment_signature(
        order_id=order.order_id,
        payment_id=payment_id,
        signature=valid_signature,
        secret_key=secret_key
    )
    assert ver_ok is True, f"Valid signature must pass verification: {ver_err}"
    print("  - HMAC-SHA256 signature calculated and verified cleanly: PASS")

    # ----------------------------------------------------
    # 3. Test Rejection of Forged / Spoofed Signature
    # ----------------------------------------------------
    print("\n[TEST 3] Testing Forged / Tampered Signature Rejection...")
    forged_signature = "bad_signature_" + "0" * 50
    ver_forged, err_forged = RazorpayPaymentEngine.verify_payment_signature(
        order_id=order.order_id,
        payment_id=payment_id,
        signature=forged_signature,
        secret_key=secret_key
    )
    assert ver_forged is False, "Forged signature MUST be rejected"
    assert "verification failed" in err_forged
    print("  - Forged signature rejected safely: PASS")

    # ----------------------------------------------------
    # 4. Test Rejection of Tampered Order ID / Payment ID
    # ----------------------------------------------------
    print("\n[TEST 4] Testing Tampered Order ID / Payment ID Rejection...")
    tampered_order_id = order.order_id + "_tampered"
    ver_tampered, err_tampered = RazorpayPaymentEngine.verify_payment_signature(
        order_id=tampered_order_id,
        payment_id=payment_id,
        signature=valid_signature,
        secret_key=secret_key
    )
    assert ver_tampered is False, "Tampered order ID must fail verification"
    print("  - Tampered order ID rejected safely: PASS")

    # ----------------------------------------------------
    # 5. Test PaymentRecord Model Status Transitions
    # ----------------------------------------------------
    print("\n[TEST 5] Testing PaymentRecord Model Serialization...")
    pay_rec = PaymentRecord(
        id="pay-rec-1",
        user_id="user_123",
        cloud_file_id=None,
        razorpay_order_id=order.order_id,
        razorpay_payment_id=payment_id,
        razorpay_signature=valid_signature,
        amount=160.0,
        currency="INR",
        status=PaymentStatus.PAID
    )
    d = pay_rec.to_dict()
    assert d["status"] == "PAID"
    assert d["amount"] == 160.0

    restored = PaymentRecord.from_dict(d)
    assert restored.status == PaymentStatus.PAID
    assert restored.razorpay_order_id == order.order_id
    print("  - PaymentRecord serialization & deserialization: PASS")

    print("\n==================================================")
    print(f"  ALL SORTIFY {APP_VERSION} RAZORPAY TESTS PASSED CLEANLY!  ")
    print("==================================================")


if __name__ == "__main__":
    run_cloud_razorpay_tests()
