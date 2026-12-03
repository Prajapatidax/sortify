"""
Sortify - SQLite Database Manager
"""

import sqlite3
import threading
from pathlib import Path
from typing import List, Dict, Any, Optional
from config import DB_PATH
from core.utils import logger
from core.models import OrganizationOperation, WatchedFolderInfo

class DatabaseManager:
    """Thread-safe SQLite Database Interface."""
    
    _instance = None
    _lock = threading.RLock()

    def __new__(cls, db_file: Path = DB_PATH):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(DatabaseManager, cls).__new__(cls)
                cls._instance.db_file = db_file
                cls._instance._init_db()
            return cls._instance

    def get_connection(self) -> sqlite3.Connection:
        """Returns a connection instance for SQLite."""
        conn = sqlite3.connect(str(self.db_file))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Initializes SQLite tables if they do not exist."""
        with self._lock:
            try:
                with self.get_connection() as conn:
                    cursor = conn.cursor()
                    
                    # Table 1: History
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS history (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            timestamp TEXT NOT NULL,
                            source_path TEXT NOT NULL,
                            dest_path TEXT NOT NULL,
                            operation_type TEXT NOT NULL,
                            category TEXT NOT NULL,
                            subcategory TEXT NOT NULL,
                            file_size INTEGER NOT NULL,
                            is_undone INTEGER DEFAULT 0
                        )
                    """)

                    # Table 2: Search History
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS search_history (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            timestamp TEXT NOT NULL,
                            query TEXT NOT NULL,
                            category_filter TEXT,
                            result_count INTEGER DEFAULT 0
                        )
                    """)

                    # Table 3: Key-Value Settings Store
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS settings (
                            key TEXT PRIMARY KEY,
                            value TEXT NOT NULL
                        )
                    """)

                    # Table 4: Daily Aggregate Statistics
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS statistics (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            date TEXT UNIQUE NOT NULL,
                            total_organized INTEGER DEFAULT 0,
                            total_bytes INTEGER DEFAULT 0,
                            category_counts_json TEXT DEFAULT '{}'
                        )
                    """)

                    # Table 5: Watched Folders
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS watched_folders (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            folder_path TEXT UNIQUE NOT NULL,
                            is_recursive INTEGER DEFAULT 1,
                            is_active INTEGER DEFAULT 1,
                            created_at TEXT NOT NULL
                        )
                    """)

                    # Table 6: Integrity Scans
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS integrity_scans (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            target_path TEXT NOT NULL,
                            timestamp TEXT NOT NULL,
                            total_files INTEGER DEFAULT 0,
                            healthy_count INTEGER DEFAULT 0,
                            warning_count INTEGER DEFAULT 0,
                            corrupted_count INTEGER DEFAULT 0,
                            unreadable_count INTEGER DEFAULT 0,
                            unsupported_count INTEGER DEFAULT 0,
                            empty_count INTEGER DEFAULT 0,
                            total_bytes INTEGER DEFAULT 0,
                            duration REAL DEFAULT 0.0
                        )
                    """)

                    # Table 7: Integrity Results
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS integrity_results (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            scan_id INTEGER NOT NULL,
                            file_path TEXT NOT NULL,
                            file_name TEXT NOT NULL,
                            file_size INTEGER NOT NULL,
                            file_type TEXT NOT NULL,
                            detected_format TEXT DEFAULT 'Unknown',
                            mime_type TEXT DEFAULT 'application/octet-stream',
                            status TEXT NOT NULL,
                            validation_level TEXT DEFAULT 'BASIC',
                            confidence REAL DEFAULT 0.5,
                            validator_name TEXT NOT NULL,
                            reason TEXT,
                            sha256_hash TEXT,
                            scan_duration REAL DEFAULT 0.0,
                            details_json TEXT DEFAULT '{}',
                            FOREIGN KEY(scan_id) REFERENCES integrity_scans(id) ON DELETE CASCADE
                        )
                    """)

                    # Column Migration for existing SQLite DB files
                    for col_sql in [
                        "ALTER TABLE integrity_scans ADD COLUMN empty_count INTEGER DEFAULT 0",
                        "ALTER TABLE integrity_results ADD COLUMN detected_format TEXT DEFAULT 'Unknown'",
                        "ALTER TABLE integrity_results ADD COLUMN mime_type TEXT DEFAULT 'application/octet-stream'",
                        "ALTER TABLE integrity_results ADD COLUMN validation_level TEXT DEFAULT 'BASIC'",
                        "ALTER TABLE integrity_results ADD COLUMN confidence REAL DEFAULT 0.5",
                        "ALTER TABLE auth_otp_codes ADD COLUMN attempts INTEGER DEFAULT 0"
                    ]:
                        try:
                            cursor.execute(col_sql)
                        except sqlite3.OperationalError:
                            pass

                    # Table 8: Access Scans
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS access_scans (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            target_path TEXT NOT NULL,
                            timestamp TEXT NOT NULL,
                            total_files INTEGER DEFAULT 0,
                            readable_count INTEGER DEFAULT 0,
                            writable_count INTEGER DEFAULT 0,
                            read_write_count INTEGER DEFAULT 0,
                            read_only_count INTEGER DEFAULT 0,
                            inaccessible_count INTEGER DEFAULT 0,
                            unknown_count INTEGER DEFAULT 0,
                            total_bytes INTEGER DEFAULT 0,
                            duration REAL DEFAULT 0.0
                        )
                    """)

                    # Table 9: Access Results
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS access_results (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            scan_id INTEGER NOT NULL,
                            file_path TEXT NOT NULL,
                            file_name TEXT NOT NULL,
                            file_size INTEGER NOT NULL,
                            readable INTEGER DEFAULT 0,
                            writable INTEGER DEFAULT 0,
                            directory_writable INTEGER DEFAULT 0,
                            status TEXT NOT NULL,
                            reason TEXT,
                            checked_at TEXT NOT NULL,
                            FOREIGN KEY(scan_id) REFERENCES access_scans(id) ON DELETE CASCADE
                        )
                    """)

                    # Table 10: Local Cloud Users
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS cloud_users (
                            id TEXT PRIMARY KEY,
                            email TEXT UNIQUE NOT NULL,
                            password_hash TEXT NOT NULL,
                            display_name TEXT,
                            email_confirmed_at TEXT,
                            created_at TEXT NOT NULL
                        )
                    """)

                    # Table 11: Local Cloud Files
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS cloud_files (
                            id TEXT PRIMARY KEY,
                            user_id TEXT NOT NULL,
                            original_name TEXT NOT NULL,
                            stored_name TEXT NOT NULL,
                            storage_path TEXT NOT NULL,
                            file_size INTEGER NOT NULL,
                            mime_type TEXT DEFAULT 'application/octet-stream',
                            is_zip INTEGER DEFAULT 0,
                            file_count INTEGER DEFAULT 1,
                            folder_name TEXT,
                            uploaded_at TEXT NOT NULL,
                            expires_at TEXT NOT NULL,
                            status TEXT DEFAULT 'ACTIVE',
                            sha256 TEXT,
                            deleted_at TEXT
                        )
                    """)

                    # Table 12: Local Storage Entitlements (Pay-First)
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS storage_entitlements (
                            id TEXT PRIMARY KEY,
                            user_id TEXT NOT NULL,
                            payment_id TEXT,
                            plan_id TEXT NOT NULL,
                            capacity_bytes INTEGER NOT NULL,
                            amount_paid REAL NOT NULL,
                            currency TEXT DEFAULT 'INR',
                            storage_days INTEGER DEFAULT 30,
                            started_at TEXT NOT NULL,
                            expires_at TEXT NOT NULL,
                            max_days INTEGER DEFAULT 30,
                            cloud_file_id TEXT,
                            status TEXT DEFAULT 'ACTIVE',
                            created_at TEXT NOT NULL
                        )
                    """)

                    # Table 13: Local Cloud Payments
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS cloud_payments (
                            id TEXT PRIMARY KEY,
                            user_id TEXT NOT NULL,
                            razorpay_order_id TEXT UNIQUE NOT NULL,
                            razorpay_payment_id TEXT,
                            razorpay_signature TEXT,
                            amount REAL NOT NULL,
                            currency TEXT DEFAULT 'INR',
                            status TEXT DEFAULT 'CREATED',
                            created_at TEXT NOT NULL,
                            paid_at TEXT
                        )
                    """)

                    # Table 14: Password Reset Tokens
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS password_reset_tokens (
                            token TEXT PRIMARY KEY,
                            user_id TEXT NOT NULL,
                            email TEXT NOT NULL,
                            expires_at TEXT NOT NULL,
                            used INTEGER DEFAULT 0,
                            created_at TEXT NOT NULL
                        )
                    """)

                    # Table 15: Email Verification Tokens
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS email_verification_tokens (
                            token TEXT PRIMARY KEY,
                            user_id TEXT NOT NULL,
                            email TEXT NOT NULL,
                            expires_at TEXT NOT NULL,
                            used INTEGER DEFAULT 0,
                            created_at TEXT NOT NULL
                        )
                    """)

                    # Table 16: Authentication OTP Codes (Email OTP & Login OTP)
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS auth_otp_codes (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            email TEXT NOT NULL,
                            otp_code TEXT NOT NULL,
                            purpose TEXT NOT NULL,
                            expires_at TEXT NOT NULL,
                            used INTEGER DEFAULT 0,
                            attempts INTEGER DEFAULT 0,
                            created_at TEXT NOT NULL
                        )
                    """)

                    conn.commit()
                logger.info("SQLite database schema initialized successfully.")
            except Exception as e:
                logger.error(f"Error initializing SQLite database: {e}")

    # History Operations
    def add_history_entry(self, op: OrganizationOperation) -> int:
        """Inserts an operation record into history."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO history (timestamp, source_path, dest_path, operation_type, category, subcategory, file_size, is_undone)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (op.timestamp, op.source_path, op.dest_path, op.operation_type, op.category, op.subcategory, op.file_size, 1 if op.is_undone else 0))
            conn.commit()
            return cursor.lastrowid

    def get_history(self, limit: int = 100, include_undone: bool = False) -> List[Dict[str, Any]]:
        """Retrieves recent history records."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM history"
            if not include_undone:
                query += " WHERE is_undone = 0"
            query += " ORDER BY id DESC LIMIT ?"
            cursor.execute(query, (limit,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def mark_undone(self, history_id: int) -> None:
        """Marks a history operation as undone."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE history SET is_undone = 1 WHERE id = ?", (history_id,))
            conn.commit()

    # Watched Folders
    def add_watched_folder(self, folder_path: str, is_recursive: bool = True) -> bool:
        """Adds a folder to the watchdog monitoring list."""
        try:
            from datetime import datetime
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT OR REPLACE INTO watched_folders (folder_path, is_recursive, is_active, created_at)
                    VALUES (?, ?, 1, ?)
                """, (folder_path, 1 if is_recursive else 0, datetime.now().isoformat()))
                conn.commit()
            return True
        except Exception as e:
            logger.error(f"Failed to add watched folder '{folder_path}': {e}")
            return False

    def get_watched_folders(self) -> List[Dict[str, Any]]:
        """Returns all active watched folders."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM watched_folders WHERE is_active = 1")
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    # Search History
    def record_search(self, query: str, category_filter: Optional[str] = None, result_count: int = 0):
        """Records search query in search history."""
        from datetime import datetime
        if not query.strip():
            return
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO search_history (timestamp, query, category_filter, result_count)
                VALUES (?, ?, ?, ?)
            """, (datetime.now().isoformat(), query, category_filter or "", result_count))
            conn.commit()

    def get_recent_searches(self, limit: int = 10) -> List[str]:
        """Gets unique recent search queries."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DISTINCT query FROM search_history ORDER BY id DESC LIMIT ?
            """, (limit,))
            rows = cursor.fetchall()
            return [row["query"] for row in rows]

    # Statistics & Analytics Operations
    def update_daily_statistics(self, file_count: int, bytes_count: int) -> None:
        """Increments today's aggregate statistics in database."""
        from datetime import date
        today_str = date.today().isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO statistics (date, total_organized, total_bytes)
                VALUES (?, ?, ?)
                ON CONFLICT(date) DO UPDATE SET
                    total_organized = total_organized + excluded.total_organized,
                    total_bytes = total_bytes + excluded.total_bytes
            """, (today_str, file_count, bytes_count))
            conn.commit()

    def get_total_statistics(self) -> Dict[str, Any]:
        """Returns overall total organized files and total processed bytes."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as count, SUM(file_size) as bytes FROM history WHERE is_undone = 0")
            row = cursor.fetchone()
            total_count = row["count"] if row and row["count"] else 0
            total_bytes = row["bytes"] if row and row["bytes"] else 0

            cursor.execute("SELECT category, COUNT(*) as count FROM history WHERE is_undone = 0 GROUP BY category")
            cat_rows = cursor.fetchall()
            category_counts = {row["category"]: row["count"] for row in cat_rows}

            return {
                "total_organized": total_count,
                "total_bytes": total_bytes,
                "category_counts": category_counts
            }

    # Integrity Scan Persistence Operations
    def save_integrity_scan(self, summary) -> int:
        """Saves integrity scan summary and file result records to SQLite database."""
        import json
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO integrity_scans (
                    target_path, timestamp, total_files, healthy_count, warning_count,
                    corrupted_count, unreadable_count, unsupported_count, empty_count, total_bytes, duration
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                summary.target_path, summary.timestamp, summary.total_files,
                summary.healthy_count, summary.warning_count, summary.corrupted_count,
                summary.unreadable_count, summary.unsupported_count, getattr(summary, 'empty_count', 0),
                summary.total_bytes, summary.duration
            ))
            scan_id = cursor.lastrowid

            for res in summary.results:
                cursor.execute("""
                    INSERT INTO integrity_results (
                        scan_id, file_path, file_name, file_size, file_type, detected_format,
                        mime_type, status, validation_level, confidence, validator_name, reason,
                        sha256_hash, scan_duration, details_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    scan_id, res.file_path, res.file_name, res.file_size, res.file_type,
                    getattr(res, 'detected_format', 'Unknown'), getattr(res, 'mime_type', 'application/octet-stream'),
                    res.status_value, getattr(res, 'level_value', 'BASIC'), getattr(res, 'confidence', 0.5),
                    res.validator_name, res.reason, res.sha256_hash, res.scan_duration, json.dumps(res.details)
                ))

            conn.commit()
            return scan_id

    def get_integrity_scans(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieves recent integrity scan summaries."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM integrity_scans ORDER BY id DESC LIMIT ?", (limit,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_integrity_scan_results(self, scan_id: int) -> List[Dict[str, Any]]:
        """Retrieves detailed file result records for a given scan_id."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM integrity_results WHERE scan_id = ? ORDER BY id ASC", (scan_id,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    # Access Scan Persistence Operations
    def save_access_scan(self, summary) -> int:
        """Saves access scan summary and file result records to SQLite database."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO access_scans (
                    target_path, timestamp, total_files, readable_count, writable_count,
                    read_write_count, read_only_count, inaccessible_count, unknown_count,
                    total_bytes, duration
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                summary.target_path, summary.timestamp, summary.total_files,
                summary.readable_count, summary.writable_count, summary.read_write_count,
                summary.read_only_count, summary.inaccessible_count, summary.unknown_count,
                summary.total_bytes, summary.duration
            ))
            scan_id = cursor.lastrowid

            for res in summary.results:
                cursor.execute("""
                    INSERT INTO access_results (
                        scan_id, file_path, file_name, file_size, readable, writable,
                        directory_writable, status, reason, checked_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    scan_id, res.path, res.file_name, res.file_size,
                    1 if res.readable else 0, 1 if res.writable else 0,
                    1 if res.directory_writable else 0, res.status_value,
                    res.reason, res.checked_at
                ))

            conn.commit()
            return scan_id

    def get_access_scans(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieves recent access scan summaries."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM access_scans ORDER BY id DESC LIMIT ?", (limit,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    # =========================================================================
    # Local Cloud Storage & User Operations (Offline Native Engine)
    # =========================================================================

    def create_or_get_cloud_user(self, email: str, password_hash: str, display_name: Optional[str] = None) -> Dict[str, Any]:
        """Creates a local cloud user or retrieves existing record."""
        import uuid
        from datetime import datetime, timezone
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM cloud_users WHERE LOWER(email) = LOWER(?)", (email.strip(),))
            row = cursor.fetchone()
            if row:
                return dict(row)
            
            user_id = str(uuid.uuid4())
            name = display_name or email.split("@")[0].capitalize()
            cursor.execute("""
                INSERT INTO cloud_users (id, email, password_hash, display_name, email_confirmed_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (user_id, email.strip(), password_hash, name, now_iso, now_iso))
            conn.commit()
            return {
                "id": user_id,
                "email": email.strip(),
                "password_hash": password_hash,
                "display_name": name,
                "email_confirmed_at": now_iso,
                "created_at": now_iso
            }

    def create_cloud_user(self, email: str, password_hash: str, display_name: Optional[str] = None) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """Creates a new cloud user account. Rejects if email already exists."""
        import uuid
        from datetime import datetime, timezone
        from core.security import hash_password
        clean_email = email.strip().lower()
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM cloud_users WHERE LOWER(email) = ?", (clean_email,))
            if cursor.fetchone():
                return False, None, "An account with this email already exists. Please sign in."

            user_id = str(uuid.uuid4())
            name = display_name or clean_email.split("@")[0].capitalize()
            # Upgrade raw or standard hash to PBKDF2-HMAC-SHA256 if not already in PBKDF2 format
            stored_pw = password_hash if password_hash.startswith("pbkdf2_sha256$") else hash_password(password_hash)
            cursor.execute("""
                INSERT INTO cloud_users (id, email, password_hash, display_name, email_confirmed_at, created_at)
                VALUES (?, ?, ?, ?, NULL, ?)
            """, (user_id, clean_email, stored_pw, name, now_iso))
            conn.commit()
            user = {
                "id": user_id,
                "email": clean_email,
                "password_hash": stored_pw,
                "display_name": name,
                "email_confirmed_at": None,
                "created_at": now_iso
            }
            return True, user, ""

    def authenticate_cloud_user(self, email: str, password_hash: str) -> Optional[Dict[str, Any]]:
        """Authenticates a cloud user by email and password using constant-time comparison."""
        clean_email = email.strip().lower()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM cloud_users WHERE LOWER(email) = ?", (clean_email,))
            row = cursor.fetchone()
            if not row:
                return None
            user = dict(row)
            stored_hash = user.get("password_hash", "")
            
            from core.security import verify_password, hash_password
            if not verify_password(stored_hash, password_hash):
                return None

            # Transparently upgrade legacy SHA-256 hash to PBKDF2 on successful login
            if not stored_hash.startswith("pbkdf2_sha256$"):
                try:
                    upgraded_hash = hash_password(password_hash)
                    cursor.execute("UPDATE cloud_users SET password_hash = ? WHERE id = ?", (upgraded_hash, user["id"]))
                    conn.commit()
                    user["password_hash"] = upgraded_hash
                except Exception:
                    pass

            return user

    def create_password_reset_token(self, email: str) -> Optional[Dict[str, Any]]:
        """Generates a secure password reset token valid for 1 hour."""
        import secrets
        from datetime import datetime, timezone, timedelta
        clean_email = email.strip().lower()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, email FROM cloud_users WHERE LOWER(email) = ?", (clean_email,))
            row = cursor.fetchone()
            if not row:
                return None
            
            user_id = row["id"]
            token = secrets.token_urlsafe(32)
            now = datetime.now(timezone.utc)
            now_iso = now.isoformat()
            expires_at = (now + timedelta(hours=1)).isoformat()

            cursor.execute("""
                INSERT INTO password_reset_tokens (token, user_id, email, expires_at, used, created_at)
                VALUES (?, ?, ?, ?, 0, ?)
            """, (token, user_id, clean_email, expires_at, now_iso))
            conn.commit()
            return {
                "token": token,
                "user_id": user_id,
                "email": clean_email,
                "expires_at": expires_at
            }

    def verify_and_reset_password(self, token: str, new_password_hash: str) -> Tuple[bool, str]:
        """Validates reset token and updates the user's password using PBKDF2-HMAC-SHA256."""
        from datetime import datetime, timezone
        from core.security import hash_password
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM password_reset_tokens
                WHERE token = ? AND used = 0 AND expires_at > ?
            """, (token.strip(), now_iso))
            row = cursor.fetchone()
            if not row:
                return False, "Password reset token is invalid, used, or expired."

            user_id = row["user_id"]
            stored_pw = new_password_hash if new_password_hash.startswith("pbkdf2_sha256$") else hash_password(new_password_hash)
            cursor.execute("UPDATE cloud_users SET password_hash = ? WHERE id = ?", (stored_pw, user_id))
            cursor.execute("UPDATE password_reset_tokens SET used = 1 WHERE token = ?", (token.strip(),))
            conn.commit()
            return True, "Password has been successfully updated. You may now sign in."

    def create_email_verification_token(self, user_id: str, email: str) -> str:
        """Generates an email verification token valid for 24 hours."""
        import secrets
        from datetime import datetime, timezone, timedelta
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        expires_at = (now + timedelta(hours=24)).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO email_verification_tokens (token, user_id, email, expires_at, used, created_at)
                VALUES (?, ?, ?, ?, 0, ?)
            """, (token, user_id, email.strip().lower(), expires_at, now_iso))
            conn.commit()
            return token

    def verify_email_token(self, token: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Verifies an email verification token and marks user confirmed."""
        from datetime import datetime, timezone
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM email_verification_tokens
                WHERE token = ? AND used = 0 AND expires_at > ?
            """, (token.strip(), now_iso))
            row = cursor.fetchone()
            if not row:
                return False, "Verification token is invalid, already used, or expired.", None

            user_id = row["user_id"]
            cursor.execute("UPDATE cloud_users SET email_confirmed_at = ? WHERE id = ?", (now_iso, user_id))
            cursor.execute("UPDATE email_verification_tokens SET used = 1 WHERE token = ?", (token.strip(),))
            conn.commit()

            cursor.execute("SELECT id, email, display_name, email_confirmed_at, created_at FROM cloud_users WHERE id = ?", (user_id,))
            user = dict(cursor.fetchone())
            return True, "Email has been successfully verified!", user

    def set_user_email_verified(self, user_id: str) -> bool:
        """Directly sets a user email as verified (for local testing/admin)."""
        from datetime import datetime, timezone
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE cloud_users SET email_confirmed_at = ? WHERE id = ?", (now_iso, user_id))
            conn.commit()
            return cursor.rowcount > 0

    def generate_otp(self, email: str, purpose: str = "login", validity_minutes: int = 10) -> str:
        """Generates a cryptographically strong 6-digit OTP code."""
        import secrets
        from datetime import datetime, timezone, timedelta
        clean_email = email.strip().lower()
        otp = f"{secrets.randbelow(900000) + 100000}"
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        expires_at = (now + timedelta(minutes=validity_minutes)).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE auth_otp_codes SET used = 1 WHERE LOWER(email) = ? AND purpose = ?", (clean_email, purpose))
            cursor.execute("""
                INSERT INTO auth_otp_codes (email, otp_code, purpose, expires_at, used, created_at)
                VALUES (?, ?, ?, ?, 0, ?)
            """, (clean_email, otp, purpose, expires_at, now_iso))
            conn.commit()
            return otp

    def verify_otp(self, email: str, otp_code: str, purpose: str = "login") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Validates a 6-digit OTP code with attempt limiting and timing-attack defense."""
        import hmac
        from datetime import datetime, timezone
        clean_email = email.strip().lower()
        clean_code = otp_code.strip()
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM auth_otp_codes
                WHERE LOWER(email) = ? AND purpose = ? AND used = 0 AND expires_at > ?
                ORDER BY id DESC LIMIT 1
            """, (clean_email, purpose, now_iso))
            row = cursor.fetchone()
            if not row:
                return False, "Invalid or expired OTP code. Please request a new code.", None

            current_attempts = row["attempts"] if "attempts" in row.keys() else 0
            if current_attempts >= 5:
                cursor.execute("UPDATE auth_otp_codes SET used = 1 WHERE id = ?", (row["id"],))
                conn.commit()
                return False, "Too many failed attempts. This OTP code has been invalidated for security. Please request a new code.", None

            # Constant-time comparison to prevent timing attacks
            if not hmac.compare_digest(row["otp_code"], clean_code):
                new_attempts = current_attempts + 1
                if new_attempts >= 5:
                    cursor.execute("UPDATE auth_otp_codes SET attempts = ?, used = 1 WHERE id = ?", (new_attempts, row["id"]))
                    conn.commit()
                    return False, "Too many failed attempts. This OTP code has been invalidated. Please request a new code.", None
                else:
                    cursor.execute("UPDATE auth_otp_codes SET attempts = ? WHERE id = ?", (new_attempts, row["id"]))
                    conn.commit()
                    remaining = 5 - new_attempts
                    return False, f"Incorrect OTP code. {remaining} attempt(s) remaining.", None

            cursor.execute("UPDATE auth_otp_codes SET used = 1 WHERE id = ?", (row["id"],))
            conn.commit()

            cursor.execute("SELECT * FROM cloud_users WHERE LOWER(email) = ?", (clean_email,))
            user_row = cursor.fetchone()
            if user_row:
                user = dict(user_row)
                if not user.get("email_confirmed_at"):
                    cursor.execute("UPDATE cloud_users SET email_confirmed_at = ? WHERE id = ?", (now_iso, user["id"]))
                    conn.commit()
                    user["email_confirmed_at"] = now_iso
                return True, "OTP verified successfully", user
            else:
                import uuid
                user_id = str(uuid.uuid4())
                name = clean_email.split("@")[0].capitalize()
                cursor.execute("""
                    INSERT INTO cloud_users (id, email, password_hash, display_name, email_confirmed_at, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (user_id, clean_email, "otp_authenticated_user", name, now_iso, now_iso))
                conn.commit()
                return True, "OTP verified successfully", {
                    "id": user_id,
                    "email": clean_email,
                    "password_hash": "otp_authenticated_user",
                    "display_name": name,
                    "email_confirmed_at": now_iso,
                    "created_at": now_iso
                }

    def create_or_get_google_user(self, email: str, display_name: Optional[str] = None, google_id: Optional[str] = None) -> Dict[str, Any]:
        """Creates or retrieves a user authenticated via Google."""
        import uuid
        from datetime import datetime, timezone
        clean_email = email.strip().lower()
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM cloud_users WHERE LOWER(email) = ?", (clean_email,))
            row = cursor.fetchone()
            if row:
                user = dict(row)
                if not user.get("email_confirmed_at"):
                    cursor.execute("UPDATE cloud_users SET email_confirmed_at = ? WHERE id = ?", (now_iso, user["id"]))
                    conn.commit()
                    user["email_confirmed_at"] = now_iso
                return user

            user_id = str(uuid.uuid4())
            name = display_name or clean_email.split("@")[0].capitalize()
            cursor.execute("""
                INSERT INTO cloud_users (id, email, password_hash, display_name, email_confirmed_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (user_id, clean_email, "google_oauth_user", name, now_iso, now_iso))
            conn.commit()
            return {
                "id": user_id,
                "email": clean_email,
                "password_hash": "google_oauth_user",
                "display_name": name,
                "email_confirmed_at": now_iso,
                "created_at": now_iso
            }

    def get_cloud_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Fetches user profile by ID."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, email, display_name, email_confirmed_at, created_at FROM cloud_users WHERE id = ?", (user_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def save_cloud_file(self, file_dict: Dict[str, Any]) -> str:
        """Persists a cloud file record in SQLite."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO cloud_files (
                    id, user_id, original_name, stored_name, storage_path, file_size,
                    mime_type, is_zip, file_count, folder_name, uploaded_at, expires_at,
                    status, sha256, deleted_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                file_dict["id"], file_dict["user_id"], file_dict["original_name"],
                file_dict["stored_name"], file_dict["storage_path"], file_dict["file_size"],
                file_dict.get("mime_type", "application/octet-stream"),
                1 if file_dict.get("is_zip") else 0,
                file_dict.get("file_count", 1),
                file_dict.get("folder_name"),
                file_dict["uploaded_at"], file_dict["expires_at"],
                file_dict.get("status", "ACTIVE"),
                file_dict.get("sha256"),
                file_dict.get("deleted_at")
            ))
            conn.commit()
            return file_dict["id"]

    def get_cloud_files(self, user_id: str, include_deleted: bool = False) -> List[Dict[str, Any]]:
        """Retrieves active cloud files for a given user."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if include_deleted:
                cursor.execute("SELECT * FROM cloud_files WHERE user_id = ? ORDER BY uploaded_at DESC", (user_id,))
            else:
                cursor.execute("SELECT * FROM cloud_files WHERE user_id = ? AND (deleted_at IS NULL OR status = 'ACTIVE') ORDER BY uploaded_at DESC", (user_id,))
            return [dict(row) for row in cursor.fetchall()]

    def get_cloud_file_by_id(self, file_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Retrieves a single cloud file record."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if user_id:
                cursor.execute("SELECT * FROM cloud_files WHERE id = ? AND user_id = ?", (file_id, user_id))
            else:
                cursor.execute("SELECT * FROM cloud_files WHERE id = ?", (file_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def delete_cloud_file(self, file_id: str, user_id: Optional[str] = None) -> bool:
        """Soft deletes a cloud file record."""
        from datetime import datetime, timezone
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if user_id:
                cursor.execute("UPDATE cloud_files SET status = 'DELETED', deleted_at = ? WHERE id = ? AND user_id = ?", (now_iso, file_id, user_id))
            else:
                cursor.execute("UPDATE cloud_files SET status = 'DELETED', deleted_at = ? WHERE id = ?", (now_iso, file_id))
            conn.commit()
            return cursor.rowcount > 0

    def extend_cloud_file(self, file_id: str, new_expires_at: str) -> bool:
        """Updates file expiration timestamp."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE cloud_files SET expires_at = ?, status = 'ACTIVE' WHERE id = ?", (new_expires_at, file_id))
            conn.commit()
            return cursor.rowcount > 0

    def get_cloud_stats(self, user_id: str) -> Dict[str, Any]:
        """Calculates storage metrics for a given user."""
        from datetime import datetime, timezone
        now_utc = datetime.now(timezone.utc)
        files = self.get_cloud_files(user_id, include_deleted=False)
        total_bytes = sum(f.get("file_size", 0) for f in files)
        active_files = len(files)
        expiring_soon = 0
        for f in files:
            try:
                exp = datetime.fromisoformat(f.get("expires_at", "").replace("Z", "+00:00"))
                if 0 <= (exp - now_utc).total_seconds() <= 86400:
                    expiring_soon += 1
            except Exception:
                pass
        return {
            "total_bytes": total_bytes,
            "active_files": active_files,
            "expiring_soon": expiring_soon
        }

    def create_storage_entitlement(self, ent_dict: Dict[str, Any]) -> str:
        """Saves a storage entitlement record."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO storage_entitlements (
                    id, user_id, payment_id, plan_id, capacity_bytes, amount_paid,
                    currency, storage_days, started_at, expires_at, max_days,
                    cloud_file_id, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                ent_dict["id"], ent_dict["user_id"], ent_dict.get("payment_id"),
                ent_dict["plan_id"], ent_dict["capacity_bytes"], ent_dict["amount_paid"],
                ent_dict.get("currency", "INR"), ent_dict.get("storage_days", 30),
                ent_dict["started_at"], ent_dict["expires_at"], ent_dict.get("max_days", 30),
                ent_dict.get("cloud_file_id"), ent_dict.get("status", "ACTIVE"),
                ent_dict.get("created_at", ent_dict["started_at"])
            ))
            conn.commit()
            return ent_dict["id"]

    def get_active_entitlements(self, user_id: str) -> List[Dict[str, Any]]:
        """Retrieves unused active entitlements."""
        from datetime import datetime, timezone
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM storage_entitlements
                WHERE user_id = ? AND status = 'ACTIVE' AND cloud_file_id IS NULL AND expires_at > ?
                ORDER BY created_at DESC
            """, (user_id, now_iso))
            return [dict(row) for row in cursor.fetchall()]

    def get_entitlement_by_id(self, entitlement_id: str, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Retrieves entitlement by ID."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if user_id:
                cursor.execute("SELECT * FROM storage_entitlements WHERE id = ? AND user_id = ?", (entitlement_id, user_id))
            else:
                cursor.execute("SELECT * FROM storage_entitlements WHERE id = ?", (entitlement_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def link_entitlement_to_file(self, entitlement_id: str, file_id: str) -> bool:
        """Links entitlement to uploaded file ID."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE storage_entitlements SET cloud_file_id = ?, status = 'PAID' WHERE id = ?", (file_id, entitlement_id))
            conn.commit()
            return cursor.rowcount > 0

    def create_payment_record(self, pay_dict: Dict[str, Any]) -> str:
        """Saves a payment record."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO cloud_payments (
                    id, user_id, razorpay_order_id, razorpay_payment_id, razorpay_signature,
                    amount, currency, status, created_at, paid_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                pay_dict["id"], pay_dict["user_id"], pay_dict["razorpay_order_id"],
                pay_dict.get("razorpay_payment_id"), pay_dict.get("razorpay_signature"),
                pay_dict["amount"], pay_dict.get("currency", "INR"),
                pay_dict.get("status", "CREATED"), pay_dict["created_at"],
                pay_dict.get("paid_at")
            ))
            conn.commit()
            return pay_dict["id"]

    def verify_payment_record(self, order_id: str, payment_id: str, signature: str) -> bool:
        """Marks payment record as verified."""
        from datetime import datetime, timezone
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE cloud_payments
                SET razorpay_payment_id = ?, razorpay_signature = ?, status = 'VERIFIED', paid_at = ?
                WHERE razorpay_order_id = ?
            """, (payment_id, signature, now_iso, order_id))
            conn.commit()
            return cursor.rowcount > 0

    def get_expired_cloud_files(self) -> List[Dict[str, Any]]:
        """Retrieves all expired cloud files across users."""
        from datetime import datetime, timezone
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM cloud_files
                WHERE expires_at < ? AND (deleted_at IS NULL OR status = 'ACTIVE')
            """, (now_iso,))
            return [dict(row) for row in cursor.fetchall()]



