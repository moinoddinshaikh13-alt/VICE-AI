"""Safe local application discovery and launch helpers for Windows."""
import base64
import hashlib
import json
import ntpath
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path

_APP_CACHE = None
_APP_CACHE_AT = 0.0
_APP_DISCOVERED_GAME_NAMES = set()
_APP_METADATA_CACHE = {}
_APP_METADATA_CONFLICTS = set()
_APP_CANDIDATE_RECORDS = []
_APP_CANDIDATE_BY_IDENTITY = {}
_APP_CANDIDATE_METADATA_CONFLICTS = set()
_APP_CACHE_LOCK = threading.Lock()


def _record_application_metadata(name, **values):
    """Record display-name metadata without mixing conflicting same-name apps.

    Windows can register unrelated products under the same display label. Keep
    metadata only while every source agrees; once a field conflicts, omit that
    field for the label rather than attaching one product's publisher/version
    or executable to another product.
    """
    key = str(name or "").strip().casefold()
    if not key:
        return
    record = _APP_METADATA_CACHE.setdefault(key, {})
    for field, value in values.items():
        if value in (None, ""):
            continue
        normalized = str(value) if isinstance(value, Path) else value
        conflict_key = (key, str(field))
        if conflict_key in _APP_METADATA_CONFLICTS:
            continue
        existing = record.get(field)
        if existing not in (None, "") and existing != normalized:
            record.pop(field, None)
            _APP_METADATA_CONFLICTS.add(conflict_key)
        else:
            record[field] = normalized



def _record_application_candidate(name, command, **metadata):
    """Keep distinct launch identities even when Windows display names collide."""
    label = str(name or "").strip()
    if not _is_safe_app_label(label):
        return
    if isinstance(command, (str, Path)):
        parts = [str(command).strip()]
    else:
        parts = [str(item).strip() for item in (command or ()) if str(item).strip()]
    if not parts:
        return
    first = parts[0]
    if len(parts) > 1 and "shell:appsfolder\\" in parts[1].casefold():
        identity = "aumid:" + parts[1].split("\\", 1)[-1].casefold()
    elif ntpath.basename(first).casefold() in {"explorer.exe", "explorer"} and len(parts) > 1:
        identity = "explorer:" + " ".join(parts[1:]).casefold()
    elif re.fullmatch(r"steam://rungameid/\d+", first, re.I):
        identity = first.casefold()
    elif metadata.get("shortcut_target"):
        target = str(metadata.get("shortcut_target") or "").strip()
        arguments = str(metadata.get("shortcut_arguments") or "").strip()
        if ntpath.splitext(target)[1].casefold() in {".exe", ".com"}:
            identity = "path:" + ntpath.normcase(ntpath.normpath(target)) + (" args:" + arguments.casefold() if arguments else "")
        else:
            identity = "shortcut-target:" + target.casefold() + (" args:" + arguments.casefold() if arguments else "")
    elif ntpath.splitext(first)[1].casefold() in {".exe", ".lnk"}:
        # The executable identifies the application, but its launch arguments
        # can select a different mode/document/profile. Keep those actions
        # distinct instead of merging them into one candidate.
        arguments = " ".join(parts[1:]).strip()
        identity = "path:" + ntpath.normcase(ntpath.normpath(first))
        if arguments:
            identity += " args:" + arguments.casefold()
    else:
        identity = "command:" + " ".join(parts).casefold()
    existing = _APP_CANDIDATE_BY_IDENTITY.get(identity)
    if existing is not None:
        aliases = list(existing.get("aliases") or [])
        if label.casefold() != str(existing.get("name") or "").casefold() and label.casefold() not in {
            str(item).casefold() for item in aliases
        }:
            aliases.append(label)
        for alias in metadata.get("aliases", ()) or ():
            if alias and str(alias).casefold() not in {str(item).casefold() for item in aliases}:
                aliases.append(str(alias))
        if aliases:
            existing["aliases"] = aliases
        for field, value in metadata.items():
            if field == "aliases" or value in (None, ""):
                continue
            conflict_key = (identity, str(field))
            if conflict_key in _APP_CANDIDATE_METADATA_CONFLICTS:
                continue
            normalized = str(value) if isinstance(value, Path) else value
            current = existing.get(field)
            if current in (None, ""):
                existing[field] = normalized
            elif current != normalized:
                existing.pop(field, None)
                _APP_CANDIDATE_METADATA_CONFLICTS.add(conflict_key)
        return
    digest = hashlib.sha256(identity.encode("utf-8", errors="replace")).hexdigest()[:16]
    record = {
        "id": f"app:{digest}", "candidate_id": f"app:{digest}",
        "name": label, "cmd": parts,
    }
    for field, value in metadata.items():
        if value not in (None, ""):
            record[field] = str(value) if isinstance(value, Path) else value
    _APP_CANDIDATE_BY_IDENTITY[identity] = record
    _APP_CANDIDATE_RECORDS.append(record)


