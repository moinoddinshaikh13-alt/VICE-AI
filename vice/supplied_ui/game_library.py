"""Persistent game-library normalization shared by Gaming Mode UI and backend."""

from __future__ import annotations

import ntpath
import re
from pathlib import Path

_SUPPORT_COMPONENT = re.compile(
    r"(?:\b(?:uninstall(?:er)?|setup|installer|repair|updater?|maintenance|"
    r"redistributable|redist|vcredist|directx(?:\s+setup)?|"
    r"easy\s+anti.?cheat(?:\s+setup)?|battleye(?:\s+launcher)?|"
    r"crash\s+reporter|prerequisite|support\s+tool)\b)",
    re.I,
)
_STEAM_GAME_URI = re.compile(r"^steam://rungameid/(\d+)$", re.I)


def _command_parts(command):
    if isinstance(command, (list, tuple)):
        return [str(item).strip() for item in command if str(item).strip()]
    value = str(command or "").strip()
    return [value] if value else []


def game_launch_identity(game):
    """Stable, case-insensitive identity for a game launch target."""
    game = game if isinstance(game, dict) else {}
    parts = _command_parts(game.get("command"))
    if not parts:
        return "name:" + re.sub(r"[^a-z0-9]+", "", str(game.get("name", "")).casefold())
    command = parts[0]
    steam = _STEAM_GAME_URI.fullmatch(command)
    if steam:
        return "steam:" + steam.group(1)
    if len(parts) > 1 and "shell:AppsFolder\\" in parts[1]:
        return "aumid:" + parts[1].split("shell:AppsFolder\\", 1)[1].casefold()
    suffix = ntpath.splitext(command)[1].casefold()
    if suffix in {".exe", ".lnk"}:
        return "path:" + ntpath.normcase(ntpath.normpath(command))
    return "command:" + " ".join(parts).casefold()


def is_supported_game_label(name):
    """Hide obvious support/installer components without filtering user-added games."""
    value = str(name or "").strip()
    return bool(value and len(value) <= 120 and not _SUPPORT_COMPONENT.search(value))


def merge_game_entries(saved_entries, discovered_entries):
    """Merge persisted custom entries with installed inventory without duplicates."""
    result = []
    seen_names = set()
    seen_identities = set()

    def add(entry, *, custom=False):
        if not isinstance(entry, dict):
            return
        name = str(entry.get("name") or entry.get("id") or "").strip()
        command = entry.get("command")
        if not name or len(name) > 120 or not _command_parts(command):
            return
        if not custom and not is_supported_game_label(name):
            return
        name_key = re.sub(r"[^a-z0-9]+", "", name.casefold())
        identity = game_launch_identity({"name": name, "command": command})
        if name_key in seen_names or identity in seen_identities:
            return
        item = dict(entry)
        item["id"] = str(item.get("id") or name.casefold())
        item["name"] = name
        item["command"] = (list(command) if len(command) > 1 else str(command[0])) if isinstance(command, (list, tuple)) else str(command)
        item["source"] = str(item.get("source") or ("Custom" if custom else "Installed game scanner"))
        result.append(item)
        seen_names.add(name_key)
        seen_identities.add(identity)

    for entry in saved_entries or ():
        if isinstance(entry, dict):
            add(entry, custom=str(entry.get("source", "")).casefold() == "custom")
    for name, command in (discovered_entries or {}).items():
        add({
            "id": str(name).casefold(),
            "name": str(name).title(),
            "command": command,
            "source": "Installed game scanner",
        })
    return result


def game_icon_source(game):
    """Return a local icon/executable/shortcut path when one is available."""
    game = game if isinstance(game, dict) else {}
    parts = _command_parts(game.get("command"))
    if not parts:
        return ""
    command = parts[0]
    steam = _STEAM_GAME_URI.fullmatch(command)
    if steam:
        app_id = steam.group(1)
        try:
            from vice.apps import _steam_install_roots
            for root_text in _steam_install_roots():
                root = Path(str(root_text)).expanduser()
                for folder in (root / "appcache" / "librarycache", root / "steamapps" / "librarycache"):
                    for suffix in ("jpg", "png", "ico"):
                        candidate = folder / f"{app_id}_icon.{suffix}"
                        try:
                            if candidate.is_file() and not candidate.is_symlink():
                                return str(candidate)
                        except OSError:
                            continue
        except Exception:
            pass
        return ""
    if len(parts) > 1 and "shell:AppsFolder\\" in parts[1]:
        return ""
    if ntpath.splitext(command)[1].casefold() not in {".exe", ".lnk", ".ico", ".png", ".jpg", ".jpeg"}:
        return ""
    try:
        path = Path(command).expanduser()
        return str(path) if path.is_file() else ""
    except (OSError, ValueError):
        return ""
