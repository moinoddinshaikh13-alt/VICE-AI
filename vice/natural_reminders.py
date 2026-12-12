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


_GFG_PREFIX = re.compile(
    r"^\\s*(?:hey\\s+vice[, :]\\s*)?(?:please\\s+)?"
    r"(?:schedule|add)\\s+(?:my\\s+)?(?:gfg|geeksforgeeks)\\s+class\\b",
    re.I,
)
_GFG_DETAILS = re.compile(
    r"^\\s*(?:hey\\s+vice[, :]\\s*)?(?:please\\s+)?"
    r"(?:schedule|add)\\s+(?:my\\s+)?(?:gfg|geeksforgeeks)\\s+class\\s+"
    r"(?:for|in)\\s+(?P<course>.+?)\\s+(?:called|titled|named)\\s+"
    r"(?P<details>.+?)\\s*$",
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
