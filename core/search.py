"""
Sortify - Instant Search Engine
Search files by name, extension, category, or rapid fuzzy matching.
"""

import os
from pathlib import Path
from typing import List, Optional

try:
    from rapidfuzz import fuzz
    HAS_RAPIDFUZZ = True
except ImportError:
    HAS_RAPIDFUZZ = False

from core.models import FileInfo, SearchFilter
from core.utils import get_file_category, is_system_or_hidden, logger
from core.database import DatabaseManager


def search_files(
    search_dir: str,
    search_filter: SearchFilter,
    ignore_hidden: bool = True
) -> List[FileInfo]:
    """
    Scans search_dir and returns files matching SearchFilter parameters.
    """
    results: List[FileInfo] = []
    search_path = Path(search_dir).resolve()

    if not search_path.exists() or not search_path.is_dir():
        logger.error(f"Search target directory invalid: '{search_dir}'")
        return results

    query = search_filter.query.strip().lower()
    target_category = search_filter.category

    # Log search in history if query is provided
    if query:
        DatabaseManager().record_search(query, category_filter=target_category, result_count=0)

    for root, dirs, files in os.walk(search_path):
        if ignore_hidden:
            dirs[:] = [d for d in dirs if not is_system_or_hidden(os.path.join(root, d))]

        for file in files:
            file_full_path = os.path.join(root, file)

            if ignore_hidden and is_system_or_hidden(file_full_path):
                continue

            try:
                stat = os.stat(file_full_path)
                category, subcategory = get_file_category(file_full_path)
                ext = Path(file).suffix.lower()

                # Category Filter check
                if target_category and target_category != "All Categories":
                    if category.lower() != target_category.lower():
                        continue

                # Extension check
                if search_filter.extension and ext != search_filter.extension.lower():
                    continue

                # Query matching (Substring & Fuzzy match)
                if query:
                    filename_lower = file.lower()
                    matched = False

                    if query in filename_lower or query in ext:
                        matched = True
                    elif search_filter.fuzzy_search and HAS_RAPIDFUZZ:
                        score = fuzz.partial_ratio(query, filename_lower)
                        if score >= 70:
                            matched = True

                    if not matched:
                        continue

                info = FileInfo(
                    path=file_full_path,
                    filename=file,
                    extension=ext,
                    category=category,
                    subcategory=subcategory,
                    size=stat.st_size,
                    created_at=stat.st_ctime,
                    modified_at=stat.st_mtime
                )
                results.append(info)
            except Exception as e:
                logger.warning(f"Error inspecting search file '{file_full_path}': {e}")

    logger.info(f"Search query '{query}' returned {len(results)} matches.")
    return results
