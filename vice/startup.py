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
    # Preserve the virtual-environment executable path; resolving a venv
    # symlink can escape to the base Python and lose VICE's dependencies.
    python = Path(sys.executable).absolute()
    entrypoint = (ROOT / "launch_vice.py").resolve()
    if not python.is_file() or not entrypoint.is_file():
        raise FileNotFoundError("VICE's Python interpreter or launch_vice.py could not be located.")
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


SCHEDULER_VALUE_NAME = "VICE Workflow Scheduler"


def _scheduler_worker_paths():
    # Keep the virtual-environment path: resolving a venv interpreter symlink
    # can escape to the base Python and lose VICE's installed dependencies.
    python = Path(sys.executable).absolute()
    pythonw = python.with_name("pythonw.exe")
    entrypoint = (ROOT / "scheduler_worker.py").resolve()
    if not pythonw.is_file() or not entrypoint.is_file():
        raise FileNotFoundError(
            "The background scheduler requires pythonw.exe and VICE's scheduler_worker.py."
        )
    return pythonw, entrypoint


def _scheduler_worker_command() -> str:
    pythonw, entrypoint = _scheduler_worker_paths()
    return subprocess.list2cmdline([str(pythonw), str(entrypoint)])


def scheduler_worker_status() -> dict:
    winreg = _registry()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_QUERY_VALUE) as key:
            command, _kind = winreg.QueryValueEx(key, SCHEDULER_VALUE_NAME)
        return {"enabled": True, "command": str(command)}
    except FileNotFoundError:
        return {"enabled": False, "command": ""}


def enable_scheduler_worker() -> str:
    winreg = _registry()
    command = _scheduler_worker_command()
    access = winreg.KEY_SET_VALUE | getattr(winreg, "KEY_QUERY_VALUE", 0)
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, access) as key:
        winreg.SetValueEx(key, SCHEDULER_VALUE_NAME, 0, winreg.REG_SZ, command)
    return command


def disable_scheduler_worker() -> bool:
    winreg = _registry()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, SCHEDULER_VALUE_NAME)
        return True
    except FileNotFoundError:
        return False


def start_scheduler_worker():
    """Start the hidden current-user worker; it only queues due workflows, never executes them."""
    pythonw, entrypoint = _scheduler_worker_paths()
    return subprocess.Popen(
        [str(pythonw), str(entrypoint)],
        cwd=str(ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        shell=False,
    )