def discover_application_records(refresh=False, progress_callback=None):
    """Return installed app candidates without collapsing distinct same-name launch targets."""
    inventory = discover_applications(refresh=refresh, progress_callback=progress_callback)
    with _APP_CACHE_LOCK:
        candidates = [dict(item) for item in _APP_CANDIDATE_RECORDS]
        metadata = {key: dict(value) for key, value in _APP_METADATA_CACHE.items()}
        game_names = set(_APP_DISCOVERED_GAME_NAMES)
    from vice.application_resolver import build_application_records, _stable_identity
    primary = build_application_records(candidates, metadata={}, game_names=game_names)
    legacy = build_application_records(inventory, metadata=metadata, game_names=game_names)
    merged = []
    by_identity = {}
    metadata_conflicts = {}
    structural_fields = {
        "id", "candidate_id", "name", "cmd", "command", "aliases",
        "installed", "is_game", "category",
    }
    for record in primary + legacy:
        identity = _stable_identity(record)
        existing = by_identity.get(identity)
        if existing is not None:
            aliases = list(existing.get("aliases") or ())
            known_aliases = {str(value).casefold() for value in aliases}
            for label in [record.get("name"), *(record.get("aliases") or ())]:
                alias = str(label or "").strip()
                if alias and alias.casefold() != str(existing.get("name") or "").casefold() and alias.casefold() not in known_aliases:
                    aliases.append(alias)
                    known_aliases.add(alias.casefold())
            if aliases:
                existing["aliases"] = aliases

            # Reconcile duplicate source records conservatively. A disagreement
            # removes the field for this launch identity; later sources cannot
            # silently repopulate it with another product's metadata.
            conflicted = metadata_conflicts.setdefault(identity, set())
            for field, value in record.items():
                if field in structural_fields or value in (None, "") or field in conflicted:
                    continue
                current = existing.get(field)
                if current in (None, ""):
                    existing[field] = value
                elif current != value:
                    existing.pop(field, None)
                    conflicted.add(field)
            continue

        item = dict(record)
        item["aliases"] = list(dict.fromkeys(
            str(value).strip() for value in item.get("aliases", ())
            if str(value).strip()
        ))
        by_identity[identity] = item
        merged.append(item)

    for record in merged:
        record["installed"] = True
        is_game = bool(record.get("is_game") or str(record.get("name") or "").casefold() in game_names)
        record["is_game"] = is_game
        record["category"] = "Installed game" if is_game else "Installed application"
    return sorted(
        merged,
        key=lambda item: (
            str(item.get("name") or "").casefold(),
            str(item.get("publisher") or "").casefold(),
            str(item.get("version") or "").casefold(),
            str(item.get("source") or "").casefold(),
            str(item.get("candidate_id") or ""),
        ),
    )


def get_application_metadata(name=None):
    """Return a defensive copy of metadata collected during the latest inventory scan."""
    with _APP_CACHE_LOCK:
        if name is not None:
            return dict(_APP_METADATA_CACHE.get(str(name).casefold(), {}))
        return {key: dict(value) for key, value in _APP_METADATA_CACHE.items()}

_APP_CACHE_SECONDS = 30.0

_UNSAFE_REGISTERED_APP_BASENAMES = {
    "cmd.exe", "powershell.exe", "pwsh.exe", "wscript.exe", "cscript.exe",
    "mshta.exe", "rundll32.exe", "regsvr32.exe", "msiexec.exe",
    "installutil.exe", "reg.exe", "schtasks.exe", "taskkill.exe",
    "sc.exe", "net.exe", "net1.exe", "certutil.exe", "bitsadmin.exe",
    # Registered helper processes are not standalone user applications.
    "claude-ssh-askpass.exe", "windowspackagemanagerserver.exe", "winget.exe",
    "msoadfsb.exe", "msoasb.exe", "msoxmled.exe", "sdxhelper.exe",
    "skypeserver.exe", "xboxpcappadminserver.exe",
}
_UNSAFE_REGISTERED_APP_PATTERN = re.compile(
    r"(?:unins\d*|uninstall(?:er)?|uninst|setup|install(?:er)?|repair|"
    r".*update(?:r)?|maintenance(?:tool)?)\.exe",
    re.I,
)

_UNSAFE_APP_LABEL_PATTERN = re.compile(
    r"\b(?:uninstall(?:er)?|unins\d*|uninst|remove|repair|setup|"
    r"install(?:er)?|update(?:r)?|maintenance(?:tool)?|redistributables?|redists?)\b",
    re.I,
)


def _is_safe_app_label(value):
    """Exclude maintenance shortcuts and labels from the user-launchable inventory."""
    label = str(value or "").strip()
    return bool(label and len(label) <= 100 and not _UNSAFE_APP_LABEL_PATTERN.search(label))


