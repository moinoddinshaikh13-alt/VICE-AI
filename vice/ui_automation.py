"""Bounded, read-only Windows UI Automation inspection.

The adapter exposes control metadata only; it never invokes controls or reads
ValuePattern/TextPattern contents. Callers must obtain risk-based approval
before inspecting a user's active application because control names can still
contain private information.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from typing import Any


_MAX_ELEMENTS = 120
_MAX_DEPTH = 5
_MAX_OUTPUT_BYTES = 64 * 1024
_TIMEOUT_SECONDS = 8

# Static PowerShell only. The target HWND is passed as a validated environment value.
# No element values, text patterns, clipboard contents or screenshots are read.
_UIA_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
try {
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $handle = [IntPtr]([long]$env:VICE_UIA_TARGET_HWND)
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
    if ($null -eq $root) { exit 3 }
    $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
    $items = New-Object 'System.Collections.Generic.List[object]'
    function Add-ControlNode($element, [int]$depth) {
        if ($null -eq $element -or $items.Count -ge 120) { return }
        try {
            $current = $element.Current
            $name = [string]$current.Name
            if ($name.Length -gt 200) { $name = $name.Substring(0, 200) }
            $automationId = [string]$current.AutomationId
            if ($automationId.Length -gt 100) { $automationId = $automationId.Substring(0, 100) }
            $items.Add([ordered]@{
                name = $name
                automation_id = $automationId
                control_type = [string]$current.ControlType.ProgrammaticName
                enabled = [bool]$current.IsEnabled
                offscreen = [bool]$current.IsOffscreen
                password = [bool]$current.IsPassword
                depth = $depth
            }) | Out-Null
            if ($depth -ge 5 -or $items.Count -ge 120) { return }
            $child = $walker.GetFirstChild($element)
            while ($null -ne $child -and $items.Count -lt 120) {
                Add-ControlNode $child ($depth + 1)
                $child = $walker.GetNextSibling($child)
            }
        } catch { }
    }
    Add-ControlNode $root 0
    ConvertTo-Json -InputObject @($items) -Depth 5 -Compress
    exit 0
} catch {
    [Console]::Error.WriteLine('UI Automation inspection is unavailable.')
    exit 2
}
"""


class UIAutomationUnavailable(RuntimeError):
    """Raised when Windows UI Automation cannot safely inspect the target."""


def inspect_foreground_controls(hwnd: int, pid: int, *, approved: bool = False) -> dict[str, Any]:
    """Return a bounded control tree for the exact approved foreground window.

    Inspection is read-only and limited to control metadata. It deliberately
    requires an explicit approval flag and rechecks HWND/PID immediately
    before starting the Windows UI Automation provider.
    """
    if not approved:
        raise PermissionError("Inspecting application controls requires explicit approval.")
    if sys.platform != "win32":
        raise UIAutomationUnavailable("Windows UI Automation is available only on Windows.")
    try:
        target_hwnd, target_pid = int(hwnd), int(pid)
    except (TypeError, ValueError) as exc:
        raise ValueError("A valid window handle and process ID are required.") from exc
    if target_hwnd <= 0 or target_pid <= 0:
        raise ValueError("A valid window handle and process ID are required.")

    from .windows_control import active_window_identity

    identity = active_window_identity()
    if not identity or int(identity.get("hwnd", 0)) != target_hwnd or int(identity.get("pid", 0)) != target_pid:
        raise PermissionError("The approved application is no longer the foreground window.")

    executable = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
    if not executable:
        raise UIAutomationUnavailable("Windows PowerShell is unavailable; no inspection was performed.")

    try:
        completed = subprocess.run(
            [
                executable, "-NoLogo", "-NoProfile", "-NonInteractive",
                "-Command", _UIA_SCRIPT,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=_TIMEOUT_SECONDS,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            env={**os.environ, "VICE_UIA_TARGET_HWND": str(target_hwnd)},
        )
    except subprocess.TimeoutExpired as exc:
        raise UIAutomationUnavailable("Windows UI Automation inspection timed out.") from exc
    except OSError as exc:
        raise UIAutomationUnavailable("Windows UI Automation could not be started.") from exc

    final_identity = active_window_identity()
    if (
        not final_identity
        or int(final_identity.get("hwnd", 0)) != target_hwnd
        or int(final_identity.get("pid", 0)) != target_pid
    ):
        raise PermissionError("The foreground application changed during UI Automation inspection.")

    stdout = str(completed.stdout or "")
    stderr = str(completed.stderr or "")
    if len(stdout.encode("utf-8", errors="replace")) > _MAX_OUTPUT_BYTES:
        raise UIAutomationUnavailable("Windows UI Automation returned an oversized control tree.")
    if completed.returncode != 0:
        raise UIAutomationUnavailable("Windows UI Automation could not inspect this application.")
    try:
        payload = json.loads(stdout.strip() or "[]")
    except (TypeError, ValueError) as exc:
        raise UIAutomationUnavailable("Windows UI Automation returned invalid control metadata.") from exc
    if isinstance(payload, dict):
        payload = [payload]
    if not isinstance(payload, list) or len(payload) > _MAX_ELEMENTS:
        raise UIAutomationUnavailable("Windows UI Automation returned an invalid control tree.")

    elements = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        try:
            depth = int(item.get("depth", 0))
        except (TypeError, ValueError):
            continue
        if not 0 <= depth <= _MAX_DEPTH:
            continue
        elements.append({
            "name": "" if bool(item.get("password", False)) else str(item.get("name") or "")[:200],
            "automation_id": str(item.get("automation_id") or "")[:100],
            "control_type": str(item.get("control_type") or "")[:100],
            "enabled": bool(item.get("enabled", False)),
            "offscreen": bool(item.get("offscreen", False)),
            "password": bool(item.get("password", False)),
            "depth": depth,
        })
    return {
        "window": {
            "title": str(identity.get("title") or "")[:300],
            "hwnd": target_hwnd,
            "pid": target_pid,
        },
        "elements": elements,
        "count": len(elements),
        "truncated": len(payload) >= _MAX_ELEMENTS,
        "read_only": True,
    }
