"""Optional local Windows toast notifications."""
from __future__ import annotations
import sys


def show_windows_toast(title: str, message: str) -> bool:
    if sys.platform != "win32":
        return False
    title = str(title).strip()[:120]
    message = str(message).strip()[:500]
    if not title or not message:
        return False
    try:
        from winotify import Notification
    except ImportError:
        return False
    try:
        toast = Notification(app_id="VICE AI", title=title, msg=message, duration="short")
        toast.show()
        return True
    except Exception:
        return False