def _resolve_shortcut_metadata(shortcut_paths):
    """Resolve bounded Start Menu .lnk targets in one static PowerShell COM batch."""
    paths = [str(item) for item in (shortcut_paths or ()) if str(item).strip()]
    if sys.platform != "win32" or not paths:
        return {}
    script = (
        "$paths = ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd()); "
        "$shell = New-Object -ComObject WScript.Shell; "
        "$out = foreach ($path in $paths) { try { "
        "$item = $shell.CreateShortcut([string]$path); "
        "[pscustomobject]@{ path=[string]$path; target=[string]$item.TargetPath; "
        "arguments=[string]$item.Arguments; working_directory=[string]$item.WorkingDirectory } "
        "} catch { } }; $out | ConvertTo-Json -Compress"
    )
    options = {
        "capture_output": True, "text": True, "input": json.dumps(paths),
        "timeout": 12, "check": False, "encoding": "utf-8", "errors": "replace",
    }
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        options["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        result = subprocess.run(
            [shutil.which("powershell.exe") or "powershell.exe",
             "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
            **options,
        )
        if result.returncode != 0:
            return {}
        payload = json.loads(str(result.stdout or "").strip() or "[]")
        if isinstance(payload, dict):
            payload = [payload]
        resolved = {}
        for item in payload if isinstance(payload, list) else ():
            if not isinstance(item, dict):
                continue
            shortcut = str(item.get("path") or "").strip()
            target = os.path.expandvars(str(item.get("target") or "").strip())
            if not shortcut or not target or len(target) > 2000:
                continue
            suffix = ntpath.splitext(target)[1].casefold()
            if suffix not in {".exe", ".com"} and not target.casefold().startswith(
                ("shell:", "ms-settings:", "steam://", "http://", "https://")
            ):
                continue
            resolved[ntpath.normcase(ntpath.normpath(shortcut))] = {
                "shortcut_target": target[:1000],
                "shortcut_arguments": str(item.get("arguments") or "")[:1000],
                "shortcut_working_directory": str(item.get("working_directory") or "")[:500],
            }
        return resolved
    except (OSError, subprocess.SubprocessError, TypeError, ValueError):
        return {}


def _is_safe_start_app_identity(name, app_id):
    """Validate each Start-app row independently before it becomes a launch target."""
    label = str(name or "").strip()
    identity = str(app_id or "").strip()
    return bool(
        _is_safe_app_label(label)
        and identity
        and len(identity) <= 260
        and re.fullmatch(r"[A-Za-z0-9._!+-]+", identity)
        and "!" in identity
    )


def _parse_start_apps(output):
    """Parse Get-StartApps JSON and retain only launchable packaged-app IDs."""
    try:
        payload = json.loads(str(output or "").strip() or "[]")
    except (TypeError, ValueError):
        return {}
    if isinstance(payload, dict):
        payload = [payload]
    if not isinstance(payload, list):
        return {}
    found = {}
    for item in payload:
        if not isinstance(item, dict):
            continue
        name = str(item.get("Name") or "").strip()
        app_id = str(item.get("AppID") or "").strip()
        if not _is_safe_start_app_identity(name, app_id):
            continue
        found.setdefault(name.casefold(), ["explorer.exe", "shell:AppsFolder\\" + app_id])
    return found


def _discover_packaged_apps():
    """Use Windows' registered Start-app catalogue for Store/packaged applications."""
    if sys.platform != "win32":
        return {}
    executable = shutil.which("powershell.exe") or "powershell.exe"
    script = "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress"
    options = {
        "capture_output": True, "text": True, "timeout": 8,
        "check": False, "encoding": "utf-8", "errors": "replace",
    }
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        options["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        result = subprocess.run(
            [executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", script],
            **options,
        )
    except (OSError, subprocess.SubprocessError):
        return {}
    if result.returncode != 0:
        return {}
    found = _parse_start_apps(result.stdout)
    try:
        payload = json.loads(str(result.stdout or "").strip() or "[]")
        if isinstance(payload, dict):
            payload = [payload]
        for item in payload if isinstance(payload, list) else ():
            if isinstance(item, dict):
                name = str(item.get("Name") or "").strip()
                app_id = str(item.get("AppID") or "").strip()
                # Validate this exact row, not merely its display name. A valid
                # sibling row with the same name must never authorize a malformed
                # or unsafe AppID to enter the candidate registry.
                if _is_safe_start_app_identity(name, app_id):
                    _record_application_metadata(name, source="packaged_app", package_id=app_id)
                    _record_application_candidate(
                        name, ["explorer.exe", "shell:AppsFolder\\" + app_id],
                        source="packaged_app", package_id=app_id, publisher="Microsoft Store",
                    )
    except (TypeError, ValueError):
        pass
    return found


def _parse_display_icon(value):
    """Return an existing executable path from a Windows uninstall DisplayIcon value."""
    raw = str(value or "").strip()
    if not raw:
        return None
    if raw.startswith('"') and '"' in raw[1:]:
        candidate = raw[1:raw.find('"', 1)]
    else:
        match = re.match(r"^(.*?\.exe)(?:,\s*-?\d+)?$", raw, re.I)
        if not match:
            return None
        candidate = match.group(1).strip().strip('"')
    candidate = os.path.expandvars(candidate)
    if ntpath.splitext(candidate)[1].casefold() != ".exe":
        return None
    path = Path(candidate).expanduser()
    try:
        return str(path.resolve(strict=True)) if path.is_file() else None
    except (OSError, RuntimeError):
        return None


def _command_executable(value):
    """Extract only the executable token from a registered Windows command."""
    raw = str(value or "").strip()
    if not raw:
        return None
    if raw.startswith('"'):
        closing = raw.find('"', 1)
        if closing < 0:
            return None
        candidate = raw[1:closing]
    else:
        match = re.match(r"^(.+?\.exe)(?:\s|$)", raw, re.I)
        if not match:
            return None
        candidate = match.group(1).strip()
    return os.path.expandvars(candidate)


def _is_safe_registered_app(display_name, executable, uninstall_commands=()):
    """Reject registry entries whose icon points at an uninstaller/registered uninstall command."""
    name = str(display_name or "").strip()
    target = str(executable or "").strip()
    if not _is_safe_app_label(name) or not target:
        return False
    basename = ntpath.basename(target).casefold()
    if (
        ntpath.splitext(basename)[1] != ".exe"
        or basename in _UNSAFE_REGISTERED_APP_BASENAMES
        or _UNSAFE_REGISTERED_APP_PATTERN.fullmatch(basename)
    ):
        return False
    target_key = ntpath.normcase(ntpath.normpath(target))
    for command in uninstall_commands or ():
        command_exe = _command_executable(command)
        if command_exe and ntpath.normcase(ntpath.normpath(command_exe)) == target_key:
            return False
    return True


def _discover_registry_apps():
    """Discover desktop programs whose registered executable is exposed in DisplayIcon."""
    if sys.platform != "win32":
        return {}
    try:
        import winreg
    except ImportError:
        return {}
    found = {}
    uninstall_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    views = (
        getattr(winreg, "KEY_WOW64_64KEY", 0),
        getattr(winreg, "KEY_WOW64_32KEY", 0),
    )
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in views:
            try:
                root = winreg.OpenKey(hive, uninstall_path, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            try:
                count = winreg.QueryInfoKey(root)[0]
                for index in range(min(count, 5000)):
                    try:
                        sub_name = winreg.EnumKey(root, index)
                        with winreg.OpenKey(root, sub_name) as item:
                            display_name = str(winreg.QueryValueEx(item, "DisplayName")[0]).strip()
                            display_icon = winreg.QueryValueEx(item, "DisplayIcon")[0]
                            def read_optional(value_name):
                                try:
                                    return winreg.QueryValueEx(item, value_name)[0]
                                except OSError:
                                    return ""
                            publisher = str(read_optional("Publisher") or "").strip()
                            version = str(read_optional("DisplayVersion") or "").strip()
                            install_location = str(read_optional("InstallLocation") or "").strip()
                            uninstall_commands = []
                            for value_name in ("UninstallString", "QuietUninstallString"):
                                try:
                                    uninstall_commands.append(winreg.QueryValueEx(item, value_name)[0])
                                except OSError:
                                    continue
                        executable = _parse_display_icon(display_icon)
                        if executable and _is_safe_registered_app(
                            display_name, executable, uninstall_commands
                        ):
                            found.setdefault(display_name.casefold(), [executable])
                            _record_application_metadata(
                                display_name, source="uninstall_registry", publisher=publisher,
                                version=version, install_location=install_location,
                                executable=executable, display_icon=str(display_icon or ""),
                            )
                            _record_application_candidate(
                                display_name, [executable], source="uninstall_registry",
                                publisher=publisher, version=version,
                                install_location=install_location, executable=executable,
                            )
                    except (OSError, ValueError, TypeError):
                        continue
            finally:
                winreg.CloseKey(root)
    return found


def _parse_app_path_entry(executable_name, registered_command):
    """Resolve one Windows App Paths registration to an existing executable."""
    key_name = ntpath.basename(str(executable_name or "").strip())
    if not re.fullmatch(r"[A-Za-z0-9_. -]{1,100}\.exe", key_name, re.I):
        return None
    candidate = _command_executable(registered_command)
    if not candidate:
        return None
    path = Path(candidate).expanduser()
    try:
        resolved = str(path.resolve(strict=True)) if path.is_file() else None
    except (OSError, RuntimeError):
        return None
    if not resolved or not _is_safe_registered_app(key_name, resolved):
        return None
    return key_name[:-4].strip().casefold(), resolved


def _discover_app_paths():
    """Discover launchable desktop apps registered under Windows App Paths."""
    if sys.platform != "win32":
        return {}
    try:
        import winreg
    except ImportError:
        return {}
    found = {}
    app_paths_key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
    views = (
        getattr(winreg, "KEY_WOW64_64KEY", 0),
        getattr(winreg, "KEY_WOW64_32KEY", 0),
    )
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in views:
            try:
                root = winreg.OpenKey(hive, app_paths_key, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            try:
                count = winreg.QueryInfoKey(root)[0]
                for index in range(count):
                    try:
                        sub_name = winreg.EnumKey(root, index)
                        with winreg.OpenKey(root, sub_name) as item:
                            registered_command = winreg.QueryValue(item, None)
                        parsed = _parse_app_path_entry(sub_name, registered_command)
                        if parsed:
                            label, executable = parsed
                            found.setdefault(label, [executable])
                            _record_application_metadata(label, source="app_paths", executable=executable)
                            _record_application_candidate(
                                label, [executable], source="app_paths", executable=executable,
                            )
                    except (OSError, ValueError, TypeError):
                        continue
            finally:
                winreg.CloseKey(root)
    return found


def _steam_install_roots():
    """Find the current-user Steam install root without scanning arbitrary disks."""
    roots = []
    if sys.platform != "win32":
        return roots
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            roots.append(winreg.QueryValueEx(key, "SteamPath")[0])
    except (ImportError, OSError):
        pass
    for env_name in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        base = os.environ.get(env_name)
        if base:
            candidate = Path(base) / ("Steam" if env_name != "LOCALAPPDATA" else "Programs/Steam")
            roots.append(str(candidate))
    unique = []
    seen = set()
    for value in roots:
        candidate = str(value or "").strip()
        key = ntpath.normcase(ntpath.normpath(candidate))
        if candidate and key not in seen:
            seen.add(key)
            unique.append(candidate)
    return unique


def _parse_steam_library_paths(vdf_text):
    """Parse bounded library path entries from Steam's libraryfolders.vdf."""
    text = str(vdf_text or "")[:1024 * 1024]
    values = re.findall(r'"path"\s*"([^"]{1,500})"', text, re.I)
    if not values:
        values = re.findall(r'"(\d+)"\s*"([^"]{1,500})"', text)
        values = [value for _, value in values]
    paths = []
    seen = set()
    for value in values:
        candidate = value.replace("\\\\", "\\").strip()
        key = ntpath.normcase(ntpath.normpath(candidate))
        if candidate and key not in seen:
            seen.add(key)
            paths.append(candidate)
    return paths


def _parse_steam_app_manifest(manifest_name, manifest_text):
    """Return a validated numeric Steam app ID, display name and install directory."""
    filename = ntpath.basename(str(manifest_name or ""))
    app_match = re.fullmatch(r"appmanifest_(\d+)\.acf", filename, re.I)
    if not app_match:
        return None
    text = str(manifest_text or "")[:65536]
    name_match = re.search(r'"name"\s*"([^"\r\n]{1,100})"', text, re.I)
    directory_match = re.search(r'"installdir"\s*"([^"\r\n]{1,260})"', text, re.I)
    if not name_match or not directory_match:
        return None
    name = name_match.group(1).strip()
    install_dir = directory_match.group(1).strip()
    if not name or not install_dir or install_dir in {".", ".."}:
        return None
    if any(part in install_dir for part in ("/", "\\")) or install_dir in {".", ".."}:
        return None
    return app_match.group(1), name, install_dir


def _discover_steam_apps():
    """Discover installed Steam games and use only the numeric Steam launch protocol."""
    if sys.platform != "win32":
        return {}
    found = {}
    for root_text in _steam_install_roots():
        root_value = str(root_text or "").strip()
        if root_value.startswith(("\\\\", "//")):
            continue
        root = Path(root_value).expanduser()
        try:
            if root.is_symlink() or not root.is_dir() or not (root / "steam.exe").is_file():
                continue
        except OSError:
            continue
        libraries = [root]
        library_file = root / "steamapps" / "libraryfolders.vdf"
        try:
            if library_file.is_file() and library_file.stat().st_size <= 1024 * 1024:
                libraries.extend(
                    Path(value).expanduser()
                    for value in _parse_steam_library_paths(
                        library_file.read_text(encoding="utf-8", errors="replace")
                    )[:16]
                    if not str(value).startswith(("\\\\", "//"))
                )
        except (OSError, UnicodeError):
            pass
        for library in libraries:
            steamapps = library / "steamapps"
            common = steamapps / "common"
            try:
                if steamapps.is_symlink() or not common.is_dir() or common.is_symlink():
                    continue
                from itertools import islice
                manifests = list(islice(steamapps.glob("appmanifest_*.acf"), 1000))
            except OSError:
                continue
            for manifest in manifests:
                try:
                    if manifest.is_symlink() or manifest.stat().st_size > 65536:
                        continue
                    parsed = _parse_steam_app_manifest(
                        manifest.name, manifest.read_text(encoding="utf-8", errors="replace")
                    )
                    if not parsed:
                        continue
                    app_id, name, install_dir = parsed
                    install_path = common / install_dir
                    resolved_common = common.resolve(strict=True)
                    resolved_install = install_path.resolve(strict=True)
                    if (
                        not resolved_install.is_dir()
                        or install_path.is_symlink()
                        or resolved_common not in resolved_install.parents
                    ):
                        continue
                    if _is_safe_app_label(name):
                        found.setdefault(name.casefold(), [f"steam://rungameid/{app_id}"])
                except (OSError, RuntimeError, ValueError):
                    continue
    return found


_EA_GAME_EXECUTABLES = {
    # EA's FC 26 entitlement metadata identifies FC26.exe as the main process.
    # Keep this allowlist explicit; never guess an executable from a game folder.
    "ea sports fc 26": ("FC26.exe",),
}


def _resolve_ea_game_executable(display_name, install_dir):
    """Resolve a known EA game only from its registered install directory."""
    key = re.sub(r"\s+", " ", str(display_name or "").casefold()).strip()
    expected = _EA_GAME_EXECUTABLES.get(key)
    raw = str(install_dir or "").strip()
    if not expected or not raw or len(raw) > 1024:
        return None
    if raw.startswith(("\\\\", "//")):
        return None
    root = Path(os.path.expandvars(raw)).expanduser()
    try:
        if root.is_symlink() or not root.is_dir():
            return None
        resolved_root = root.resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    for executable_name in expected:
        candidate = root / executable_name
        try:
            if candidate.is_symlink() or not candidate.is_file():
                continue
            resolved = candidate.resolve(strict=True)
            if resolved_root not in resolved.parents:
                continue
            if resolved.name.casefold() != executable_name.casefold():
                continue
            return str(resolved)
        except (OSError, RuntimeError):
            continue
    return None




def _parse_epic_manifest(manifest_path, payload):
    """Resolve an Epic game only from a bounded, registered manifest and contained executable."""
    if not isinstance(payload, dict):
        return None
    name = str(payload.get("DisplayName") or "").strip()
    install_text = str(payload.get("InstallLocation") or "").strip()
    executable_text = str(payload.get("LaunchExecutable") or "").strip()
    if not _is_safe_app_label(name) or not install_text or not executable_text:
        return None
    if len(install_text) > 1024 or len(executable_text) > 500:
        return None
    if install_text.startswith(("\\\\", "//")):
        return None
    relative = Path(executable_text.replace("\\", "/"))
    if relative.is_absolute() or any(part in {"..", ""} for part in relative.parts):
        return None
    if relative.suffix.casefold() != ".exe":
        return None
    root = Path(os.path.expandvars(install_text)).expanduser()
    try:
        if root.is_symlink() or not root.is_dir():
            return None
        resolved_root = root.resolve(strict=True)
        candidate = root / relative
        if candidate.is_symlink() or not candidate.is_file():
            return None
        resolved_executable = candidate.resolve(strict=True)
        if resolved_root not in resolved_executable.parents:
            return None
    except (OSError, RuntimeError):
        return None
    return name, [str(resolved_executable)]


def _discover_epic_games():
    """Discover Epic games from their installed .item manifests; never guess executables."""
    if sys.platform != "win32":
        return {}
    roots = []
    for base in (os.environ.get("PROGRAMDATA"), os.environ.get("LOCALAPPDATA")):
        if not base:
            continue
        roots.append(
            Path(base) / (
                "Epic/EpicGamesLauncher/Data/Manifests"
                if "PROGRAMDATA" in base.upper()
                else "EpicGamesLauncher/Saved/Manifests"
            )
        )
    found = {}
    visited = 0
    for root in roots:
        try:
            if root.is_symlink() or not root.is_dir():
                continue
            for manifest in root.glob("*.item"):
                visited += 1
                if visited > 1000:
                    return found
                try:
                    if manifest.is_symlink() or manifest.stat().st_size > 256 * 1024:
                        continue
                    payload = json.loads(manifest.read_text(encoding="utf-8", errors="replace"))
                    parsed = _parse_epic_manifest(manifest, payload)
                    if parsed:
                        name, command = parsed
                        found.setdefault(name.casefold(), command)
                except (OSError, ValueError, TypeError, RuntimeError):
                    continue
        except OSError:
            continue
    return found


def _parse_microsoft_game_config(payload):
    """Read a GDK title name and executable names from a bounded MicrosoftGame.config."""
    text = str(payload or "")
    if not text or len(text) > 256 * 1024:
        return None
    try:
        root = ET.fromstring(text)
    except (ET.ParseError, TypeError, ValueError):
        return None
    if root.tag.rsplit("}", 1)[-1].casefold() != "game":
        return None

    identity = next(
        (element for element in root.iter() if element.tag.rsplit("}", 1)[-1].casefold() == "identity"),
        None,
    )
    if identity is None or not identity.attrib.get("Name") or not identity.attrib.get("Publisher"):
        return None

    display_name = ""
    executable_names = []
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1].casefold()
        if tag == "shellvisuals":
            display_name = (
                element.attrib.get("DefaultDisplayName")
                or element.attrib.get("OverrideDisplayName")
                or display_name
            )
        elif tag == "executable":
            override = element.attrib.get("OverrideDisplayName")
            if not display_name and override:
                display_name = override
            raw_name = str(element.attrib.get("Name") or "").strip()
            if (
                raw_name
                and len(raw_name) <= 260
                and ntpath.basename(raw_name) == raw_name
                and "/" not in raw_name
                and chr(92) not in raw_name
                and raw_name.casefold().endswith(".exe")
                and not any(ord(char) < 32 for char in raw_name)
            ):
                executable_names.append(raw_name)

    display_name = str(display_name or "").strip()
    if not _is_safe_app_label(display_name) or not executable_names:
        return None
    return display_name, tuple(dict.fromkeys(executable_names))


def _xbox_game_roots():
    """Find only standard XboxGames folders on fixed/removable Windows drives."""
    if sys.platform != "win32":
        return []
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        drive_mask = int(kernel32.GetLogicalDrives())
        roots = []
        for index in range(26):
            if not drive_mask & (1 << index):
                continue
            drive = f"{chr(65 + index)}:" + chr(92)
            drive_type = int(kernel32.GetDriveTypeW(drive))
            if drive_type not in {2, 3}:  # removable or fixed; never scan network drives
                continue
            candidate = Path(drive) / "XboxGames"
            if candidate.is_dir() and not candidate.is_symlink():
                roots.append(candidate)
        return roots
    except Exception:
        return []


def _discover_xbox_games_from_roots(roots, start_apps=None):
    """Discover GDK/Xbox titles only when a manifest and safe launch target agree."""
    from itertools import islice

    start_apps = start_apps if isinstance(start_apps, dict) else {}
    found = {}
    try:
        root_values = list(roots or [])[:26]
    except TypeError:
        return found

    for root_value in root_values:
        root = Path(root_value)
        try:
            if root.is_symlink() or not root.is_dir():
                continue
            resolved_root = root.resolve(strict=True)
            game_directories = list(islice(root.iterdir(), 250))
        except (OSError, RuntimeError, TypeError, ValueError):
            continue

        for game_dir in game_directories:
            try:
                if game_dir.is_symlink() or not game_dir.is_dir():
                    continue
                resolved_game = game_dir.resolve(strict=True)
                if resolved_root not in resolved_game.parents:
                    continue
            except (OSError, RuntimeError, ValueError):
                continue

            for config_path in (
                game_dir / "MicrosoftGame.config",
                game_dir / "Content" / "MicrosoftGame.config",
            ):
                try:
                    if config_path.is_symlink() or not config_path.is_file():
                        continue
                    if config_path.stat().st_size > 256 * 1024:
                        continue
                    resolved_config = config_path.resolve(strict=True)
                    if resolved_game not in resolved_config.parents:
                        continue
                    parsed = _parse_microsoft_game_config(
                        config_path.read_text(encoding="utf-8-sig")
                    )
                except (OSError, RuntimeError, UnicodeError, ValueError):
                    continue
                if not parsed:
                    continue

                display_name, executable_names = parsed
                launch_command = None
                for executable_name in executable_names:
                    for base in (game_dir, game_dir / "Content"):
                        candidate = base / executable_name
                        try:
                            if candidate.is_symlink() or not candidate.is_file():
                                continue
                            resolved_executable = candidate.resolve(strict=True)
                            if resolved_game not in resolved_executable.parents:
                                continue
                            launch_command = [str(resolved_executable)]
                            break
                        except (OSError, RuntimeError, ValueError):
                            continue
                    if launch_command:
                        break

                if launch_command is None:
                    registered = start_apps.get(display_name.casefold())
                    if (
                        isinstance(registered, (list, tuple))
                        and len(registered) == 2
                        and str(registered[0]).casefold() == "explorer.exe"
                    ):
                        target = str(registered[1])
                        prefix = "shell:AppsFolder" + chr(92)
                        app_id = target[len(prefix):] if target.casefold().startswith(prefix.casefold()) else ""
                        if app_id and "!" in app_id and re.fullmatch(r"[A-Za-z0-9_.!+-]{1,256}", app_id):
                            launch_command = [str(registered[0]), target]

                if launch_command:
                    found.setdefault(display_name.casefold(), launch_command)
                    break

    return found


def _discover_xbox_games():
    if sys.platform != "win32":
        return {}
    roots = _xbox_game_roots()
    if not roots:
        return {}
    # Start Apps supplies a registered AUMID when the installed GDK executable is protected.
    return _discover_xbox_games_from_roots(roots, _discover_packaged_apps())


def discover_installed_games():
    """Return games discovered from supported launchers without scanning arbitrary disks."""
    if sys.platform != "win32":
        return {}
    found = {}
    for scanner in (_discover_steam_apps, _discover_ea_games, _discover_epic_games, _discover_xbox_games):
        try:
            for name, command in scanner().items():
                found.setdefault(name.casefold(), list(command))
        except Exception:
            continue
    return found

def _discover_ea_games():
    """Discover explicitly supported EA games from EA's registered Install Dir."""
    if sys.platform != "win32":
        return {}
    try:
        import winreg
    except ImportError:
        return {}
    found = {}
    registry_paths = (
        r"SOFTWARE\EA Sports",
        r"SOFTWARE\WOW6432Node\EA Sports",
    )
    views = (
        getattr(winreg, "KEY_WOW64_64KEY", 0),
        getattr(winreg, "KEY_WOW64_32KEY", 0),
    )
    for hive in (winreg.HKEY_LOCAL_MACHINE,):
        for registry_path in registry_paths:
            for view in views:
                try:
                    root = winreg.OpenKey(hive, registry_path, 0, winreg.KEY_READ | view)
                except OSError:
                    continue
                try:
                    count = winreg.QueryInfoKey(root)[0]
                    for index in range(count):
                        try:
                            sub_name = winreg.EnumKey(root, index)
                            with winreg.OpenKey(root, sub_name) as game_key:
                                install_dir = winreg.QueryValueEx(game_key, "Install Dir")[0]
                            executable = _resolve_ea_game_executable(sub_name, install_dir)
                            if executable:
                                found.setdefault(sub_name.casefold(), [executable])
                        except (OSError, ValueError, TypeError):
                            continue
                finally:
                    winreg.CloseKey(root)
    return found


def _merge_discovered_applications(found, discovered, prefer_executable=False):
    """Merge app sources while preferring a registered executable over a Start Menu shortcut."""
    for name, command in (discovered or {}).items():
        key = str(name or "").casefold()
        incoming = list(command) if isinstance(command, (list, tuple)) else [str(command)]
        existing = found.get(key)
        existing_is_shortcut = (
            isinstance(existing, (list, tuple))
            and len(existing) == 1
            and ntpath.splitext(str(existing[0]))[1].casefold() == ".lnk"
        )
        incoming_is_executable = (
            len(incoming) == 1
            and ntpath.splitext(str(incoming[0]))[1].casefold() == ".exe"
        )
        if prefer_executable and existing_is_shortcut and incoming_is_executable:
            found[key] = incoming
        else:
            found.setdefault(key, incoming)

def _discover_applications_uncached(progress_callback=None):
    """Discover apps in bounded, observable stages; callback receives stage text."""
    global _APP_DISCOVERED_GAME_NAMES, _APP_METADATA_CACHE, _APP_METADATA_CONFLICTS
    global _APP_CANDIDATE_RECORDS, _APP_CANDIDATE_BY_IDENTITY, _APP_CANDIDATE_METADATA_CONFLICTS
    _APP_DISCOVERED_GAME_NAMES = set()
    _APP_METADATA_CACHE = {}
    _APP_METADATA_CONFLICTS = set()
    _APP_CANDIDATE_RECORDS = []
    _APP_CANDIDATE_BY_IDENTITY = {}
    _APP_CANDIDATE_METADATA_CONFLICTS = set()
    found = {}

    def report(message):
        if progress_callback is not None:
            try:
                progress_callback(str(message))
            except Exception:
                pass

    if sys.platform != "win32":
        _APP_DISCOVERED_GAME_NAMES = set()
        report("Checking available desktop applications…")
        for name in ("notepad", "calc", "explorer", "taskmgr"):
            path = shutil.which(name)
            if path:
                found[name] = [path]
                _record_application_candidate(name, [path], source="path_lookup", executable=path)
        return found

    start_roots = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
        Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
    ]
    report("Scanning Start Menu shortcuts…")
    # Avoid an unbounded recursive Path.rglob() over damaged junctions or
    # unexpectedly large trees. Never follow directory symlinks.
    shortcut_candidates = []
    for base in start_roots:
        try:
            if not base.is_dir():
                continue
            visited = 0
            for current, directories, filenames in os.walk(base, followlinks=False):
                directories[:] = [
                    name for name in directories
                    if not (Path(current) / name).is_symlink()
                ]
                visited += len(directories)
                if visited > 12000:
                    directories[:] = []
                    break
                for filename in filenames:
                    visited += 1
                    if visited > 12000:
                        break
                    if not filename.casefold().endswith(".lnk"):
                        continue
                    item = Path(current) / filename
                    label = item.stem.strip()
                    if _is_safe_app_label(label):
                        shortcut_candidates.append((label, str(item)))
                if visited > 12000:
                    break
        except OSError:
            continue

    shortcut_metadata = _resolve_shortcut_metadata(
        [shortcut for _, shortcut in shortcut_candidates]
    )
    for label, shortcut in shortcut_candidates:
        command = [shortcut]
        metadata = shortcut_metadata.get(
            ntpath.normcase(ntpath.normpath(shortcut)), {}
        )
        found.setdefault(label.casefold(), command)
        _record_application_metadata(
            label, source="start_menu", shortcut_path=shortcut, **metadata,
        )
        _record_application_candidate(
            label, command, source="start_menu", shortcut_path=shortcut, **metadata,
        )

    report(f"Start Menu scan complete · {len(found)} shortcut(s). Checking Microsoft Store apps…")
    # Registered Store/packaged apps (for example WhatsApp) are not guaranteed
    # to have ordinary .lnk shortcuts, so merge Windows' Start-app catalogue.
    found.update({key: value for key, value in _discover_packaged_apps().items()
                  if key not in found})
    report("Checking installed desktop programs…")
    # Registry metadata covers conventional desktop installers that do not
    # create a Start Menu shortcut (for example some game launcher installs).
    _merge_discovered_applications(
        found, _discover_registry_apps(), prefer_executable=True,
    )
    report("Checking Windows App Paths…")
    # Windows App Paths registrations cover apps whose installers omit
    # Start Menu shortcuts and conventional uninstall DisplayIcon metadata.
    _merge_discovered_applications(
        found, _discover_app_paths(), prefer_executable=True,
    )
    report("Checking supported EA game registrations…")
    # Capture game names during this same inventory pass so the Applications
    # view can keep games separate without running a second full game scan.
    ea_games = _discover_ea_games()
    _APP_DISCOVERED_GAME_NAMES.update(str(name).casefold() for name in ea_games)
    for name, command in ea_games.items():
        _record_application_metadata(name, source="ea_game_registration", publisher="Electronic Arts", is_game=True)
        _record_application_candidate(
            name, command, source="ea_game_registration", publisher="Electronic Arts", is_game=True,
        )
    found.update({key: value for key, value in ea_games.items() if key not in found})
    report("Checking Steam library manifests…")
    # Steam game installs are listed only when their manifest and install folder
    # are present; launch uses the numeric Steam URI, never a guessed executable.
    steam_games = _discover_steam_apps()
    _APP_DISCOVERED_GAME_NAMES.update(str(name).casefold() for name in steam_games)
    for name, command in steam_games.items():
        _record_application_metadata(name, source="steam_manifest", publisher="Valve", is_game=True)
        _record_application_candidate(
            name, command, source="steam_manifest", publisher="Valve", is_game=True,
        )
    found.update({key: value for key, value in steam_games.items() if key not in found})
    for scanner, source, publisher in (
        (_discover_epic_games, "epic_manifest", "Epic Games"),
        (_discover_xbox_games, "xbox_gdk_manifest", "Microsoft Xbox"),
    ):
        try:
            launcher_games = scanner()
        except Exception:
            launcher_games = {}
        for name, command in launcher_games.items():
            _APP_DISCOVERED_GAME_NAMES.add(str(name).casefold())
            _record_application_metadata(name, source=source, publisher=publisher, is_game=True)
            _record_application_candidate(
                name, command, source=source, publisher=publisher, is_game=True,
            )
            found.setdefault(str(name).casefold(), list(command))
    report("Adding verified Windows system shortcuts…")

    known = {
        "notepad": ["notepad.exe"],
        "calculator": ["calc.exe"],
        "file explorer": ["explorer.exe"],
        "task manager": ["taskmgr.exe"],
        "paint": ["mspaint.exe"],
        "snipping tool": ["snippingtool.exe"],
        "character map": ["charmap.exe"],
        "windows terminal": ["wt.exe"],
        "settings": ["ms-settings:"],
        "windows settings": ["ms-settings:"],
        "recycle bin": ["shell:RecycleBinFolder"],
        "control panel": ["control.exe"],
        "device manager": ["mmc.exe", "devmgmt.msc"],
        "this pc": ["shell:MyComputerFolder"],
        "network": ["shell:NetworkPlacesFolder"],
    }
    for name, command in known.items():
        _record_application_metadata(name, source="windows_system", publisher="Microsoft")
        if name in {"settings", "windows settings", "recycle bin", "this pc", "network"}:
            found[name] = command
            _record_application_candidate(name, command, source="windows_system", publisher="Microsoft")
            continue
        exe = shutil.which(command[0])
        if exe:
            found[name] = [exe, *command[1:]]
        elif name in {"notepad", "calculator", "file explorer", "task manager"}:
            found[name] = command
        if name in found:
            _record_application_candidate(name, found[name], source="windows_system", publisher="Microsoft")

    from vice.windows_paths import get_known_folder_path
    folder_aliases = {
        "downloads": ["downloads folder", "download folder", "my downloads"],
        "documents": ["documents folder", "document folder", "my documents"],
        "pictures": ["pictures folder", "picture folder", "my pictures", "photos folder"],
        "desktop": ["desktop folder", "my desktop"],
        "videos": ["videos folder", "video folder", "my videos"],
    }
    for label in folder_aliases:
        try:
            folder = get_known_folder_path(label)
        except (OSError, RuntimeError, ValueError):
            continue
        if folder and Path(folder).is_dir():
            command = ["explorer.exe", str(folder)]
            found[label] = command
            _record_application_metadata(
                label, source="known_folder", shortcut_path=str(folder),
                aliases=folder_aliases[label], publisher="Microsoft Windows",
            )
            _record_application_candidate(
                label, command, source="known_folder", shortcut_path=str(folder),
                aliases=folder_aliases[label], publisher="Microsoft Windows",
            )

    result = dict(sorted(found.items()))
    report(f"Discovery complete · {len(result)} launch entries.")
    return result


def get_discovered_game_names():
    """Return game names captured by the most recent shared app inventory scan."""
    with _APP_CACHE_LOCK:
        return set(_APP_DISCOVERED_GAME_NAMES)


def discover_applications(refresh=False, progress_callback=None):
    """Return a cached local launch inventory; refresh explicitly from the Apps view."""
    global _APP_CACHE, _APP_CACHE_AT
    now = time.monotonic()
    with _APP_CACHE_LOCK:
        if (not refresh and _APP_CACHE is not None
                and now - _APP_CACHE_AT < _APP_CACHE_SECONDS):
            return {name: list(command) for name, command in _APP_CACHE.items()}
        found = (
            _discover_applications_uncached(progress_callback)
            if progress_callback is not None
            else _discover_applications_uncached()
        )
        _APP_CACHE = {name: list(command) for name, command in found.items()}
        _APP_CACHE_AT = time.monotonic()
        return {name: list(command) for name, command in _APP_CACHE.items()}


def launch_application(command):
    if not command:
        raise ValueError("Empty launch command.")
    values = [str(x) for x in command]
    if sys.platform == "win32":
        first = values[0].lower()
        if len(values) == 1 and (
            first.endswith(".lnk") or first.startswith("ms-settings:") or first.startswith("shell:")
            or re.fullmatch(r"steam://rungameid/\d+", first)
        ):
            os.startfile(values[0])
            return None
        if ntpath.basename(first) in {"explorer.exe", "explorer"}:
            # Explorer reuses its existing process; its short-lived launcher PID
            # is not evidence that the requested folder/app failed to open.
            os.startfile(values[1] if len(values) > 1 else values[0])
            return None
    return subprocess.Popen(values, shell=False)


def launch_result_is_process_verified(result):
    """Only a surviving spawned process counts as process-level launch evidence."""
    return str(result or "").startswith("Application launch verified at process level:")


def launch_result_is_shell_handoff(result):
    """Identify a successful Windows ShellExecute handoff without claiming a visible window."""
    value = str(result or "").casefold()
    return value.startswith("windows accepted the launch request for ") and "cannot independently confirm" in value



def verify_explorer_folder_open(folder_path, timeout_seconds=5.0):
    """Verify that a Windows Explorer Shell window is showing this exact folder."""
    if sys.platform != "win32":
        return None
    try:
        target = Path(folder_path).resolve(strict=True)
        if not target.is_dir():
            return False
    except (OSError, RuntimeError, TypeError, ValueError):
        return False
    powershell = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
    if not powershell:
        return None
    try:
        seconds = max(0.5, min(float(timeout_seconds), 10.0))
    except (TypeError, ValueError):
        seconds = 5.0
    target_b64 = base64.b64encode(str(target).encode("utf-8")).decode("ascii")
    script = (
        "$target = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('" + target_b64 + "'))\n"
        "$target = [IO.Path]::GetFullPath($target).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)\n"
        f"$deadline = [DateTime]::UtcNow.AddSeconds({seconds:.1f})\n"
        "do {\n"
        "  try {\n"
        "    $shell = New-Object -ComObject Shell.Application\n"
        "    foreach ($window in @($shell.Windows())) {\n"
        "      try {\n"
        "        if ([IO.Path]::GetFileName([string]$window.FullName) -ine 'explorer.exe') { continue }\n"
        "        $candidate = [string]$window.Document.Folder.Self.Path\n"
        "        if (-not [string]::IsNullOrWhiteSpace($candidate)) {\n"
        "          $candidate = [IO.Path]::GetFullPath($candidate).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)\n"
        "          if ([string]::Equals($candidate, $target, [StringComparison]::OrdinalIgnoreCase)) {\n"
        "            Write-Output 'VICE_FOLDER_VERIFIED'\n"
        "            exit 0\n"
        "          }\n"
        "        }\n"
        "      } catch {}\n"
        "    }\n"
        "  } catch {}\n"
        "  Start-Sleep -Milliseconds 200\n"
        "} while ([DateTime]::UtcNow -lt $deadline)\n"
        "exit 1\n"
    )
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    try:
        completed = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
            capture_output=True, text=True, timeout=seconds + 3.0, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode == 0 and "VICE_FOLDER_VERIFIED" in (completed.stdout or ""):
        return True
    if completed.returncode == 1:
        return False
    return None


def verify_process_launch(process, wait_seconds=0.8):
    """
    Check that a spawned process survives a short startup window.

    Returns True when it remains running for the full window, False when it
    exits during that window, and None when process-level verification is
    unavailable (for example, a Windows ShellExecute/Explorer launch).
    """
    if process is None:
        return None
    try:
        timeout = max(0.0, float(wait_seconds))
        deadline = time.monotonic() + timeout
        while True:
            code = process.poll()
            if code is not None:
                return False
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return True
            time.sleep(min(0.05, remaining))
    except Exception:
        return None
