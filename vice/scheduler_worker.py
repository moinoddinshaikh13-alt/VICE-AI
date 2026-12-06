"""Opt-in Windows background scheduler.

This process only claims due workflow definitions and raises a bounded toast.
It never executes an action, launches applications, reads documents, captures
audio, or bypasses the foreground VICE approval flow.
"""
from __future__ import annotations

import sys
import time

from .config import database_path, load_config
from .workflow_store import claim_due_workflows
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


def _acquire_single_instance_lock():
    """Use a per-user file lock so duplicate Run-key launches cannot double-poll."""
    if sys.platform != "win32":
        return None
    try:
        import msvcrt
        path = database_path().with_name("workflow-scheduler.lock")
        stream = path.open("a+b")
        stream.seek(0, 2)
        if stream.tell() == 0:
            stream.write(b"\0")
            stream.flush()
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            stream.close()
            return None
        return stream
    except Exception:
        return None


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
            except Exception:
                cfg = {}
            if not cfg.get("workflow_scheduler_background_enabled", False):
                return
            try:
                queue_due_workflows(cfg)
            except Exception:
                # Keep the worker alive; the foreground UI reports detailed
                # failures when it next checks the persisted approval queue.
                pass
            sleep(POLL_SECONDS)
    finally:
        lock.close()


def main():
    run_forever()


if __name__ == "__main__":
    main()
