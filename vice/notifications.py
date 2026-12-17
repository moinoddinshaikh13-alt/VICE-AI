"""Central, persistent notification dispatch for VICE.

The SQLite store is shared by the foreground desktop UI and the optional
background workflow scheduler. OS toasts are an optional delivery channel;
in-app history is retained regardless of that preference.
"""
from __future__ import annotations

import sqlite3
from uuid import uuid4

from . import database
from .config import load_config
from .windows_notifications import show_windows_toast


def notify(title, message, *, severity="info", source="system", windows_toast=None):
    """Persist and dispatch one notification through VICE's shared pipeline."""
    notification_id = uuid4().hex
    try:
        record = database.create_notification(
            notification_id, title, message, severity, source
        )
    except sqlite3.OperationalError as exc:
        # A background scheduler can start after an app update but before the
        # foreground UI has run the additive schema migration for this table.
        if "no such table: notifications" not in str(exc).casefold():
            raise
        database.initialize()
        record = database.create_notification(
            notification_id, title, message, severity, source
        )
    if windows_toast is None:
        try:
            windows_toast = load_config().get("windows_notifications_enabled", False) is True
        except Exception:
            windows_toast = False
    if windows_toast:
        # A failed optional OS-toast provider must never undo the local history entry.
        show_windows_toast(record["title"], record["message"])
    return record


__all__ = ["notify"]
