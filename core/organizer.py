"""
Sortify - Core File Organizer Engine
Handles file scanning, category determination, move/copy operations,
safe overwrite resolution, database history logging, and operation undo.
"""

import os
import shutil
from pathlib import Path
from typing import List, Tuple, Optional
from datetime import datetime

from core.models import FileInfo, OrganizationOperation
from core.utils import get_file_category, is_system_or_hidden, logger, validate_path_safety
from core.database import DatabaseManager


def scan_directory(source_dir: str, ignore_hidden: bool = True) -> List[FileInfo]:
    """
    Recursively scans source_dir and returns a list of FileInfo objects
    categorized by file extension.
    """
    scanned_files: List[FileInfo] = []
    source_path = Path(source_dir).resolve()

    if not source_path.exists() or not source_path.is_dir():
        logger.error(f"Scan directory does not exist or is not a folder: '{source_dir}'")
        return scanned_files

    for root, dirs, files in os.walk(source_path):
        # Filter hidden directories if ignore_hidden is active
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
                scanned_files.append(info)
            except Exception as e:
                logger.warning(f"Skipping unreadable file '{file_full_path}': {e}")

    logger.info(f"Scanned {len(scanned_files)} files in '{source_dir}'.")
    return scanned_files


def get_destination_path(file_info: FileInfo, target_base_dir: str, safe_overwrite: bool = True) -> str:
    """
    Calculates organized destination path: target_base_dir / Category / Subcategory / filename.
    Handles duplicate file names cleanly if safe_overwrite is enabled (e.g., photo (1).png).
    """
    base = Path(target_base_dir).resolve()
    category_dir = base / file_info.category / file_info.subcategory
    category_dir.mkdir(parents=True, exist_ok=True)

    dest_file = category_dir / file_info.filename

    if safe_overwrite and dest_file.exists() and str(dest_file.resolve()) != str(Path(file_info.path).resolve()):
        stem = dest_file.stem
        suffix = dest_file.suffix
        counter = 1
        while dest_file.exists():
            dest_file = category_dir / f"{stem} ({counter}){suffix}"
            counter += 1

    return str(dest_file)


def organize_files(
    files: List[FileInfo],
    target_base_dir: str,
    mode: str = "Move",
    safe_overwrite: bool = True
) -> Tuple[List[OrganizationOperation], int, int]:
    """
    Executes Move or Copy operations on a list of FileInfo objects.
    Logs each operation to SQLite database and updates total statistics.
    Returns: (operations_list, count_success, total_bytes_processed)
    """
    db = DatabaseManager()
    operations: List[OrganizationOperation] = []
    success_count = 0
    total_bytes = 0

    base_path = Path(target_base_dir).resolve()
    base_path.mkdir(parents=True, exist_ok=True)

    for file_info in files:
        src = Path(file_info.path)
        if not src.exists():
            logger.warning(f"File no longer exists, skipping: '{file_info.path}'")
            continue

        dest_str = get_destination_path(file_info, target_base_dir, safe_overwrite=safe_overwrite)
        dest = Path(dest_str)

        # Prevent moving file onto itself
        if src.resolve() == dest.resolve():
            continue

        try:
            op_type = mode.lower()
            if op_type == "move":
                shutil.move(str(src), str(dest))
            else:
                shutil.copy2(str(src), str(dest))

            op = OrganizationOperation(
                id=None,
                timestamp=datetime.now().isoformat(),
                source_path=str(src),
                dest_path=str(dest),
                operation_type=op_type,
                category=file_info.category,
                subcategory=file_info.subcategory,
                file_size=file_info.size,
                is_undone=False
            )

            op_id = db.add_history_entry(op)
            op.id = op_id
            operations.append(op)

            success_count += 1
            total_bytes += file_info.size

        except Exception as e:
            logger.error(f"Failed to {mode.lower()} file '{src}' to '{dest_str}': {e}")

    # Update daily stats
    if success_count > 0:
        db.update_daily_statistics(success_count, total_bytes)

    logger.info(f"Successfully processed {success_count} files ({total_bytes} bytes) in {mode} mode.")
    return operations, success_count, total_bytes


def undo_operation(operation_id: int) -> bool:
    """
    Restores an operation recorded in DB by moving the file from dest_path back to source_path.
    """
    db = DatabaseManager()
    history = db.get_history(limit=1000, include_undone=True)
    target_op = next((item for item in history if item["id"] == operation_id), None)

    if not target_op:
        logger.error(f"Operation ID {operation_id} not found in history.")
        return False

    if target_op.get("is_undone"):
        logger.warning(f"Operation ID {operation_id} has already been undone.")
        return False

    dest = Path(target_op["dest_path"])
    src = Path(target_op["source_path"])

    if not dest.exists():
        logger.error(f"Destination file no longer exists for undo: '{dest}'")
        return False

    try:
        # Create parent dir of source if it was deleted
        src.parent.mkdir(parents=True, exist_ok=True)

        if target_op["operation_type"] == "move":
            shutil.move(str(dest), str(src))
        else: # Copy operation undo removes copied file
            if dest.exists():
                os.remove(str(dest))

        db.mark_undone(operation_id)
        logger.info(f"Successfully undone operation #{operation_id}: Restored '{src.name}'.")
        return True
    except Exception as e:
        logger.error(f"Failed to undo operation #{operation_id}: {e}")
        return False
