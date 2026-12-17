"""Presentation-only normalization for the installed Windows application catalog.

The underlying VICE discovery inventory remains authoritative and unmodified.
This module only builds a deduplicated, searchable normal-user view.
"""
from __future__ import annotations

import ntpath
import re
import shutil
from pathlib import Path

_STEAM_GAME_URI = re.compile(r"^steam://rungameid/(\d+)$", re.I)
_SUPPORT_LABEL = re.compile(
    r"\b(?:help|documentation|docs?|manual|readme|uninstall(?:er)?|unins\d*|"
    r"setup|installer|repair|update(?:r)?|maintenance|admin(?:istrator|istration)?|"
    r"support(?: tool)?|redistributable|redist|crash reporter|release notes|"
    r"changelog|user guide|advanced security|group policy editor|device manager|event viewer|registry editor|computer management|local security policy|administrative tools|services)\b",
    re.I,
)
_SUPPORT_EXECUTABLE = re.compile(
    r"^(?:unins\d*|uninstall(?:er)?|setup|install(?:er)?|repair|update(?:r)?|"
    r"maintenance|vcredist[^\\]*|dxsetup)\.exe$",
    re.I,
)


def application_command_parts(command):
    """Return a safe, normalized argument list from an inventory command."""
    if isinstance(command, (list, tuple)):
        return [str(item).strip() for item in command if str(item).strip()]
    value = str(command or "").strip()
    return [value] if value else []


def application_launch_identity(application):
    """Stable identity for deduplicating aliases from multiple Windows inventories."""
    application = application if isinstance(application, dict) else {}
    parts = application_command_parts(
        application.get("cmd", application.get("command"))
    )
    if not parts:
        name = re.sub(r"[^a-z0-9]+", "", str(application.get("name", "")).casefold())
        return "name:" + name

    first = parts[0]
    steam = _STEAM_GAME_URI.fullmatch(first)
    if steam:
        return "steam:" + steam.group(1)

    if len(parts) > 1 and "shell:appsfolder\\" in parts[1].casefold():
        return "aumid:" + parts[1].split("\\", 1)[-1].casefold()

    # Explorer targets are distinct launch destinations even though they share
    # explorer.exe (Downloads, Documents, shell folders, etc.).
    if ntpath.basename(first).casefold() in {"explorer.exe", "explorer"} and len(parts) > 1:
        return "explorer-target:" + " ".join(parts[1:]).casefold()

    suffix = ntpath.splitext(first)[1].casefold()
    if suffix in {".exe", ".lnk"}:
        return "path:" + ntpath.normcase(ntpath.normpath(first))
    return "command:" + " ".join(parts).casefold()


def is_normal_user_application(application):
    """Whether an entry belongs in the default launcher view (not the inventory)."""
    if not isinstance(application, dict) or application.get("is_game"):
        return False
    name = str(application.get("name") or application.get("id") or "").strip()
    if not name or len(name) > 120 or _SUPPORT_LABEL.search(name):
        return False
    parts = application_command_parts(
        application.get("cmd", application.get("command"))
    )
    if parts and _SUPPORT_EXECUTABLE.fullmatch(ntpath.basename(parts[0])):
        return False
    return True


def merge_application_entries(entries):
    """Deduplicate the UI catalog while retaining filtered support entries for opt-in."""
    candidates = []
    for raw in entries or ():
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name") or raw.get("id") or "").strip()
        command = raw.get("cmd", raw.get("command"))
        parts = application_command_parts(command)
        if not name or len(name) > 120 or not parts:
            continue
        item = dict(raw)
        item["id"] = str(item.get("id") or name.casefold())
        item["name"] = name
        item["cmd"] = list(command) if isinstance(command, (list, tuple)) else str(command)
        item["is_game"] = bool(item.get("is_game"))
        item["visible_by_default"] = is_normal_user_application(item)
        candidates.append(item)

    # Prefer a normal launch entry over a help/admin alias if both point to the
    # same executable. Stable alphabetical ordering makes results deterministic.
    candidates.sort(
        key=lambda item: (
            not item["visible_by_default"],
            item["name"].casefold(),
            application_launch_identity(item),
        )
    )
    result = []
    seen_names = set()
    seen_targets = set()
    for item in candidates:
        name_key = re.sub(r"[^a-z0-9]+", "", item["name"].casefold())
        target_key = application_launch_identity(item)
        if name_key in seen_names or target_key in seen_targets:
            continue
        result.append(item)
        seen_names.add(name_key)
        seen_targets.add(target_key)
    return result


def filter_application_entries(entries, query="", include_support=False):
    """Filter the presentation catalog; game entries remain in Gaming Mode only."""
    needle = str(query or "").strip().casefold()
    result = []
    for item in entries or ():
        if not isinstance(item, dict) or item.get("is_game"):
            continue
        if not include_support and not item.get("visible_by_default", is_normal_user_application(item)):
            continue
        searchable = " ".join((
            str(item.get("name") or ""),
            str(item.get("category") or ""),
        )).casefold()
        if needle and needle not in searchable:
            continue
        result.append(item)
    return result


def application_icon_source(application):
    """Return an existing local executable/shortcut/icon path for Qt shell extraction."""
    parts = application_command_parts(
        application.get("cmd", application.get("command"))
        if isinstance(application, dict) else None
    )
    if not parts:
        return ""
    if len(parts) > 1 and "shell:appsfolder\\" in parts[1].casefold():
        return ""
    command = parts[0]
    suffix = ntpath.splitext(command)[1].casefold()
    if suffix not in {".exe", ".lnk", ".ico", ".png", ".jpg", ".jpeg"}:
        return ""
    candidate = Path(command).expanduser()
    if not candidate.is_absolute():
        resolved = shutil.which(command)
        if resolved:
            candidate = Path(resolved)
    try:
        if candidate.is_file() and not candidate.is_symlink():
            return str(candidate)
    except (OSError, ValueError):
        pass
    return ""
