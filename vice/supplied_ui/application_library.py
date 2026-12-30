"""Presentation-only normalization for the installed Windows application catalog.

The underlying VICE discovery inventory remains authoritative and unmodified.
This module only builds a deduplicated, searchable normal-user view.
"""
from __future__ import annotations

import ntpath
import re
import unicodedata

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
    r"maintenance|vcredist[^\\]*|dxsetup|crashpad_handler|crashreporter|"
    r"werfault|wermgr|.*(?:update(?:r)?|crashreporter))\.exe$",
    re.I,
)

_NON_LAUNCHABLE_EXECUTABLE = re.compile(
    r"^(?:.*(?:uninstall(?:er)?|unins\d*|install(?:er)?|setup|repair|"
    r"maintenance(?:tool)?|vcredist[^\\]*|dxsetup|update(?:r)?|crashreporter)|"
    r"crashpad_handler|crashreporter|werfault|wermgr)\.exe$",
    re.I,
)


def is_non_launchable_support_binary(application):
    """Reject background maintenance/crash binaries even in the opt-in support view."""
    parts = application_command_parts(
        application.get("cmd", application.get("command"))
        if isinstance(application, dict) else None
    )
    if not parts:
        return False
    basename = ntpath.basename(parts[0])
    suffix = ntpath.splitext(basename)[1].casefold()
    return bool(
        _NON_LAUNCHABLE_EXECUTABLE.fullmatch(basename)
        or suffix in {
            ".dll", ".sys", ".ocx", ".mui", ".cpl", ".msi", ".msp",
            ".manifest", ".pak", ".dat",
        }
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
        name = unicodedata.normalize("NFKC", str(application.get("name", "")).strip()).casefold()
        return "name:" + name

    first = parts[0]
    # AUMID is the Windows identity of a packaged app. Its Start-app record
    # (explorer.exe + shell:AppsFolder) and executable/shortcut records can
    # expose different commands for the same installed app. Collapse them by
    # the full AUMID, while keeping distinct entry points within one package
    # separate when their AUMIDs differ.
    package_id = str(application.get("package_id") or "").strip()
    if "!" in package_id and len(package_id) <= 260:
        return "aumid:" + package_id.casefold()

    steam = _STEAM_GAME_URI.fullmatch(first)
    if steam:
        return "steam:" + steam.group(1)

    if len(parts) > 1 and "shell:appsfolder\\" in parts[1].casefold():
        return "aumid:" + parts[1].split("\\", 1)[-1].casefold()

    # Explorer targets are distinct launch destinations even though they share
    # explorer.exe (Downloads, Documents, shell folders, etc.).
    if ntpath.basename(first).casefold() in {"explorer.exe", "explorer"} and len(parts) > 1:
        return "explorer-target:" + " ".join(parts[1:]).casefold()

    if application.get("shortcut_target"):
        target = str(application.get("shortcut_target") or "").strip()
        arguments = str(application.get("shortcut_arguments") or "").strip()
        if ntpath.splitext(target)[1].casefold() in {".exe", ".com"}:
            return "path:" + ntpath.normcase(ntpath.normpath(target)) + (" args:" + arguments if arguments else "")
        return "shortcut-target:" + target.casefold() + (" args:" + arguments if arguments else "")

    suffix = ntpath.splitext(first)[1].casefold()
    if suffix in {".exe", ".lnk"}:
        # Preserve command-line variants (e.g. clients with different modes)
        # while still collapsing case/path variants of the same plain launch.
        arguments = " ".join(parts[1:]).strip()
        identity = "path:" + ntpath.normcase(ntpath.normpath(first))
        return identity + (" args:" + arguments if arguments else "")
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
        if is_non_launchable_support_binary({"cmd": parts}):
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
            -len(item["name"]),
            item["name"].casefold(),
            application_launch_identity(item),
        )
    )
    result = []
    by_target = {}
    metadata_conflicts = {}
    for item in candidates:
        target_key = application_launch_identity(item)
        existing = by_target.get(target_key)
        if existing is None:
            item["aliases"] = list(dict.fromkeys(
                str(value).strip() for value in item.get("aliases", ())
                if str(value).strip()
            ))
            by_target[target_key] = item
            result.append(item)
            continue

        # Multiple Windows inventories often expose one launch target under
        # different friendly labels. Preserve those labels as searchable
        # aliases instead of silently discarding the later records.
        aliases = list(existing.get("aliases") or ())
        labels = [item.get("name"), *(item.get("aliases") or ())]
        known = {str(value).casefold() for value in aliases}
        primary_name = str(existing.get("name") or "").strip()
        for value in labels:
            alias = str(value or "").strip()
            if alias and alias.casefold() != primary_name.casefold() and alias.casefold() not in known:
                aliases.append(alias)
                known.add(alias.casefold())
        if aliases:
            existing["aliases"] = aliases

        # Merge only agreed metadata. If sources disagree about a field for
        # the same launch target, remove it and keep it absent for this merge.
        conflicted = metadata_conflicts.setdefault(target_key, set())
        for field, value in item.items():
            if field in {"id", "name", "cmd", "command", "aliases"} or value in (None, ""):
                continue
            if field in conflicted:
                continue
            current = existing.get(field)
            if current in (None, ""):
                existing[field] = value
            elif current != value:
                existing.pop(field, None)
                conflicted.add(field)
    return result


def filter_application_entries(entries, query="", include_support=False):
    """Filter the presentation catalog using shared fuzzy/alias resolution."""
    candidates = [
        item for item in (entries or ())
        if isinstance(item, dict) and not item.get("is_game")
        and (include_support or item.get("visible_by_default", is_normal_user_application(item)))
    ]
    if not str(query or "").strip():
        return candidates
    # Prefer the same canonical resolver used by approved launch requests.
    # Keep the legacy ranker as a compatibility fallback for UI-only fuzzy
    # searches that the canonical catalogue deliberately declines to guess.
    from vice.app_catalog import resolve_application
    canonical = resolve_application(str(query), candidates)
    if canonical.status == "matched" and canonical.application:
        return [canonical.application]
    if canonical.status == "ambiguous":
        return list(canonical.matches)
    from vice.application_resolver import rank_application_entries
    return rank_application_entries(str(query), candidates)


