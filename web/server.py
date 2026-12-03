"""
Sortify v3.0.0 - Local Cloud Web Backend Server & REST API
Provides static asset serving for the Web Application and local REST API endpoints
for Razorpay order creation, HMAC-SHA256 signature verification, local file storage,
direct streaming downloads, metadata management, and automatic background expiration cleanup.
Works 100% offline and locally using SQLite and local storage directories.
"""

import os
import re
import sys
import json
import time
import uuid
import hmac
import hashlib
import base64
import secrets
import threading
import mimetypes
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List

# Add parent directory to sys.path
BASE_DIR = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(BASE_DIR))

from config import CLOUD_STORAGE_DIR
from core.database import DatabaseManager
from core.cloud.config import CloudConfig
from core.cloud.razorpay_engine import RazorpayPaymentEngine
from core.cloud.email_service import EmailService
from core.utils import logger

WEB_PORT = int(os.getenv("PORT", "5000"))
PUBLIC_DIR = Path(__file__).parent / "public"

# Active in-memory session tokens: { token_str: user_dict }
ACTIVE_SESSIONS: Dict[str, Dict[str, Any]] = {}
SESSION_LOCK = threading.RLock()


# ==============================================================================
# Helper Functions & Local Auth / Razorpay Handlers
# ==============================================================================

def get_auth_token_from_header(headers, query_params: Optional[dict] = None) -> Optional[str]:
    """Extracts Bearer token from Authorization header or query params."""
    auth_header = headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    if query_params and "token" in query_params:
        tokens = query_params["token"]
        if tokens:
            return tokens[0].strip()
    return None


def issue_session(user: dict) -> str:
    """Issues a cryptographically secure random session token mapped to user."""
    from core.security import generate_secure_token
    session_token = generate_secure_token(32)
    session_data = {
        "user": user,
        "expires_at_ts": time.time() + 86400 * 7
    }
    with SESSION_LOCK:
        ACTIVE_SESSIONS[session_token] = session_data
        # Also map user["id"] for compatibility
        ACTIVE_SESSIONS[user["id"]] = session_data
    return session_token


def get_user_from_token(token: Optional[str]) -> Optional[dict]:
    """Validates session token and returns user dictionary from SQLite/sessions."""
    if not token:
        return None

    now_ts = time.time()
    with SESSION_LOCK:
        if token in ACTIVE_SESSIONS:
            sess = ACTIVE_SESSIONS[token]
            if isinstance(sess, dict) and "expires_at_ts" in sess:
                if now_ts > sess["expires_at_ts"]:
                    del ACTIVE_SESSIONS[token]
                    return None
                return sess.get("user", sess)
            return sess

    # Check if token is a direct user UUID or email in SQLite
    try:
        db = DatabaseManager()
        user = db.get_cloud_user_by_id(token)
        if user:
            with SESSION_LOCK:
                ACTIVE_SESSIONS[token] = {
                    "user": user,
                    "expires_at_ts": now_ts + 86400 * 7
                }
            return user
    except Exception as e:
        logger.warning(f"Error querying user by token: {e}")

    # Fallback demo/local session ONLY if ALLOW_MOCK_AUTH is explicitly set in environment
    if os.getenv("ALLOW_MOCK_AUTH", "0") == "1" and len(token) >= 8:
        user = {
            "id": token,
            "email": f"user_{token[:8]}@sortify.local",
            "display_name": f"User {token[:6]}",
            "email_confirmed_at": datetime.now(timezone.utc).isoformat()
        }
        with SESSION_LOCK:
            ACTIVE_SESSIONS[token] = {
                "user": user,
                "expires_at_ts": now_ts + 86400 * 7
            }
        return user

    return None


def calculate_server_quote(days: int, base_price: float = 100.0, rate: float = 0.10, max_days: int = 30) -> dict:
    """Calculates server-authoritative pricing quote."""
    if days < 1 or days > max_days:
        raise ValueError(f"Storage days must be between 1 and {max_days}")
    
    extension_days = days - 1
    daily_ext_charge = base_price * rate
    ext_price = extension_days * daily_ext_charge
    total_price = base_price + ext_price

    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(days=days)).isoformat()

    return {
        "days": days,
        "base_price": base_price,
        "extension_price": ext_price,
        "total_price": total_price,
        "currency": "INR",
        "expires_at": expires_at,
        "max_days": max_days
    }


def verify_razorpay_hmac_signature(order_id: str, payment_id: str, signature: str, secret_key: Optional[str] = None) -> bool:
    """Cryptographically verifies HMAC-SHA256 signature."""
    if not order_id or not payment_id or not signature:
        return False

    # Mock signature is only permitted if in test mode with test keys
    is_test_mode = (
        (CloudConfig.RAZORPAY_KEY_ID or "").startswith("rzp_test_") and
        os.getenv("ALLOW_MOCK_PAYMENTS", "1") == "1"
    )
    if is_test_mode and signature in ("sig_mock_verified", "mock_signature", "test_signature"):
        return True

    secret = secret_key or CloudConfig.RAZORPAY_KEY_SECRET or "sortify_local_secret"
    payload = f"{order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


# ==============================================================================
# Periodic Expiration Sweep Background Worker (Local Filesystem)
# ==============================================================================

