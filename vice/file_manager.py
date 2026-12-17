"""Bounded, read-only file inventory and duplicate detection."""
from __future__ import annotations
import hashlib
import os
from pathlib import Path

SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "windows", "program files", "program files (x86)", "appdata"}


def inventory(root_text, max_files=5000):
    supplied_root = Path(root_text).expanduser()
    # Check the caller-supplied path before resolve(), which would erase the
    # final symlink identity and make the subsequent is_symlink() check useless.
    if supplied_root.is_symlink():
        raise ValueError("Choose an existing regular folder, not a symbolic link.")
    try:
        limit = int(max_files)
    except (TypeError, ValueError):
        raise ValueError("File inventory limit must be an integer between 1 and 100000.")
    if limit < 1 or limit > 100000:
        raise ValueError("File inventory limit must be between 1 and 100000.")
    root = supplied_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Choose an existing regular folder.")
    rows = []
    for base, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if d.lower() not in SKIP_DIRS and not (Path(base) / d).is_symlink()]
        for name in files:
            path = Path(base) / name
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                stat = path.stat()
                rows.append((path, stat.st_size, stat.st_mtime))
                if len(rows) >= limit:
                    return rows
            except OSError:
                continue
    return rows


def inventory_report(root_text, max_files=5000):
    rows = inventory(root_text, max_files)
    total = sum(item[1] for item in rows)
    lines = [f"FILE INVENTORY: {Path(root_text).expanduser()}", f"Files listed: {len(rows)} (cap {max_files})", f"Combined size: {total / 2**20:.2f} MB"]
    for path, size, _ in sorted(rows, key=lambda item: (item[0].suffix.lower(), item[0].name.lower()))[:100]:
        lines.append(f"{size:>12} bytes  {path}")
    if len(rows) > 100:
        lines.append(f"... {len(rows)-100} additional files omitted from display.")
    return "\n".join(lines)


def find_duplicates(root_text, max_files=5000, max_hash_bytes=100 * 1024 * 1024):
    rows = inventory(root_text, max_files)
    groups = {}
    skipped = 0
    for path, size, _ in rows:
        if size == 0:
            # Empty files are grouped by size but still require a hash for exact match.
            pass
        if size > max_hash_bytes:
            skipped += 1
            continue
        try:
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            groups.setdefault((size, digest.hexdigest()), []).append(path)
        except OSError:
            skipped += 1
    duplicates = [items for items in groups.values() if len(items) > 1]
    lines = [f"DUPLICATE SCAN: {root_text}", f"Duplicate groups: {len(duplicates)}", f"Files skipped/unreadable/over size cap: {skipped}"]
    for group in duplicates[:100]:
        lines.append(f"\n{len(group)} identical files ({group[0].stat().st_size} bytes):")
        lines.extend(f"  {path}" for path in group)
    if not duplicates:
        lines.append("No exact SHA-256 duplicates were found in the scanned set.")
    lines.append("Read-only scan: VICE has not deleted, moved or modified any file.")
    return "\n".join(lines)
