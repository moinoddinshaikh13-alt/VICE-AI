"""Independent canonical Windows application catalogue and launcher resolver.

This module deliberately does not import or call vice.apps discovery,
vice.application_resolver, or the legacy presentation inventory. It owns
source collection, identity reconciliation, aliases, matching and target choice.
The existing VICE approval/execution pipeline remains the only launch executor.
"""
from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
import hashlib
import json
import ntpath
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
import xml.etree.ElementTree as ET

_CACHE_SECONDS = 30.0
_CACHE_LOCK = threading.RLock()
_CACHE: list[dict] | None = None
_CACHE_AT = 0.0
_MAX_SHORTCUTS = 12000
_MAX_REGISTRY_ENTRIES = 5000
_MAX_CANDIDATES = 20000
_SAFE_LABEL = re.compile(r"^[^\x00-\x1f\x7f]{1,120}$")
_SAFE_AUMID = re.compile(r"^[A-Za-z0-9._!+-]{3,260}$")
_BAD_LABEL = re.compile(
    r"\b(?:uninstall(?:er)?|unins\d*|setup|installer|repair|update(?:r)?|"
    r"maintenance|readme|documentation|release notes|crash reporter|redistributable|"
    r"runtime installer|webview2 runtime|reset preferences|cache files|htdocs folder|skinned)\b", re.I
)
_BAD_EXE = re.compile(
    r"^(?:cmd|powershell|pwsh|wscript|cscript|mshta|rundll32|regsvr32|"
    r"msiexec|installutil|reg|schtasks|taskkill|sc|net|net1|certutil|"
    r"bitsadmin|unins\d*|uninstall(?:er)?|setup|.*setup|installer|repair|.*updater|.*update|"
    r"maintenance(?:tool)?|crashpad_handler|crashreporter|werfault|wermgr|"
    r"winget|windowspackagemanagerserver|steamwebhelper|msedgewebview2|webviewhost|squirrel|"
    r"vc_redist.*|vcredist.*|vc_runtime.*|.*helper.*|.*askpass.*|.*ssh-proxy.*|.*-ssh-.*|.*clicktorun.*|"
    r".*shellext.*|.*make-data-folder.*|iediagcmd|skypeserver|msoadfsb|msoasb|msoxmled)\.exe$", re.I
)
_GENERIC_EXE_STEMS = frozenset({
    "app", "application", "main", "launcher", "run", "start", "client",
    "explorer", "program", "binary", "game", "win", "setup", "install",
    "update", "updater", "helper", "server", "service",
})

# Aliases are authored against canonical display names, not discovered metadata.
BUILTIN_ALIASES = {
    # Both Windows display labels identify the same product. Keep one canonical
    # owner so discovered "Microsoft VS Code" records resolve the shared aliases.
    "visual studio code": ("microsoft vs code", "vs code", "vscode", "code"),
    "microsoft vs code": ("vs code", "vscode", "code", "visual studio code"),
    "ea sports fc 26": ("fc", "fc26", "fc 26", "ea fc"),
    "valorant": ("valo",),
    "google chrome": ("chrome",),
    "calculator": ("calc",),
    "command prompt": ("cmd",),
    "file explorer": ("files", "explorer"),
    "control panel": ("control",),
    "recycle bin": ("trash", "where deleted files go", "thing where deleted files go"),
    "downloads": ("my downloads",),
    "documents": ("my documents",),
    "pictures": ("my pictures",),
    "videos": ("my videos",),
    "desktop": ("my desktop",),
    "settings": ("system settings",),
    "vlc media player": ("vlc",),
    "obs studio": ("obs",),
    "microsoft word": ("word", "ms word"),
    "microsoft excel": ("excel", "ms excel"),
    "microsoft powerpoint": ("powerpoint", "ppt", "ms powerpoint"),
    "microsoft teams": ("teams",),
    "onedrive": ("one drive",),
    "microsoft store": ("store",),
    "paint": ("mspaint",),
    "snipping tool": ("snip", "snippingtool"),
    "task manager": ("taskmgr",),
    "microsoft edge": ("edge",),
    "windows terminal": ("wt",),
}

_SYSTEM_APPS = (
    ("Notepad", ("notepad.exe",), "Microsoft Corporation"),
    ("Calculator", ("calc.exe",), "Microsoft Corporation"),
    ("File Explorer", ("explorer.exe",), "Microsoft Corporation"),
    ("Control Panel", ("control.exe",), "Microsoft Corporation"),
    ("Paint", ("mspaint.exe",), "Microsoft Corporation"),
    ("Task Manager", ("taskmgr.exe",), "Microsoft Corporation"),
    ("Snipping Tool", ("snippingtool.exe",), "Microsoft Corporation"),
)

_SPOKEN_TEENS = {
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19,
}
_SPOKEN_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_SPOKEN_UNITS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9,
}

def _clean_publisher(value: object) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    if ("CN=" in raw or "O=" in raw) and ("OID." in raw or "SERIALNUMBER=" in raw or ", C=" in raw):
        match = re.search(r'(?:^|,\s*)(?:CN|O)="?([^",]+)"?', raw)
        if match:
            return match.group(1).strip()[:120]
    return raw[:120]


def _strip_noise_suffixes(text: str) -> str:
    value = str(text or "")
    value = re.sub(r"[™®©]", "", value)
    value = re.sub(r"\s*\((?:64-bit|32-bit|x64|x86|amd64|arm64)(?:\s+x(?:64|86))?\)\s*$", "", value, flags=re.I)
    value = re.sub(r"\s*-\s*[a-z]{2}-[a-z]{2}\s*$", "", value, flags=re.I)
    return value


def normalize_name(value: object) -> str:
    text = unicodedata.normalize("NFKC", _strip_noise_suffixes(str(value or ""))).casefold()
    text = text.replace("+", " plus ")
    text = re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", text)
    raw_tokens = re.findall(r"[^\W_]+", text, flags=re.UNICODE)
    tokens = []
    index = 0
    while index < len(raw_tokens):
        token = raw_tokens[index]
        if len(token) == 1 and token.isalpha():
            end = index
            letters = []
            while end < len(raw_tokens) and len(raw_tokens[end]) == 1 and raw_tokens[end].isalpha():
                letters.append(raw_tokens[end])
                end += 1
            tokens.append("".join(letters) if len(letters) > 1 else letters[0])
            index = end
            continue
        tokens.append(token)
        index += 1
    normalized = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in _SPOKEN_TENS:
            number = _SPOKEN_TENS[token]
            if index + 1 < len(tokens):
                next_token = tokens[index + 1]
                if next_token in _SPOKEN_UNITS:
                    number += _SPOKEN_UNITS[next_token]
                    index += 1
                elif next_token.isdecimal() and 0 <= int(next_token) <= 9:
                    number += int(next_token)
                    index += 1
            normalized.append(str(number))
        elif token in _SPOKEN_TEENS:
            normalized.append(str(_SPOKEN_TEENS[token]))
        else:
            normalized.append(token)
        index += 1
    return " ".join(normalized)

def _publisher_key(value: object) -> str:
    key = normalize_name(value)
    if "microsoft corporation" in key or key in {"microsoft", "microsoft store", "microsoft windows"}:
        return "microsoft"
    if "google llc" in key or key in {"google", "google inc"}:
        return "google"
    return key

def _safe_label(value: object) -> str:
    label = str(value or "").strip()
    if not _SAFE_LABEL.fullmatch(label) or _BAD_LABEL.search(label):
        return ""
    return label

def _safe_aumid(value: object) -> str:
    value = str(value or "").strip()
    return value if _SAFE_AUMID.fullmatch(value) and "!" in value else ""

def _path_key(value: object) -> str:
    raw = os.path.expandvars(str(value or "").strip().strip('"'))
    if not raw or ntpath.splitext(raw)[1].casefold() not in {".exe", ".com"}:
        return ""
    try:
        return ntpath.normcase(ntpath.normpath(raw)).casefold()
    except (TypeError, ValueError):
        return ""

def _valid_executable(value: object) -> str:
    raw = os.path.expandvars(str(value or "").strip().strip('"'))
    if not raw or len(raw) > 2048 or raw.startswith(("\\\\", "//")):
        return ""
    if _BAD_EXE.fullmatch(ntpath.basename(raw)):
        return ""
    if ntpath.splitext(raw)[1].casefold() not in {".exe", ".com"}:
        return ""
    if not os.path.isabs(raw):
        found = shutil.which(raw)
        if not found:
            return ""
        raw = found
    try:
        path = Path(raw)
        if path.is_symlink() or not path.is_file():
            return ""
        return str(path.resolve(strict=True))
    except (OSError, RuntimeError, ValueError):
        return ""

def _command_for_executable(path: str) -> list[str]:
    return [path] if path else []