def run_periodic_expiration_sweep():
    """Background thread that deletes expired local storage files every hour."""
    while True:
        try:
            db = DatabaseManager()
            expired_files = db.get_expired_cloud_files()
            for f in expired_files:
                file_id = f["id"]
                storage_path = f.get("storage_path", "")
                full_path = CLOUD_STORAGE_DIR / storage_path
                try:
                    if full_path.exists() and full_path.is_file():
                        full_path.unlink()
                        # Also remove parent file directory if empty
                        if full_path.parent.exists() and not any(full_path.parent.iterdir()):
                            full_path.parent.rmdir()
                except Exception as del_err:
                    logger.warning(f"Error removing expired file on disk: {del_err}")

                db.delete_cloud_file(file_id)
                logger.info(f"[Local Auto-Cleanup] Expired file #{file_id} ({f.get('original_name')}) unlinked and purged from disk.")
        except Exception as e:
            logger.warning(f"Periodic local expiration cleaner error: {e}")
        time.sleep(3600)  # Sweep hourly


# ==============================================================================
# HTTP Request Handler & REST API Router
# ==============================================================================

class SortifyCloudHTTPHandler(SimpleHTTPRequestHandler):
    """Serves static frontend files and handles JSON REST API calls locally."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC_DIR), **kwargs)

    def end_headers(self):
        """Attaches defensive security headers to all responses (static assets and API)."""
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("X-XSS-Protection", "1; mode=block")
        super().end_headers()

    def _get_client_ip(self) -> str:
        """Safely extracts client IP address, checking X-Forwarded-For if proxied."""
        x_forwarded = self.headers.get("X-Forwarded-For")
        if x_forwarded:
            return x_forwarded.split(",")[0].strip()
        client_address = getattr(self, "client_address", None)
        return client_address[0] if client_address else "127.0.0.1"

    def _send_json(self, status_code: int, data: dict):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Entitlement-Id, X-File-Name, X-Is-Zip, X-File-Count, X-Folder-Name, X-SHA256")
        self.end_headers()
        self.wfile.write(body)

    def _serve_404(self):
        """Renders the Google One styled custom 404 error page."""
        not_found_file = PUBLIC_DIR / "404.html"
        if not_found_file.exists():
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            content = not_found_file.read_bytes()
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(content)
        else:
            self._send_json(404, {"error": "Page Not Found"})

    def do_OPTIONS(self):
        """Handles CORS preflight."""
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Entitlement-Id, X-File-Name, X-Is-Zip, X-File-Count, X-Folder-Name, X-SHA256")
        self.end_headers()

    def do_HEAD(self):
        """Handles HEAD probes for clean URLs and health checks."""
        parsed = urlparse(self.path)
        path = parsed.path
        if path == "/api/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            return
        html_page_routes = {
            "/pricing": "pricing.html",
            "/privacy": "privacy.html",
            "/terms": "terms.html",
            "/refund": "refund.html",
            "/verify": "verify.html",
            "/verify-otp": "verify.html",
            "/otp": "verify.html",
            "/login": "login.html",
            "/signin": "login.html",
            "/signup": "signup.html",
            "/register": "signup.html",
            "/forgot": "forgot-password.html",
            "/forgot-password": "forgot-password.html",
            "/reset": "reset-password.html",
            "/reset-password": "reset-password.html",
            "/404": "404.html"
        }
        stripped_path = path.rstrip("/")
        if stripped_path in html_page_routes:
            self.send_response(200 if html_page_routes[stripped_path] != "404.html" else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            return
        return super().do_HEAD()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # ----------------------------------------------------
        # API: Health Check (Readiness Probe)
        # ----------------------------------------------------
        if path == "/api/health":
            self._send_json(200, {
                "status": "ok",
                "app": "Sortify Cloud (Local Engine)",
                "version": "3.0.0",
                "storage_mode": "LOCAL",
                "timestamp": datetime.now(timezone.utc).isoformat()
            })
            return

        # ----------------------------------------------------
        # Route: Google-Style Web Pages (/pricing, /privacy, etc.)
        # ----------------------------------------------------
        html_page_routes = {
            "/pricing": "pricing.html",
            "/privacy": "privacy.html",
            "/terms": "terms.html",
            "/refund": "refund.html",
            "/verify": "verify.html",
            "/verify-otp": "verify.html",
            "/otp": "verify.html",
            "/login": "login.html",
            "/signin": "login.html",
            "/signup": "signup.html",
            "/register": "signup.html",
            "/forgot": "forgot-password.html",
            "/forgot-password": "forgot-password.html",
            "/reset": "reset-password.html",
            "/reset-password": "reset-password.html",
            "/404": "404.html"
        }
        stripped_path = path.rstrip("/")
        if stripped_path in html_page_routes:
            page_name = html_page_routes[stripped_path]
            page_file = PUBLIC_DIR / page_name
            if page_file.exists():
                status_code = 404 if page_name == "404.html" else 200
                self.send_response(status_code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                content = page_file.read_bytes()
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
                return

        # ----------------------------------------------------
        # API: Public Client Config
        # ----------------------------------------------------
        if path == "/api/config":
            config_data = CloudConfig.get_public_config()
            config_data["storage_mode"] = "LOCAL"
            self._send_json(200, config_data)
            return

        # ----------------------------------------------------
        # API: Storage Pricing Plans
        # ----------------------------------------------------
        if path == "/api/storage/plans":
            self._send_json(200, {
                "currency": "INR",
                "max_storage_days": CloudConfig.MAX_STORAGE_DAYS,
                "plans": CloudConfig.get_storage_plans()
            })
            return

        # ----------------------------------------------------
        # API: Current Authenticated User Session
        # ----------------------------------------------------
        if path == "/api/auth/user":
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized. Please sign in."})
                return
            self._send_json(200, {"user": user})
            return

        # ----------------------------------------------------
        # API: List User Cloud Files (from Local SQLite)
        # ----------------------------------------------------
        if path == "/api/files":
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized. Please sign in."})
                return

            db = DatabaseManager()
            files = db.get_cloud_files(user["id"])
            self._send_json(200, {"files": files})
            return

        # ----------------------------------------------------
        # API: User Storage Stats (from Local SQLite)
        # ----------------------------------------------------
        if path == "/api/stats":
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return

            db = DatabaseManager()
            stats = db.get_cloud_stats(user["id"])
            stats["max_days"] = CloudConfig.MAX_STORAGE_DAYS
            self._send_json(200, stats)
            return

        # ----------------------------------------------------
        # API: Pending Verified Entitlements
        # ----------------------------------------------------
        if path == "/api/entitlements/pending":
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return

            db = DatabaseManager()
            pending = db.get_active_entitlements(user["id"])
            self._send_json(200, {"pending_entitlements": pending})
            return

        # ----------------------------------------------------
        # API: Direct Local File Download (Streaming from Disk)
        # ----------------------------------------------------
        m_download = re.match(r"^/api/files/([a-zA-Z0-9_-]+)/download$", path)
        if m_download:
            file_id = m_download.group(1)
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return

            db = DatabaseManager()
            cf = db.get_cloud_file_by_id(file_id, user["id"])
            if not cf or cf.get("status") == "DELETED":
                self._send_json(404, {"error": "File not found or has been deleted."})
                return

            from core.security import safe_resolve_storage_path, sanitize_filename
            storage_path = cf.get("storage_path", "")
            file_disk_path = safe_resolve_storage_path(CLOUD_STORAGE_DIR, storage_path)
            if not file_disk_path or not file_disk_path.exists() or not file_disk_path.is_file():
                self._send_json(404, {"error": "File object missing on local storage disk or path is invalid."})
                return

            # Stream binary file safely
            try:
                mime_type = cf.get("mime_type") or mimetypes.guess_type(cf.get("original_name", ""))[0] or "application/octet-stream"
                file_bytes = file_disk_path.read_bytes()
                orig_name = sanitize_filename(cf.get("original_name", "download.bin")).replace('"', '')

                self.send_response(200)
                self.send_header("Content-Type", mime_type)
                self.send_header("Content-Length", str(len(file_bytes)))
                self.send_header("Content-Disposition", f'attachment; filename="{orig_name}"')
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(file_bytes)
                return
            except Exception as stream_err:
                logger.error(f"Error streaming local download file {file_id}: {stream_err}")
                self._send_json(500, {"error": f"Download stream failed: {stream_err}"})
                return

        # ----------------------------------------------------
        # API: Generate Download URL (Direct local URL)
        # ----------------------------------------------------
        m_url = re.match(r"^/api/files/([a-zA-Z0-9_-]+)/download-url$", path)
        if m_url:
            file_id = m_url.group(1)
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return

            db = DatabaseManager()
            cf = db.get_cloud_file_by_id(file_id, user["id"])
            if not cf or cf.get("status") == "DELETED":
                self._send_json(404, {"error": "File not found or permission denied"})
                return

            download_url = f"/api/files/{file_id}/download?token={token}"
            self._send_json(200, {"download_url": download_url, "file": cf})
            return

        # ----------------------------------------------------
        # API: Verify Email Token (GET for direct browser link click)
        # ----------------------------------------------------
        if path == "/api/auth/verify-token":
            token = query.get("token", [""])[0]
            if not token:
                self._send_json(400, {"error": "Verification token is required."})
                return
            db = DatabaseManager()
            ok, msg, user = db.verify_email_token(token)
            if ok:
                if user:
                    with SESSION_LOCK:
                        ACTIVE_SESSIONS[user["id"]] = user
                self._send_json(200, {"success": True, "message": msg, "user": user})
            else:
                self._send_json(400, {"error": msg})
            return

        # ----------------------------------------------------
        # Default: Static Web Files or Custom 404 Error Page
        # ----------------------------------------------------
        clean_rel = path.lstrip("/") or "index.html"
        target_file = (PUBLIC_DIR / clean_rel).resolve()
        try:
            target_file.relative_to(PUBLIC_DIR.resolve())
            if target_file.is_file():
                return super().do_GET()
        except (ValueError, Exception):
            pass

        return self._serve_404()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # ----------------------------------------------------
        # API: Direct Local Binary File Upload Stream
        # ----------------------------------------------------
        if path == "/api/upload/file":
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized. Please sign in."})
                return

            user_id = user["id"]
            entitlement_id = self.headers.get("X-Entitlement-Id", "")
            if not entitlement_id:
                self._send_json(403, {"error": "Upload authorization denied: Missing verified storage entitlement."})
                return

            db = DatabaseManager()
            ent = db.get_entitlement_by_id(entitlement_id, user_id)
            if not ent or ent.get("status") not in ("ACTIVE", "PAID"):
                self._send_json(403, {"error": "Upload authorization denied: Storage entitlement is inactive or expired."})
                return

            content_length = int(self.headers.get("Content-Length", 0))
            if content_length <= 0:
                self._send_json(400, {"error": "Upload payload is empty."})
                return

            capacity_bytes = int(ent.get("capacity_bytes", 1073741824))
            if content_length > capacity_bytes:
                self._send_json(403, {
                    "error": f"Uploaded file size ({content_length} bytes) exceeds purchased plan capacity ({capacity_bytes} bytes)."
                })
                return

            # Read file bytes directly from request stream
            file_bytes = self.rfile.read(content_length)

            from core.security import sanitize_filename
            original_name = unquote(self.headers.get("X-File-Name", "uploaded_file.bin"))
            safe_name = sanitize_filename(original_name, fallback="upload.bin")
            is_zip = self.headers.get("X-Is-Zip", "0") in ("1", "true", "True")
            file_count = int(self.headers.get("X-File-Count", "1"))
            raw_folder = unquote(self.headers.get("X-Folder-Name", "")) or None
            folder_name = sanitize_filename(raw_folder) if raw_folder else None
            sha256 = self.headers.get("X-SHA256", "") or hashlib.sha256(file_bytes).hexdigest()

            file_id = str(uuid.uuid4())
            stored_name = f"{file_id[:8]}_{safe_name}"
            rel_storage_path = f"{user_id}/{file_id}/{stored_name}"
            
            # Save file to disk
            target_dir = CLOUD_STORAGE_DIR / user_id / file_id
            target_dir.mkdir(parents=True, exist_ok=True)
            target_file_path = target_dir / stored_name
            target_file_path.write_bytes(file_bytes)

            expires_at = ent.get("expires_at") or (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
            cloud_file = {
                "id": file_id,
                "user_id": user_id,
                "original_name": safe_name,
                "stored_name": stored_name,
                "storage_path": rel_storage_path,
                "file_size": content_length,
                "mime_type": "application/zip" if is_zip else (mimetypes.guess_type(safe_name)[0] or "application/octet-stream"),
                "is_zip": 1 if is_zip else 0,
                "file_count": file_count,
                "folder_name": folder_name,
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "expires_at": expires_at,
                "status": "ACTIVE",
                "sha256": sha256
            }

            db.save_cloud_file(cloud_file)
            db.link_entitlement_to_file(entitlement_id, file_id)

            logger.info(f"Local Cloud file '{safe_name}' ({content_length} bytes) stored at {target_file_path}")
            self._send_json(200, {"success": True, "file": cloud_file})
            return

        # Enforce maximum 2 MB body size on JSON endpoints to prevent memory DoS
        content_length = int(self.headers.get("Content-Length", 0))
        if path != "/api/upload/file" and content_length > 2 * 1024 * 1024:
            self._send_json(413, {"error": "Payload Too Large: JSON request body must not exceed 2 MB."})
            return

        # Read JSON body for remaining endpoints
        body_bytes = self.rfile.read(content_length) if content_length > 0 else b"{}"
        body = {}
        if body_bytes:
            try:
                body = json.loads(body_bytes.decode("utf-8"))
            except Exception:
                body = {}

        # Base URL for email callback links
        host_hdr = self.headers.get("Host") or f"127.0.0.1:{WEB_PORT}"
        base_url = f"http://{host_hdr}"

        # ----------------------------------------------------
        # API: Local Auth (Sign Up with Email Verification Link & OTP)
        # ----------------------------------------------------
        if path == "/api/auth/signup":
            client_ip = self._get_client_ip()
            from core.security import GLOBAL_RATE_LIMITER
            allowed, _, retry_after = GLOBAL_RATE_LIMITER.is_allowed(f"signup:{client_ip}", max_requests=10, window_seconds=3600)
            if not allowed:
                self._send_json(429, {"error": f"Too many registration requests. Please wait {int(retry_after)} seconds."})
                return

            email = body.get("email", "").strip().lower()
            password = body.get("password", "")
            display_name = body.get("display_name", "").strip() or email.split("@")[0].capitalize()
            if not email:
                self._send_json(400, {"error": "Email is required."})
                return
            if len(password) < 6:
                self._send_json(400, {"error": "Password must be at least 6 characters."})
                return

            db = DatabaseManager()
            ok, user, err_msg = db.create_cloud_user(email, password, display_name)
            if not ok or not user:
                self._send_json(409, {"error": err_msg or "An account with this email already exists. Please sign in."})
                return

            token = issue_session(user)

            # Generate Email Verification Token & 6-digit OTP
            v_token = db.create_email_verification_token(user["id"], email)
            otp_code = db.generate_otp(email, purpose="verification")
            EmailService.send_verification_email(email, v_token, otp_code, base_url)

            self._send_json(200, {
                "session": {
                    "access_token": token,
                    "user": user
                },
                "message": "Account created! Verification code and link sent to your email."
            })
            return

        # ----------------------------------------------------
        # API: Local Auth (Sign In with Password)
        # ----------------------------------------------------
        if path == "/api/auth/signin":
            client_ip = self._get_client_ip()
            from core.security import GLOBAL_RATE_LIMITER
            allowed, _, retry_after = GLOBAL_RATE_LIMITER.is_allowed(f"signin:{client_ip}", max_requests=10, window_seconds=60)
            if not allowed:
                self._send_json(429, {"error": f"Too many login attempts. Please wait {int(retry_after)} seconds."})
                return

            email = body.get("email", "").strip().lower()
            password = body.get("password", "")
            if not email or not password:
                self._send_json(400, {"error": "Email and password are required."})
                return

            db = DatabaseManager()
            user = db.authenticate_cloud_user(email, password)
            if not user:
                self._send_json(401, {"error": "Invalid email or password. Please verify your credentials or reset your password."})
                return

            token = issue_session(user)

            self._send_json(200, {
                "session": {
                    "access_token": token,
                    "user": user
                }
            })
            return

        # ----------------------------------------------------
        # API: Continue with Google OAuth2
        # ----------------------------------------------------
        if path == "/api/auth/google":
            email = body.get("email", "").strip().lower()
            display_name = body.get("display_name") or body.get("name")
            cred = body.get("credential", "")

            # If credential JWT token is passed from Google Identity Services
            if cred and not email:
                try:
                    import base64
                    payload_part = cred.split(".")[1]
                    payload_part += "=" * ((4 - len(payload_part) % 4) % 4)
                    decoded_json = json.loads(base64.urlsafe_b64decode(payload_part).decode("utf-8"))
                    email = decoded_json.get("email", "").strip().lower()
                    display_name = decoded_json.get("name") or display_name
                except Exception as e:
                    logger.warning(f"Error parsing Google credential JWT: {e}")

            if not email:
                self._send_json(400, {"error": "Google sign-in failed: Could not determine verified email."})
                return

            db = DatabaseManager()
            user = db.create_or_get_google_user(email, display_name)
            token = issue_session(user)

            self._send_json(200, {
                "session": {
                    "access_token": token,
                    "user": user
                },
                "message": "Signed in with Google successfully!"
            })
            return

        # ----------------------------------------------------
        # API: Send 6-Digit Email OTP (Login / Verification / Reset)
        # ----------------------------------------------------
        if path == "/api/auth/send-otp":
            email = body.get("email", "").strip().lower()
            purpose = body.get("purpose", "login").lower()
            if not email:
                self._send_json(400, {"error": "Email is required."})
                return

            client_ip = self._get_client_ip()
            from core.security import GLOBAL_RATE_LIMITER
            allowed, _, retry_after = GLOBAL_RATE_LIMITER.is_allowed(f"send_otp:{client_ip}:{email}", max_requests=5, window_seconds=300)
            if not allowed:
                self._send_json(429, {"error": f"Too many OTP requests. Please wait {int(retry_after)} seconds before requesting a new code."})
                return

            db = DatabaseManager()
            otp_code = db.generate_otp(email, purpose=purpose)

            if purpose == "login":
                EmailService.send_login_otp_email(email, otp_code)
            elif purpose == "reset":
                r_info = db.create_password_reset_token(email)
                r_token = r_info["token"] if r_info else ""
                EmailService.send_password_reset_email(email, r_token, otp_code, base_url)
            elif purpose == "verification":
                user = db.create_or_get_cloud_user(email, "otp_user")
                v_token = db.create_email_verification_token(user["id"], email)
                EmailService.send_verification_email(email, v_token, otp_code, base_url)

            self._send_json(200, {
                "success": True,
                "message": f"6-digit code sent to {email}. Please check your inbox or spam folder."
            })
            return

        # ----------------------------------------------------
        # API: Verify 6-Digit Email OTP
        # ----------------------------------------------------
        if path == "/api/auth/verify-otp":
            email = body.get("email", "").strip().lower()
            otp_code = body.get("otp_code", "").strip()
            purpose = body.get("purpose", "login").lower()
            if not email or not otp_code:
                self._send_json(400, {"error": "Email and 6-digit OTP code are required."})
                return

            client_ip = self._get_client_ip()
            from core.security import GLOBAL_RATE_LIMITER
            allowed, _, retry_after = GLOBAL_RATE_LIMITER.is_allowed(f"verify_otp:{client_ip}", max_requests=10, window_seconds=60)
            if not allowed:
                self._send_json(429, {"error": f"Too many verification attempts. Please wait {int(retry_after)} seconds."})
                return

            db = DatabaseManager()
            ok, msg, user = db.verify_otp(email, otp_code, purpose=purpose)
            if not ok or not user:
                self._send_json(400, {"error": msg or "Invalid or expired OTP code."})
                return

            token = issue_session(user)

            self._send_json(200, {
                "success": True,
                "session": {
                    "access_token": token,
                    "user": user
                },
                "message": "OTP verified successfully!"
            })
            return

        # ----------------------------------------------------
        # API: Password Reset Request (Forgot Password)
        # ----------------------------------------------------
        if path in ("/api/auth/forgot", "/api/auth/forgot-password"):
            email = body.get("email", "").strip().lower()
            if not email:
                self._send_json(400, {"error": "Email address is required."})
                return

            client_ip = self._get_client_ip()
            from core.security import GLOBAL_RATE_LIMITER
            allowed, _, retry_after = GLOBAL_RATE_LIMITER.is_allowed(f"forgot:{client_ip}:{email}", max_requests=5, window_seconds=300)
            if not allowed:
                self._send_json(429, {"error": f"Too many password reset requests. Please wait {int(retry_after)} seconds."})
                return

            db = DatabaseManager()
            reset_info = db.create_password_reset_token(email)
            if reset_info:
                otp_code = db.generate_otp(email, purpose="reset")
                EmailService.send_password_reset_email(email, reset_info["token"], otp_code, base_url)

            self._send_json(200, {
                "success": True,
                "message": "If an account matches that email address, password reset instructions and OTP code have been sent."
            })
            return

        # ----------------------------------------------------
        # API: Confirm Password Reset
        # ----------------------------------------------------
        if path == "/api/auth/reset-password":
            token = body.get("token", "").strip()
            email = body.get("email", "").strip().lower()
            otp_code = body.get("otp_code", "").strip()
            password = body.get("password", "")

            if not password or len(password) < 6:
                self._send_json(400, {"error": "New password must be at least 6 characters."})
                return

            pw_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
            db = DatabaseManager()

            # Case A: Reset via token URL
            if token:
                ok, msg = db.verify_and_reset_password(token, pw_hash)
                if ok:
                    self._send_json(200, {"success": True, "message": msg})
                else:
                    self._send_json(400, {"error": msg})
                return

            # Case B: Reset via 6-digit OTP code
            if email and otp_code:
                ok, msg, user = db.verify_otp(email, otp_code, purpose="reset")
                if not ok or not user:
                    self._send_json(400, {"error": msg or "Invalid or expired OTP code."})
                    return

                # Update user password
                with db.get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("UPDATE cloud_users SET password_hash = ? WHERE id = ?", (pw_hash, user["id"]))
                    conn.commit()

                self._send_json(200, {"success": True, "message": "Password updated successfully! You can now sign in."})
                return

            self._send_json(400, {"error": "Either reset token or email + OTP code is required."})
            return

        # ----------------------------------------------------
        # API: Resend Verification Email (Authenticated User)
        # ----------------------------------------------------
        if path == "/api/auth/send-verification":
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized. Please sign in."})
                return

            email = user["email"]
            db = DatabaseManager()
            v_token = db.create_email_verification_token(user["id"], email)
            otp_code = db.generate_otp(email, purpose="verification")
            EmailService.send_verification_email(email, v_token, otp_code, base_url)

            self._send_json(200, {
                "success": True,
                "message": f"Verification code sent to {email}."
            })
            return

        # ----------------------------------------------------
        # API: Local Auth (Sign Out)
        # ----------------------------------------------------
        if path == "/api/auth/signout":
            token = get_auth_token_from_header(self.headers, query)
            if token and token in ACTIVE_SESSIONS:
                with SESSION_LOCK:
                    ACTIVE_SESSIONS.pop(token, None)
            self._send_json(200, {"success": True})
            return

        # ----------------------------------------------------
        # API: Create Razorpay Order (Tiered Storage Plans)
        # ----------------------------------------------------
        if path == "/api/payment/create-order":
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized. Please sign in."})
                return

            plan_id = body.get("plan_id", "1gb")
            file_size = int(body.get("file_size", 0))
            plan = CloudConfig.get_plan_by_id(plan_id)
            if not plan:
                self._send_json(400, {"error": f"Invalid storage plan '{plan_id}'"})
                return

            if file_size > 0 and file_size > plan["capacity_bytes"]:
                self._send_json(400, {
                    "error": f"Your file ({file_size} bytes) is larger than the {plan['name']} ({plan['capacity_bytes']} bytes). Please select a larger storage plan."
                })
                return

            price_inr = float(plan["price_inr"])
            ok, err_msg, order_info = RazorpayPaymentEngine.create_order(
                amount_inr=price_inr,
                user_id=user["id"],
                currency="INR",
                plan_id=plan["id"]
            )
            if not ok or not order_info:
                self._send_json(500, {"error": err_msg or "Failed to initialize payment order"})
                return

            db = DatabaseManager()
            db.create_payment_record({
                "id": str(uuid.uuid4()),
                "user_id": user["id"],
                "razorpay_order_id": order_info.order_id,
                "amount": price_inr,
                "currency": "INR",
                "status": "CREATED",
                "created_at": datetime.now(timezone.utc).isoformat()
            })

            self._send_json(200, {
                "order_id": order_info.order_id,
                "amount_inr": price_inr,
                "amount_subunits": order_info.amount_subunits,
                "currency": order_info.currency,
                "key_id": order_info.key_id or CloudConfig.RAZORPAY_KEY_ID or "rzp_test_sortify_local",
                "is_mock": order_info.is_mock,
                "plan_id": plan["id"],
                "plan_name": plan["name"],
                "capacity_bytes": plan["capacity_bytes"],
                "retention_days": plan["retention_days"]
            })
            return

        # ----------------------------------------------------
        # API: Verify Razorpay Payment & Grant Storage Entitlement
        # ----------------------------------------------------
        if path == "/api/payment/verify":
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return

            order_id = body.get("order_id", "").strip()
            payment_id = body.get("payment_id", "").strip()
            signature = body.get("signature", "").strip()
            plan_id = body.get("plan_id", "1gb")

            if not order_id or not signature:
                self._send_json(400, {"error": "Missing order_id or signature for payment verification."})
                return

            if not payment_id:
                payment_id = f"pay_test_{uuid.uuid4().hex[:10]}"

            is_valid = verify_razorpay_hmac_signature(order_id, payment_id, signature)
            if not is_valid:
                self._send_json(400, {"error": "Invalid payment signature."})
                return

            plan = CloudConfig.get_plan_by_id(plan_id) or CloudConfig.get_storage_plans()[0]
            now_dt = datetime.now(timezone.utc)
            now_iso = now_dt.isoformat()
            expires_at = (now_dt + timedelta(days=plan["retention_days"])).isoformat()
            ent_id = str(uuid.uuid4())

            db = DatabaseManager()
            db.create_storage_entitlement({
                "id": ent_id,
                "user_id": user["id"],
                "payment_id": payment_id,
                "plan_id": plan["id"],
                "capacity_bytes": plan["capacity_bytes"],
                "amount_paid": plan["price_inr"],
                "currency": "INR",
                "storage_days": plan["retention_days"],
                "started_at": now_iso,
                "expires_at": expires_at,
                "max_days": CloudConfig.MAX_STORAGE_DAYS,
                "status": "ACTIVE"
            })
            db.verify_payment_record(order_id, payment_id, signature)

            self._send_json(200, {
                "verified": True,
                "entitlement_id": ent_id,
                "upload_session_id": str(uuid.uuid4()),
                "plan_id": plan["id"],
                "plan_name": plan["name"],
                "capacity_bytes": plan["capacity_bytes"],
                "storage_days": plan["retention_days"],
                "expires_at": expires_at
            })
            return

        # ----------------------------------------------------
        # API: Complete Upload Metadata (Alternative/JSON Registration)
        # ----------------------------------------------------
        if path == "/api/upload/complete":
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return

            user_id = user["id"]
            entitlement_id = body.get("entitlement_id")
            if not entitlement_id:
                self._send_json(403, {"error": "Upload authorization denied: Missing verified storage entitlement."})
                return

            db = DatabaseManager()
            ent = db.get_entitlement_by_id(entitlement_id, user_id)
            if not ent or ent.get("status") not in ("ACTIVE", "PAID"):
                self._send_json(403, {"error": "Upload authorization denied: Invalid or expired storage entitlement."})
                return

            file_size = int(body.get("file_size", 0))
            capacity_bytes = int(ent.get("capacity_bytes", 1073741824))
            if file_size > capacity_bytes:
                self._send_json(403, {
                    "error": f"Upload denied: Uploaded file size ({file_size} bytes) exceeds purchased plan capacity."
                })
                return

            from core.security import sanitize_filename
            original_name = sanitize_filename(body.get("original_name", "unnamed.zip"))
            stored_name = f"{uuid.uuid4().hex[:8]}_{original_name}"
            storage_path = f"{user_id}/{uuid.uuid4()}/{stored_name}"
            is_zip = bool(body.get("is_zip", False))
            file_count = int(body.get("file_count", 1))
            folder_name = sanitize_filename(body.get("folder_name", "")) if body.get("folder_name") else None
            expires_at = ent.get("expires_at") or (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
            sha256 = body.get("sha256")

            file_id = str(uuid.uuid4())
            cloud_file = {
                "id": file_id,
                "user_id": user_id,
                "original_name": original_name,
                "stored_name": stored_name,
                "storage_path": storage_path,
                "file_size": file_size,
                "mime_type": "application/zip" if is_zip else "application/octet-stream",
                "is_zip": 1 if is_zip else 0,
                "file_count": file_count,
                "folder_name": folder_name,
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
                "expires_at": expires_at,
                "status": "ACTIVE",
                "sha256": sha256
            }

            db.save_cloud_file(cloud_file)
            db.link_entitlement_to_file(entitlement_id, file_id)
            self._send_json(200, {"success": True, "file": cloud_file})
            return

        # ----------------------------------------------------
        # API: Complete Retrieval & Instant Auto-Purge from Local Storage
        # ----------------------------------------------------
        m_retrieval = re.match(r"^/api/files/([a-zA-Z0-9_-]+)/complete-retrieval$", path)
        if m_retrieval:
            file_id = m_retrieval.group(1)
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return

            db = DatabaseManager()
            cf = db.get_cloud_file_by_id(file_id, user["id"])
            if cf:
                from core.security import safe_resolve_storage_path
                storage_path = cf.get("storage_path", "")
                file_disk_path = safe_resolve_storage_path(CLOUD_STORAGE_DIR, storage_path)
                try:
                    if file_disk_path and file_disk_path.exists() and file_disk_path.is_file():
                        file_disk_path.unlink()
                        if file_disk_path.parent.exists() and not any(file_disk_path.parent.iterdir()):
                            file_disk_path.parent.rmdir()
                except Exception as del_err:
                    logger.warning(f"Error purging file on disk: {del_err}")

                db.delete_cloud_file(file_id, user["id"])
                logger.info(f"[Local Auto-Purge] Deleted file #{file_id} from disk on download completion.")

                self._send_json(200, {
                    "success": True,
                    "message": "File downloaded and auto-purged from cloud storage."
                })
            else:
                self._send_json(404, {"error": "File not found"})
            return

        # ----------------------------------------------------
        # API: Extend Storage Duration (in Local SQLite)
        # ----------------------------------------------------
        m_extend = re.match(r"^/api/files/([a-zA-Z0-9_-]+)/extend$", path)
        if m_extend:
            file_id = m_extend.group(1)
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return

            additional_days = int(body.get("additional_days", 3))
            db = DatabaseManager()
            cf = db.get_cloud_file_by_id(file_id, user["id"])
            if not cf:
                self._send_json(404, {"error": "File not found"})
                return

            curr_exp = datetime.fromisoformat(cf["expires_at"].replace("Z", "+00:00"))
            orig_up = datetime.fromisoformat(cf["uploaded_at"].replace("Z", "+00:00"))
            new_exp = curr_exp + timedelta(days=additional_days)
            max_allowed = orig_up + timedelta(days=CloudConfig.MAX_STORAGE_DAYS)
            if new_exp > max_allowed:
                self._send_json(400, {"error": f"Extension exceeds 30-day limit. Max expiration is {max_allowed.isoformat()[:10]}."})
                return

            db.extend_cloud_file(file_id, new_exp.isoformat())
            self._send_json(200, {"success": True, "new_expires_at": new_exp.isoformat()})
            return

        self._send_json(404, {"error": "API route not found"})

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # ----------------------------------------------------
        # API: Permanent File Deletion
        # ----------------------------------------------------
        m_del = re.match(r"^/api/files/([a-zA-Z0-9_-]+)$", path)
        if m_del:
            file_id = m_del.group(1)
            token = get_auth_token_from_header(self.headers, query)
            user = get_user_from_token(token)
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return

            db = DatabaseManager()
            cf = db.get_cloud_file_by_id(file_id, user["id"])
            if cf:
                from core.security import safe_resolve_storage_path
                storage_path = cf.get("storage_path", "")
                file_disk_path = safe_resolve_storage_path(CLOUD_STORAGE_DIR, storage_path)
                try:
                    if file_disk_path and file_disk_path.exists() and file_disk_path.is_file():
                        file_disk_path.unlink()
                        if file_disk_path.parent.exists() and not any(file_disk_path.parent.iterdir()):
                            file_disk_path.parent.rmdir()
                except Exception as del_err:
                    logger.warning(f"Error removing file from disk: {del_err}")

                db.delete_cloud_file(file_id, user["id"])
                self._send_json(200, {"success": True})
            else:
                self._send_json(404, {"error": "File not found"})
            return

        self._send_json(404, {"error": "Endpoint not found"})


# ==============================================================================
# Server Starter
# ==============================================================================

def start_server(host: str = "127.0.0.1", port: int = WEB_PORT):
    """Starts the Sortify Local Cloud HTTP Server."""
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    CLOUD_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    
    # Initialize SQLite database tables
    DatabaseManager()
    logger.info("Sortify Local Cloud Storage initialized on local disk.")

    # Start background cleanup worker thread
    cleanup_thread = threading.Thread(target=run_periodic_expiration_sweep, daemon=True)
    cleanup_thread.start()

    server_address = (host, port)
    httpd = HTTPServer(server_address, SortifyCloudHTTPHandler)
    logger.info(f"Sortify Cloud Web Application Server running at http://{host}:{port}")
    print(f"==================================================")
    print(f"  SORTIFY CLOUD WEB SERVER RUNNING ON PORT {port} ")
    print(f"  URL: http://{host}:{port}                       ")
    print(f"  STORAGE MODE: LOCAL (Offline SQLite & Disk)     ")
    print(f"==================================================")
    try:
        httpd.serve_forever()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Sortify Cloud Web Server stopping...")
    finally:
        httpd.server_close()
        logger.info("Sortify Cloud Web Server stopped cleanly.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Sortify Cloud Web Server")
    parser.add_argument("--host", "-H", default=os.getenv("CLOUD_SERVER_HOST", "127.0.0.1"), help="Host address to bind (default: 127.0.0.1)")
    parser.add_argument("--port", "-p", type=int, default=int(os.getenv("CLOUD_SERVER_PORT", "5000")), help="Port to bind (default: 5000)")
    args = parser.parse_args()

    raw_h = args.host
    if "://" in raw_h:
        from urllib.parse import urlparse
        bind_host = urlparse(raw_h).hostname or "127.0.0.1"
    else:
        bind_host = raw_h.split(":")[0] if ":" in raw_h else raw_h

    start_server(host=bind_host, port=args.port)
