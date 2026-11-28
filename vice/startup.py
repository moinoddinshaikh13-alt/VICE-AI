"""Opt-in per-user Windows startup registration for VICE.

The feature is disabled by default. It only writes/removes VICE's own value in
HKCU Run and never requires administrator privileges or edits machine-wide keys.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from .config import ROOT

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "VICE AI"


def _registry():
    if os.name != "nt":
        raise RuntimeError("Windows startup registration is available only on Windows.")
    import winreg
    return winreg


def _startup_command() -> str:
    python = Path(sys.executable).resolve()
    entrypoint = (ROOT / "main.py").resolve()
    if not python.is_file() or not entrypoint.is_file():
        raise FileNotFoundError("VICE's Python interpreter or main.py could not be located.")
    return subprocess.list2cmdline([str(python), str(entrypoint)])


def startup_status() -> dict:
    winreg = _registry()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_QUERY_VALUE) as key:
            command, _kind = winreg.QueryValueEx(key, VALUE_NAME)
        return {"enabled": True, "command": str(command)}
    except FileNotFoundError:
        return {"enabled": False, "command": ""}


def enable_startup() -> str:
    winreg = _registry()
    command = _startup_command()
    access = winreg.KEY_SET_VALUE | getattr(winreg, "KEY_QUERY_VALUE", 0)
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, access) as key:
        winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, command)
    return command


def disable_startup() -> bool:
    winreg = _registry()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, VALUE_NAME)
        return True
    except FileNotFoundError:
        return False
