"""
Sortify v3.0.0 - Cloud ZIP Engine (Folder Packaging & Extraction)
Handles background directory-to-ZIP compression, structural preservation,
CRC32 validation, and safe extraction avoiding path traversal vulnerabilities.
"""

import os
import zipfile
from pathlib import Path
from typing import Optional, Callable, Tuple
from core.cloud.models import ZipProgressInfo
from core.utils import logger, is_system_or_hidden


class CloudZipEngine:
    """High-performance ZIP packaging and extraction engine."""

    @staticmethod
    def scan_folder_stats(folder_path: str, ignore_hidden: bool = True) -> Tuple[int, int]:
        """
        Calculates total file count and total raw byte size of a folder.
        Returns: (file_count, total_bytes)
        """
        root = Path(folder_path).resolve()
        if not root.exists() or not root.is_dir():
            return 0, 0

        total_files = 0
        total_bytes = 0

        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            if ignore_hidden:
                dirnames[:] = [d for d in dirnames if not is_system_or_hidden(os.path.join(dirpath, d))]

            for f in filenames:
                file_full = os.path.join(dirpath, f)
                if ignore_hidden and is_system_or_hidden(file_full):
                    continue
                try:
                    total_bytes += os.path.getsize(file_full)
                    total_files += 1
                except Exception:
                    pass

        return total_files, total_bytes

    @classmethod
    def create_folder_zip(
        cls,
        folder_path: str,
        output_zip_path: str,
        ignore_hidden: bool = True,
        progress_callback: Optional[Callable[[ZipProgressInfo], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[bool, str, int, int]:
        """
        Packs a folder into a ZIP archive preserving the original relative hierarchy.
        Example:
            Folder: /projects/MyProject
            ZIP Contents:
                MyProject/src/main.py
                MyProject/assets/icon.png
                MyProject/README.md

        Returns: (success: bool, error_message: str, file_count: int, zip_size_bytes: int)
        """
        source_dir = Path(folder_path).resolve()
        if not source_dir.exists() or not source_dir.is_dir():
            return False, f"Source directory does not exist: {folder_path}", 0, 0

        target_zip = Path(output_zip_path).resolve()
        target_zip.parent.mkdir(parents=True, exist_ok=True)

        total_files, total_bytes = cls.scan_folder_stats(str(source_dir), ignore_hidden=ignore_hidden)
        if total_files == 0:
            return False, "Folder is empty or contains no readable files", 0, 0

        root_folder_name = source_dir.name
        files_processed = 0
        bytes_processed = 0

        try:
            with zipfile.ZipFile(
                target_zip,
                mode="w",
                compression=zipfile.ZIP_DEFLATED,
                allowZip64=True
            ) as zf:
                for dirpath, dirnames, filenames in os.walk(source_dir, followlinks=False):
                    if cancel_check and cancel_check():
                        zf.close()
                        if target_zip.exists():
                            target_zip.unlink()
                        return False, "ZIP creation cancelled by user", 0, 0

                    if ignore_hidden:
                        dirnames[:] = [d for d in dirnames if not is_system_or_hidden(os.path.join(dirpath, d))]

                    # Add empty directory entries if any
                    rel_dir = os.path.relpath(dirpath, source_dir)
                    if rel_dir != ".":
                        archive_dir_name = os.path.join(root_folder_name, rel_dir).replace("\\", "/") + "/"
                        zf.writestr(archive_dir_name, b"")

                    for filename in filenames:
                        if cancel_check and cancel_check():
                            zf.close()
                            if target_zip.exists():
                                target_zip.unlink()
                            return False, "ZIP creation cancelled by user", 0, 0

                        file_path = os.path.join(dirpath, filename)
                        if ignore_hidden and is_system_or_hidden(file_path):
                            continue

                        rel_file = os.path.relpath(file_path, source_dir)
                        archive_name = os.path.join(root_folder_name, rel_file).replace("\\", "/")

                        try:
                            file_size = os.path.getsize(file_path)
                            zf.write(file_path, arcname=archive_name)
                            files_processed += 1
                            bytes_processed += file_size

                            if progress_callback:
                                percent = (bytes_processed / total_bytes * 100.0) if total_bytes > 0 else 100.0
                                info = ZipProgressInfo(
                                    current_file=rel_file,
                                    files_processed=files_processed,
                                    total_files=total_files,
                                    bytes_processed=bytes_processed,
                                    total_bytes=total_bytes,
                                    percent=min(100.0, percent)
                                )
                                progress_callback(info)
                        except Exception as write_err:
                            logger.warning(f"Error packing file '{file_path}' into ZIP: {write_err}")

            # Verify integrity of newly created ZIP
            is_valid, val_err = cls.verify_zip_integrity(str(target_zip))
            if not is_valid:
                if target_zip.exists():
                    target_zip.unlink()
                return False, f"ZIP integrity verification failed: {val_err}", 0, 0

            final_zip_size = target_zip.stat().st_size
            logger.info(f"Successfully created ZIP '{target_zip.name}' ({files_processed} files, {final_zip_size} bytes).")
            return True, "", files_processed, final_zip_size

        except Exception as e:
            if target_zip.exists():
                try:
                    target_zip.unlink()
                except Exception:
                    pass
            logger.error(f"Failed to create ZIP for '{folder_path}': {e}", exc_info=True)
            return False, str(e), 0, 0

    @staticmethod
    def verify_zip_integrity(zip_path: str) -> Tuple[bool, str]:
        """
        Validates ZIP central directory, headers, and CRC32 checksums.
        Returns: (is_valid: bool, error_message: str)
        """
        path = Path(zip_path).resolve()
        if not path.exists() or not path.is_file():
            return False, "File does not exist"

        if path.stat().st_size < 22:
            return False, "File size too small to be a valid ZIP"

        try:
            with zipfile.ZipFile(path, 'r') as zf:
                corrupted_file = zf.testzip()
                if corrupted_file:
                    return False, f"CRC32 or compression checksum mismatch in file: '{corrupted_file}'"
                if len(zf.namelist()) == 0:
                    return False, "ZIP archive contains no file entries"
            return True, ""
        except zipfile.BadZipFile as bzf:
            return False, f"Corrupted or invalid ZIP structure: {bzf}"
        except Exception as e:
            return False, f"Error validating ZIP: {e}"

    @classmethod
    def extract_folder_zip(
        cls,
        zip_path: str,
        destination_dir: str,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[bool, str, int]:
        """
        Safely extracts a ZIP archive into destination_dir while reconstructing
        the original directory structure and protecting against Zip Slip vulnerabilities.

        Returns: (success: bool, error_message: str, extracted_count: int)
        """
        src_zip = Path(zip_path).resolve()
        if not src_zip.exists() or not src_zip.is_file():
            return False, "ZIP archive file not found", 0

        dest_base = Path(destination_dir).resolve()
        dest_base.mkdir(parents=True, exist_ok=True)

        try:
            with zipfile.ZipFile(src_zip, 'r') as zf:
                members = zf.infolist()
                total_members = len(members)
                extracted_count = 0

                for idx, member in enumerate(members):
                    if cancel_check and cancel_check():
                        return False, "Extraction cancelled by user", extracted_count

                    # Zip Slip Security Guard: ensure resolved member path is within dest_base
                    target_member_path = (dest_base / member.filename).resolve()
                    if not str(target_member_path).startswith(str(dest_base)):
                        return False, f"Malicious path traversal detected in ZIP: '{member.filename}'", extracted_count

                    zf.extract(member, dest_base)
                    extracted_count += 1

                    if progress_callback:
                        progress_callback(extracted_count, total_members, member.filename)

            logger.info(f"Successfully extracted {extracted_count} items to '{dest_base}'.")
            return True, "", extracted_count

        except Exception as e:
            logger.error(f"Failed to extract ZIP '{zip_path}' to '{destination_dir}': {e}", exc_info=True)
            return False, str(e), 0
