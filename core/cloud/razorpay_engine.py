"""
Sortify v3.0.0 - Razorpay Payment & Signature Verification Engine
Handles server-side Razorpay order generation, HMAC-SHA256 signature verification,
and anti-tampering checks to prevent forged payment approvals.
"""

import hmac
import hashlib
import uuid
import requests
from typing import Optional, Tuple
from core.cloud.config import CloudConfig
from core.cloud.models import RazorpayOrderInfo
from core.utils import logger


class RazorpayPaymentEngine:
    """Razorpay Gateway Engine and Cryptographic Signature Verifier."""

    @classmethod
    def create_order(
        cls,
        amount_inr: float,
        user_id: str,
        receipt_id: Optional[str] = None,
        currency: str = "INR",
        plan_id: Optional[str] = None
    ) -> Tuple[bool, str, Optional[RazorpayOrderInfo]]:
        """
        Creates a Razorpay order.
        Amount is converted to paise (1 INR = 100 paise).
        """
        if amount_inr <= 0:
            return False, "Order amount must be greater than zero", None

        receipt = receipt_id or f"rcpt_{uuid.uuid4().hex[:12]}"
        amount_paise = int(round(amount_inr * 100))

        # Check if live backend or custom proxy service is configured
        if CloudConfig.BACKEND_SERVICE_URL:
            try:
                backend_url = f"{CloudConfig.BACKEND_SERVICE_URL.rstrip('/')}/api/payments/create-order"
                resp = requests.post(backend_url, json={
                    "amount": amount_paise,
                    "currency": currency,
                    "receipt": receipt,
                    "user_id": user_id
                }, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    order_info = RazorpayOrderInfo(
                        order_id=data.get("order_id", f"order_{uuid.uuid4().hex[:14]}"),
                        amount_inr=amount_inr,
                        amount_subunits=amount_paise,
                        currency=currency,
                        key_id=data.get("key_id", CloudConfig.RAZORPAY_KEY_ID),
                        receipt=receipt,
                        is_mock=False
                    )
                    return True, "", order_info
            except Exception as e:
                logger.warning(f"Backend order service unreachable: {e}")

        # Check if real Razorpay credentials are configured
        key_id = CloudConfig.RAZORPAY_KEY_ID or ""
        key_secret = CloudConfig.RAZORPAY_KEY_SECRET or ""
        is_real_key = bool(
            key_id and
            key_secret and
            not key_id.startswith("rzp_test_sortify_") and
            "local" not in key_id.lower() and
            "default" not in key_id.lower()
        )

        if is_real_key:
            try:
                resp = requests.post(
                    "https://api.razorpay.com/v1/orders",
                    auth=(key_id, key_secret),
                    json={
                        "amount": amount_paise,
                        "currency": currency,
                        "receipt": receipt,
                        "notes": {
                            "user_id": user_id,
                            "plan_id": plan_id or ""
                        }
                    },
                    timeout=10
                )
                if resp.status_code in (200, 201):
                    data = resp.json()
                    order_id = data.get("id")
                    if order_id:
                        logger.info(f"Generated live Razorpay Order '{order_id}' for amount ₹{amount_inr:.2f} (User: {user_id}).")
                        return True, "", RazorpayOrderInfo(
                            order_id=order_id,
                            amount_inr=amount_inr,
                            amount_subunits=amount_paise,
                            currency=currency,
                            key_id=key_id,
                            receipt=receipt,
                            is_mock=False
                        )
                    else:
                        logger.warning(f"Razorpay API responded with status {resp.status_code} but missing order id: {resp.text}")
                else:
                    logger.warning(f"Razorpay API order creation failed (status {resp.status_code}): {resp.text}")
            except Exception as e:
                logger.warning(f"Razorpay live API unreachable, falling back to mock mode: {e}")

        # Local / Mock Razorpay Order Generation
        order_id = f"order_{uuid.uuid4().hex[:14]}"
        order_info = RazorpayOrderInfo(
            order_id=order_id,
            amount_inr=round(amount_inr, 2),
            amount_subunits=amount_paise,
            currency=currency,
            key_id=key_id or "rzp_test_sortify_local",
            receipt=receipt,
            is_mock=True
        )

        logger.info(f"Generated mock Razorpay Order '{order_id}' for amount ₹{amount_inr:.2f} (User: {user_id}).")
        return True, "", order_info

    @classmethod
    def generate_signature(cls, order_id: str, payment_id: str, secret_key: Optional[str] = None) -> str:
        """
        Computes HMAC-SHA256 signature for Razorpay verification:
        signature = hmac_sha256(order_id + "|" + payment_id, secret_key)
        """
        secret = secret_key or CloudConfig.RAZORPAY_KEY_SECRET
        payload = f"{order_id}|{payment_id}".encode("utf-8")
        return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()

    @classmethod
    def verify_payment_signature(
        cls,
        order_id: str,
        payment_id: str,
        signature: str,
        secret_key: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Cryptographically validates the Razorpay payment signature using HMAC-SHA256.
        Protects against client-side payment spoofing.
        """
        if not order_id or not payment_id or not signature:
            return False, "Missing order_id, payment_id, or signature for verification"

        expected_sig = cls.generate_signature(order_id, payment_id, secret_key=secret_key)

        # Constant-time comparison to prevent timing attacks
        if hmac.compare_digest(expected_sig, signature):
            logger.info(f"Razorpay payment '{payment_id}' for order '{order_id}' verified successfully.")
            return True, ""

        logger.error(f"Razorpay signature mismatch for payment '{payment_id}' on order '{order_id}'.")
        return False, "Razorpay payment signature verification failed. Untrusted or tampered transaction."
