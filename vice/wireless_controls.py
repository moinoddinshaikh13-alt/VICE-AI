"""Bounded Windows Wi-Fi and Bluetooth controls.

All external commands use argument arrays (never shell=True). Wi-Fi connections
are limited to profiles already saved in Windows. Bluetooth device actions are
limited to exact devices returned by the local PnP inventory.
"""
from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
import unicodedata


class WirelessControlUnavailable(RuntimeError):
    pass


def _require_windows():
    if sys.platform != "win32":
        raise WirelessControlUnavailable("Wi-Fi and Bluetooth controls are supported only on Windows.")


def _run(args, timeout=12):
    _require_windows()
    kwargs = {"capture_output": True, "text": True, "timeout": timeout, "check": False}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    try:
        result = subprocess.run(args, **kwargs)
    except FileNotFoundError as exc:
        raise WirelessControlUnavailable(f"Required Windows utility was not found: {args[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise WirelessControlUnavailable("Windows wireless command timed out.") from exc
    output = ((result.stdout or "") + "\n" + (result.stderr or "")).strip()
    if result.returncode != 0:
        detail = output[:500] or f"exit code {result.returncode}"
        raise WirelessControlUnavailable(f"Windows command failed: {detail}")
    return output[:12000]


def _safe_name(value, label):
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text.")
    value = value.strip()
    if not value or len(value) > 128 or any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError(f"{label} must contain 1–128 printable characters.")
    return value


def wifi_status():
    """Return bounded Windows WLAN interface information; never reveals saved passwords."""
    output = _run(["netsh", "wlan", "show", "interfaces"])
    return "WINDOWS WI-FI INTERFACES\n" + output + "\n\nVICE does not display saved Wi-Fi passwords."


def wifi_profiles():
    """List only saved profile names, never profile key material."""
    output = _run(["netsh", "wlan", "show", "profiles"])
    profiles = []
    for line in output.splitlines():
        match = re.match(r"^\s*(?:All User Profile|User Profile)\s*:\s*(.*?)\s*$", line, re.IGNORECASE)
        if match and match.group(1):
            name = match.group(1).strip()
            if name and len(name) <= 128 and not any(ord(ch) < 32 for ch in name):
                profiles.append(name)
    if not profiles:
        return []
    return list(dict.fromkeys(profiles))[:100]


def wifi_connect_saved_profile(profile_name, interface_name=None):
    """Connect only to a profile already stored in Windows; no password is read."""
    profile = _safe_name(profile_name, "Wi-Fi profile name")
    profiles = wifi_profiles()
    if profile not in profiles:
        raise PermissionError("That exact Wi-Fi profile is not in Windows' saved profile list.")
    args = ["netsh", "wlan", "connect", f"name={profile}"]
    if interface_name is not None:
        interface = _safe_name(interface_name, "Wi-Fi interface name")
        args.append(f"interface={interface}")
    output = _run(args, timeout=20)
    return "Windows accepted the saved-profile connection request.\n" + output


def wifi_disconnect(interface_name=None):
    args = ["netsh", "wlan", "disconnect"]
    if interface_name is not None:
        args.append(f"interface={_safe_name(interface_name, 'Wi-Fi interface name')}")
    return _run(args, timeout=15)


def bluetooth_devices():
    """Return bounded Bluetooth PnP inventory; does not pair or connect devices."""
    script = (
        "Get-PnpDevice -Class Bluetooth -ErrorAction Stop | "
        "Select-Object FriendlyName,InstanceId,Status,Class | ConvertTo-Json -Compress"
    )
    output = _run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script], timeout=20)
    try:
        payload = json.loads(output)
    except json.JSONDecodeError as exc:
        raise WirelessControlUnavailable("Windows returned an unreadable Bluetooth device inventory.") from exc
    if payload is None:
        rows = []
    elif isinstance(payload, dict):
        rows = [payload]
    elif isinstance(payload, list):
        rows = payload
    else:
        raise WirelessControlUnavailable("Windows returned an unexpected Bluetooth inventory.")
    cleaned = []
    for row in rows[:100]:
        if not isinstance(row, dict):
            continue
        name = str(row.get("FriendlyName") or "Unknown device")[:160]
        instance_id = str(row.get("InstanceId") or "")[:512]
        status = str(row.get("Status") or "Unknown")[:40]
        if not instance_id or len(instance_id) > 512 or any(ord(ch) < 32 for ch in instance_id):
            continue
        cleaned.append({"name": name, "instance_id": instance_id, "status": status})
    return cleaned


def bluetooth_status():
    devices = bluetooth_devices()
    if not devices:
        return "No Bluetooth devices were reported by Windows. This may mean Bluetooth is unavailable or no devices are present."
    lines = ["WINDOWS BLUETOOTH DEVICES"]
    for index, device in enumerate(devices, 1):
        lines.append(f"{index}. {device['name']} — {device['status']} — {device['instance_id']}")
    lines.append("VICE only inventories devices here; it does not pair, connect or disconnect them.")
    return "\n".join(lines)



def _normalize_device_name(value):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", str(value or "")).casefold(), flags=re.UNICODE))


