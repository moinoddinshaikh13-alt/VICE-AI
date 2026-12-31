"""Canonical application discovery, identity, approval, and window-operation facade.

ApplicationManager is the single application-facing boundary used by the desktop
backend. It delegates policy decisions to the existing PolicyBroker and routes
approved side effects through VICE's established executor and cancellation token.
"""
from __future__ import annotations

import base64
import ntpath
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterable

from .app_catalog import (
    add_application_alias,
    discover_applications,
    get_application_aliases,
    get_orphaned_application_aliases,
    remove_application_alias,
    resolve_application,
    resolve_application_identity,
)
from .policy import PolicyBroker



def launch_application(command, working_directory=None):
    """Launch one approved canonical target without shell-string interpretation."""
    if not command:
        raise ValueError("Empty launch command.")
    values = [str(value) for value in command]
    if sys.platform == "win32":
        first = values[0].casefold()
        if len(values) == 1 and (
            first.endswith(".lnk")
            or first.startswith("ms-settings:")
            or first.startswith("shell:")
            or re.fullmatch(r"steam://rungameid/\d+", first)
        ):
            os.startfile(values[0])
            return None
        if ntpath.basename(first) in {"explorer.exe", "explorer"}:
            # Explorer reuses its existing process; the ShellExecute handoff
            # is not a new Explorer process that can be independently verified.
            os.startfile(values[1] if len(values) > 1 else values[0])
            return None
    cwd = str(working_directory or "").strip()
    if cwd:
        return subprocess.Popen(values, shell=False, cwd=cwd)
    return subprocess.Popen(values, shell=False)


def verify_process_launch(process, wait_seconds=0.8):
    """Return True only when a spawned process survives the startup window."""
    if process is None:
        return None
    try:
        timeout = max(0.0, float(wait_seconds))
        deadline = time.monotonic() + timeout
        while True:
            if process.poll() is not None:
                return False
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return True
            time.sleep(min(0.05, remaining))
    except Exception:
        return None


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
        seconds = max(0.5, min(float(timeout_seconds), 30.0))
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

def execute_window_action(*args, **kwargs):
    """Execute one approved, identity-bound native window operation."""
    from .system_controls import window_action
    return window_action(*args, **kwargs)


def launch_verification_timeout(proposal) -> float:
    """Choose a bounded window-detection timeout from the approved launch identity."""
    parameters = tuple(getattr(proposal, "parameters", ()) or ())
    identity = str(getattr(proposal, "identity", "") or "")
    launch_kind = identity.rsplit("|", 1)[-1].casefold()
    first = str(parameters[0]).casefold() if parameters else ""
    second = str(parameters[1]).casefold() if len(parameters) > 1 else ""
    if launch_kind.startswith("game_") or first.startswith("steam://rungameid/"):
        return 40.0
    if launch_kind == "aumid" or (
        ntpath.basename(first) in {"explorer.exe", "explorer"}
        and second.startswith("shell:appsfolder\\")
    ):
        return 20.0
    if launch_kind == "shortcut" or first.endswith(".lnk"):
        return 15.0
    if launch_kind == "shell_folder" or ntpath.basename(first) in {"explorer.exe", "explorer"}:
        return 12.0
    return 12.0


