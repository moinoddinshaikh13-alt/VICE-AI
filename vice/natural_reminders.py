"""Conservative parser for explicit one-time natural-language reminders."""
from __future__ import annotations

import re


_TIME = (
    r"(?:in\s+\d{1,5}\s+(?:minutes?|mins?|hours?|hrs?|days?)"
    r"|(?:today|tomorrow)\s+at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?"
    r"(?:\s+[A-Za-z][A-Za-z0-9_+.-]*(?:/[A-Za-z0-9_+.-]+)*)?"
    r"|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2}))"
)
_PREFIX = re.compile(
    rf"^\s*(?:hey\s+vice[, :]\s*)?(?:please\s+)?remind\s+me\s+"
    rf"(?P<schedule>{_TIME})\s+(?:(?:to|about|for)\s+)?(?P<content>.+?)\s*[.!?]*\s*$",
    re.I,
)
_SUFFIX = re.compile(
    rf"^\s*(?:hey\s+vice[, :]\s*)?(?:please\s+)?remind\s+me\s+"
    rf"(?:to\s+)?(?P<content>.+?)\s+(?P<schedule>{_TIME})\s*[.!?]*\s*$",
    re.I,
)


def is_reminder_request(request: str) -> bool:
    return bool(re.match(
        r"^\s*(?:hey\s+vice[, :]\s*)?(?:please\s+)?remind\s+me\b",
        str(request or ""), re.I
    ))


def parse_natural_reminder(request: str) -> dict | None:
    """Return {schedule, content} only for an explicit one-time reminder request."""
    text = str(request or "").strip()
    if not text or len(text) > 700:
        return None
    match = _PREFIX.fullmatch(text) or _SUFFIX.fullmatch(text)
    if not match:
        return None
    schedule = str(match.group("schedule") or "").strip()
    content = str(match.group("content") or "").strip().strip(".!?")
    if not schedule or not content or len(content) > 500:
        return None
    return {"schedule": schedule, "content": content}




_TIMER_REQUEST = re.compile(
    r"^\\s*(?:hey\\s+vice[, :]\\s*)?(?:please\\s+)?"
    r"(?:set|start|create)\\s+(?:a\\s+)?timer\\s+(?:for|in)\\s+"
    r"(?P<amount>\\d{1,5})\\s+(?P<unit>minutes?|mins?|hours?|hrs?)"
    r"(?:\\s+to\\s+(?P<label>.+?))?\\s*[.!?]*\\s*$",
    re.I,
)
_ALARM_REQUEST = re.compile(
    r"^\\s*(?:hey\\s+vice[, :]\\s*)?(?:please\\s+)?"
    r"(?:set|create|start)\\s+(?:an\\s+)?alarm\\s+(?:for\\s+|at\\s+)"
    r"(?:(?P<day>today|tomorrow)\\s+at\\s+)?"
    r"(?P<clock>\\d{1,2}(?::\\d{2})?\\s*(?:am|pm))"
    r"(?:\\s+to\\s+(?P<label>.+?))?\\s*[.!?]*\\s*$",
    re.I,
)
_TIMER_ALARM_PREFIX = re.compile(
    r"^\\s*(?:hey\\s+vice[, :]\\s*)?(?:please\\s+)?"
    r"(?:set|start|create)\\s+(?:a|an)?\\s*(?:timer|alarm)\\b",
    re.I,
)


def is_timer_alarm_request(request: str) -> bool:
    """Identify timer/alarm commands, including incomplete commands needing clarification."""
    return bool(_TIMER_ALARM_PREFIX.match(str(request or "")))


def parse_timer_alarm(request: str, now=None) -> dict | None:
    """Convert explicit timer/alarm phrases to the existing one-time reminder format."""
    text = str(request or "").strip()
    if not text or len(text) > 500:
        return None

    timer = _TIMER_REQUEST.fullmatch(text)
    if timer:
        amount = int(timer.group("amount"))
        if amount < 1:
            return None
        unit = timer.group("unit").lower()
        normalized_unit = "minutes" if unit in {"minute", "minutes", "min", "mins"} else "hours"
        schedule = f"in {amount} {normalized_unit}"
        label = " ".join(str(timer.group("label") or "").split()).strip(" .,:;")
        content = f"Timer: {label}" if label else "Timer finished"
        return {"kind": "timer", "schedule": schedule, "content": content}

    alarm = _ALARM_REQUEST.fullmatch(text)
    if not alarm:
        return None
    day = (alarm.group("day") or "").lower()
    clock = " ".join(alarm.group("clock").split()).lower()
    label = " ".join(str(alarm.group("label") or "").split()).strip(" .,:;")
    content = f"Alarm: {label}" if label else "Alarm"

    from .schedule_parser import parse_schedule
    if day:
        schedule = f"{day} at {clock}"
        try:
            parse_schedule(schedule, now)
        except ValueError:
            return None
    else:
        schedule = f"today at {clock}"
        try:
            parse_schedule(schedule, now)
        except ValueError:
            schedule = f"tomorrow at {clock}"
            try:
                parse_schedule(schedule, now)
            except ValueError:
                return None
    return {"kind": "alarm", "schedule": schedule, "content": content}


_GFG_PREFIX = re.compile(
    r"^\s*(?:hey\s+vice[, :]\s*)?(?:please\s+)?"
    r"(?:schedule|add)\s+(?:my\s+)?(?:gfg|geeksforgeeks)\s+class\b",
    re.I,
)
_GFG_DETAILS = re.compile(
    r"^\s*(?:hey\s+vice[, :]\s*)?(?:please\s+)?"
    r"(?:schedule|add)\s+(?:my\s+)?(?:gfg|geeksforgeeks)\s+class\s+"
    r"(?:for|in)\s+(?P<course>.+?)\s+(?:called|titled|named)\s+"
    r"(?P<details>.+?)\s*$",
    re.I,
)


def is_gfg_schedule_request(request: str) -> bool:
    """Identify explicit GFG class scheduling requests before ordinary chat/planning."""
    return bool(_GFG_PREFIX.match(str(request or "")))


def parse_natural_gfg_schedule(request: str) -> dict | None:
    """Parse an explicit course, class title and supported one-time schedule phrase."""
    text = str(request or "").strip()
    if not text or len(text) > 700 or not is_gfg_schedule_request(text):
        return None
    match = _GFG_DETAILS.fullmatch(text)
    if not match:
        return None
    course = " ".join(match.group("course").split()).strip(" .,:;")
    details = match.group("details").strip()
    if not course or not details or len(course) > 200 or "|" in course or "|" in details:
        return None
    reminder = parse_natural_reminder("Remind me " + details)
    if reminder is None:
        return None
    title = " ".join(reminder["content"].split()).strip(" .,:;")
    if title.lower().startswith("to "):
        title = title[3:].strip()
    if not title or len(title) > 200 or "|" in title:
        return None
    return {"course": course, "class_title": title, "schedule": reminder["schedule"]}
