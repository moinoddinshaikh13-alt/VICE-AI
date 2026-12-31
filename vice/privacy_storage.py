"""Inventory and safe deletion for VICE-managed local storage."""
from __future__ import annotations

import os
import shutil
import stat
import tempfile
from pathlib import Path

from .config import ROOT, CONFIG_PATH, database_path


def managed_storage_paths():
    local = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".vice-ai")) / "ViceAI"
    user_home = Path(os.environ.get("USERPROFILE", Path.home()))
    try:
        from .key_store import default_key_path
        key_path = default_key_path()
    except Exception:
        key_path = local / "security" / "master-key.dpapi"
    try:
        from .app_monitor import default_watchlist_path
        watchlist = default_watchlist_path()
    except Exception:
        watchlist = local / "app_watchlist.json"
    try:
        from .browser_automation import BrowserAutomation
        profile = BrowserAutomation._default_profile_path()
    except Exception:
        profile = local / "browser-profile"
    try:
        from .asr import _data_root as asr_data_root
        model_root = asr_data_root()
    except Exception:
        model_root = local
    try:
        from .voice_manager import default_voice_directory
        voice_models = default_voice_directory()
    except Exception:
        voice_models = local / "voices"
    return {
        "configuration": CONFIG_PATH,
        "database": database_path(),
        "master-key": key_path,
        "pairing-tls": local / "pairing",
        "app-watchlist": watchlist,
        "browser-profile": profile,
        "browser-settings": profile.parent / "browser_settings.json",
        "local-models": model_root / "models",
        "voice-models": voice_models,
        "asr-environments": model_root / "asr-environments",
        # ASR writes short-lived WAVs under this VICE-owned directory, not the
        # process-wide temporary directory. Inventory it separately and narrowly.
        "asr-temporary-audio": model_root / "temp",
        "python-environments": local / "python-environments",
        "backups": ROOT / "backups",
        "recovery": ROOT / "recovery",
        "phone-transfers": user_home / "Documents" / "ViceTransfers",
        "phone-share": user_home / "Documents" / "ViceShare",
        "logs": ROOT / "logs",
        # These entries are filtered by exact VICE-owned filename prefixes;
        # never recursively inventory the entire Windows or POSIX temp folder.
        "database-artifacts": database_path().parent,
        "temporary-audio": Path(tempfile.gettempdir()),
    }


def _scan(path: Path, max_entries=5000):
    if path.is_symlink() or not path.exists():
        return {"exists": False, "files": 0, "directories": 0, "bytes": 0}
    if path.is_file():
        return {"exists": True, "files": 1, "directories": 0, "bytes": path.stat().st_size}
    files = directories = total = visited = 0
    for current, dirnames, filenames in os.walk(path, followlinks=False):
        current_path = Path(current)
        dirnames[:] = [name for name in dirnames if not (current_path / name).is_symlink()]
        directories += len(dirnames)
        visited += len(dirnames)
        if visited > max_entries:
            return {"exists": True, "files": files, "directories": directories,
                    "bytes": total, "truncated": True}
        for name in filenames:
            item = current_path / name
            visited += 1
            if visited > max_entries:
                return {"exists": True, "files": files, "directories": directories,
                        "bytes": total, "truncated": True}
            try:
                if item.is_symlink() or not item.is_file():
                    continue
                files += 1
                total += item.stat().st_size
            except OSError:
                continue
    return {"exists": True, "files": files, "directories": directories, "bytes": total, "truncated": False}


def _scan_prefixed_files(directory: Path, *, prefixes, suffixes=None, max_entries=5000):
    """Count only regular VICE-owned files matching narrow prefixes in one directory."""
    if directory.is_symlink() or not directory.exists() or not directory.is_dir():
        return {"exists": False, "files": 0, "directories": 0, "bytes": 0, "truncated": False}
    allowed_suffixes = set(suffixes or ())
    files = total = visited = 0
    try:
        for item in directory.iterdir():
            visited += 1
            if visited > max_entries:
                return {
                    "exists": True, "files": files, "directories": 0,
                    "bytes": total, "truncated": True,
                }
            if not any(item.name.startswith(prefix) for prefix in prefixes):
                continue
            if allowed_suffixes and item.suffix.casefold() not in allowed_suffixes:
                continue
            try:
                metadata = item.stat(follow_symlinks=False)
                if not stat.S_ISREG(metadata.st_mode):
                    continue
                files += 1
                total += int(metadata.st_size)
            except OSError:
                continue
    except OSError:
        return {"exists": True, "files": files, "directories": 0, "bytes": total, "truncated": False}
    return {"exists": True, "files": files, "directories": 0, "bytes": total, "truncated": False}


def storage_inventory(paths=None):
    paths = paths or managed_storage_paths()
    result = {}
    for category, path in paths.items():
        target = Path(path)
        if category == "database-artifacts":
            stats = _scan_prefixed_files(target, prefixes=("vice.db",))
        elif category == "temporary-audio":
            stats = _scan_prefixed_files(
                target, prefixes=("vice-tts-", "vice-asr-"), suffixes={".wav"}
            )
        elif category == "asr-temporary-audio":
            stats = _scan_prefixed_files(
                target, prefixes=("vice-asr-",), suffixes={".wav"}
            )
        else:
            stats = _scan(target)
        result[category] = {"path": str(path), **stats}
    return result


def delete_storage_category(category, paths=None):
    """Delete only explicitly supported VICE-owned storage categories."""
    paths = paths or managed_storage_paths()
    allowed = {"backups", "recovery", "logs", "browser-profile", "browser-settings", "app-watchlist"}
    if category not in allowed:
        raise ValueError("Choose one deletable category: " + ", ".join(sorted(allowed)))
    target = Path(paths[category])
    if target.is_symlink():
        raise ValueError("Refusing to delete a symbolic link.")
    if not target.exists():
        return {"category": category, "deleted": 0, "bytes": 0}
    if category in {"backups", "recovery"}:
        if not target.is_dir():
            raise ValueError("Backup/recovery path is not a directory.")
        patterns = (
            ("vice-backup-*.zip", "vice-encrypted-*.vicebackup", "vice-pre-restore-*.vicebackup")
            if category == "backups"
            else ("vice-restore-recovery-*.vicebackup", "vice-legacy-restore-recovery-*.vicebackup")
        )
        candidates = [item for pattern in patterns for item in target.glob(pattern)]
        candidates = sorted(set(candidates))
        deleted = total = 0
        for item in candidates:
            if item.is_symlink() or not item.is_file():
                continue
            size = item.stat().st_size
            item.unlink()
            deleted += 1
            total += size
        return {"category": category, "deleted": deleted, "bytes": total}
    if category == "logs":
        if not target.is_dir():
            raise ValueError("Log path is not a directory.")
        candidates = list(target.glob("vice-runtime.log*"))
        deleted = total = 0
        for item in candidates:
            if item.is_symlink() or not item.is_file():
                continue
            size = item.stat().st_size
            item.unlink()
            deleted += 1
            total += size
        return {"category": category, "deleted": deleted, "bytes": total}
    if category == "browser-profile":
        if not target.is_dir():
            raise ValueError("Browser profile path is not a directory.")
        stats = _scan(target)
        shutil.rmtree(target)
        return {"category": category, "deleted": stats["files"] + stats["directories"], "bytes": stats["bytes"]}
    if category in {"browser-settings", "app-watchlist"}:
        if not target.is_file():
            raise ValueError("Storage item is not a regular file.")
        size = target.stat().st_size
        target.unlink()
        return {"category": category, "deleted": 1, "bytes": size}
    raise ValueError("Unsupported storage category.")
