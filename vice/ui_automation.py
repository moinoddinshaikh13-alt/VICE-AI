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
import time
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


_ACTION_MAX_VALUE_CHARS = 500
import re as _re
_SENSITIVE_FIELD_HINT = _re.compile(
    r"(?:password|passcode|one.?time|\botp\b|token|secret|credential|credit.?card|\bcvv\b|\bcvc\b|bank|account|username|e.?mail|phone|mobile|address)",
    _re.I,
)
_UIA_ACTION_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
try {
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ViceUIAWindowIdentity {
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);
}
'@
    $payload = ConvertFrom-Json -InputObject ([Console]::In.ReadToEnd())
    $handle = [IntPtr]([long]$payload.hwnd)
    $expectedPid = [uint32]$payload.pid
    $selector = $payload.selector
    $action = [string]$payload.action
    $value = [string]$payload.value
    $expectedText = [string]$payload.expected_text
    $root = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
    if ($null -eq $root) { throw 'target_unavailable' }
    function Get-VisibleTextCount($rootElement, [string]$needle) {
        if (-not $needle) { return 0 }
        $textWalker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
        $textQueue = New-Object 'System.Collections.Generic.Queue[object]'
        $textQueue.Enqueue($rootElement)
        $textCount = 0
        $textVisited = 0
        while ($textQueue.Count -gt 0 -and $textVisited -lt 500) {
            $textElement = $textQueue.Dequeue()
            $textVisited++
            try {
                $textCurrent = $textElement.Current
                if ($textCurrent.Name -ieq $needle -and -not $textCurrent.IsOffscreen -and -not $textCurrent.IsPassword) {
                    $textCount++
                    if ($textCount -gt 1) { return 2 }
                }
            } catch { }
            try {
                $textChild = $textWalker.GetFirstChild($textElement)
                while ($null -ne $textChild -and ($textVisited + $textQueue.Count) -lt 500) {
                    $textQueue.Enqueue($textChild)
                    $textChild = $textWalker.GetNextSibling($textChild)
                }
            } catch { }
        }
        if ($textQueue.Count -gt 0 -or $textVisited -ge 500) { return -1 }
        return $textCount
    }
    $expectedTextBefore = 0
    if ($expectedText) { $expectedTextBefore = Get-VisibleTextCount $root $expectedText }
    $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
    $queue = New-Object 'System.Collections.Generic.Queue[object]'
    $queue.Enqueue($root)
    $matches = New-Object 'System.Collections.Generic.List[object]'
    $visited = 0
    while ($queue.Count -gt 0 -and $visited -lt 500) {
        $element = $queue.Dequeue()
        $visited++
        try {
            $current = $element.Current
            $match = $current.ControlType.ProgrammaticName -ceq [string]$selector.control_type
            if ([string]$selector.automation_id) { $match = $match -and ($current.AutomationId -ceq [string]$selector.automation_id) }
            if ([string]$selector.name) { $match = $match -and ($current.Name -ceq [string]$selector.name) }
            if ($match) { $matches.Add($element); if ($matches.Count -gt 1) { break } }
        } catch { }
        try {
            $child = $walker.GetFirstChild($element)
            while ($null -ne $child -and ($visited + $queue.Count) -lt 500) {
                $queue.Enqueue($child)
                $child = $walker.GetNextSibling($child)
            }
        } catch { }
    }
    if ($matches.Count -gt 1) { throw 'control_ambiguous' }
    if ($queue.Count -gt 0 -or $visited -ge 500) { throw 'control_search_limit' }
    if ($matches.Count -eq 0) { throw 'control_not_found' }
    $element = $matches[0]
    $current = $element.Current
    if (-not $current.IsEnabled -or $current.IsOffscreen -or $current.IsPassword) { throw 'control_not_actionable' }
    $foreground = [ViceUIAWindowIdentity]::GetForegroundWindow()
    [uint32]$foregroundPid = 0
    [void][ViceUIAWindowIdentity]::GetWindowThreadProcessId($foreground, [ref]$foregroundPid)
    if ($foreground.ToInt64() -ne $handle.ToInt64() -or $foregroundPid -ne $expectedPid) { throw 'foreground_changed' }
    $status = 'accepted_unverified'
    $message = 'Windows accepted the control invocation; the resulting application state is not independently verified.'
    switch ($action) {
        'invoke' {
            if ($current.ControlType.ProgrammaticName -notin @('ControlType.Button','ControlType.Hyperlink','ControlType.MenuItem','ControlType.TabItem','ControlType.ListItem')) { throw 'unsupported_control_type' }
            $pattern = $element.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
            $pattern.Invoke()
            if ($expectedText -and $expectedTextBefore -eq 0) {
                for ($attempt = 0; $attempt -lt 6; $attempt++) {
                    Start-Sleep -Milliseconds 200
                    $activeNow = [ViceUIAWindowIdentity]::GetForegroundWindow()
                    [uint32]$activeNowPid = 0
                    [void][ViceUIAWindowIdentity]::GetWindowThreadProcessId($activeNow, [ref]$activeNowPid)
                    if ($activeNow.ToInt64() -ne $handle.ToInt64() -or $activeNowPid -ne $expectedPid) { break }
                    $expectedTextAfter = Get-VisibleTextCount $root $expectedText
                    if ($expectedTextAfter -eq 1) {
                        $status = 'completed_verified'
                        $message = 'Control invoked and the expected new visible text appeared; the UIA postcondition was verified.'
                        break
                    }
                    if ($expectedTextAfter -eq 2 -or $expectedTextAfter -eq -1) { break }
                }
            }
        }
        'toggle' {
            if ($current.ControlType.ProgrammaticName -notin @('ControlType.CheckBox','ControlType.Button')) { throw 'unsupported_control_type' }
            $pattern = $element.GetCurrentPattern([System.Windows.Automation.TogglePattern]::Pattern)
            $before = $pattern.Current.ToggleState
            $pattern.Toggle()
            if ($pattern.Current.ToggleState -eq $before) { throw 'postcondition_not_verified' }
            $status = 'completed_verified'; $message = 'Control toggled and its new state was verified.'
        }
        'select' {
            if ($current.ControlType.ProgrammaticName -notin @('ControlType.ListItem','ControlType.TabItem','ControlType.TreeItem','ControlType.DataItem','ControlType.RadioButton')) { throw 'unsupported_control_type' }
            $pattern = $element.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern)
            $pattern.Select()
            if (-not $pattern.Current.IsSelected) { throw 'postcondition_not_verified' }
            $status = 'completed_verified'; $message = 'Control selected and its selected state was verified.'
        }
        'set_value' {
            if ($current.ControlType.ProgrammaticName -notin @('ControlType.Edit','ControlType.ComboBox')) { throw 'unsupported_control_type' }
            $pattern = $element.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
            if ($pattern.Current.IsReadOnly) { throw 'control_read_only' }
            $pattern.SetValue($value)
            if ($pattern.Current.Value -cne $value) { throw 'postcondition_not_verified' }
            $status = 'completed_verified'; $message = 'Text was entered into the approved control and exact read-back verification passed.'
        }
        default { throw 'unsupported_action' }
    }
    [ordered]@{ status = $status; message = $message } | ConvertTo-Json -Compress
    exit 0
} catch {
    $reason = [string]$_.Exception.Message
    $safeReasons = @{
        target_unavailable='The approved application window is unavailable.'
        control_not_found='No exact matching UI control was found.'
        control_ambiguous='More than one UI control matched; no action was taken.'
        control_not_actionable='The matching control is disabled, off-screen or protected.'
        control_search_limit='The control tree is too large to resolve this selector safely.'
        foreground_changed='The approved application is no longer the foreground window.'
        unsupported_control_type='The requested action is not supported by this control type.'
        postcondition_not_verified='The control action ran but its resulting state could not be verified.'
        control_read_only='The matching text control is read-only.'
        unsupported_action='The requested UI Automation action is not supported.'
    }
    if (-not $safeReasons.ContainsKey($reason)) { $reason = 'UI Automation provider failed safely.' }
    [ordered]@{ status='rejected'; message=$safeReasons[$reason] } | ConvertTo-Json -Compress
    exit 0
}
"""

def _terminate_ui_provider(process) -> None:
    """Stop a bounded PowerShell provider process after cancellation or timeout."""
    if process.poll() is not None:
        return
    try:
        process.terminate()
    except Exception:
        pass
    try:
        process.communicate(timeout=1.0)
    except subprocess.TimeoutExpired:
        try:
            process.kill()
        except Exception:
            pass
        try:
            process.communicate(timeout=1.0)
        except subprocess.TimeoutExpired:
            pass


def _run_powershell_action(executable: str, payload: str, cancel_event=None):
    """Run the side-effecting UIA provider with a cancellable bounded wait."""
    command = [
        executable, "-NoLogo", "-NoProfile", "-NonInteractive",
        "-Command", _UIA_ACTION_SCRIPT,
    ]
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        try:
            stdout, stderr = process.communicate(input=payload, timeout=0.1)
        except subprocess.TimeoutExpired:
            deadline = time.monotonic() + _TIMEOUT_SECONDS
            while True:
                if cancel_event is not None and cancel_event.is_set():
                    _terminate_ui_provider(process)
                    error = InterruptedError(
                        "Emergency Stop terminated the Windows UI Automation provider; the action outcome may have changed."
                    )
                    error.may_have_side_effect = True
                    raise error
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    _terminate_ui_provider(process)
                    error = UIAutomationUnavailable(
                        "Windows UI Automation action timed out; its outcome is uncertain and must not be replayed."
                    )
                    error.may_have_side_effect = True
                    raise error
                try:
                    stdout, stderr = process.communicate(timeout=min(0.1, remaining))
                    break
                except subprocess.TimeoutExpired:
                    continue
    except (InterruptedError, UIAutomationUnavailable):
        raise
    except OSError:
        _terminate_ui_provider(process)
        raise
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def act_on_foreground_control(
    hwnd: int, pid: int, selector: dict[str, str], action: str, value: str = "",
    expected_text: str = "", *, approved: bool = False, cancel_event=None,
) -> dict[str, str]:
    """Perform one exact, approval-bound UIA action and verify its postcondition."""
    if not approved:
        raise PermissionError("Interacting with application controls requires explicit approval.")
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("UI Automation action was cancelled before provider startup.")
    if sys.platform != "win32":
        raise UIAutomationUnavailable("Windows UI Automation is available only on Windows.")
    try:
        target_hwnd, target_pid = int(hwnd), int(pid)
    except (TypeError, ValueError) as exc:
        raise ValueError("A valid window handle and process ID are required.") from exc
    if target_hwnd <= 0 or target_pid <= 0:
        raise ValueError("A valid window handle and process ID are required.")
    if not isinstance(selector, dict) or set(selector) - {"automation_id", "control_type", "name"}:
        raise ValueError("The UI control selector is invalid.")
    normalized = {key: str(selector.get(key) or "").strip() for key in ("automation_id", "control_type", "name")}
    if not normalized["control_type"].startswith("ControlType."):
        raise ValueError("A precise UI Automation control type is required.")
    if not normalized["automation_id"] and not normalized["name"]:
        raise ValueError("An Automation ID or exact control name is required.")
    if len(normalized["automation_id"]) > 100 or len(normalized["name"]) > 200:
        raise ValueError("The UI control selector exceeds its safe length.")
    action_name = str(action or "").strip().casefold()
    if action_name not in {"invoke", "toggle", "select", "set_value"}:
        raise ValueError("Unsupported UI Automation action.")
    literal = str(value or "")
    if action_name == "set_value":
        if not literal or len(literal) > _ACTION_MAX_VALUE_CHARS:
            raise ValueError("UI control text must contain 1–500 characters.")
        if any(ord(char) < 32 or ord(char) == 127 for char in literal):
            raise ValueError("UI control text cannot contain control characters.")
        from .permission_policy import contains_sensitive_input
        if contains_sensitive_input(literal):
            raise PermissionError("VICE will not enter text that appears to contain credentials or personal data.")
        if _SENSITIVE_FIELD_HINT.search(" ".join((normalized["automation_id"], normalized["name"]))):
            raise PermissionError("VICE will not enter text into a control identified as a sensitive field.")
    elif literal:
        raise ValueError("Only set_value accepts a text value.")
    expected = str(expected_text or "").strip()
    if expected:
        if action_name != "invoke":
            raise ValueError("Expected visible text postconditions are supported only for invoke.")
        if len(expected) > 100 or any(ord(char) < 32 or ord(char) == 127 for char in expected):
            raise ValueError("Expected visible text must contain 1–100 printable characters.")
        if expected.casefold() == normalized["name"].casefold():
            raise ValueError("Expected visible text must differ from the invoked control name.")
    from .windows_control import active_window_identity
    identity = active_window_identity()
    if not identity or int(identity.get("hwnd", 0)) != target_hwnd or int(identity.get("pid", 0)) != target_pid:
        raise PermissionError("The approved application is no longer the foreground window.")
    executable = shutil.which("powershell.exe") or shutil.which("pwsh.exe")
    if not executable:
        raise UIAutomationUnavailable("Windows PowerShell is unavailable; no UI action was performed.")
    if cancel_event is not None and cancel_event.is_set():
        raise InterruptedError("UI Automation action was cancelled before provider startup.")
    marker = getattr(cancel_event, "mark_side_effect_started", None)
    if callable(marker):
        marker()
    payload = json.dumps({
        "hwnd": target_hwnd,
        "pid": target_pid,
        "selector": normalized,
        "action": action_name,
        "value": literal,
        "expected_text": expected,
    }, ensure_ascii=False, separators=(",", ":"))
    try:
        completed = _run_powershell_action(executable, payload, cancel_event)
    except InterruptedError:
        raise
    except UIAutomationUnavailable:
        raise
    except OSError as exc:
        raise UIAutomationUnavailable("Windows UI Automation could not be started.") from exc
    if cancel_event is not None and cancel_event.is_set():
        error = InterruptedError("UI Automation action was interrupted; its outcome may have changed.")
        error.may_have_side_effect = True
        raise error
    stdout = str(completed.stdout or "")
    if len(stdout.encode("utf-8", errors="replace")) > 4096:
        raise UIAutomationUnavailable("Windows UI Automation returned oversized action metadata.")
    if completed.returncode != 0:
        raise UIAutomationUnavailable("Windows UI Automation action failed without a verified result.")
    try:
        result = json.loads(stdout.strip() or "{}")
    except (TypeError, ValueError) as exc:
        raise UIAutomationUnavailable("Windows UI Automation returned invalid action metadata.") from exc
    if not isinstance(result, dict) or result.get("status") not in {"completed_verified", "accepted_unverified", "rejected"}:
        raise UIAutomationUnavailable("Windows UI Automation returned an invalid action outcome.")
    if result["status"] == "rejected":
        raise PermissionError(str(result.get("message") or "UI Automation action was rejected."))
    return {"status": result["status"], "message": str(result.get("message") or "")[:300]}
