"""Deterministic, timezone-aware parsing for explicit local reminder schedules."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re

_RELATIVE = re.compile(
    r"^in\s+(\d{1,5})\s+(minute|minutes|min|mins|hour|hours|hr|hrs|day|days)$",
    re.IGNORECASE,
)
_CALENDAR = re.compile(
    r"^(today|tomorrow)\s+at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?$",
    re.IGNORECASE,
)
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}t", re.IGNORECASE)


def _aware_now(now=None):
    value = now if now is not None else datetime.now().astimezone()
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("The reference time must include a timezone.")
    return value


def _display(value):
    return value.strftime("%a, %d %b %Y at %I:%M %p").lstrip("0")


def parse_schedule(expression: str, now: datetime | None = None) -> dict:
    """Parse a small, explicit reminder-time grammar.

    Supported: in N minutes/hours/days; today at HH:MM; tomorrow at 9am;
    and ISO date/time with an explicit UTC offset. It does not infer vague
    phrases, recurrence, workflow actions or hidden instructions.
    """
    text = str(expression or "").strip()
    if not text or len(text) > 100:
        raise ValueError("Enter 'in 20 minutes', 'tomorrow at 9am', or an ISO date/time.")
    reference = _aware_now(now)

    if _ISO.match(text.lower()):
        try:
            due = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("The ISO date/time is invalid.") from exc
        if due.tzinfo is None or due.utcoffset() is None:
            raise ValueError("ISO date/time must include an explicit timezone offset.")
    else:
        relative = _RELATIVE.fullmatch(text)
        calendar = _CALENDAR.fullmatch(text)
        if relative:
            amount = int(relative.group(1))
            unit = relative.group(2).lower()
            if amount < 1:
                raise ValueError("Schedule duration must be at least one unit.")
            if unit in {"minute", "minutes", "min", "mins"}:
                delta = timedelta(minutes=amount)
            elif unit in {"hour", "hours", "hr", "hrs"}:
                delta = timedelta(hours=amount)
            else:
                delta = timedelta(days=amount)
            if delta > timedelta(days=365):
                raise ValueError("Schedule duration cannot exceed 365 days.")
            due = reference + delta
        elif calendar:
            day, hour_text, minute_text, meridiem = calendar.groups()
            hour = int(hour_text)
            minute = int(minute_text or "0")
            if minute > 59:
                raise ValueError("Minutes must be between 00 and 59.")
            if meridiem:
                if not 1 <= hour <= 12:
                    raise ValueError("Use an hour from 1 to 12 with am/pm.")
                hour = hour % 12 + (12 if meridiem.lower() == "pm" else 0)
            elif not 0 <= hour <= 23:
                raise ValueError("Use a 24-hour time from 00 to 23.")
            target_day = reference.date()
            if day.lower() == "tomorrow":
                target_day += timedelta(days=1)
            due = datetime(target_day.year, target_day.month, target_day.day,
                           hour, minute, tzinfo=reference.tzinfo)
        else:
            raise ValueError(
                "Unsupported or ambiguous time. Use 'in 20 minutes', "
                "'tomorrow at 9am', or ISO date/time with timezone."
            )

    if due <= reference:
        raise ValueError("Reminder time must be in the future.")
    local_due = due.astimezone(reference.tzinfo)
    return {
        "due_at": due.astimezone(timezone.utc).isoformat(),
        "local_display": _display(local_due),
        "timezone": str(local_due.tzinfo),
        "utc_offset": local_due.strftime("%z"),
    }
