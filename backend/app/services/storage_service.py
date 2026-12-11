import re
import secrets
from pathlib import Path

from app.core.config import get_settings

settings = get_settings()

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mkv", ".mov", ".webm", ".m4v"}
ALLOWED_SNAPSHOT_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_MIME_PREFIXES = ("video/", "image/")


def _safe_name(filename: str) -> str:
    stem = Path(filename).stem
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", stem)[:80] or "file"
    return cleaned


def save_upload(file_bytes: bytes, original_filename: str, kind: str = "videos") -> str:
    """Persist an uploaded file under UPLOAD_DIR/<kind>/ and return the relative path."""
    ext = Path(original_filename).suffix.lower()
    target_dir = Path(settings.upload_dir) / kind
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{_safe_name(original_filename)}_{secrets.token_hex(6)}{ext}"
    target = target_dir / stored_name
    target.write_bytes(file_bytes)
    return str(target.relative_to(settings.upload_dir)).replace("\\", "/")


def resolve_path(relative_path: str) -> Path | None:
    """Resolve a stored relative path, refusing path traversal."""
    base = Path(settings.upload_dir).resolve()
    candidate = (base / relative_path).resolve()
    try:
        candidate.relative_to(base)
    except ValueError:
        return None
    return candidate if candidate.exists() else None


def validate_video(filename: str, content_type: str | None, size: int) -> str | None:
    """Return an error string or None if valid."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTENSIONS:
        return f"Unsupported video extension '{ext}'. Allowed: {sorted(ALLOWED_VIDEO_EXTENSIONS)}"
    if content_type and not (
        content_type.startswith(ALLOWED_MIME_PREFIXES) or content_type == "application/octet-stream"
    ):
        return f"Unsupported MIME type '{content_type}'"
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if size > max_bytes:
        return f"File exceeds maximum size of {settings.max_upload_size_mb} MB"
    return None