class ApplicationManager:
    """Own canonical app/game lookup and approved app/window operation routing."""

    def __init__(self, policy: PolicyBroker | None = None, *, coordinator=None):
        if policy is not None and coordinator is not None and policy.coordinator is not coordinator:
            raise ValueError("ApplicationManager and PolicyBroker must share one cancellation coordinator.")
        self.policy = policy or PolicyBroker(coordinator=coordinator)
        self.coordinator = self.policy.coordinator

    def discover(self, *, refresh: bool = False, progress_callback=None) -> list[dict]:
        """Return defensive canonical records for installed apps and games."""
        return discover_applications(refresh=refresh, progress_callback=progress_callback)

    def resolve(self, query: str, records: Iterable[dict] | None = None):
        """Resolve an app/game name, alias, or bounded fuzzy query without guessing."""
        return resolve_application(query, list(records) if records is not None else None)

    def resolve_identity(self, identity: str, records: Iterable[dict] | None = None):
        """Resolve a stable catalog identity or return a stale result."""
        return resolve_application_identity(identity, list(records) if records is not None else None)

    def add_alias(self, record: dict, alias: str, records: Iterable[dict]) -> bool:
        return add_application_alias(record, alias, list(records))

    def get_aliases(self, record: dict) -> tuple[str, ...]:
        return get_application_aliases(record)

    def remove_alias(self, record: dict, alias: str) -> bool:
        return remove_application_alias(record, alias)

    def alias_inventory(self, records: Iterable[dict] | None = None) -> dict:
        """Return installed aliases and orphaned saved aliases without resolving orphans."""
        inventory = list(records) if records is not None else self.discover()
        installed = [
            {
                "id": str(record.get("id") or ""),
                "name": str(record.get("name") or ""),
                "aliases": list(record.get("aliases") or ()),
                "installed": True,
            }
            for record in inventory if isinstance(record, dict)
        ]
        orphaned = get_orphaned_application_aliases(inventory)
        return {"installed": installed, "orphaned": orphaned}

    def propose_launch(self, query: str, records: Iterable[dict] | None = None):
        """Resolve one unique installed target and create an approval-bound proposal."""
        resolution = self.resolve(query, records)
        if resolution.status != "matched" or not resolution.application:
            return resolution, None
        application = resolution.application
        return resolution, self.propose_launch_record(application, query)

    def propose_launch_record(self, application: dict, query: str = "", *, command_override=None, launch_mode="default"):
        """Create an approval proposal from one already-resolved catalog record."""
        if not isinstance(application, dict):
            raise ValueError("A resolved application record is required.")
        raw = command_override if command_override is not None else application.get("cmd", application.get("command", ()))
        command = (
            [str(value).strip() for value in raw if str(value).strip()]
            if isinstance(raw, (list, tuple)) else [str(raw).strip()] if raw else []
        )
        if not command or not command[0]:
            return None
        targets = application.get("launch_targets") or ()
        launch_kind = str(targets[0].get("kind") or "") if targets and isinstance(targets[0], dict) else ""
        if not launch_kind:
            first = command[0].casefold()
            second = command[1].casefold() if len(command) > 1 else ""
            if first.startswith("steam://rungameid/"):
                launch_kind = "steam_uri"
            elif ntpath.basename(first) in {"explorer.exe", "explorer"} and second.startswith("shell:appsfolder\\"):
                launch_kind = "aumid"
            elif first.endswith(".lnk"):
                launch_kind = "shortcut"
            elif ntpath.basename(first) in {"explorer.exe", "explorer"}:
                launch_kind = "shell_folder"
            else:
                launch_kind = "executable"
        is_game = bool(application.get("is_game")) or str(application.get("category") or "").casefold() == "installed game"
        if is_game:
            launch_kind = "game_" + launch_kind
        return self.policy.propose_open(
            str(application.get("name") or query or "Application").strip(),
            command,
            application_id=str(application.get("id") or ""),
            launch_kind=launch_kind,
            launch_mode=launch_mode,
            working_directory=(
                str(targets[0].get("working_directory") or "").strip()
                if targets and isinstance(targets[0], dict)
                and list(targets[0].get("cmd") or ()) == command
                and launch_kind in {"executable", "game_executable"}
                else ""
            ),
        )

    def propose_window_action(self, action: str, query: str, window_identity=None):
        """Create an approval bound to one live HWND/PID/process/AUMID identity."""
        return self.policy.propose_window_action(
            action, query, window_identity=window_identity
        )

    def visible_windows(self):
        from .system_controls import list_visible_windows
        return list_visible_windows()

    def resolve_window(self, query: str, preferred_identity=None):
        from .system_controls import resolve_visible_window
        return resolve_visible_window(query, preferred_identity=preferred_identity)

    def execute_window_action(self, *args, **kwargs):
        return execute_window_action(*args, **kwargs)

    def execute_approved(self, proposal, cancel_token=None, *, executor=None):
        """Execute only a proposal from this manager's policy generation."""
        if proposal is None:
            raise ValueError("An approved application proposal is required.")
        if proposal.operation not in {"open_application", "window_action"}:
            raise PermissionError("ApplicationManager only executes application and window operations.")
        if proposal.generation != self.coordinator.generation or self.coordinator.stopped:
            raise InterruptedError("The approved application action was invalidated by Emergency Stop.")
        token = cancel_token or self.coordinator.execution_token(generation=proposal.generation)
        if token.is_set():
            raise InterruptedError("The approved application action was cancelled.")
        # Import lazily to avoid coupling the application catalog to the broad
        # action executor during module initialization.
        if executor is None:
            from .agent import execute_approved as executor
        return executor(proposal, cancel_event=token)
