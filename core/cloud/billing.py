"""
Sortify v3.0.0 - Cloud Pricing & Duration Billing Engine
Calculates server-authoritative pricing quotes, extension charges,
and enforces the 30-day hard retention limit.
"""

from datetime import datetime, timezone, timedelta
from typing import Tuple
from core.cloud.config import CloudConfig
from core.cloud.models import PricingQuote


class CloudBillingEngine:
    """Server-side Pricing and Storage Duration Engine."""

    @classmethod
    def calculate_quote(
        cls,
        days: int,
        file_size_bytes: int = 0,
        base_price: float = None,
        daily_extension_rate: float = None,
        max_days: int = None
    ) -> Tuple[bool, str, PricingQuote]:
        """
        Calculates pricing quote for requested storage duration.
        Formula:
            Day 1: Base Price (₹100)
            Days 2..N: Base Price + (days - 1) * (Base Price * 10%)

        Returns: (success: bool, error_msg: str, quote: PricingQuote)
        """
        base = base_price if base_price is not None else CloudConfig.BASE_PRICE_INR
        ext_rate = daily_extension_rate if daily_extension_rate is not None else CloudConfig.DAILY_EXTENSION_PERCENTAGE
        max_allowed = max_days if max_days is not None else CloudConfig.MAX_STORAGE_DAYS

        if days < 1:
            return False, "Storage duration must be at least 1 day", None

        if days > max_allowed:
            return False, f"Storage duration exceeds the maximum limit of {max_allowed} days", None

        base_charge = float(base)
        additional_days = days - 1
        daily_extension_charge = base_charge * float(ext_rate)
        total_extension_charge = additional_days * daily_extension_charge
        total_price = base_charge + total_extension_charge

        now_utc = datetime.now(timezone.utc)
        expires_at_dt = now_utc + timedelta(days=days)
        expires_at_iso = expires_at_dt.isoformat()

        quote = PricingQuote(
            days=days,
            base_price=round(base_charge, 2),
            extension_price=round(total_extension_charge, 2),
            total_price=round(total_price, 2),
            currency="INR",
            expires_at=expires_at_iso,
            max_allowed_days=max_allowed
        )

        return True, "", quote

    @classmethod
    def calculate_extension_quote(
        cls,
        current_expires_at: str,
        original_uploaded_at: str,
        additional_days: int,
        base_price: float = None,
        daily_extension_rate: float = None,
        max_days: int = None
    ) -> Tuple[bool, str, PricingQuote]:
        """
        Calculates extension pricing for an active cloud file.
        Enforces that (original_uploaded_at + new total days) <= max_days.
        """
        base = base_price if base_price is not None else CloudConfig.BASE_PRICE_INR
        ext_rate = daily_extension_rate if daily_extension_rate is not None else CloudConfig.DAILY_EXTENSION_PERCENTAGE
        max_allowed = max_days if max_days is not None else CloudConfig.MAX_STORAGE_DAYS

        if additional_days < 1:
            return False, "Extension duration must be at least 1 day", None

        try:
            exp_dt = datetime.fromisoformat(current_expires_at.replace("Z", "+00:00"))
            up_dt = datetime.fromisoformat(original_uploaded_at.replace("Z", "+00:00"))
        except Exception as e:
            return False, f"Invalid date format: {e}", None

        new_expires_dt = exp_dt + timedelta(days=additional_days)
        total_lifetime_days = (new_expires_dt - up_dt).total_seconds() / 86400.0

        if total_lifetime_days > (max_allowed + 0.1):  # small float tolerance
            allowed_add = max(0, int(max_allowed - ((exp_dt - up_dt).total_seconds() / 86400.0)))
            return False, f"Extension would exceed the 30-day lifetime limit. Max days you can add: {allowed_add}", None

        extension_charge = round(additional_days * (base * ext_rate), 2)

        quote = PricingQuote(
            days=additional_days,
            base_price=0.0,
            extension_price=extension_charge,
            total_price=extension_charge,
            currency="INR",
            expires_at=new_expires_dt.isoformat(),
            max_allowed_days=max_allowed
        )

        return True, "", quote
