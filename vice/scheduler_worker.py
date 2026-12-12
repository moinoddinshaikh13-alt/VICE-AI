"""Opt-in Windows background scheduler.

This process only claims due workflow definitions and raises a bounded toast.
It never executes an action, launches applications, reads documents, captures
audio, or bypasses the foreground VICE approval flow.
"""
from __future__ import annotations

import logging
import sys
import time

logger = logging.getLogger(__name__)

from .config import load_config
from .workflow_store import claim_due_workflows
from .gfg_scheduler import claim_due_gfg_classes
from .windows_notifications import show_windows_toast

POLL_SECONDS = 30
MAX_DUE_PER_POLL = 5


def queue_due_workflows(config=None, *, now=None):
    """Queue due work for later foreground approval; do not execute any step."""
    cfg = config if isinstance(config, dict) else load_config()
    if not cfg.get("workflow_scheduler_background_enabled", False):
        return []
    if not cfg.get("workflow_scheduler_enabled", False):
        return []
    if cfg.get("workflow_scheduler_paused", False):
        return []
    due = claim_due_workflows(now=now, limit=MAX_DUE_PER_POLL)
    if due and cfg.get("windows_notifications_enabled", False):
        count = len(due)
        show_windows_toast(
            "VICE workflow approval needed",
            f"{count} saved workflow(s) are due. Open VICE to review and approve each step.",
        )
    return due


def queue_due_gfg_classes(config=None, *, now=None):
    """Queue due GFG reminders and notify the user; never opens or joins a class."""
    cfg = config if isinstance(config, dict) else load_config()
    if not cfg.get("gfg_class_scheduler_enabled", False):
        return []
    if cfg.get("workflow_scheduler_paused", False):
        return []
    # Do not claim a due reminder when the user has disabled its only
    # background delivery channel; leave it pending for the foreground UI.
    if not cfg.get("windows_notifications_enabled", False):
        return []
    due = claim_due_gfg_classes(now=now, limit=MAX_DUE_PER_POLL)
    if due and cfg.get("windows_notifications_enabled", False):
        show_windows_toast(
            "VICE GFG class reminder",
            f"{len(due)} GeeksforGeeks class(es) are due. Open VICE to prepare and verify the class.",
        )
    return due


def _acquire_single_instance_lock():
    """Hold a per-logon-session Windows mutex so only one worker can poll."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = [
            ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p
        ]
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.SetLastError.argtypes = [ctypes.c_ulong]
        kernel32.GetLastError.restype = ctypes.c_ulong
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.SetLastError(0)
        handle = kernel32.CreateMutexW(
            None, False, r"Local\VICE.WorkflowScheduler.v1"
        )
        if not handle:
            return None
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(handle)
            return None
        return kernel32, handle
    except Exception:
        return None


def _release_single_instance_lock(lock):
    if not lock:
        return
    kernel32, handle = lock
    try:
        kernel32.CloseHandle(handle)
    except Exception:
        pass


def run_forever(*, sleep=time.sleep):
    """Poll until the user disables background mode or Windows signs out."""
    if sys.platform != "win32":
        return
    lock = _acquire_single_instance_lock()
    if lock is None:
        return
    try:
        while True:
            try:
                cfg = load_config()
            except Exception as exc:
                logger.warning("Background scheduler config reload failed (%s).", type(exc).__name__)
                cfg = {}
            if not (
                cfg.get("workflow_scheduler_background_enabled", False)
                or cfg.get("gfg_class_scheduler_enabled", False)
            ):
                return
            try:
                queue_due_workflows(cfg)
            except Exception as exc:
                # Keep the worker alive, but never silently discard a failed poll.
                logger.warning("Background workflow poll failed (%s).", type(exc).__name__)
            try:
                queue_due_gfg_classes(cfg)
            except Exception as exc:
                # A malformed GFG reminder must not stop generic workflow scheduling.
                logger.warning("Background GFG reminder poll failed (%s).", type(exc).__name__)
            sleep(POLL_SECONDS)
    finally:
        _release_single_instance_lock(lock)


def main():
    run_forever()


if __name__ == "__main__":
    main()
