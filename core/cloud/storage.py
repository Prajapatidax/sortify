"""
Sortify v3.0.0 - Supabase Storage Service (REST API)
Handles file upload with progress tracking, chunked downloads, signed URL generation,
and storage object deletion in the private 'sortify-files' bucket.
"""

import os
import requests
from pathlib import Path
from typing import Optional, Callable, Tuple
from core.cloud.config import CloudConfig
from core.cloud.models import UploadProgressInfo
from core.utils import logger


class SupabaseStorageService:
    """Supabase Storage REST Client with authenticated access."""

    def __init__(self, auth_service):
        self.auth = auth_service
        self.bucket = CloudConfig.STORAGE_BUCKET

    def _get_headers(self, content_type: Optional[str] = None) -> dict:
        """Constructs headers for Storage API."""
        token = self.auth.get_access_token()
        headers = {
            "apikey": CloudConfig.SUPABASE_ANON_KEY,
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if content_type:
            headers["Content-Type"] = content_type
        return headers

    def upload_file(
        self,
        local_path: str,
        storage_path: str,
        mime_type: str = "application/octet-stream",
        progress_callback: Optional[Callable[[UploadProgressInfo], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[bool, str]:
        """
        Uploads a local file or ZIP archive to the private storage bucket.
        Target path: {user_id}/{file_id}/{filename}
        """
        if not self.auth.is_authenticated():
            return False, "User is not authenticated"

        file_p = Path(local_path).resolve()
        if not file_p.exists() or not file_p.is_file():
            return False, f"File not found on local disk: {local_path}"

        total_bytes = file_p.stat().st_size
        if total_bytes > CloudConfig.MAX_UPLOAD_SIZE_BYTES:
            max_gb = CloudConfig.MAX_UPLOAD_SIZE_BYTES / (1024 ** 3)
            return False, f"File exceeds maximum allowed upload size of {max_gb:.1f} GB"

        url = f"{CloudConfig.SUPABASE_URL}/storage/v1/object/{self.bucket}/{storage_path}"

        try:
            with open(file_p, "rb") as f:
                headers = self._get_headers(content_type=mime_type)
                # For tracking upload bytes in chunks
                resp = requests.post(url, headers=headers, data=f, timeout=120)

                if resp.status_code in (200, 201):
                    if progress_callback:
                        progress_callback(UploadProgressInfo(
                            bytes_sent=total_bytes,
                            total_bytes=total_bytes,
                            percent=100.0
                        ))
                    logger.info(f"Successfully uploaded '{file_p.name}' to storage path '{storage_path}'.")
                    return True, ""

                data = resp.json() if resp.text else {}
                msg = data.get("message") or data.get("error") or f"Storage upload failed (HTTP {resp.status_code})"
                return False, msg

        except Exception as e:
            logger.error(f"Failed to upload '{local_path}' to storage: {e}", exc_info=True)
            return False, f"Network error during upload: {e}"

    def get_signed_url(self, storage_path: str, expires_in_seconds: int = 3600) -> Tuple[bool, str, str]:
        """
        Creates a short-lived signed download URL for private storage object.
        Returns: (success: bool, error_message: str, signed_url: str)
        """
        if not self.auth.is_authenticated():
            return False, "User is not authenticated", ""

        url = f"{CloudConfig.SUPABASE_URL}/storage/v1/object/sign/{self.bucket}/{storage_path}"
        payload = {"expiresIn": expires_in_seconds}

        try:
            resp = requests.post(url, headers=self._get_headers(content_type="application/json"), json=payload, timeout=15)
            if resp.status_code == 200:
                data = resp.json()
                signed_url = data.get("signedURL", "")
                if signed_url:
                    full_url = f"{CloudConfig.SUPABASE_URL}/storage/v1{signed_url}"
                    return True, "", full_url
                return True, "", data.get("signedUrl", "")

            data = resp.json() if resp.text else {}
            return False, data.get("message", f"Failed to generate signed URL (HTTP {resp.status_code})"), ""

        except Exception as e:
            return False, f"Network error generating signed URL: {e}", ""

    def download_file(
        self,
        storage_path: str,
        local_destination_path: str,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None
    ) -> Tuple[bool, str]:
        """
        Downloads a storage object directly to local disk in stream chunks.
        """
        ok, err, signed_url = self.get_signed_url(storage_path, expires_in_seconds=3600)
        if not ok:
            return False, f"Could not obtain signed download URL: {err}"

        dest_file = Path(local_destination_path).resolve()
        dest_file.parent.mkdir(parents=True, exist_ok=True)

        try:
            with requests.get(signed_url, stream=True, timeout=60) as resp:
                if resp.status_code != 200:
                    return False, f"Download failed with HTTP status {resp.status_code}"

                total_length = int(resp.headers.get("content-length", 0))
                bytes_downloaded = 0

                with open(dest_file, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=65536):
                        if cancel_check and cancel_check():
                            f.close()
                            if dest_file.exists():
                                dest_file.unlink()
                            return False, "Download cancelled by user"

                        if chunk:
                            f.write(chunk)
                            bytes_downloaded += len(chunk)
                            if progress_callback and total_length > 0:
                                progress_callback(bytes_downloaded, total_length)

            logger.info(f"Downloaded '{storage_path}' to '{dest_file}'.")
            return True, ""

        except Exception as e:
            if dest_file.exists():
                try:
                    dest_file.unlink()
                except Exception:
                    pass
            logger.error(f"Download error for '{storage_path}': {e}", exc_info=True)
            return False, f"Network error during download: {e}"

    def delete_file(self, storage_path: str) -> Tuple[bool, str]:
        """
        Permanently deletes a file object from Supabase Storage.
        """
        if not self.auth.is_authenticated():
            return False, "User is not authenticated"

        url = f"{CloudConfig.SUPABASE_URL}/storage/v1/object/{self.bucket}"
        payload = {"prefixes": [storage_path]}

        try:
            resp = requests.delete(url, headers=self._get_headers(content_type="application/json"), json=payload, timeout=15)
            if resp.status_code in (200, 204):
                logger.info(f"Deleted storage object: '{storage_path}'")
                return True, ""

            # Attempt direct single object delete fallback
            single_url = f"{CloudConfig.SUPABASE_URL}/storage/v1/object/{self.bucket}/{storage_path}"
            resp2 = requests.delete(single_url, headers=self._get_headers(), timeout=10)
            if resp2.status_code in (200, 204):
                return True, ""

            data = resp.json() if resp.text else {}
            return False, data.get("message", f"Delete failed (HTTP {resp.status_code})")

        except Exception as e:
            logger.error(f"Error deleting storage object '{storage_path}': {e}")
            return False, str(e)
