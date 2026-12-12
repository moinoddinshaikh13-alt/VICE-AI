"""Deterministic parsing for explicit local and IANA-timezone reminder schedules."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_RELATIVE = re.compile(
    r"^in\s+(\d{1,5})\s+(minute|minutes|min|mins|hour|hours|hr|hrs|day|days)$",
    re.IGNORECASE,
)
_CALENDAR = re.compile(
    r"^(today|tomorrow)\s+at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?"
    r"(?:\s+([A-Za-z][A-Za-z0-9_+.-]*(?:/[A-Za-z0-9_+.-]+)*))?$",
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


def _localize_wall_time(value: datetime, zone: ZoneInfo) -> datetime:
    """Resolve a local wall time, rejecting DST gaps and folds instead of guessing."""
    candidates = []
    seen_offsets = set()
    for fold in (0, 1):
        candidate = value.replace(tzinfo=zone, fold=fold)
        round_trip = candidate.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)
        offset = candidate.utcoffset()
        if round_trip == value and offset not in seen_offsets:
            candidates.append(candidate)
            seen_offsets.add(offset)
    if not candidates:
        raise ValueError(
            "That local time does not exist in the selected timezone because of a clock change."
        )
    if len(candidates) > 1:
        raise ValueError(
            "That local time occurs twice in the selected timezone; specify an ISO timestamp with an explicit UTC offset."
        )
    return candidates[0]


def parse_schedule(expression: str, now: datetime | None = None) -> dict:
    """Parse an explicit reminder time without guessing ambiguous clock changes.

    Supported: in N minutes/hours/days; today/tomorrow at a clock time, optionally
    followed by an IANA timezone such as America/New_York; and ISO date/time with
    an explicit UTC offset. Vague phrases, recurrence and hidden instructions are
    not interpreted.
    """
    text = str(expression or "").strip()
    if not text or len(text) > 100:
        raise ValueError(
            "Enter 'in 20 minutes', 'tomorrow at 9am', "
            "'tomorrow at 9am Asia/Kolkata', or an ISO date/time."
        )
    reference = _aware_now(now)
    display_zone = reference.tzinfo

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
            due = (reference.astimezone(timezone.utc) + delta).astimezone(reference.tzinfo)
        elif calendar:
            day, hour_text, minute_text, meridiem, zone_name = calendar.groups()
            if zone_name:
                try:
                    display_zone = ZoneInfo(zone_name)
                except (ZoneInfoNotFoundError, ValueError) as exc:
                    raise ValueError(
                        f"Unknown IANA timezone '{zone_name}'. Use a valid region/city name."
                    ) from exc
            zone_now = reference.astimezone(display_zone)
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
            target_day = zone_now.date()
            if day.lower() == "tomorrow":
                target_day += timedelta(days=1)
            wall_time = datetime(
                target_day.year, target_day.month, target_day.day, hour, minute
            )
            if isinstance(display_zone, ZoneInfo):
                due = _localize_wall_time(wall_time, display_zone)
            else:
                due = wall_time.replace(tzinfo=display_zone)
        else:
            raise ValueError(
                "Unsupported or ambiguous time. Use 'in 20 minutes', "
                "'tomorrow at 9am', an IANA timezone suffix, or ISO date/time with timezone."
            )

    if due.astimezone(timezone.utc) <= reference.astimezone(timezone.utc):
        raise ValueError("Reminder time must be in the future.")
    local_due = due.astimezone(display_zone)
    return {
        "due_at": due.astimezone(timezone.utc).isoformat(),
        "local_display": _display(local_due),
        "timezone": getattr(local_due.tzinfo, "key", str(local_due.tzinfo)),
        "utc_offset": local_due.strftime("%z"),
    }