def _run_powershell(script: str, *, timeout: int = 12, input_text: str | None = None):
    if sys.platform != "win32":
        return None
    executable = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
    if not executable:
        return None
    options = {
        "capture_output": True, "text": True, "timeout": timeout,
        "check": False, "encoding": "utf-8", "errors": "replace",
    }
    if input_text is not None:
        options["input"] = input_text
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        options["creationflags"] = subprocess.CREATE_NO_WINDOW
    full_script = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; " + script
    try:
        result = subprocess.run(
            [executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", full_script],
            **options,
        )
        if result.returncode != 0:
            return None
        payload = json.loads(str(result.stdout or "").strip() or "[]")
        if isinstance(payload, dict):
            return [payload]
        return payload if isinstance(payload, list) else None
    except (OSError, subprocess.SubprocessError, TypeError, ValueError):
        return None

def _file_metadata(paths: list[str]) -> dict[str, dict]:
    """Read executable product identity in one bounded PowerShell batch."""
    unique = list(dict.fromkeys(str(path) for path in paths if path))[:_MAX_CANDIDATES]
    if not unique or sys.platform != "win32":
        return {}
    script = (
        "$paths = ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd()); "
        "$out = foreach ($path in $paths) { try { "
        "$item = Get-Item -LiteralPath ([string]$path) -ErrorAction Stop; "
        "$v = $item.VersionInfo; "
        "[pscustomobject]@{ path=[string]$path; product=[string]$v.ProductName; "
        "company=[string]$v.CompanyName; description=[string]$v.FileDescription; "
        "version=[string]$v.ProductVersion } "
        "} catch { } }; $out | ConvertTo-Json -Compress"
    )
    rows = _run_powershell(script, timeout=20, input_text=json.dumps(unique))
    result = {}
    for row in rows or ():
        if not isinstance(row, dict):
            continue
        key = _path_key(row.get("path"))
        if not key:
            continue
        result[key] = {
            "product_name": str(row.get("product") or row.get("description") or "").strip(),
            "file_description": str(row.get("description") or "").strip(),
            "publisher": str(row.get("company") or "").strip(),
            "version": str(row.get("version") or "").strip(),
        }
    return result

def _package_metadata():
    script = (
        "Get-AppxPackage | Select-Object Name,PackageFamilyName,Publisher,Version,InstallLocation "
        "| ConvertTo-Json -Compress"
    )
    rows = _run_powershell(script, timeout=15) or []
    result = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        family = str(row.get("PackageFamilyName") or "").casefold()
        name = str(row.get("Name") or "").casefold()
        if family or name:
            install_loc = str(row.get("InstallLocation") or "").strip()
            data = {
                "publisher": str(row.get("Publisher") or ""),
                "version": str(row.get("Version") or ""),
                "package_name": str(row.get("Name") or ""),
                "package_family": str(row.get("PackageFamilyName") or ""),
                "install_location": install_loc,
            }
            if family:
                result[family] = data
            if name:
                result[name] = data
    return result

def _appx_icon_path(install_location: str) -> str:
    """Resolve a packaged Store app's real PNG icon from its AppxManifest.xml."""
    if not install_location:
        return ""
    try:
        root = Path(install_location)
        manifest = root / "AppxManifest.xml"
        if not manifest.is_file():
            return ""
        text = manifest.read_text(encoding="utf-8", errors="ignore")
        for attr in ("Square44x44Logo", "Square150x150Logo", "Logo"):
            match = re.search(rf'{attr}\s*=\s*"([^"]+)"', text)
            if not match:
                continue
            rel = match.group(1).replace("\\", "/")
            direct = root / rel
            if direct.is_file():
                return str(direct)
            parent = direct.parent
            if parent.is_dir():
                stem = direct.stem
                suffix = direct.suffix or ".png"
                matches = sorted(
                    parent.glob(f"{stem}*{suffix}"),
                    key=lambda p: (0 if "targetsize-48" in p.name else 1 if "scale-200" in p.name else 2, len(p.name)),
                )
                for candidate in matches:
                    if candidate.is_file() and "unplated" not in candidate.name.casefold():
                        return str(candidate)
                if matches and matches[0].is_file():
                    return str(matches[0])
    except OSError:
        return ""
    return ""


def _discover_start_apps(package_data: dict) -> list[dict]:
    rows = _run_powershell(
        "Get-StartApps | Select-Object Name,AppID | ConvertTo-Json -Compress",
        timeout=12,
    ) or []
    found = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = _safe_label(row.get("Name"))
        aumid = _safe_aumid(row.get("AppID"))
        if not name or not aumid:
            continue
        package_prefix = aumid.split("!", 1)[0].casefold()
        package = package_data.get(package_prefix, {})
        found.append({
            "name": name, "publisher": package.get("publisher", ""),
            "package_id": aumid, "aumid": aumid,
            "icon_path": _appx_icon_path(package.get("install_location", "")),
            "source": "start_apps",
            "launch_targets": [{"cmd": ["explorer.exe", "shell:AppsFolder\\" + aumid], "kind": "aumid", "priority": 1}],
        })
    return found

def _start_menu_shortcuts() -> list[str]:
    roots = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
        Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
    ]
    paths = []
    for root in roots:
        try:
            if not root.is_dir() or root.is_symlink():
                continue
            visited = 0
            for current, directories, filenames in os.walk(root, followlinks=False):
                directories[:] = [d for d in directories if not (Path(current) / d).is_symlink()]
                for filename in filenames:
                    visited += 1
                    if visited > _MAX_SHORTCUTS:
                        break
                    if filename.casefold().endswith(".lnk"):
                        path = Path(current) / filename
                        if _safe_label(path.stem):
                            paths.append(str(path))
                if visited > _MAX_SHORTCUTS:
                    break
        except OSError:
            continue
    return paths[:_MAX_SHORTCUTS]

def _resolve_shortcuts(paths: list[str]) -> list[dict]:
    if not paths:
        return []
    script = (
        "$paths = ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd()); "
        "$shell = New-Object -ComObject WScript.Shell; "
        "$out = foreach ($path in $paths) { try { "
        "$item = $shell.CreateShortcut([string]$path); "
        "[pscustomobject]@{ path=[string]$path; target=[string]$item.TargetPath; "
        "arguments=[string]$item.Arguments; working_directory=[string]$item.WorkingDirectory } "
        "} catch { } }; $out | ConvertTo-Json -Compress"
    )
    rows = _run_powershell(script, timeout=18, input_text=json.dumps(paths))
    if rows is None:
        return []
    found = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        shortcut = str(row.get("path") or "")
        name = _safe_label(Path(shortcut).stem)
        if not name:
            continue
        target = _valid_executable(row.get("target"))
        args = str(row.get("arguments") or "")[:1000]
        raw_target = str(row.get("target") or "").strip()
        if not target:
            # Do not discard valid Start Menu shortcuts just because WScript.Shell
            # returned an empty/unreadable TargetPath (common for MSI/advertised or
            # protected shortcuts). Skip only obvious non-app targets.
            if raw_target and ntpath.splitext(raw_target)[1].casefold() in {".url", ".chm", ".pdf", ".txt", ".html", ".htm", ".doc", ".docx"}:
                continue
            if raw_target and _BAD_EXE.fullmatch(ntpath.basename(raw_target)):
                continue
            if not shortcut or not Path(shortcut).is_file():
                continue
            found.append({
                "name": name, "publisher": "", "source": "start_menu",
                "shortcut_path": shortcut,
                "aumid": "",
                "package_id": "",
                "launch_targets": [{
                    "cmd": [shortcut],
                    "kind": "shortcut",
                    "priority": 25,
                    "working_directory": str(row.get("working_directory") or "").strip()[:500],
                }],
            })
            continue
        aumid_match = re.fullmatch(r"shell:AppsFolder\\([A-Za-z0-9._!+-]{3,260})", args, re.I)
        aumid = _safe_aumid(aumid_match.group(1)) if aumid_match else ""
        found.append({
            "name": name, "publisher": "", "source": "start_menu",
            "shortcut_path": shortcut,
            "aumid": aumid,
            "package_id": aumid,
            "launch_targets": [{
                "cmd": [target, *([args] if args else [])],
                "kind": "aumid" if aumid else "executable",
                "priority": 1 if aumid else 10,
                "working_directory": str(row.get("working_directory") or "").strip()[:500],
            }],
        })
    return found

