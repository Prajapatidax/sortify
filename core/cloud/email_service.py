"""
Sortify v3.0.0 - Google SMTP Email Service
Sends authentic HTML transactional emails using Google Gmail SMTP (smtp.gmail.com).
Includes fallback development logger if SMTP credentials are not yet configured.
"""

import os
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Tuple, Optional

logger = logging.getLogger("Sortify.EmailService")


class EmailService:
    """Manages transactional email dispatch via Google SMTP (smtp.gmail.com)."""

    @classmethod
    def get_smtp_config(cls) -> dict:
        """Retrieves SMTP configuration from environment."""
        host = os.getenv("SMTP_HOST", "smtp.gmail.com")
        port = int(os.getenv("SMTP_PORT", "587"))
        user = os.getenv("SMTP_USER", "") or os.getenv("GMAIL_USER", "")
        password = os.getenv("SMTP_PASSWORD", "") or os.getenv("GMAIL_APP_PASSWORD", "")
        from_email = os.getenv("SMTP_FROM_EMAIL", "") or user or "no-reply@sortify.io"
        from_name = os.getenv("SMTP_FROM_NAME", "Sortify Cloud")
        return {
            "host": host,
            "port": port,
            "user": user,
            "password": password,
            "from_email": from_email,
            "from_name": from_name,
            "is_live": bool(user and password and not user.startswith("your-email"))
        }

    @classmethod
    def send_email(
        cls,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Dispatches an email through Google SMTP.
        Falls back to console logger if credentials are not configured or network is sandboxed.
        """
        cfg = cls.get_smtp_config()

        if not text_content:
            text_content = html_content.replace("<br>", "\n").replace("</p>", "\n\n")

        # Defensive check to strictly reject SMTP header injection attempts
        if any(c in to_email for c in ("\r", "\n", "\0")):
            logger.warning(f"Rejected recipient email containing CRLF control characters: {to_email}")
            return False, "Invalid recipient email address: contains prohibited control characters"

        clean_to = to_email.strip()
        clean_subject = subject.strip().replace("\r", "").replace("\n", "").replace("\0", "")
        if not clean_to or "@" not in clean_to:
            logger.warning(f"Rejected invalid recipient email: {to_email}")
            return False, "Invalid recipient email address"

        # Live Google SMTP attempt
        if cfg["is_live"]:
            try:
                msg = MIMEMultipart("alternative")
                msg["Subject"] = clean_subject
                msg["From"] = f"{cfg['from_name']} <{cfg['from_email']}>"
                msg["To"] = clean_to

                part1 = MIMEText(text_content, "plain", "utf-8")
                part2 = MIMEText(html_content, "html", "utf-8")
                msg.attach(part1)
                msg.attach(part2)

                server = smtplib.SMTP(cfg["host"], cfg["port"], timeout=10)
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(cfg["user"], cfg["password"])
                server.sendmail(cfg["from_email"], [clean_to], msg.as_string())
                server.quit()

                logger.info(f"Google SMTP email sent successfully to {clean_to} (Subject: '{clean_subject}')")
                return True, "Email sent successfully via Google SMTP"
            except Exception as e:
                logger.warning(f"Google SMTP dispatch failed ({e}). Falling back to local log.")

        # Local development / offline mock fallback
        print("\n" + "=" * 64)
        print(f" [SORTIFY CLOUD LOCAL EMAIL DISPATCH] ")
        print(f" To: {clean_to}")
        print(f" Subject: {clean_subject}")
        print("-" * 64)
        print(text_content.strip())
        print("=" * 64 + "\n")

        return True, "Email logged to development console (Configure Gmail App Password in web/.env for live dispatch)"

    @classmethod
    def send_verification_email(cls, to_email: str, token: str, otp_code: str, base_url: str = "http://127.0.0.1:5000") -> Tuple[bool, str]:
        """Sends an email verification link and 6-digit OTP code."""
        verify_url = f"{base_url.rstrip('/')}/verify.html?token={token}"
        subject = f"Verify your Sortify Cloud Account — Code: {otp_code}"

        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background-color:#f8fafd;font-family:'Inter',-apple-system,BlinkMacSystemFont,Roboto,sans-serif;color:#1f1f1f;">
  <!-- Google 4-Color Accent Line -->
  <div style="height:4px;width:100%;background:linear-gradient(90deg,#4285F4 0%,#EA4335 35%,#FBBC04 65%,#34A853 100%);"></div>

  <div style="max-width:540px;margin:32px auto;background:#ffffff;border:1px solid #dadce0;border-radius:24px;padding:36px 32px;box-shadow:0 2px 8px rgba(60,64,67,0.08);">
    <div style="margin-bottom:24px;">
      <span style="font-size:28px;">🌿</span>
      <strong style="font-size:20px;letter-spacing:-0.5px;color:#1f1f1f;margin-left:6px;">SORTIFY</strong>
      <span style="background:#e8f0fe;color:#1a73e8;font-size:11px;font-weight:700;padding:3px 8px;border-radius:999px;margin-left:6px;">Cloud</span>
    </div>

    <h2 style="font-size:24px;font-weight:800;color:#1f1f1f;margin:0 0 12px 0;">Verify your email address</h2>
    <p style="font-size:14px;color:#5f6368;line-height:1.6;margin:0 0 24px 0;">
      Thank you for choosing Sortify Cloud for temporary storage. Use this 6-digit verification code to confirm your account:
    </p>

    <div style="text-align:center;background:#f8fafd;border:2px dashed #dadce0;border-radius:16px;padding:20px;margin-bottom:28px;">
      <div style="font-size:12px;font-weight:700;color:#5f6368;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px;">Verification Code</div>
      <div style="font-size:36px;font-weight:800;letter-spacing:6px;color:#1a73e8;font-family:monospace;">{otp_code}</div>
      <div style="font-size:12px;color:#80868b;margin-top:6px;">Valid for 10 minutes</div>
    </div>

    <div style="text-align:center;margin-bottom:28px;">
      <a href="{verify_url}" style="display:inline-block;background-color:#1a73e8;color:#ffffff;text-decoration:none;padding:12px 28px;border-radius:999px;font-size:14px;font-weight:600;box-shadow:0 1px 3px rgba(26,115,232,0.3);">
        Confirm Email Address →
      </a>
    </div>

    <p style="font-size:12px;color:#80868b;line-height:1.5;margin:0 0 12px 0;">
      Or paste this URL in your browser: <br>
      <a href="{verify_url}" style="color:#1a73e8;word-break:break-all;">{verify_url}</a>
    </p>

    <hr style="border:none;border-top:1px solid #edf2f7;margin:28px 0;">
    <p style="font-size:11px;color:#9aa0a6;margin:0;line-height:1.5;">
      If you did not request this email, no action is needed. Your temporary cloud files remain protected.
    </p>
  </div>
</body>
</html>"""

        text_body = f"""Sortify Cloud Email Verification
====================================
Your 6-digit verification code is: {otp_code}
Valid for 10 minutes.

Alternatively, visit this link to confirm your account:
{verify_url}

If you didn't request this email, you can safely ignore it.
"""
        return cls.send_email(to_email, subject, html_body, text_body)

    @classmethod
    def send_login_otp_email(cls, to_email: str, otp_code: str) -> Tuple[bool, str]:
        """Sends an instant login OTP code."""
        subject = f"Your Sortify Cloud Sign-In Code is: {otp_code}"

        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background-color:#f8fafd;font-family:'Inter',-apple-system,BlinkMacSystemFont,Roboto,sans-serif;color:#1f1f1f;">
  <div style="height:4px;width:100%;background:linear-gradient(90deg,#4285F4 0%,#EA4335 35%,#FBBC04 65%,#34A853 100%);"></div>

  <div style="max-width:540px;margin:32px auto;background:#ffffff;border:1px solid #dadce0;border-radius:24px;padding:36px 32px;box-shadow:0 2px 8px rgba(60,64,67,0.08);">
    <div style="margin-bottom:24px;">
      <span style="font-size:28px;">🌿</span>
      <strong style="font-size:20px;letter-spacing:-0.5px;color:#1f1f1f;margin-left:6px;">SORTIFY</strong>
      <span style="background:#e8f0fe;color:#1a73e8;font-size:11px;font-weight:700;padding:3px 8px;border-radius:999px;margin-left:6px;">Cloud</span>
    </div>

    <h2 style="font-size:24px;font-weight:800;color:#1f1f1f;margin:0 0 12px 0;">Sign in with One-Time Password</h2>
    <p style="font-size:14px;color:#5f6368;line-height:1.6;margin:0 0 24px 0;">
      Use the following single-use security code to complete your login:
    </p>

    <div style="text-align:center;background:#f8fafd;border:2px dashed #dadce0;border-radius:16px;padding:20px;margin-bottom:28px;">
      <div style="font-size:12px;font-weight:700;color:#5f6368;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px;">Sign-In Security Code</div>
      <div style="font-size:36px;font-weight:800;letter-spacing:6px;color:#1a73e8;font-family:monospace;">{otp_code}</div>
      <div style="font-size:12px;color:#80868b;margin-top:6px;">Expires in 10 minutes • Never share this code</div>
    </div>

    <hr style="border:none;border-top:1px solid #edf2f7;margin:28px 0;">
    <p style="font-size:11px;color:#9aa0a6;margin:0;line-height:1.5;">
      If you did not attempt to sign in to Sortify Cloud, please secure your email account immediately.
    </p>
  </div>
</body>
</html>"""

        text_body = f"""Sortify Cloud Sign-In Code
====================================
Your one-time sign-in code is: {otp_code}
Valid for 10 minutes.

If you did not request this, please ignore this email.
"""
        return cls.send_email(to_email, subject, html_body, text_body)

    @classmethod
    def send_password_reset_email(cls, to_email: str, token: str, otp_code: str, base_url: str = "http://127.0.0.1:5000") -> Tuple[bool, str]:
        """Sends a password recovery link and reset OTP code."""
        reset_url = f"{base_url.rstrip('/')}/reset-password.html?token={token}"
        subject = f"Reset your Sortify Cloud Password — Code: {otp_code}"

        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background-color:#f8fafd;font-family:'Inter',-apple-system,BlinkMacSystemFont,Roboto,sans-serif;color:#1f1f1f;">
  <div style="height:4px;width:100%;background:linear-gradient(90deg,#4285F4 0%,#EA4335 35%,#FBBC04 65%,#34A853 100%);"></div>

  <div style="max-width:540px;margin:32px auto;background:#ffffff;border:1px solid #dadce0;border-radius:24px;padding:36px 32px;box-shadow:0 2px 8px rgba(60,64,67,0.08);">
    <div style="margin-bottom:24px;">
      <span style="font-size:28px;">🌿</span>
      <strong style="font-size:20px;letter-spacing:-0.5px;color:#1f1f1f;margin-left:6px;">SORTIFY</strong>
      <span style="background:#e8f0fe;color:#1a73e8;font-size:11px;font-weight:700;padding:3px 8px;border-radius:999px;margin-left:6px;">Cloud</span>
    </div>

    <h2 style="font-size:24px;font-weight:800;color:#1f1f1f;margin:0 0 12px 0;">Reset your password</h2>
    <p style="font-size:14px;color:#5f6368;line-height:1.6;margin:0 0 24px 0;">
      We received a request to reset your password. You can enter this 6-digit code or click the button below:
    </p>

    <div style="text-align:center;background:#f8fafd;border:2px dashed #dadce0;border-radius:16px;padding:20px;margin-bottom:28px;">
      <div style="font-size:12px;font-weight:700;color:#5f6368;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px;">Reset Authorization Code</div>
      <div style="font-size:36px;font-weight:800;letter-spacing:6px;color:#ea4335;font-family:monospace;">{otp_code}</div>
      <div style="font-size:12px;color:#80868b;margin-top:6px;">Valid for 1 hour</div>
    </div>

    <div style="text-align:center;margin-bottom:28px;">
      <a href="{reset_url}" style="display:inline-block;background-color:#1a73e8;color:#ffffff;text-decoration:none;padding:12px 28px;border-radius:999px;font-size:14px;font-weight:600;box-shadow:0 1px 3px rgba(26,115,232,0.3);">
        Set New Password →
      </a>
    </div>

    <p style="font-size:12px;color:#80868b;line-height:1.5;margin:0 0 12px 0;">
      Reset URL: <br>
      <a href="{reset_url}" style="color:#1a73e8;word-break:break-all;">{reset_url}</a>
    </p>

    <hr style="border:none;border-top:1px solid #edf2f7;margin:28px 0;">
    <p style="font-size:11px;color:#9aa0a6;margin:0;line-height:1.5;">
      If you did not request a password reset, you can safely ignore this email. Your current password remains unchanged.
    </p>
  </div>
</body>
</html>"""

        text_body = f"""Sortify Cloud Password Reset
====================================
Your reset authorization code is: {otp_code}
Reset your password here: {reset_url}
Valid for 1 hour.

If you did not request this, please ignore this email.
"""
        return cls.send_email(to_email, subject, html_body, text_body)
