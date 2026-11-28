"""Bounded public-URL downloads using the DNS-pinned direct HTTP client."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from .safe_http import safe_http_get

MAX_DOWNLOAD_BYTES = 100 * 1024 * 1024


def _inside(path: Path, roots):
    resolved = path.resolve()
    for item in roots:
        try:
            root = Path(item).expanduser().resolve(strict=True)
            if resolved == root or root in resolved.parents:
                return True
        except OSError:
            continue
    return False


def download_public_file(url: str, destination: str, allowed_roots):
    raw = Path(destination).expanduser()
    if raw.exists() or raw.is_symlink():
        raise FileExistsError("Download destination already exists; VICE will not overwrite it.")
    parent = raw.parent.resolve(strict=True)
    if not parent.is_dir() or not _inside(parent, allowed_roots):
        raise PermissionError("Download destination folder must exist inside configured search roots.")
    target = parent / raw.name
    if not target.name or target.name in {".", ".."}:
        raise ValueError("Invalid download destination filename.")
    response = safe_http_get(url, max_bytes=MAX_DOWNLOAD_BYTES, timeout=30)
    body = response["body"]
    if not body:
        raise ValueError("Server returned an empty download.")
    digest = hashlib.sha256(body).hexdigest()
    try:
        # Exclusive creation prevents overwriting a destination created after preflight.
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise FileExistsError("Download destination appeared during the request; VICE did not overwrite it.")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return {
        "path": str(target),
        "bytes": len(body),
        "sha256": digest,
        "content_type": response["content_type"],
        "url": response["url"],
    }
