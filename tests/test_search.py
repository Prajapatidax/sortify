"""
Sortify v2.0.5 - Instant Search Engine Test Suite
Tests exact query matching, category filtering, fuzzy string search (RapidFuzz),
and graceful non-existent path handling.
"""

import os
import sys
import shutil
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.resolve()))

from config import APP_VERSION
from core.models import SearchFilter
from core.search import search_files


def run_search_tests():
    print("==================================================")
    print(f"    STARTING SORTIFY {APP_VERSION} SEARCH TESTS    ")
    print("==================================================")

    temp_dir = Path(tempfile.mkdtemp(prefix="sortify_search_test_"))
    print(f"Temporary test directory: {temp_dir}\n")

    try:
        # Create sample files for searching
        (temp_dir / "invoice_2026.pdf").write_text("Invoice PDF data", encoding="utf-8")
        (temp_dir / "report_financial.docx").write_text("Financial Report DOCX", encoding="utf-8")
        (temp_dir / "user_avatar.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
        (temp_dir / "test_script.py").write_text("print('Hello')", encoding="utf-8")

        # ----------------------------------------------------
        # 1. Test Exact / Substring Query Matching
        # ----------------------------------------------------
        print("[TEST 1] Testing Exact & Substring Search...")
        flt = SearchFilter(query="invoice")
        results = search_files(str(temp_dir), search_filter=flt)
        assert len(results) >= 1, f"Expected >= 1 match for 'invoice', got {len(results)}"
        assert results[0].filename == "invoice_2026.pdf", f"Expected invoice_2026.pdf, got {results[0].filename}"
        print("  - Substring search query: PASS")

        # ----------------------------------------------------
        # 2. Test Category Filter Search
        # ----------------------------------------------------
        print("\n[TEST 2] Testing Category Filtering...")
        flt_cat = SearchFilter(query="", category="Programming")
        code_results = search_files(str(temp_dir), search_filter=flt_cat)
        assert len(code_results) >= 1, f"Expected >= 1 match for category 'Programming', got {len(code_results)}"
        assert code_results[0].category == "Programming", "Expected result category to be 'Programming'"
        print("  - Category filtering: PASS")

        # ----------------------------------------------------
        # 3. Test Fuzzy Search (RapidFuzz)
        # ----------------------------------------------------
        print("\n[TEST 3] Testing RapidFuzz Fuzzy Search...")
        flt_fuzzy = SearchFilter(query="invoise", fuzzy_search=True)
        fuzzy_results = search_files(str(temp_dir), search_filter=flt_fuzzy)
        assert len(fuzzy_results) >= 1, f"Expected >= 1 match for typo 'invoise', got {len(fuzzy_results)}"
        print("  - RapidFuzz typo-tolerant fuzzy search: PASS")

        # ----------------------------------------------------
        # 4. Test Non-Existent Path Safety
        # ----------------------------------------------------
        print("\n[TEST 4] Testing Non-Existent Path Safety...")
        flt_missing = SearchFilter(query="test")
        empty_res = search_files(str(temp_dir / "missing_folder"), search_filter=flt_missing)
        assert len(empty_res) == 0, f"Expected 0 results for non-existent path, got {len(empty_res)}"
        print("  - Missing target path error handling: PASS")

        print("\n==================================================")
        print(f"   ALL SORTIFY {APP_VERSION} SEARCH TESTS PASSED CLEANLY!  ")
        print("==================================================")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
        print("Cleaned up temporary test directory.")


if __name__ == "__main__":
    run_search_tests()
