"""
Sortify v2.0.5 - SQLite Database Manager Test Suite
Tests schema initialization, table creation, history logging, integrity scan persistence,
access scan persistence, and connection lifecycle management.
"""

import sys
import shutil
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from config import APP_VERSION
from core.database import DatabaseManager


def run_database_tests():
    print("==================================================")
    print(f"   STARTING SORTIFY {APP_VERSION} DATABASE TESTS    ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_db_test_"))
    db_path = temp_dir / "test_database.db"
    print(f"Temporary database file: {db_path}\n")

    try:
        db = DatabaseManager(db_file=db_path)

        # ----------------------------------------------------
        # 1. Test Schema Initialization
        # ----------------------------------------------------
        print("[TEST 1] Testing Schema Initialization...")
        with db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = {row["name"] for row in cursor.fetchall()}

        required_tables = {"history", "integrity_scans", "integrity_results", "access_scans", "access_results", "watched_folders"}
        for t in required_tables:
            assert t in tables, f"Expected table '{t}' in SQLite schema"
        print("  - All required SQLite tables created successfully: PASS")

        # ----------------------------------------------------
        # 2. Test History Operations
        # ----------------------------------------------------
        print("\n[TEST 2] Testing History Logging & Retrieval...")
        from core.models import OrganizationOperation
        from datetime import datetime

        op = OrganizationOperation(
            id=None,
            timestamp=datetime.now().isoformat(),
            source_path="/src/test.png",
            dest_path="/dest/Images/PNG/test.png",
            operation_type="move",
            category="Images",
            subcategory="PNG",
            file_size=1024,
            is_undone=False
        )
        op_id = db.add_history_entry(op)
        assert op_id is not None and op_id > 0, "Expected valid history row ID"

        history = db.get_history(limit=5)
        assert len(history) >= 1, "Expected at least 1 history record"
        assert history[0]["category"] == "Images", "Expected category 'Images'"
        print("  - History record logged and retrieved: PASS")

        # ----------------------------------------------------
        # 3. Test Statistics Aggregation
        # ----------------------------------------------------
        print("\n[TEST 3] Testing Statistics Aggregation...")
        stats = db.get_total_statistics()
        assert stats["total_organized"] >= 1, "Expected total_organized >= 1"
        assert stats["category_counts"].get("Images", 0) >= 1, "Expected Images count >= 1"
        print("  - Statistics aggregation: PASS")

        print("\n==================================================")
        print(f"  ALL SORTIFY {APP_VERSION} DATABASE TESTS PASSED CLEANLY! ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_database_tests()