def parse_wireless_command(request):
    """Parse a small allowlist of Wi-Fi/Bluetooth requests without guessing a target."""
    text = " ".join(str(request or "").strip().split())
    normalized = unicodedata.normalize("NFKC", text).casefold()
    if not normalized or len(normalized) > 500:
        return None

    if re.search(r"\b(?:show|check|what(?:'s| is)?|tell me)\b", normalized) and re.search(
        r"\b(?:wi[\s-]?fi|wireless)\b", normalized
    ) and re.search(r"\b(?:status|connection|connected|network)\b", normalized):
        return {"kind": "action", "operation": "wifi_status", "target": "current Wi-Fi status"}

    if re.search(r"\b(?:list|show|view)\b", normalized) and re.search(
        r"\b(?:saved\s+)?(?:wi[\s-]?fi|wireless)\s+(?:profiles|networks)\b", normalized
    ):
        return {"kind": "action", "operation": "wifi_profiles", "target": "saved Wi-Fi profiles"}

    disconnect = re.search(
        r"\bdisconnect(?:\s+from)?\s+(?:the\s+)?(?:wi[\s-]?fi|wireless|network)\b", normalized
    )
    if disconnect:
        return {
            "kind": "action", "operation": "wifi_disconnect",
            "target": "current Wi-Fi connection", "destination": "",
        }

    connect = re.search(
        r"\b(?:connect|join)\s+(?:to\s+)?(?:the\s+)?(?:wi[\s-]?fi\s+)?(?:network\s+|profile\s+)?(.+?)\s*$",
        text, re.I,
    )
    wifi_connect_intent = bool(re.search(
        r"\b(?:wi[\s-]?fi|wireless|saved\s+profile|network)\b", normalized
    ))
    if connect and wifi_connect_intent and re.search(r"\b(?:connect|join)\b", normalized):
        requested = connect.group(1).strip().strip(" .!?\"'")
        if requested and requested.casefold() not in {"wifi", "wi-fi", "wireless", "network"}:
            profiles = wifi_profiles()
            exact = [name for name in profiles if _normalize_device_name(name) == _normalize_device_name(requested)]
            if len(exact) == 1:
                return {
                    "kind": "action", "operation": "wifi_connect_saved_profile",
                    "target": exact[0], "destination": "",
                }
            return {
                "kind": "clarification",
                "message": (
                    f"I couldn't identify one exact saved Wi-Fi profile matching '{requested}'. "
                    "Please use the exact profile name shown in the saved Wi-Fi profile list."
                ),
            }

    if re.search(r"\b(?:list|show|view)\b", normalized) and re.search(r"\bbluetooth\s+devices?\b", normalized):
        return {"kind": "action", "operation": "bluetooth_devices", "target": "Bluetooth devices"}

    if re.search(r"\b(?:show|check|what(?:'s| is)?|tell me)\b", normalized) and re.search(
        r"\bbluetooth\s+status\b", normalized
    ):
        return {"kind": "action", "operation": "bluetooth_status", "target": "Bluetooth device status"}

    toggle = re.search(
        r"\b(?:enable|disable|turn\s+on|turn\s+off)\s+(?:my\s+|the\s+)?(.+?)\s+bluetooth(?:\s+device)?\b",
        text, re.I,
    )
    if toggle:
        requested = toggle.group(1).strip()
        enabled = not bool(re.match(r"\s*(?:disable|turn\s+off)\b", toggle.group(0), re.I))
        devices = bluetooth_devices()
        matches = [
            item for item in devices
            if _normalize_device_name(item.get("name")) == _normalize_device_name(requested)
        ]
        if len(matches) == 1:
            return {
                "kind": "action", "operation": "bluetooth_set_enabled",
                "target": matches[0]["name"],
                "destination": "enable" if enabled else "disable",
                "instance_id": matches[0]["instance_id"],
            }
        return {
            "kind": "clarification",
            "message": (
                f"I couldn't identify one exact Bluetooth device named '{requested}'. "
                "Please use its exact name from the Bluetooth device list."
            ),
        }

    return None

def set_bluetooth_device_enabled(instance_id, enabled):
    """Enable/disable one exact enumerated PnP device; requires Windows elevation."""
    if not isinstance(enabled, bool):
        raise ValueError("Bluetooth enabled state must be true or false.")
    target = _safe_name(instance_id, "Bluetooth device instance ID")
    devices = bluetooth_devices()
    match = next((item for item in devices if item["instance_id"] == target), None)
    if match is None:
        raise PermissionError("That exact Bluetooth device is not in the current Windows device inventory.")
    cmdlet = "Enable-PnpDevice" if enabled else "Disable-PnpDevice"
    # Device ID is passed as a separate PowerShell argument; it is not interpolated into script text.
    escaped_target = target.replace("'", "''")
    script = f"{cmdlet} -InstanceId '{escaped_target}' -Confirm:$false -ErrorAction Stop"
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    output = _run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded], timeout=20)
    return f"Windows accepted the {('enable' if enabled else 'disable')} request for {match['name']}.\n{output}".strip()
