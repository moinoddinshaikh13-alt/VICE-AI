"""Safe cleanup for stale VICE-owned temporary audio files.

Only regular files with a caller-supplied VICE prefix in the exact target
directory are eligible. Fresh files, unrelated files, symlinks and files
owned by another POSIX user are left untouched.
"""
from __future__ import annotations

import os
import stat
import time
from pathlib import Path


def cleanup_stale_audio_files(
    directory,
    *,
    prefix: str,
    suffix: str = ".wav",
    max_age_seconds: float = 24 * 60 * 60,
    now: float | None = None,
) -> int:
    """Remove only old, regular VICE temporary audio files from one directory."""
    if (
        not prefix
        or Path(prefix).name != prefix
        or any(character in prefix for character in "*?[]/\\")
        or not suffix
        or Path(suffix).name != suffix
    ):
        return 0
    try:
        root = Path(directory).resolve(strict=True)
        if not root.is_dir():
            return 0
        cutoff = (
            time.time() if now is None else float(now)
        ) - max(0.0, float(max_age_seconds))
    except (OSError, RuntimeError, TypeError, ValueError):
        return 0

    removed = 0
    try:
        candidates = root.glob(f"{prefix}*{suffix}")
        for candidate in candidates:
            try:
                if candidate.parent.resolve(strict=True) != root:
                    continue
                metadata = candidate.stat(follow_symlinks=False)
                if not stat.S_ISREG(metadata.st_mode):
                    continue
                if hasattr(os, "getuid") and metadata.st_uid != os.getuid():
                    continue
                if metadata.st_mtime >= cutoff:
                    continue
                candidate.unlink()
                removed += 1
            except (OSError, RuntimeError):
                # Cleanup is best-effort and must never interrupt audio capture
                # or playback because a temporary file is locked or replaced.
                continue
    except OSError:
        return removed
    return removed
