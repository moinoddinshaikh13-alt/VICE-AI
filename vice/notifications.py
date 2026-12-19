"""Central, persistent notification dispatch and history for VICE.

The SQLite store is shared by the foreground desktop UI and the optional
background workflow scheduler. OS toasts are an optional delivery channel;
in-app history is retained regardless of that preference.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from . import database
from .config import load_config
from .windows_notifications import show_windows_toast


_DEDUPE_WINDOW_SECONDS = 60
_MAX_HISTORY_QUERY = 20


def _utc_now():
    return datetime.now(timezone.utc)


def _normalized(value):
    return " ".join(str(value or "").split()).casefold()


def _parse_timestamp(value):
    try:
        parsed = datetime.fromisoformat(str(value or "").replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except (TypeError, ValueError):
        return None


def should_persist_notification(title, severity="info", source="system"):
    """Keep actionable events; routine status transitions belong in the UI."""
    title_key = _normalized(title)
    severity_key = str(severity or "info").casefold()
    source_key = str(source or "system").casefold()
    if source_key == "application" and severity_key == "success":
        return False
    if (
        source_key == "voice"
        and title_key.startswith("wake-word listener ")
        and severity_key in {"info", "success"}
    ):
        return False
    if (
        source_key == "system"
        and title_key == "vice actions resumed"
        and severity_key == "success"
    ):
        return False
    return True


def _find_recent_unread_duplicate(title, message, severity, source):
    if severity not in {"warning", "error"}:
        return None
    try:
        records = database.list_notifications(limit=200)
    except sqlite3.OperationalError as exc:
        # Background dispatch can race the additive migration on first launch.
        if "no such table: notifications" not in str(exc).casefold():
            raise
        database.initialize()
        records = []
    now = _utc_now()
    title_key = _normalized(title)
    message_key = _normalized(message)
    source_key = _normalized(source)
    for record in records:
        if record.get("read_at") is not None:
            continue
        if (
            _normalized(record.get("title")) != title_key
            or _normalized(record.get("message")) != message_key
            or _normalized(record.get("source")) != source_key
            or str(record.get("severity") or "").casefold() != severity
        ):
            continue
        created_at = _parse_timestamp(record.get("created_at"))
        if created_at is None:
            continue
        age = (now - created_at).total_seconds()
        if 0 <= age <= _DEDUPE_WINDOW_SECONDS:
            return record
    return None


def notify(title, message, *, severity="info", source="system", windows_toast=None):
    """Persist and dispatch one notification through VICE's shared pipeline."""
    title = str(title or "").strip()
    message = str(message or "").strip()
    severity = str(severity or "info").casefold()
    source = str(source or "system").strip() or "system"
    if not should_persist_notification(title, severity, source):
        return None

    duplicate = _find_recent_unread_duplicate(title, message, severity, source)
    if duplicate is not None:
        # Preserve the original record, unread/read state and toast dismissal;
        # a repeated warning must not create another row or another toast.
        return duplicate

    notification_id = uuid4().hex
    try:
        record = database.create_notification(
            notification_id, title, message, severity, source
        )
    except sqlite3.OperationalError as exc:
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
        try:
            show_windows_toast(record["title"], record["message"])
        except Exception:
            pass
    return record


def parse_notification_request(request):
    """Recognize history requests separately from Windows toast preference questions."""
    text = " ".join(str(request or "").strip().casefold().split())
    if not text:
        return None
    if "toast" in text and "notification" in text and re.search(
        r"\b(enabled|disabled|on|off|status|setting|settings|preference)\b", text
    ):
        return {"kind": "settings"}
    if not re.search(r"\bnotifications?\b", text):
        return None
    history_cues = re.search(
        r"\b(show|list|display|read|latest|recent|last|history|any|my|"
        r"what\s+(?:are|were|is|do\s+i\s+have)|give\s+me)\b",
        text,
    )
    if not history_cues and text not in {"notification", "notifications"}:
        return None
    severity = None
    if re.search(r"\b(errors?|failed|failures)\b", text):
        severity = "error"
    elif re.search(r"\bwarnings?\b", text):
        severity = "warning"
    if re.search(r"\b(latest|last|one|single)\b", text):
        limit = 1
    elif re.search(r"\brecent\b", text):
        limit = 5
    else:
        limit = 10
    return {"kind": "history", "severity": severity, "limit": limit}


def get_notification_history(*, limit=10, severity=None):
    limit = max(1, min(int(limit), _MAX_HISTORY_QUERY))
    severity = str(severity or "").casefold().strip() or None
    if severity not in {None, "info", "success", "warning", "error"}:
        raise ValueError("Unsupported notification severity filter.")
    records = database.list_notifications(limit=500)
    if severity:
        records = [
            item for item in records
            if str(item.get("severity") or "").casefold() == severity
        ]
    return records[:limit]


def format_notification_history(records):
    items = list(records or [])
    if not items:
        return "There are no saved notifications matching that request."
    lines = ["Your latest VICE notifications:"]
    for index, item in enumerate(items, 1):
        severity = str(item.get("severity") or "info").upper()
        read_state = "read" if item.get("read_at") else "unread"
        title = str(item.get("title") or "Notification").strip()
        message = " ".join(str(item.get("message") or "").split())
        if len(message) > 320:
            message = message[:317].rstrip() + "..."
        timestamp = str(item.get("created_at") or "")
        parsed = _parse_timestamp(timestamp)
        if parsed is not None:
            timestamp = parsed.astimezone().strftime("%Y-%m-%d %H:%M")
        else:
            timestamp = timestamp[:32]
        lines.append(
            f"{index}. [{severity}, {read_state}] {title}: {message}"
            + (f" ({timestamp})" if timestamp else "")
        )
    return "\n".join(lines)


__all__ = [
    "notify",
    "should_persist_notification",
    "parse_notification_request",
    "get_notification_history",
    "format_notification_history",
]
