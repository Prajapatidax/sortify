"""
Sortify - Duplicate File Finder Engine
High-performance SHA256 cryptographic hashing to identify exact duplicate files
and clean them safely via Send2Trash or OS removal.
"""

import hashlib
import os
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Callable
from send2trash import send2trash

from core.models import FileInfo, DuplicateGroup
from core.utils import get_file_category, is_system_or_hidden, logger


def calculate_sha256(file_path: str, chunk_size: int = 65536) -> Optional[str]:
    """Calculates SHA256 hash string for a file reading in binary chunks."""
    sha256 = hashlib.sha256()
    try:
        with open(file_path, 'rb') as f:
            while chunk := f.read(chunk_size):
                sha256.update(chunk)
        return sha256.hexdigest()
    except Exception as e:
        logger.error(f"Failed to calculate SHA256 hash for '{file_path}': {e}")
        return None


def find_duplicates(
    search_dir: str,
    ignore_hidden: bool = True,
    progress_callback: Optional[Callable[[int, str], None]] = None
) -> List[DuplicateGroup]:
    """
    Two-pass fast duplicate finder:
    1. Group files by file size.
    2. Compute SHA-256 hashes ONLY for files sharing identical size (>1 file).
    """
    search_path = Path(search_dir).resolve()
    if not search_path.exists() or not search_path.is_dir():
        logger.error(f"Duplicate scan target is invalid: '{search_dir}'")
        return []

    # Pass 1: Size grouping
    size_map: Dict[int, List[FileInfo]] = {}
    total_scanned = 0

    for root, dirs, files in os.walk(search_path):
        if ignore_hidden:
            dirs[:] = [d for d in dirs if not is_system_or_hidden(os.path.join(root, d))]

        for file in files:
            file_full_path = os.path.join(root, file)
            if ignore_hidden and is_system_or_hidden(file_full_path):
                continue

            try:
                stat = os.stat(file_full_path)
                size = stat.st_size

                # Skip 0-byte empty files
                if size == 0:
                    continue

                category, subcategory = get_file_category(file_full_path)
                info = FileInfo(
                    path=file_full_path,
                    filename=file,
                    extension=Path(file).suffix.lower(),
                    category=category,
                    subcategory=subcategory,
                    size=size,
                    created_at=stat.st_ctime,
                    modified_at=stat.st_mtime
                )
                size_map.setdefault(size, []).append(info)
                total_scanned += 1
            except Exception as e:
                logger.warning(f"Error inspecting file '{file_full_path}': {e}")

    # Pass 2: Hashing size candidates
    candidates = [file_list for file_list in size_map.values() if len(file_list) > 1]
    duplicate_groups: Dict[str, DuplicateGroup] = {}

    hashed_count = 0
    total_candidates = sum(len(lst) for lst in candidates)

    for file_list in candidates:
        for file_info in file_list:
            hashed_count += 1
            if progress_callback:
                progress_callback(int((hashed_count / max(total_candidates, 1)) * 100), file_info.filename)

            h = calculate_sha256(file_info.path)
            if not h:
                continue

            file_info.sha256_hash = h
            file_info.is_duplicate = True

            if h not in duplicate_groups:
                duplicate_groups[h] = DuplicateGroup(sha256_hash=h, file_size=file_info.size, files=[])
            duplicate_groups[h].files.append(file_info)

    # Filter out hash groups with only 1 file
    results = [group for group in duplicate_groups.values() if len(group.files) > 1]
    logger.info(f"Duplicate scan completed: Found {len(results)} duplicate groups among {total_scanned} files.")
    return results


def delete_duplicates(file_paths: List[str], use_trash: bool = True) -> Tuple[int, int]:
    """
    Safely deletes specified duplicate files using Send2Trash or os.remove.
    Returns: (deleted_count, freed_bytes)
    """
    deleted_count = 0
    freed_bytes = 0

    for path_str in file_paths:
        p = Path(path_str)
        if not p.exists():
            continue

        try:
            size = p.stat().st_size
            if use_trash:
                send2trash(str(p))
            else:
                os.remove(str(p))

            deleted_count += 1
            freed_bytes += size
            logger.info(f"Removed duplicate file: '{path_str}'")
        except Exception as e:
            logger.error(f"Failed to delete duplicate file '{path_str}': {e}")

    return deleted_count, freed_bytes
