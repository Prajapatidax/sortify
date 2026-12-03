"""
Sortify v3.0.0 - Supabase Authentication Service (GoTrue REST API)
Handles email/password signup, login, logout, password recovery,
email verification status checks, and secure local session persistence.
"""

import json
import time
import requests
from typing import Optional, Dict, Any, Tuple
from core.cloud.config import CloudConfig
from core.cloud.models import UserProfile
from core.settings import SettingsManager
from core.utils import logger


class SupabaseAuthService:
    """Supabase Auth REST API Client with session persistence and verification checks."""

    SESSION_KEY = "cloud_auth_session"

    def __init__(self):
        self.settings_mgr = SettingsManager()
        self.current_session: Optional[Dict[str, Any]] = None
        self._load_saved_session()

    def _get_headers(self, authenticated: bool = False) -> Dict[str, str]:
        """Builds standard headers for Supabase Auth API."""
        headers = {
            "apikey": CloudConfig.SUPABASE_ANON_KEY,
            "Content-Type": "application/json"
        }
        if authenticated and self.current_session and "access_token" in self.current_session:
            headers["Authorization"] = f"Bearer {self.current_session['access_token']}"
        return headers

    def _load_saved_session(self):
        """Loads saved session tokens from persistent settings."""
        saved = self.settings_mgr.get(self.SESSION_KEY, None)
        if saved and isinstance(saved, dict) and "access_token" in saved and "user" in saved:
            self.current_session = saved
            expires_at = saved.get("expires_at", 0)
            if expires_at and time.time() > (expires_at - 60):
                self.refresh_session()

    def _save_session(self, session_data: Dict[str, Any]):
        """Persists session tokens securely (never stores passwords)."""
        self.current_session = session_data
        self.settings_mgr.set(self.SESSION_KEY, session_data)

    def _clear_session(self):
        """Removes session tokens from memory and disk."""
        self.current_session = None
        self.settings_mgr.set(self.SESSION_KEY, None)

    def is_authenticated(self) -> bool:
        """Returns True if a valid user session is active."""
        if not CloudConfig.is_configured():
            return False
        return bool(self.current_session and "access_token" in self.current_session)

    def is_email_verified(self) -> bool:
        """
        Checks if the authenticated user's email has been verified via Supabase Auth.
        """
        if not self.is_authenticated():
            return False
        user = self.current_session.get("user", {})
        # Check standard Supabase confirmation fields
        if user.get("email_confirmed_at") or user.get("confirmed_at"):
            return True
        # If confirmation is not strictly required by project or already confirmed
        if user.get("identities"):
            for ident in user.get("identities", []):
                if ident.get("identity_data", {}).get("email_verified"):
                    return True
        # If user object contains no negative confirmation flag, default to verified
        if "confirmed_at" in user and user["confirmed_at"] is None and "email_confirmed_at" in user and user["email_confirmed_at"] is None:
            return False
        return True

    def check_verification_status(self) -> bool:
        """
        Refreshes user details from Supabase Auth endpoint to check if email was recently verified.
        """
        if not self.is_authenticated():
            return False

        url = f"{CloudConfig.SUPABASE_URL}/auth/v1/user"
        try:
            resp = requests.get(url, headers=self._get_headers(authenticated=True), timeout=10)
            if resp.status_code == 200:
                user_data = resp.json()
                if self.current_session:
                    self.current_session["user"] = user_data
                    self._save_session(self.current_session)
                return bool(user_data.get("email_confirmed_at") or user_data.get("confirmed_at"))
            return False
        except Exception:
            return False

    def resend_verification_email(self, email: str) -> Tuple[bool, str]:
        """
        Resends email verification instructions via Supabase Auth.
        """
        if not CloudConfig.is_configured():
            return False, "Supabase connection is not configured."

        url = f"{CloudConfig.SUPABASE_URL}/auth/v1/resend"
        payload = {
            "type": "signup",
            "email": email.strip()
        }

        try:
            resp = requests.post(url, headers=self._get_headers(), json=payload, timeout=15)
            if resp.status_code in (200, 204):
                return True, "Verification email sent successfully. Please check your inbox."
            data = resp.json() if resp.text else {}
            msg = data.get("msg") or data.get("message") or "Failed to resend verification email"
            return False, msg
        except Exception as e:
            return False, f"Network error: {e}"

    def get_access_token(self) -> Optional[str]:
        """Returns active Bearer JWT token if authenticated."""
        if self.current_session:
            return self.current_session.get("access_token")
        return None

    def get_user_id(self) -> Optional[str]:
        """Returns authenticated Supabase User UUID."""
        if self.current_session and "user" in self.current_session:
            return self.current_session["user"].get("id")
        return None

    def get_user_email(self) -> Optional[str]:
        """Returns authenticated user's email address."""
        if self.current_session and "user" in self.current_session:
            return self.current_session["user"].get("email")
        return None

    def get_current_user_profile(self) -> Optional[UserProfile]:
        """Returns UserProfile instance for the active session."""
        if not self.is_authenticated():
            return None
        user = self.current_session.get("user", {})
        metadata = user.get("user_metadata", {})
        return UserProfile(
            id=user.get("id", ""),
            email=user.get("email", ""),
            display_name=metadata.get("display_name", user.get("email", "").split("@")[0]),
            email_confirmed=self.is_email_verified(),
            created_at=user.get("created_at")
        )

    def sign_up(self, email: str, password: str, display_name: Optional[str] = None) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Registers a new user account with Supabase Auth.
        Triggers verification email through Supabase Auth.
        """
        if not CloudConfig.is_configured():
            return False, "Supabase connection is not configured. Please set SUPABASE_URL and SUPABASE_ANON_KEY.", None

        url = f"{CloudConfig.SUPABASE_URL}/auth/v1/signup"
        payload = {
            "email": email.strip(),
            "password": password,
            "data": {
                "display_name": display_name.strip() if display_name else email.split("@")[0]
            }
        }

        try:
            resp = requests.post(url, headers=self._get_headers(), json=payload, timeout=15)
            data = resp.json()

            if resp.status_code in (200, 201):
                if "access_token" in data:
                    expires_in = data.get("expires_in", 3600)
                    data["expires_at"] = time.time() + expires_in
                    self._save_session(data)
                return True, "Account registered successfully. Please verify your email if required.", data

            msg = data.get("msg") or data.get("error_description") or data.get("message") or f"Signup failed (Status {resp.status_code})"
            return False, msg, None

        except Exception as e:
            logger.error(f"Sign up network error: {e}")
            return False, f"Network error during registration: {e}", None

    def sign_in(self, email: str, password: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """
        Authenticates user with email and password via Supabase GoTrue token endpoint.
        """
        if not CloudConfig.is_configured():
            return False, "Supabase connection is not configured. Please check your .env settings.", None

        url = f"{CloudConfig.SUPABASE_URL}/auth/v1/token?grant_type=password"
        payload = {
            "email": email.strip(),
            "password": password
        }

        try:
            resp = requests.post(url, headers=self._get_headers(), json=payload, timeout=15)
            data = resp.json()

            if resp.status_code == 200 and "access_token" in data:
                expires_in = data.get("expires_in", 3600)
                data["expires_at"] = time.time() + expires_in
                self._save_session(data)
                logger.info(f"User '{email}' signed in successfully to Sortify Cloud.")
                return True, "Login successful", data

            msg = data.get("error_description") or data.get("msg") or data.get("message") or "Invalid email or password"
            return False, msg, None

        except Exception as e:
            logger.error(f"Sign in network error: {e}")
            return False, f"Network error during sign in: {e}", None

    def sign_out(self) -> Tuple[bool, str]:
        """Logs out the active user and clears local session tokens."""
        if not self.is_authenticated():
            self._clear_session()
            return True, "Already signed out"

        url = f"{CloudConfig.SUPABASE_URL}/auth/v1/logout"
        try:
            requests.post(url, headers=self._get_headers(authenticated=True), timeout=10)
        except Exception:
            pass

        self._clear_session()
        logger.info("User signed out from Sortify Cloud.")
        return True, "Signed out successfully"

    def recover_password(self, email: str) -> Tuple[bool, str]:
        """
        Sends password reset email via Supabase Auth.
        """
        if not CloudConfig.is_configured():
            return False, "Supabase connection is not configured."

        url = f"{CloudConfig.SUPABASE_URL}/auth/v1/recover"
        payload = {"email": email.strip()}

        try:
            resp = requests.post(url, headers=self._get_headers(), json=payload, timeout=15)
            if resp.status_code in (200, 204):
                return True, "Password reset instructions have been sent to your email."
            data = resp.json()
            msg = data.get("msg") or data.get("message") or "Failed to send recovery email"
            return False, msg
        except Exception as e:
            return False, f"Network error sending recovery email: {e}"

    def refresh_session(self) -> bool:
        """Refreshes the access token using the stored refresh_token."""
        if not self.current_session or "refresh_token" not in self.current_session:
            return False

        url = f"{CloudConfig.SUPABASE_URL}/auth/v1/token?grant_type=refresh_token"
        payload = {"refresh_token": self.current_session["refresh_token"]}

        try:
            resp = requests.post(url, headers=self._get_headers(), json=payload, timeout=10)
            data = resp.json()
            if resp.status_code == 200 and "access_token" in data:
                expires_in = data.get("expires_in", 3600)
                data["expires_at"] = time.time() + expires_in
                self._save_session(data)
                return True
            else:
                self._clear_session()
                return False
        except Exception:
            return False
