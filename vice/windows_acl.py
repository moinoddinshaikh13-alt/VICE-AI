"""Windows current-user/System ACL hardening for VICE private-key storage."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


class WindowsACLUnavailable(RuntimeError):
    pass


def _icacls_executable():
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    candidate = Path(system_root) / "System32" / "icacls.exe"
    return str(candidate) if candidate.is_file() else "icacls.exe"


def secure_current_user_acl(path, is_directory=False):
    """Disable inherited ACLs and grant only current user plus SYSTEM full control."""
    if sys.platform != "win32":
        return False
    target = Path(path)
    if target.is_symlink() or not target.exists():
        raise ValueError("ACL target must exist and must not be a symbolic link.")
    account_domain = os.environ.get("USERDOMAIN", "").strip()
    account_name = os.environ.get("USERNAME", "").strip()
    if not account_domain or not account_name:
        raise WindowsACLUnavailable("Current Windows account name could not be determined.")
    account = f"{account_domain}\\{account_name}"
    if any(ord(ch) < 32 for ch in account) or len(account) > 256:
        raise WindowsACLUnavailable("Current Windows account name is invalid.")
    permissions = "(OI)(CI)F" if is_directory else "F"
    executable = _icacls_executable()

    # /inheritance:r removes inherited ACEs only; it does not remove unrelated
    # explicit grants or denies already present on the object. Reset first so
    # the final protected DACL cannot retain an old explicit principal.
    commands = (
        ("reset", [executable, str(target), "/reset"]),
        ("restrict", [
            executable, str(target),
            "/inheritance:r",
            "/grant:r",
            f"{account}:{permissions}",
            f"NT AUTHORITY\\SYSTEM:{permissions}",
        ]),
    )
    for stage, command in commands:
        try:
            result = subprocess.run(
                command, capture_output=True, text=True, timeout=15, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise WindowsACLUnavailable(
                f"Could not {stage} Windows ACLs: {type(exc).__name__}"
            ) from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "icacls failed")[:300]
            raise WindowsACLUnavailable(
                f"Windows ACL {stage} failed: {detail}"
            )
    return True
