import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

def discover_applications():
    """
    Discover launchable applications from PATH and Windows Start Menu shortcuts.
    Returns {display_name: [executable_or_shortcut_path]}.
    Does not execute discovered items.
    """
    found = {}
    if sys.platform != "win32":
        for name in ("notepad", "calc", "explorer", "taskmgr"):
            path = shutil.which(name)
            if path:
                found[name] = [path]
        return found

    start_roots = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
        Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
    ]
    for base in start_roots:
        if not base.exists():
            continue
        for item in base.rglob("*.lnk"):
            try:
                # .lnk is passed to Windows ShellExecute via os.startfile, not treated as shell input.
                label = item.stem.strip()
                if label and len(label) < 100:
                    found.setdefault(label.lower(), [str(item)])
            except OSError:
                continue

    # A conservative set of common built-in Windows applications.
    known = {
        "notepad": ["notepad.exe"],
        "calculator": ["calc.exe"],
        "file explorer": ["explorer.exe"],
        "task manager": ["taskmgr.exe"],
        "paint": ["mspaint.exe"],
        "snipping tool": ["snippingtool.exe"],
        "character map": ["charmap.exe"],
        "windows terminal": ["wt.exe"],
    }
    for name, command in known.items():
        exe = shutil.which(command[0])
        if exe:
            found[name] = [exe]
        elif name in {"notepad", "calculator", "file explorer", "task manager"}:
            found[name] = command
    return dict(sorted(found.items()))

def launch_application(command):
    if not command:
        raise ValueError("Empty launch command.")
    if sys.platform == "win32" and len(command) == 1 and str(command[0]).lower().endswith(".lnk"):
        os.startfile(str(command[0]))
        return None
    return subprocess.Popen([str(x) for x in command], shell=False)

def verify_process_launch(process, wait_seconds=0.8):
    """
    Check that a spawned process survives a short startup window.

    Returns True when it remains running for the full window, False when it
    exits during that window, and None when process-level verification is
    unavailable (for example, a Windows .lnk launched through ShellExecute).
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
