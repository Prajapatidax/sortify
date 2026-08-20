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
                        "ALTER TABLE integrity_results ADD COLUMN confidence REAL DEFAULT 0.5"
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


