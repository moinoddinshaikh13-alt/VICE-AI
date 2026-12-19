"""Reversible, allowlisted Windows power-plan selection for Relax Mode."""
from __future__ import annotations

import re
import subprocess
import sys

POWER_SAVER_GUID = "a1841308-3541-4fab-bc81-f71556f20b4a"
_GUID = re.compile(r"(?i)\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b")


class PowerProfileUnavailable(RuntimeError):
    """Raised when the requested Windows power plan cannot be safely applied."""


def _run_powercfg(arguments):
    if sys.platform != "win32":
        raise PowerProfileUnavailable("Windows power profiles are available only on Windows.")
    try:
        result = subprocess.run(
            ["powercfg", *[str(value) for value in arguments]],
            capture_output=True, text=True, timeout=8, check=False,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PowerProfileUnavailable(
            f"Windows power profile command failed ({type(exc).__name__})."
        ) from exc
    if result.returncode != 0:
        raise PowerProfileUnavailable(
            f"Windows power profile command was rejected (exit {result.returncode})."
        )
    return (result.stdout or "") + "\n" + (result.stderr or "")


def get_active_power_scheme():
    output = _run_powercfg(["/getactivescheme"])
    match = _GUID.search(output)
    if not match:
        raise PowerProfileUnavailable("Windows did not return a verifiable active power-plan ID.")
    return match.group(1).lower()


def activate_power_saver():
    """Activate the built-in Power saver plan and return the previous scheme ID."""
    previous = get_active_power_scheme()
    schemes = _run_powercfg(["/list"])
    available = {value.lower() for value in _GUID.findall(schemes)}
    if POWER_SAVER_GUID not in available:
        raise PowerProfileUnavailable(
            "The built-in Power saver plan is not available on this Windows installation."
        )
    if previous == POWER_SAVER_GUID:
        return previous
    _run_powercfg(["/setactive", POWER_SAVER_GUID])
    actual = get_active_power_scheme()
    if actual != POWER_SAVER_GUID:
        # Best-effort immediate rollback; the caller retains its checkpoint too.
        try:
            _run_powercfg(["/setactive", previous])
        except PowerProfileUnavailable:
            pass
        raise PowerProfileUnavailable(
            "Windows accepted the power-plan change but read-back did not confirm Power saver."
        )
    return previous


def restore_power_scheme(previous_scheme):
    value = str(previous_scheme or "").strip().lower()
    if not _GUID.fullmatch(value):
        raise ValueError("The saved Windows power-plan ID is invalid.")
    current = get_active_power_scheme()
    if current == value:
        return True
    _run_powercfg(["/setactive", value])
    return get_active_power_scheme() == value