def _discover_registry_apps() -> list[dict]:
    if sys.platform != "win32":
        return []
    try:
        import winreg
    except ImportError:
        return []
    rows = []
    root_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    views = (getattr(winreg, "KEY_WOW64_64KEY", 0), getattr(winreg, "KEY_WOW64_32KEY", 0))
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in views:
            try:
                root = winreg.OpenKey(hive, root_path, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            try:
                count = min(winreg.QueryInfoKey(root)[0], _MAX_REGISTRY_ENTRIES)
                for index in range(count):
                    try:
                        subkey = winreg.EnumKey(root, index)
                        with winreg.OpenKey(root, subkey) as key:
                            values = {}
                            for field in ("DisplayName", "Publisher", "DisplayVersion", "DisplayIcon", "UninstallString"):
                                try:
                                    values[field] = winreg.QueryValueEx(key, field)[0]
                                except OSError:
                                    pass
                        name = _safe_label(values.get("DisplayName"))
                        if not name:
                            continue
                        icon = str(values.get("DisplayIcon") or "").strip()
                        match = re.match(r'^\s*"?(.+?\.exe)"?(?:,\s*-?\d+)?$', icon, re.I)
                        executable = _valid_executable(match.group(1) if match else "")
                        if not executable:
                            continue
                        uninstall_raw = str(values.get("UninstallString") or "").strip()
                        uninstall_match = re.match(r'^\s*"?(.+?\.exe)"?', uninstall_raw, re.I)
                        if uninstall_match:
                            uninstall_exe = _path_key(uninstall_match.group(1))
                            if uninstall_exe and uninstall_exe == _path_key(executable):
                                continue
                        rows.append({
                            "name": name, "publisher": _clean_publisher(values.get("Publisher")),
                            "version": str(values.get("DisplayVersion") or ""),
                            "source": "uninstall_registry",
                            "launch_targets": [{"cmd": [executable], "kind": "executable", "priority": 5}],
                        })
                    except (OSError, ValueError, TypeError):
                        continue
            finally:
                winreg.CloseKey(root)
    return rows

def _discover_app_paths() -> list[dict]:
    if sys.platform != "win32":
        return []
    try:
        import winreg
    except ImportError:
        return []
    rows = []
    root_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
    views = (
        getattr(winreg, "KEY_WOW64_64KEY", 0),
        getattr(winreg, "KEY_WOW64_32KEY", 0),
    )
    seen = set()
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in views:
            try:
                root = winreg.OpenKey(hive, root_path, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            try:
                count = min(winreg.QueryInfoKey(root)[0], 2000)
                for index in range(count):
                    try:
                        subkey = winreg.EnumKey(root, index)
                        if not subkey.casefold().endswith(".exe"):
                            continue
                        with winreg.OpenKey(root, subkey) as key:
                            raw, _ = winreg.QueryValueEx(key, "")
                        executable = _valid_executable(raw)
                        identity = _path_key(executable)
                        if executable and identity and identity not in seen:
                            seen.add(identity)
                            rows.append({
                                "name": Path(subkey).stem, "publisher": "",
                                "source": "app_paths",
                                "launch_targets": [{"cmd": [executable], "kind": "executable", "priority": 8}],
                            })
                    except (OSError, ValueError, TypeError):
                        continue
            finally:
                winreg.CloseKey(root)
    return rows

def _discover_system_apps() -> list[dict]:
    rows = []
    for name, aliases, publisher in _SYSTEM_APPS:
        path = shutil.which(aliases[0])
        if not path and sys.platform == "win32":
            system_root = os.environ.get("SystemRoot") or os.environ.get("WINDIR") or r"C:\\Windows"
            fallback = Path(system_root) / "System32" / aliases[0]
            if fallback.is_file():
                path = str(fallback)
        if path:
            executable = _valid_executable(path)
            if executable:
                rows.append({
                    "name": name, "publisher": publisher, "source": "windows_system",
                    "launch_targets": [{"cmd": [executable], "kind": "executable", "priority": 1}],
                })
    if sys.platform != "win32":
        return rows
    # Settings and Store are shell applications; only the explicit Store app
    # AUMID is accepted here, never every app published by Microsoft Store.
    # Preserve the shell destinations exposed by the previous VICE launcher.
    rows.extend([
        {
            "name": "Settings", "publisher": "Microsoft Corporation",
            "source": "windows_shell",
            "launch_targets": [{"cmd": ["ms-settings:"], "kind": "uri", "priority": 0}],
        },
        {
            "name": "Recycle Bin", "publisher": "Microsoft Corporation",
            "source": "windows_shell",
            "launch_targets": [{"cmd": ["shell:RecycleBinFolder"], "kind": "shell", "priority": 1}],
        },
        {
            "name": "Device Manager", "publisher": "Microsoft Corporation",
            "source": "windows_shell",
            "launch_targets": [{"cmd": ["mmc.exe", "devmgmt.msc"], "kind": "executable", "priority": 2}],
        },
        {
            "name": "This PC", "publisher": "Microsoft Corporation",
            "source": "windows_shell",
            "launch_targets": [{"cmd": ["shell:MyComputerFolder"], "kind": "shell", "priority": 1}],
        },
        {
            "name": "Network", "publisher": "Microsoft Corporation",
            "source": "windows_shell",
            "launch_targets": [{"cmd": ["shell:NetworkPlacesFolder"], "kind": "shell", "priority": 1}],
        },
    ])
    try:
        from vice.windows_paths import get_known_folder_path
        folder_aliases = {
            "Downloads": ("my downloads", "download folder", "downloads folder"),
            "Documents": ("my documents", "document folder", "documents folder"),
            "Pictures": ("my pictures", "pictures folder", "photos folder"),
            "Desktop": ("my desktop", "desktop folder"),
            "Videos": ("my videos", "video folder", "videos folder"),
        }
        for label, aliases in folder_aliases.items():
            try:
                folder = get_known_folder_path(label.casefold())
                if folder and Path(folder).is_dir():
                    rows.append({
                        "name": label, "publisher": "Microsoft Windows",
                        "aliases": list(aliases), "source": "known_folder",
                        "launch_targets": [{
                            "cmd": ["explorer.exe", str(folder)],
                            "kind": "shell_folder", "priority": 1,
                        }],
                    })
            except (OSError, RuntimeError, ValueError):
                continue
    except (ImportError, OSError, RuntimeError):
        pass
    if sys.platform == "win32":
        for name, aumid, aliases in (
            ("Microsoft Store", "Microsoft.WindowsStore_8wekyb3d8bbwe!App", ("store", "windows store")),
            ("Photos", "Microsoft.Windows.Photos_8wekyb3d8bbwe!App", ("microsoft photos", "photo viewer")),
        ):
            rows.append({
                "name": name, "publisher": "Microsoft Corporation",
                "package_id": aumid, "aumid": aumid, "source": "windows_system",
                "launch_targets": [{"cmd": ["explorer.exe", "shell:AppsFolder\\" + aumid], "kind": "aumid", "priority": 1}],
            })
    return rows

def _legacy_alias_keys(record: dict) -> set[str]:
    """Read old VICE alias keys without consulting the old resolver."""
    keys = set()
    for shortcut in record.get("shortcut_paths", ()):
        raw = str(shortcut or "").strip()
        if raw:
            keys.add("path:" + ntpath.normcase(ntpath.normpath(raw)).casefold())
    targets = list(record.get("launch_targets", ()))
    legacy_command = record.get("cmd", record.get("command"))
    if legacy_command:
        targets.append({"cmd": legacy_command})
    package_id = _safe_aumid(record.get("package_id"))
    if package_id:
        keys.add("aumid:" + package_id.casefold())
    shortcut_target = str(record.get("shortcut_target") or "").strip()
    if shortcut_target:
        shortcut_arguments = str(record.get("shortcut_arguments") or "").strip()
        if ntpath.splitext(shortcut_target)[1].casefold() in {".exe", ".com"}:
            shortcut_key = "path:" + ntpath.normcase(ntpath.normpath(shortcut_target)).casefold()
        else:
            shortcut_key = "shortcut-target:" + shortcut_target.casefold()
        if shortcut_arguments:
            shortcut_key += " args:" + shortcut_arguments
        keys.add(shortcut_key)
    for target in targets:
        command = target.get("cmd") if isinstance(target, dict) else None
        if not isinstance(command, (list, tuple)) or not command:
            continue
        parts = [str(value).strip() for value in command if str(value).strip()]
        if not parts:
            continue
        if len(parts) > 1 and str(parts[1]).casefold().startswith("shell:appsfolder\\"):
            keys.add("aumid:" + str(parts[1]).split("\\", 1)[-1].casefold())
        elif ntpath.basename(parts[0]).casefold() in {"explorer.exe", "explorer"} and len(parts) > 1:
            keys.add("explorer-target:" + " ".join(parts[1:]).strip().casefold())
        else:
            suffix = ntpath.splitext(parts[0])[1].casefold()
            path = (
                ntpath.normcase(ntpath.normpath(parts[0])).casefold()
                if suffix in {".exe", ".com", ".lnk"} else _path_key(parts[0])
            )
            if path:
                keys.add("path:" + path + ((" args:" + " ".join(parts[1:]).strip()) if len(parts) > 1 else ""))
            elif suffix not in {".exe", ".com", ".lnk"}:
                keys.add("command:" + " ".join(parts).casefold())
    if not keys:
        name = unicodedata.normalize("NFKC", str(record.get("name") or record.get("id") or "")).casefold().strip()
        if name:
            keys.add("name:" + name)
    return keys

def _config_aliases() -> dict:
    try:
        from vice.config import load_config
        value = load_config().get("vice_app_aliases", {})
    except Exception:
        return {}
    return value if isinstance(value, dict) else {}

def _validated_alias(value: object) -> str:
    alias = str(value or "").strip()
    if not re.fullmatch(r"[\w][\w .+'()&-]{0,63}", alias, re.UNICODE):
        raise ValueError("Use a short application alias containing letters, numbers, spaces or . + ' ( ) & -.")
    return alias

def _reserved_alias_owners() -> dict[str, str]:
    owners = {}
    for canonical_name, aliases in BUILTIN_ALIASES.items():
        owners.setdefault(normalize_name(canonical_name), canonical_name)
        for alias in aliases:
            # Several display-name variants intentionally share aliases
            # (for example Visual Studio Code and Microsoft VS Code). Keep
            # the first canonical owner instead of overwriting it.
            owners.setdefault(normalize_name(alias), canonical_name)
    return owners


def _safe_record_aliases(record: dict, values) -> list[str]:
    owners = _reserved_alias_owners()
    canonical_name = normalize_name(record.get("name"))
    safe = []
    for value in values:
        label = _safe_label(value)
        if not label:
            continue
        normalized_alias = normalize_name(label)
        if normalized_alias == canonical_name:
            continue
        owner = owners.get(normalized_alias)
        if owner and canonical_name != owner:
            continue
        if label.casefold() not in {item.casefold() for item in safe}:
            safe.append(label)
    return safe


def apply_saved_aliases(records: list[dict], saved: dict | None = None) -> list[dict]:
    aliases = saved if isinstance(saved, dict) else _config_aliases()
    for record in records:
        values = list(record.get("aliases") or ())
        keys = {str(record.get("id") or ""), *_legacy_alias_keys(record)}
        for key in keys:
            raw = aliases.get(key, ())
            if isinstance(raw, str):
                raw = (raw,)
            if isinstance(raw, (list, tuple, set)):
                values.extend(str(item).strip() for item in raw if str(item).strip())
        record["aliases"] = sorted(_safe_record_aliases(record, values), key=str.casefold)
    return records

def add_application_alias(record: dict, alias: str, records: list[dict]) -> bool:
    value = _validated_alias(alias)
    collision = resolve_application(value, records)
    if collision.status == "ambiguous":
        raise ValueError("That alias already matches multiple installed applications.")
    if collision.status == "matched" and collision.application and collision.application.get("id") != record.get("id"):
        raise ValueError("That alias already identifies a different installed application.")
    from vice.config import load_config, save_config_updates
    current = load_config().get("vice_app_aliases", {})
    updated = dict(current) if isinstance(current, dict) else {}
    key = str(record.get("id") or "")
    values = list(updated.get(key, ())) if isinstance(updated.get(key, ()), (list, tuple)) else []
    if value.casefold() not in {str(item).casefold() for item in values}:
        values.append(value)
    updated[key] = values
    save_config_updates({"vice_app_aliases": updated})
    return True

def remove_application_alias(record: dict, alias: str) -> bool:
    value = _validated_alias(alias)
    from vice.config import load_config, save_config_updates
    current = load_config().get("vice_app_aliases", {})
    if not isinstance(current, dict):
        return False
    updated = dict(current)
    changed = False
    for key in {str(record.get("id") or ""), *_legacy_alias_keys(record)}:
        values = updated.get(key)
        if not isinstance(values, (list, tuple)):
            continue
        kept = [item for item in values if str(item).casefold() != value.casefold()]
        if len(kept) != len(values):
            changed = True
            if kept:
                updated[key] = kept
            else:
                updated.pop(key, None)
    if changed:
        save_config_updates({"vice_app_aliases": updated})
    return changed

def get_orphaned_application_aliases(records=None, saved=None) -> list[dict]:
    """Expose aliases whose canonical application is no longer installed."""
    aliases = saved if isinstance(saved, dict) else _config_aliases()
    inventory = list(records) if isinstance(records, (list, tuple)) else discover_applications()
    known = set()
    for record in inventory:
        if not isinstance(record, dict):
            continue
        known.add(str(record.get("id") or ""))
        known.update(_legacy_alias_keys(record))
    orphaned = []
    for key, raw in aliases.items():
        identity = str(key or "").strip()
        if not identity or identity in known:
            continue
        values = (raw,) if isinstance(raw, str) else raw
        if not isinstance(values, (list, tuple, set)):
            continue
        safe = _safe_record_aliases({"id": identity, "name": ""}, values)
        if safe:
            orphaned.append({
                "id": identity,
                "name": "",
                "aliases": sorted(safe, key=str.casefold),
                "installed": False,
                "source": "saved_alias",
            })
    return orphaned


def get_application_aliases(record: dict) -> tuple[str, ...]:
    fresh = apply_saved_aliases([dict(record)])[0]
    return tuple(fresh.get("aliases", ()))

_APP_VARIANT_SUFFIXES = {
    "beta", "canary", "dev", "nightly", "preview", "insider", "legacy", "old",
    "pro", "professional", "enterprise", "community", "education", "ultimate",
    "home", "standard", "personal", "family", "business",
}


def _variant_key(name: object) -> str:
    tokens = normalize_name(name).split()
    return next((token for token in reversed(tokens) if token in _APP_VARIANT_SUFFIXES), "stable")


def _candidate_launch_targets(candidate: dict) -> list[dict]:
    """Return normalized launch targets for canonical and legacy inventory records."""
    raw = candidate.get("launch_targets")
    if isinstance(raw, (list, tuple)):
        targets = []
        for target in raw:
            if not isinstance(target, dict):
                continue
            command = target.get("cmd")
            if isinstance(command, (list, tuple)) and command:
                targets.append(dict(target, cmd=[str(value) for value in command]))
        if targets:
            return targets
    command = candidate.get("cmd", candidate.get("command"))
    if isinstance(command, str):
        parts = [command.strip()] if command.strip() else []
    elif isinstance(command, (list, tuple)):
        parts = [str(value).strip() for value in command if str(value).strip()]
    else:
        parts = []
    if not parts:
        return []
    first = parts[0].casefold()
    if first.startswith(("shell:", "ms-settings:", "ms-windows-store:")):
        kind = "shell" if first.startswith("shell:") else "uri"
    elif first in {"explorer.exe", "explorer"} and len(parts) > 1 and parts[1].casefold().startswith("shell:appsfolder\\"):
        kind = "aumid"
    elif "://" in first:
        kind = "uri"
    else:
        kind = "executable"
    return [{
        "cmd": parts,
        "kind": kind,
        "priority": 50,
        "working_directory": str(candidate.get("working_directory") or "").strip()[:500],
    }]


def _candidate_keys(candidate: dict) -> set[str]:
    keys = set()
    aumid = _safe_aumid(candidate.get("aumid") or candidate.get("package_id"))
    if aumid:
        keys.add("aumid:" + aumid.casefold())
    publisher = _publisher_key(candidate.get("publisher"))
    name = normalize_name(candidate.get("name"))
    if name and publisher:
        keys.add("name-publisher:" + name + "|" + publisher)
    # Product metadata can reconcile different install paths only when the
    # discovered display name is the product name or one of its explicit
    # canonical built-in aliases. This keeps Chrome Beta separate from Chrome.
    product = normalize_name(candidate.get("product_name"))
    product_aliases = {
        normalize_name(alias)
        for alias in BUILTIN_ALIASES.get(product, ())
    } if product else set()
    if product and publisher and (name == product or name in product_aliases):
        keys.add("product-publisher:" + product + "|" + publisher)
    shortcut_target = str(candidate.get("shortcut_target") or "").strip()
    if shortcut_target:
        shortcut_path = _path_key(shortcut_target)
        if shortcut_path:
            shortcut_args = str(candidate.get("shortcut_arguments") or "").strip()
            keys.add("path:" + shortcut_path + ((" args:" + shortcut_args) if shortcut_args else ""))
    for target in _candidate_launch_targets(candidate):
        command = target.get("cmd") if isinstance(target, dict) else None
        if not isinstance(command, (list, tuple)) or not command:
            continue
        first = ntpath.basename(str(command[0])).casefold()
        if first in {"explorer.exe", "explorer"} and len(command) > 1:
            destination = " ".join(str(value) for value in command[1:]).strip()
            if destination.casefold().startswith("shell:appsfolder\\"):
                aumid_value = _safe_aumid(destination.split("\\", 1)[-1])
                if aumid_value:
                    keys.add("aumid:" + aumid_value.casefold())
                continue
            keys.add("explorer-target:" + destination.casefold())
            continue
        path = _path_key(command[0])
        if path:
            arguments = " ".join(str(value) for value in command[1:]).strip()
            keys.add("path:" + path + ((" args:" + arguments) if arguments else ""))
        elif "://" in str(command[0]):
            keys.add("uri:" + " ".join(str(value) for value in command).casefold())
    # Keep 2-letter/short acronyms out unless >= 3 chars to avoid noisy collisions
    # like "ms" (Microsoft Store vs MySQL Shell) or "sr" (Sound vs Steps Recorder).
    return keys

def _canonical_id(keys: set[str], candidate: dict) -> str:
    aumids = sorted(key for key in keys if key.startswith("aumid:"))
    names = sorted(key for key in keys if key.startswith("name-publisher:"))
    seed = (
        aumids[0] if aumids else
        names[0] if names else
        sorted(keys)[0] if keys else
        "name:" + normalize_name(candidate.get("name"))
    )
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()

def _merge_candidates(candidates: list[dict]) -> list[dict]:
    # Union-find reconciles records by strong identity hints. Publisher and
    # exact display-name agreement is a logical-app key, not a search field.
    parent = list(range(len(candidates)))
    def find(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index
    def union(left, right):
        a, b = find(left), find(right)
        if a != b:
            parent[max(a, b)] = min(a, b)
    owners = {}
    name_publisher_products = {}
    for candidate in candidates:
        product = normalize_name(candidate.get("product_name"))
        if not product:
            continue
        for key in _candidate_keys(candidate):
            if key.startswith("name-publisher:"):
                name_publisher_products.setdefault(key, set()).add(product)
    # Preserve distinct products that happen to share a display name and
    # publisher (for example Photos and OneDrive-branded utilities). Only
    # relax the conflict when the records are the same known built-in app
    # and every product label is itself that app name or a known alias.
    builtin_identity_keys = {
        "name-publisher:" + normalize_name(name) + "|" + _publisher_key(publisher)
        for name, publishers in (
            ("Notepad", ("Microsoft Corporation",)),
            ("Calculator", ("Microsoft Corporation",)),
            ("File Explorer", ("Microsoft Corporation",)),
            ("Control Panel", ("Microsoft Corporation",)),
            ("Paint", ("Microsoft Corporation",)),
        )
        for publisher in publishers
    }
    conflicting_name_publisher_keys = {
        key for key, products in name_publisher_products.items()
        if len(products) > 1 and key not in builtin_identity_keys
    }
    for index, candidate in enumerate(candidates):
        for key in _candidate_keys(candidate):
            if key in conflicting_name_publisher_keys:
                continue
            previous = owners.get(key)
            if previous is not None:
                union(index, previous)
            else:
                owners[key] = index

    # Second safe reconciliation pass: merge a registration with the exact same
    # normalized display name when it does NOT have a conflicting concrete .exe
    # path (e.g., Start Menu .lnk without TargetPath + App Paths exe, or
    # ms-settings: + windows.immersivecontrolpanel, or EA exe + Steam URI for
    # the exact same normalized game name after stripping ™/®/©).
    # Keep distinct 32-bit vs 64-bit tools separate.
    def _bitness_tag(cand):
        raw = str(cand.get("name") or "")
        if re.search(r"\b(?:32-bit|x86)\b", raw, re.I):
            return "32"
        if re.search(r"\b(?:64-bit|x64|amd64)\b", raw, re.I):
            return "64"
        return ""

    def _concrete_exe_paths(cand):
        paths = set()
        for target in _candidate_launch_targets(cand):
            cmd = target.get("cmd") if isinstance(target, dict) else None
            if not isinstance(cmd, (list, tuple)) or not cmd:
                continue
            first = str(cmd[0])
            if ntpath.splitext(first)[1].casefold() in {".exe", ".com"}:
                if ntpath.basename(first).casefold() not in {"explorer.exe", "explorer"}:
                    pk = _path_key(first)
                    if pk:
                        paths.add(pk)
        return paths

    by_safe_name = {}
    for index, candidate in enumerate(candidates):
        norm = normalize_name(candidate.get("name"))
        if not norm:
            continue
        group_key = (norm, _bitness_tag(candidate))
        by_safe_name.setdefault(group_key, []).append(index)

    for _group_key, indices in by_safe_name.items():
        if len(indices) < 2:
            continue
        # Only reconcile records when their known publisher and packaged
        # identities do not conflict, and at least one side has no concrete
        # exe path or both share the same exe basename.
        anchor = indices[0]
        anchor_exes = _concrete_exe_paths(candidates[anchor])
        anchor_publisher = _publisher_key(candidates[anchor].get("publisher"))
        def _candidate_aumid(candidate):
            explicit = _safe_aumid(candidate.get("aumid") or candidate.get("package_id"))
            if explicit:
                return explicit
            for target in _candidate_launch_targets(candidate):
                command = target.get("cmd") if isinstance(target, dict) else None
                if isinstance(command, (list, tuple)) and len(command) > 1:
                    if ntpath.basename(str(command[0])).casefold() in {"explorer.exe", "explorer"}:
                        destination = str(command[1]).strip()
                        if destination.casefold().startswith("shell:appsfolder\\"):
                            return _safe_aumid(destination.split("\\", 1)[-1])
            return ""
        anchor_aumid = _candidate_aumid(candidates[anchor])
        for idx in indices[1:]:
            other = candidates[idx]
            other_publisher = _publisher_key(other.get("publisher"))
            other_aumid = _candidate_aumid(other)
            if anchor_publisher and other_publisher and anchor_publisher != other_publisher:
                continue
            if anchor_aumid and other_aumid and anchor_aumid.casefold() != other_aumid.casefold():
                continue
            other_exes = _concrete_exe_paths(other)
            if not anchor_exes or not other_exes:
                union(anchor, idx)
                anchor_exes |= other_exes
                anchor_publisher = anchor_publisher or other_publisher
                anchor_aumid = anchor_aumid or other_aumid
            else:
                anchor_names = {ntpath.basename(p).casefold() for p in anchor_exes}
                other_names = {ntpath.basename(p).casefold() for p in other_exes}
                if anchor_names == other_names:
                    union(anchor, idx)
                    anchor_exes |= other_exes
                    anchor_publisher = anchor_publisher or other_publisher
                    anchor_aumid = anchor_aumid or other_aumid

    # Third safe reconciliation pass: merge a shortcut-only candidate (no
    # concrete exe path) into a single unique concrete exe/AUMID entry whose
    # exe stem or built-in alias matches the shortcut name (e.g. "Chrome.lnk"
    # + "Google Chrome" chrome.exe -> one canonical "Google Chrome").
    alias_owners_exe = {}
    for index, candidate in enumerate(candidates):
        if not _concrete_exe_paths(candidate) and not _safe_aumid(candidate.get("aumid") or candidate.get("package_id")):
            continue
        norm = normalize_name(candidate.get("name"))
        if norm:
            alias_owners_exe.setdefault(norm, set()).add(index)
            for built_alias in BUILTIN_ALIASES.get(norm, ()):
                alias_owners_exe.setdefault(normalize_name(built_alias), set()).add(index)
        for pk in _concrete_exe_paths(candidate):
            stem = normalize_name(ntpath.splitext(ntpath.basename(pk))[0])
            if stem and stem not in _GENERIC_EXE_STEMS:
                alias_owners_exe.setdefault(stem, set()).add(index)

    for index, candidate in enumerate(candidates):
        if candidate.get("source") != "start_menu" or _concrete_exe_paths(candidate):
            continue
        norm = normalize_name(candidate.get("name"))
        owners_set = alias_owners_exe.get(norm, set())
        if len({find(i) for i in owners_set}) == 1 and owners_set:
            union(next(iter(owners_set)), index)
    groups = {}
    for index, candidate in enumerate(candidates):
        groups.setdefault(find(index), []).append(candidate)
    result = []
    for group in groups.values():
        names = []
        source_aliases = set()
        publishers = []
        targets = {}
        sources = set()
        package_ids = []
        product_names = []
        versions = []
        shortcut_paths = []
        icon_paths = []
        for candidate in group:
            label = _safe_label(candidate.get("name"))
            if label and label.casefold() not in {x.casefold() for x in names}:
                names.append(label)
            product_label = _safe_label(candidate.get("product_name"))
            if label and product_label and SequenceMatcher(
                None, normalize_name(label), normalize_name(product_label)
            ).ratio() >= 0.55:
                source_aliases.add(product_label)
                if normalize_name(product_label) in BUILTIN_ALIASES and product_label.casefold() not in {x.casefold() for x in names}:
                    names.append(product_label)
            raw_aliases = candidate.get("aliases", ())
            if isinstance(raw_aliases, str):
                raw_aliases = (raw_aliases,)
            if isinstance(raw_aliases, (list, tuple, set)):
                source_aliases.update(
                    value for value in (_safe_label(item) for item in raw_aliases) if value
                )
            publisher = _clean_publisher(candidate.get("publisher"))
            publisher_key = _publisher_key(publisher)
            if publisher_key == "microsoft":
                publisher = "Microsoft Corporation"
            elif publisher_key == "google":
                publisher = "Google LLC"
            if publisher and publisher.casefold() not in {x.casefold() for x in publishers}:
                publishers.append(publisher)
            if candidate.get("source"):
                sources.add(str(candidate["source"]))
            if candidate.get("package_id"):
                package_ids.append(str(candidate["package_id"]))
            if candidate.get("product_name"):
                product_names.append(str(candidate["product_name"]).strip())
            if candidate.get("version"):
                versions.append(str(candidate["version"]).strip())
            if candidate.get("shortcut_path"):
                shortcut_paths.append(str(candidate["shortcut_path"]))
            if candidate.get("icon_path"):
                icon_paths.append(str(candidate["icon_path"]))
            for target in _candidate_launch_targets(candidate):
                if not isinstance(target, dict):
                    continue
                command = target.get("cmd")
                if not isinstance(command, (list, tuple)) or not command:
                    continue
                if _BAD_EXE.fullmatch(ntpath.basename(str(command[0]).strip())):
                    continue
                normalized = tuple(str(x) for x in command)
                old = targets.get(normalized)
                if old is None or int(target.get("priority", 50)) < int(old.get("priority", 50)):
                    targets[normalized] = dict(target)
        if not names or not targets:
            continue
        # Prefer the most descriptive display label; case-fold duplicates are
        # already removed. Keep all other source labels as aliases.
        primary = sorted(names, key=lambda value: (-len(value), value.casefold()))[0]
        aliases = set(source_aliases)
        aliases.update(BUILTIN_ALIASES.get(normalize_name(primary), ()))
        # Add dynamic, generalized aliases for every discovered app (present or
        # future) without maintaining a hardcoded vendor list:
        # 1. Executable basename stem (excluding generic stems like app/launcher)
        # 2. Compact display name without spaces (e.g., "fc 26" -> "fc26")
        # 3. Multi-word acronym when >= 2 chars (e.g., "Visual Studio Code" -> "vsc")
        for target in targets.values():
            command = target.get("cmd")
            if not isinstance(command, (list, tuple)) or not command:
                continue
            executable = ntpath.basename(str(command[0]))
            stem = ntpath.splitext(executable)[0]
            stem_norm = normalize_name(stem)
            if (
                stem
                and stem_norm
                and stem_norm not in _GENERIC_EXE_STEMS
                and stem_norm != normalize_name(primary)
                and not _BAD_EXE.fullmatch(executable)
            ):
                aliases.add(stem)
        norm_primary = normalize_name(primary)
        primary_tokens = norm_primary.split()
        if len(primary_tokens) >= 2:
            compact_primary = "".join(primary_tokens)
            if len(compact_primary) >= 3 and compact_primary != norm_primary:
                aliases.add(compact_primary)
            if len(primary_tokens) <= 4:
                acronym = "".join(tok[0] for tok in primary_tokens if tok and tok[0].isalnum())
                if len(acronym) >= 3:
                    aliases.add(acronym)
        # General vendor-prefix alias: if a record is named "<publisher> <app>"
        # (e.g. "Microsoft VS Code" -> "vs code", "vscode"), also accept the
        # prefix-stripped short name when it matches a reserved alias owner or
        # adds a unambiguous compact form.
        for pub in publishers:
            pub_norm = normalize_name(pub)
            if pub_norm and norm_primary.startswith(pub_norm.split()[0] + " "):
                stripped = norm_primary[len(pub_norm.split()[0]) + 1:].strip()
                if stripped and len(stripped) >= 3:
                    aliases.add(stripped)
                    compact_stripped = "".join(stripped.split())
                    if len(compact_stripped) >= 3 and compact_stripped != stripped:
                        aliases.add(compact_stripped)
        for label in names:
            if label.casefold() != primary.casefold():
                aliases.add(label)
            aliases.update(BUILTIN_ALIASES.get(normalize_name(label), ()))
        launch_targets = sorted(
            targets.values(),
            key=lambda item: (int(item.get("priority", 50)), tuple(item.get("cmd") or ())),
        )
        selected = launch_targets[0]
        selected_command = list(selected.get("cmd") or ())
        selected_kind = str(selected.get("kind") or "executable")
        executable = (
            str(selected_command[0])
            if selected_command and selected_kind in {"executable", "game_executable"}
            else ""
        )
        record = {
            "id": _canonical_id(set().union(*(_candidate_keys(x) for x in group)), group[0]),
            "name": primary,
            "edition_key": _variant_key(primary),
            "executable": executable,
            "launch_kind": selected_kind,
            "args": selected_command[1:],
            "working_directory": str(selected.get("working_directory") or "").strip()[:500],
            "aliases": sorted(aliases, key=str.casefold),
            "publishers": sorted(publishers, key=str.casefold),
            "package_id": package_ids[0] if len(set(package_ids)) == 1 and package_ids else "",
            "product_name": product_names[0] if len(set(product_names)) == 1 and product_names else "",
            "version": versions[0] if len(set(versions)) == 1 and versions else "",
            "icon_path": icon_paths[0] if icon_paths else "",
            "shortcut_paths": sorted(set(shortcut_paths), key=str.casefold),
            "launch_targets": launch_targets,
            "cmd": list(selected["cmd"]),
            "source": ",".join(sorted(sources)),
            "installed": True,
            "is_game": any(bool(item.get("is_game")) for item in group),
            "category": "Installed game" if any(bool(item.get("is_game")) for item in group) else "Installed application",
        }
        if len(publishers) == 1:
            record["publisher"] = publishers[0]
        result.append(record)
    result.sort(key=lambda item: (normalize_name(item["name"]), item["id"]))
    return result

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
                    if bool(_safe_label(name)):
                        found.setdefault(name, [f"steam://rungameid/{app_id}"])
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
    if not bool(_safe_label(name)) or not install_text or not executable_text:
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
                        found.setdefault(name, command)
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
    if not bool(_safe_label(display_name)) or not executable_names:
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
                    found.setdefault(display_name, launch_command)
                    break

    return found


def _discover_xbox_games():
    if sys.platform != "win32":
        return {}
    roots = _xbox_game_roots()
    if not roots:
        return {}
    # Start Apps supplies a registered AUMID when the installed GDK executable is protected.
    return _discover_xbox_games_from_roots(roots, _discover_catalog_packaged_apps())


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
                                found.setdefault(sub_name, [executable])
                        except (OSError, ValueError, TypeError):
                            continue
                finally:
                    winreg.CloseKey(root)
    return found



def _discover_catalog_packaged_apps():
    """Return Start Apps registrations in the legacy launch-command shape."""
    rows = _discover_start_apps(_package_metadata())
    found = {}
    for row in rows:
        command = row.get("launch_targets", [{}])[0].get("cmd", [])
        if row.get("name") and command:
            found[str(row["name"]).casefold()] = list(command)
    return found


def _discover_game_candidates() -> list[dict]:
    """Collect supported launcher games as canonical catalog candidates."""
    if sys.platform != "win32":
        return []
    candidates = []
    providers = (
        (_discover_steam_apps, "steam_manifest", "Valve"),
        (_discover_ea_games, "ea_game_registration", "Electronic Arts"),
        (_discover_epic_games, "epic_manifest", "Epic Games"),
        (_discover_xbox_games, "xbox_gdk_manifest", "Microsoft Xbox"),
    )
    for scanner, source, publisher in providers:
        try:
            games = scanner()
        except Exception:
            continue
        if not isinstance(games, dict):
            continue
        for name, command in games.items():
            label = _safe_label(name)
            parts = [str(value).strip() for value in command] if isinstance(command, (list, tuple)) else []
            if not label or not parts or not parts[0]:
                continue
            first = parts[0].casefold()
            if re.fullmatch(r"steam://rungameid/\d+", first):
                kind, priority = "steam_uri", 2
            elif len(parts) >= 2 and ntpath.basename(first) in {"explorer.exe", "explorer"} and parts[1].casefold().startswith("shell:appsfolder\\"):
                kind, priority = "aumid", 1
            else:
                executable = _valid_executable(parts[0])
                if not executable:
                    continue
                parts[0] = executable
                kind, priority = "executable", 5
            candidates.append({
                "name": label, "publisher": publisher, "source": source,
                "is_game": True,
                "launch_targets": [{"cmd": parts, "kind": kind, "priority": priority}],
            })
    return candidates

def invalidate_discovery_cache() -> None:
    """Invalidate the installed-app snapshot after install/uninstall or source changes."""
    global _CACHE, _CACHE_AT
    with _CACHE_LOCK:
        _CACHE = None
        _CACHE_AT = 0.0


def _discover_user_program_apps() -> list[dict]:
    """Discover per-user desktop apps under %LOCALAPPDATA%\\Programs dynamically."""
    if sys.platform != "win32":
        return []
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if not local_app_data:
        return []
    programs_root = Path(local_app_data) / "Programs"
    if not programs_root.is_dir():
        return []
    skip_dirs = {"common", "python", "node_modules", "__pycache__"}
    rows = []
    try:
        entries = list(programs_root.iterdir())[:200]
    except OSError:
        return []
    for folder in entries:
        if not folder.is_dir() or folder.name.casefold() in skip_dirs:
            continue
        folder_norm = normalize_name(folder.name)
        best_exe = None
        best_score = -1
        candidates_exe = []
        try:
            for item in folder.iterdir():
                if item.is_file() and item.suffix.casefold() == ".exe":
                    candidates_exe.append(item)
                elif item.is_dir() and item.name.casefold() in {"bin", "app"}:
                    for sub in item.iterdir():
                        if sub.is_file() and sub.suffix.casefold() == ".exe":
                            candidates_exe.append(sub)
        except OSError:
            continue
        for exe in candidates_exe:
            if _BAD_EXE.fullmatch(exe.name):
                continue
            valid = _valid_executable(str(exe))
            if not valid:
                continue
            stem_norm = normalize_name(exe.stem)
            if not stem_norm:
                continue
            # Prefer exe whose stem closely matches its install folder name.
            ratio = SequenceMatcher(None, stem_norm, folder_norm).ratio()
            score = (2.0 if stem_norm in folder_norm or folder_norm in stem_norm else 0.0) + ratio
            if score > best_score:
                best_score = score
                best_exe = valid
        if best_exe:
            label = _safe_label(folder.name)
            if label:
                rows.append({
                    "name": label,
                    "publisher": "",
                    "source": "user_programs",
                    "launch_targets": [{"cmd": [best_exe], "kind": "executable", "priority": 8}],
                })
    return rows


def discover_applications(refresh: bool = False, progress_callback=None) -> list[dict]:
    global _CACHE, _CACHE_AT
    with _CACHE_LOCK:
        now = time.monotonic()
        if not refresh and _CACHE is not None and now - _CACHE_AT < _CACHE_SECONDS:
            cached = [
                dict(item, aliases=list(item.get("aliases", ())), launch_targets=[dict(t, cmd=list(t["cmd"])) for t in item.get("launch_targets", ())])
                for item in _CACHE
            ]
            return apply_saved_aliases(cached)
        if progress_callback:
            try:
                progress_callback("Building the canonical installed-application catalogue…")
            except Exception:
                pass
        package_data = _package_metadata() if sys.platform == "win32" else {}
        candidates = []
        if sys.platform == "win32":
            candidates.extend(_discover_start_apps(package_data))
            candidates.extend(_resolve_shortcuts(_start_menu_shortcuts()))
            candidates.extend(_discover_registry_apps())
            candidates.extend(_discover_app_paths())
            candidates.extend(_discover_user_program_apps())
        candidates.extend(_discover_system_apps())
        candidates.extend(_discover_game_candidates())
        if len(candidates) > _MAX_CANDIDATES:
            candidates = candidates[:_MAX_CANDIDATES]
        executable_paths = []
        for candidate in candidates:
            for target in candidate.get("launch_targets", ()):
                command = target.get("cmd") if isinstance(target, dict) else None
                if isinstance(command, (list, tuple)) and command:
                    first = ntpath.basename(str(command[0])).casefold()
                    if first in {"explorer.exe", "explorer"}:
                        continue
                    path = _valid_executable(command[0])
                    if path:
                        executable_paths.append(path)
        file_metadata = _file_metadata(executable_paths)
        for candidate in candidates:
            for target in candidate.get("launch_targets", ()):
                command = target.get("cmd") if isinstance(target, dict) else None
                if not isinstance(command, (list, tuple)) or not command:
                    continue
                metadata = file_metadata.get(_path_key(command[0]), {})
                if metadata.get("product_name") and not candidate.get("product_name"):
                    candidate["product_name"] = metadata["product_name"]
                if metadata.get("file_description"):
                    desc = _safe_label(metadata["file_description"])
                    if desc and normalize_name(desc) not in {
                        "application", "windows", "program", "launcher",
                        "microsoft windows operating system",
                    }:
                        desc_aliases = list(candidate.get("aliases") or ())
                        if desc.casefold() not in {str(x).casefold() for x in desc_aliases}:
                            desc_aliases.append(desc)
                        candidate["aliases"] = desc_aliases
                        # Replace raw exe-stem app_paths names (e.g. "Winword", "powerpnt")
                        # with the real PE FileDescription ("Microsoft Word", etc.).
                        if candidate.get("source") == "app_paths":
                            desc_norm = normalize_name(desc)
                            if desc_norm and desc_norm != normalize_name(candidate.get("name")):
                                candidate["name"] = desc
                if metadata.get("publisher") and not candidate.get("publisher"):
                    candidate["publisher"] = metadata["publisher"]
                if metadata.get("version") and not candidate.get("version"):
                    candidate["version"] = metadata["version"]
        _CACHE = _merge_candidates(candidates)
        _CACHE_AT = time.monotonic()
        if progress_callback:
            try:
                progress_callback(f"Canonical catalogue ready · {len(_CACHE)} applications.")
            except Exception:
                pass
        fresh = [
            dict(item, aliases=list(item.get("aliases", ())), launch_targets=[dict(t, cmd=list(t["cmd"])) for t in item.get("launch_targets", ())])
            for item in _CACHE
        ]
        return apply_saved_aliases(fresh)

def _record_with_identity(record: dict) -> dict:
    item = dict(record)
    existing_id = str(item.get("id") or "").strip().casefold()
    if re.fullmatch(r"[a-f0-9]{64}", existing_id):
        item["id"] = existing_id
        item["aliases"] = _safe_record_aliases(item, item.get("aliases") or ())
        return item
    aumid = _safe_aumid(item.get("aumid") or item.get("package_id"))
    seed = "aumid:" + aumid.casefold() if aumid else ""
    command = item.get("cmd", item.get("command"))
    parts = [str(value).strip() for value in command if str(value).strip()] if isinstance(command, (list, tuple)) else ([str(command).strip()] if command else [])
    if not seed and parts:
        first = ntpath.basename(parts[0]).casefold()
        if first in {"explorer.exe", "explorer"} and len(parts) > 1:
            destination = " ".join(parts[1:]).strip()
            if destination.casefold().startswith("shell:appsfolder\\"):
                seed = "aumid:" + destination.split("\\", 1)[-1].casefold()
            else:
                seed = "explorer-target:" + destination.casefold()
        else:
            suffix = ntpath.splitext(parts[0])[1].casefold()
            path = (
                ntpath.normcase(ntpath.normpath(parts[0])).casefold()
                if suffix in {".exe", ".com", ".lnk"} else _path_key(parts[0])
            )
            if path:
                seed = "path:" + path + ((" args:" + " ".join(parts[1:]).strip()) if len(parts) > 1 else "")
    if not seed:
        raw_name = unicodedata.normalize("NFKC", str(item.get("name") or "")).casefold().strip()
        name = normalize_name(item.get("name"))
        publisher = _publisher_key(item.get("publisher"))
        seed = ("name-publisher:" + name + "|" + publisher) if publisher else ("name:" + raw_name)
    item["id"] = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    item["aliases"] = _safe_record_aliases(item, item.get("aliases") or ())
    return item

def _inventory_records(records=None) -> list[dict]:
    if records is None:
        return discover_applications()
    if isinstance(records, dict):
        if "name" in records and ("cmd" in records or "launch_targets" in records):
            return [_record_with_identity(records)]
        values = []
        for name, value in records.items():
            if isinstance(value, dict):
                item = dict(value)
                item.setdefault("name", str(name))
            else:
                command = list(value) if isinstance(value, (list, tuple)) else [str(value)]
                label = str(name)
                item = {
                    "name": label, "cmd": command,
                    "aliases": list(BUILTIN_ALIASES.get(normalize_name(label), ())),
                }
            values.append(_record_with_identity(item))
        return values
    if isinstance(records, (list, tuple)):
        values = []
        for item in records:
            if isinstance(item, dict):
                prepared = dict(item)
                if not prepared.get("aliases"):
                    prepared["aliases"] = list(BUILTIN_ALIASES.get(normalize_name(prepared.get("name")), ()))
                values.append(_record_with_identity(prepared))
            elif isinstance(item, str) and item.strip():
                label = _safe_label(item)
                if not label:
                    continue
                values.append(_record_with_identity({
                    "name": label,
                    "aliases": list(BUILTIN_ALIASES.get(normalize_name(label), ())),
                }))
        return values
    return []

@dataclass(frozen=True)
class CatalogResolution:
    status: str
    application: dict | None = None
    matches: tuple[dict, ...] = ()

    @property
    def candidate_names(self):
        return tuple(str(item.get("name") or item.get("id") or "") for item in self.matches)

    @property
    def candidate_labels(self):
        labels = []
        for item in self.matches:
            label = str(item.get("name") or "Installed application")
            details = []
            if item.get("publisher"):
                details.append(str(item["publisher"]))
            if item.get("product_name") and normalize_name(item["product_name"]) != normalize_name(label):
                details.append(str(item["product_name"]))
            if item.get("version"):
                details.append("v" + str(item["version"]))
            if not details and item.get("package_id"):
                details.append("package " + str(item["package_id"]).split("!")[-1])
            labels.append(label + ((" — " + " · ".join(details)) if details else ""))
        return tuple(labels)

def resolve_application(query: str, records: list[dict] | None = None) -> CatalogResolution:
    needle = normalize_name(query)
    if not needle:
        return CatalogResolution("not_found")
    inventory = _inventory_records(records)
    # Exclude explicitly obsolete/maintenance variants unless the user names
    # that qualifier. Apply this before exact-alias matching as well as fuzzy
    # matching; otherwise a built-in alias can bypass the later fuzzy guard.
    unsafe_qualifiers = {
        "old", "legacy", "backup", "uninstall", "uninstaller",
        "repair", "setup", "installer", "portable",
    }
    query_tokens_for_variant = set(needle.split())
    inventory = [
        item for item in inventory
        if not (
            (set(normalize_name(item.get("name")).split()) - query_tokens_for_variant)
            & unsafe_qualifiers
        )
    ]
    exact_names = [
        item for item in inventory
        if normalize_name(item.get("name")) == needle
    ]
    unique_names = {str(item.get("id")): item for item in exact_names}
    if len(unique_names) == 1:
        return CatalogResolution("matched", next(iter(unique_names.values())))
    if len(unique_names) > 1:
        return CatalogResolution("ambiguous", matches=tuple(unique_names.values()))

    # "FC" is a family shorthand, not a unique product identity. If more
    # than one EA SPORTS FC edition is installed, ask which edition.
    if needle == "fc":
        fc_family = [
            item for item in inventory
            if normalize_name(item.get("name")).startswith("ea sports fc ")
        ]
        fc_unique = {str(item.get("id")): item for item in fc_family}
        if len(fc_unique) > 1:
            return CatalogResolution("ambiguous", matches=tuple(fc_unique.values()))
        if len(fc_unique) == 1:
            return CatalogResolution("matched", next(iter(fc_unique.values())))

    # Reserved built-in aliases identify one canonical application. Resolve
    # them before fuzzy name matching so "control panel" cannot be captured
    # by NVIDIA Control Panel or XAMPP Control Panel.
    reserved = _reserved_alias_owners()
    canonical_target = reserved.get(needle)
    if canonical_target is None:
        close_targets = [
            (SequenceMatcher(None, needle, alias).ratio(), target)
            for alias, target in reserved.items()
            if len(needle) >= 7 and len(alias) >= 7
        ]
        if close_targets:
            best_score = max(score for score, _ in close_targets)
            best_targets = {target for score, target in close_targets if best_score - score <= 0.02}
            if best_score >= 0.84 and len(best_targets) == 1:
                canonical_target = next(iter(best_targets))
    if canonical_target:
        canonical_matches = [
            item for item in inventory
            if (
                normalize_name(item.get("name")) == canonical_target
                or normalize_name(item.get("name")).startswith(canonical_target + " ")
                or reserved.get(normalize_name(item.get("name"))) == canonical_target
            )
        ]
        unique_canonical = {str(item.get("id")): item for item in canonical_matches}
        if len(unique_canonical) == 1:
            return CatalogResolution("matched", next(iter(unique_canonical.values())))
        if len(unique_canonical) > 1:
            return CatalogResolution("ambiguous", matches=tuple(unique_canonical.values()))
        return CatalogResolution("not_found")

    exact_aliases = [
        item for item in inventory
        if any(normalize_name(value) == needle for value in (item.get("aliases") or ()))
    ]
    unique_aliases = {str(item.get("id")): item for item in exact_aliases}
    if len(unique_aliases) == 1:
        return CatalogResolution("matched", next(iter(unique_aliases.values())))
    if len(unique_aliases) > 1:
        return CatalogResolution("ambiguous", matches=tuple(unique_aliases.values()))
    scored = []
    query_tokens = needle.split()
    shared_exact_token = False
    if len(query_tokens) == 1:
        exact_token_ids = set()
        for item in inventory:
            names = [item.get("name"), *(item.get("aliases") or ())]
            if any(query_tokens[0] in normalize_name(value).split() for value in names):
                exact_token_ids.add(str(item.get("id") or ""))
        shared_exact_token = len(exact_token_ids) > 1
    for item in inventory:
        names = [item.get("name"), *(item.get("aliases") or ())]
        # Never treat a maintenance, backup, or explicitly obsolete variant
        # as the canonical app when the user omitted that qualifier.
        canonical_name = normalize_name(item.get("name"))
        canonical_tokens = canonical_name.split()
        unsafe_qualifiers = {
            "old", "legacy", "backup", "uninstall", "uninstaller",
            "repair", "setup", "installer", "portable",
        }
        if (
            len(query_tokens) < len(canonical_tokens)
            and set(canonical_tokens) - set(query_tokens)
            and (set(canonical_tokens) - set(query_tokens)) & unsafe_qualifiers
        ):
            continue
        score = 0.0
        for value in names:
            candidate = normalize_name(value)
            if not candidate:
                continue
            candidate_tokens = candidate.split()
            if len(query_tokens) == 1:
                token = query_tokens[0]
                generic_suffixes = {"desktop", "app", "application", "launcher", "browser"}
                if (
                    len(token) >= 4 and len(candidate_tokens) > 1
                    and candidate_tokens[0] == token
                    and not shared_exact_token
                    and not set(candidate_tokens[1:]).issubset(generic_suffixes)
                ):
                    current = 0.0
                else:
                    token_scores = []
                    for candidate_token in candidate_tokens:
                        token_score = SequenceMatcher(None, token, candidate_token).ratio()
                        if len(token) >= 3 and candidate_token.startswith(token) and len(token) / len(candidate_token) >= 0.55:
                            token_score = max(token_score, 0.90)
                        token_scores.append(token_score)
                    current = max(token_scores, default=0.0)
            else:
                token_scores = []
                used = set()
                for token in query_tokens:
                    options = [
                        (SequenceMatcher(None, token, candidate_token).ratio(), index, candidate_token)
                        for index, candidate_token in enumerate(candidate_tokens)
                        if index not in used
                    ]
                    if not options:
                        token_scores = []
                        break
                    best_score, best_index, best_token = max(options)
                    if len(token) >= 4 and best_token.startswith(token) and len(token) / len(best_token) >= 0.50:
                        best_score = max(best_score, 0.90)
                    if best_score < 0.78:
                        token_scores = []
                        break
                    used.add(best_index)
                    token_scores.append(best_score)
                current = (
                    sum(token_scores) / len(token_scores) - max(0, len(candidate_tokens) - len(query_tokens)) * 0.012
                    if token_scores else 0.0
                )
            score = max(score, current)
        if score >= 0.82:
            scored.append((score, item))
    scored.sort(key=lambda pair: (-pair[0], normalize_name(pair[1].get("name"))))
    if not scored:
        return CatalogResolution("not_found")
    best = scored[0][0]
    winners = {str(item.get("id")): item for score, item in scored if best - score <= 0.035}
    if len(winners) == 1:
        return CatalogResolution("matched", next(iter(winners.values())))
    return CatalogResolution("ambiguous", matches=tuple(winners.values()))

def resolve_application_identity(identity: str, records: list[dict] | None = None) -> CatalogResolution:
    token = str(identity or "").strip().casefold()
    inventory = _inventory_records(records)
    for item in inventory:
        if str(item.get("id") or "").casefold() == token:
            return CatalogResolution("matched", item)
        legacy_tokens = {
            hashlib.sha256(key.encode("utf-8", errors="replace")).hexdigest()
            for key in _legacy_alias_keys(item)
        }
        if token in legacy_tokens:
            return CatalogResolution("matched", item)
    return CatalogResolution("stale")

def resolve_application_choice(answer: str, pending: dict, records: list[dict] | None = None) -> CatalogResolution:
    options = pending.get("candidates", ()) if isinstance(pending, dict) else ()
    text = str(answer or "").strip()
    match = re.search(r"\b(\d{1,2})\b", text)
    ordinal = re.search(r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)(?:\s+one)?\b", text)
    if match:
        index = int(match.group(1)) - 1
    elif ordinal:
        index = {
            "first": 0, "second": 1, "third": 2, "fourth": 3, "fifth": 4,
            "sixth": 5, "seventh": 6, "eighth": 7, "ninth": 8, "tenth": 9,
        }[ordinal.group(1)]
    else:
        index = -1
    if 0 <= index < len(options):
        identity = str(options[index].get("identity") or "")
        return resolve_application_identity(identity, records)
    # Publisher is accepted only as a discriminator inside an already displayed
    # pending choice, never as a global application-search alias.
    inventory = _inventory_records(records)
    candidates = []
    answer = normalize_name(text)
    for option in options:
        if not isinstance(option, dict):
            continue
        identity = str(option.get("identity") or "")
        resolved = resolve_application_identity(identity, inventory)
        if resolved.status != "matched" or not resolved.application:
            continue
        application = resolved.application
        publishers = [normalize_name(value) for value in application.get("publishers", ())]
        if application.get("publisher"):
            publishers.append(normalize_name(application["publisher"]))
        if answer and any(answer == publisher or answer in publisher for publisher in publishers if publisher):
            candidates.append(application)
    unique = {str(item.get("id")): item for item in candidates}
    if len(unique) == 1:
        return CatalogResolution("matched", next(iter(unique.values())))
    if len(unique) > 1:
        return CatalogResolution("ambiguous", matches=tuple(unique.values()))
    return resolve_application(text, inventory)
