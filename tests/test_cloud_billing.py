"""
Sortify v3.0.0 - Cloud Pricing & Billing Engine Test Suite
Tests server-side pricing quotes, daily extension calculations (Day 1 base + 10%/day),
and enforcement of the 30-day hard retention limit.
"""

import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

from config import APP_VERSION
from core.cloud.billing import CloudBillingEngine


def run_cloud_billing_tests():
    print("==================================================")
    print(f"  STARTING SORTIFY {APP_VERSION} CLOUD BILLING TESTS  ")
    print("==================================================")

    # ----------------------------------------------------
    # 1. Test Day 1 Base Pricing Quote
    # ----------------------------------------------------
    print("[TEST 1] Testing Day 1 Base Pricing Quote...")
    ok, err, quote1 = CloudBillingEngine.calculate_quote(days=1, base_price=100.0, daily_extension_rate=0.10, max_days=30)
    assert ok is True, f"Expected success for day 1, got error: {err}"
    assert quote1.base_price == 100.0, f"Expected base price 100, got {quote1.base_price}"
    assert quote1.extension_price == 0.0, f"Expected extension price 0, got {quote1.extension_price}"
    assert quote1.total_price == 100.0, f"Expected total 100, got {quote1.total_price}"
    assert quote1.currency == "INR"
    print("  - Day 1 Base Quote (₹100): PASS")

    # ----------------------------------------------------
    # 2. Test Multi-Day Pricing Quotes (Day 1 + 10%/day)
    # ----------------------------------------------------
    print("\n[TEST 2] Testing Multi-Day Quotes (Day 2, Day 7, Day 30)...")
    # Day 2: 100 + 1 * 10 = 110
    ok2, _, quote2 = CloudBillingEngine.calculate_quote(days=2, base_price=100.0, daily_extension_rate=0.10)
    assert quote2.total_price == 110.0, f"Expected 110, got {quote2.total_price}"

    # Day 7: 100 + 6 * 10 = 160
    ok7, _, quote7 = CloudBillingEngine.calculate_quote(days=7, base_price=100.0, daily_extension_rate=0.10)
    assert quote7.total_price == 160.0, f"Expected 160, got {quote7.total_price}"

    # Day 30: 100 + 29 * 10 = 390
    ok30, _, quote30 = CloudBillingEngine.calculate_quote(days=30, base_price=100.0, daily_extension_rate=0.10)
    assert quote30.total_price == 390.0, f"Expected 390, got {quote30.total_price}"
    print("  - Day 2 (₹110), Day 7 (₹160), Day 30 (₹390) Quotes: PASS")

    # ----------------------------------------------------
    # 3. Test 30-Day Maximum Hard Limit Enforcement
    # ----------------------------------------------------
    print("\n[TEST 3] Testing 30-Day Maximum Retention Enforcement...")
    ok31, err31, _ = CloudBillingEngine.calculate_quote(days=31, max_days=30)
    assert ok31 is False, "31 days must be rejected"
    assert "exceeds the maximum limit" in err31

    ok0, err0, _ = CloudBillingEngine.calculate_quote(days=0)
    assert ok0 is False, "0 days must be rejected"
    print("  - Exceeding maximum retention limit (>30d) rejected safely: PASS")

    # ----------------------------------------------------
    # 4. Test Extension Pricing Quotes
    # ----------------------------------------------------
    print("\n[TEST 4] Testing Extension Pricing Quotes...")
    now = datetime.now(timezone.utc)
    upload_time = now.isoformat()
    current_exp = (now + timedelta(days=5)).isoformat()

    # Extend by 3 days: 3 * 10 = 30
    ext_ok, _, ext_quote = CloudBillingEngine.calculate_extension_quote(
        current_expires_at=current_exp,
        original_uploaded_at=upload_time,
        additional_days=3,
        base_price=100.0,
        daily_extension_rate=0.10,
        max_days=30
    )
    assert ext_ok is True
    assert ext_quote.total_price == 30.0, f"Expected extension charge 30, got {ext_quote.total_price}"

    # Extension exceeding 30 days total
    ext_overflow, _, _ = CloudBillingEngine.calculate_extension_quote(
        current_expires_at=current_exp,
        original_uploaded_at=upload_time,
        additional_days=26,  # 5 + 26 = 31 > 30
        max_days=30
    )
    assert ext_overflow is False, "Extension exceeding 30 days total must be rejected"
    print("  - Extension quote calculation & 30-day lifetime guard: PASS")

    print("\n==================================================")
    print(f" ALL SORTIFY {APP_VERSION} CLOUD BILLING TESTS PASSED CLEANLY! ")
    print("==================================================")


if __name__ == "__main__":
    run_cloud_billing_tests()
