"""
downloader.py — Google Drive file download utilities.

Supports:
  - gdown for public/shared links
  - Google Drive API for authenticated access (service account or OAuth)
"""

import os
import re
import tempfile
import requests
import gdown


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_file_id(drive_url: str) -> str:
    """Extract the Google Drive file ID from a share URL."""
    patterns = [
        r"/file/d/([a-zA-Z0-9_-]+)",   # /file/d/<id>/view
        r"id=([a-zA-Z0-9_-]+)",          # ?id=<id>
        r"open\?id=([a-zA-Z0-9_-]+)",    # open?id=<id>
    ]
    for pattern in patterns:
        match = re.search(pattern, drive_url)
        if match:
            return match.group(1)
    raise ValueError(
        f"Could not extract a Google Drive file ID from URL: {drive_url}\n"
        "Make sure the link is a standard 'share' or 'view' URL."
    )


def _infer_extension_from_headers(url: str) -> str:
    """HEAD request to guess the file extension from Content-Type."""
    try:
        resp = requests.head(url, allow_redirects=True, timeout=10)
        content_type = resp.headers.get("Content-Type", "")
        mapping = {
            "video/mp4": ".mp4",
            "video/quicktime": ".mov",
            "video/x-msvideo": ".avi",
            "video/webm": ".webm",
            "audio/mpeg": ".mp3",
            "audio/mp4": ".m4a",
            "audio/wav": ".wav",
            "audio/x-wav": ".wav",
            "audio/ogg": ".ogg",
        }
        for mime, ext in mapping.items():
            if mime in content_type:
                return ext
    except Exception:
        pass
    return ".mp4"  # safe default


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def download_from_google_drive(drive_url: str, dest_dir: str = "temp") -> str:
    """
    Download a file from Google Drive using gdown.

    Parameters
    ----------
    drive_url : str
        A Google Drive share/view URL.
    dest_dir : str
        Directory where the file will be saved.

    Returns
    -------
    str
        Absolute path to the downloaded file.
    """
    os.makedirs(dest_dir, exist_ok=True)
    file_id = _extract_file_id(drive_url)

    # Build a direct-download URL so gdown doesn't fight the virus-scan page
    download_url = f"https://drive.google.com/uc?id={file_id}&export=download"

    # Probe the extension before downloading
    ext = _infer_extension_from_headers(download_url)
    dest_path = os.path.join(dest_dir, f"{file_id}{ext}")

    print(f"[downloader] Downloading file ID '{file_id}' → {dest_path}")
    gdown.download(download_url, dest_path, quiet=False, fuzzy=True)

    if not os.path.exists(dest_path) or os.path.getsize(dest_path) == 0:
        raise RuntimeError(
            "Download failed or resulted in an empty file. "
            "Make sure the Google Drive link is set to 'Anyone with the link can view'."
        )

    print(f"[downloader] Download complete: {os.path.getsize(dest_path) / 1_048_576:.1f} MB")
    return os.path.abspath(dest_path)


def save_uploaded_file(uploaded_file, dest_dir: str = "temp") -> str:
    """
    Persist a Streamlit UploadedFile object to disk.

    Parameters
    ----------
    uploaded_file : streamlit.runtime.uploaded_file_manager.UploadedFile
    dest_dir : str

    Returns
    -------
    str
        Absolute path to the saved file.
    """
    os.makedirs(dest_dir, exist_ok=True)
    dest_path = os.path.join(dest_dir, uploaded_file.name)
    with open(dest_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    print(f"[downloader] Saved upload: {dest_path} ({os.path.getsize(dest_path) / 1_048_576:.1f} MB)")
    return os.path.abspath(dest_path)
