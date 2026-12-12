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
        r"^\\s*(?:hey\\s+vice[, :]\\s*)?(?:please\\s+)?remind\\s+me\\b",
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
