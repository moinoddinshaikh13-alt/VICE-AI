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


def _normalize_hinglish_reminder(text: str) -> str:
    """Normalize a small set of unambiguous Hinglish reminder phrases."""
    value = str(text or "").strip()
    value = re.sub(r"^(?:hey\s+)?vice[\s,:-]+", "", value, flags=re.I).strip()
    if re.fullmatch(r"(?:meri\s+)?reminders?\s+(?:dikhao|batao|list\s+karo)\s*[?.!]*", value, re.I):
        return "show my reminders"
    cancel = re.fullmatch(r"reminder\s+#?(\d+)\s+(?:cancel\s+karo|band\s+karo|hatao)\s*[?.!]*", value, re.I)
    if cancel:
        return f"cancel reminder {cancel.group(1)}"
    create = re.fullmatch(r"(?:mujhe\s+)?(\d{1,5})\s+(minutes?|mins?|hours?|hrs?)\s+(?:mein|baad)\s+(.+?)\s+(?:ki\s+)?yaad\s+dilao\s*[?.!]*", value, re.I)
    if create:
        unit = "minutes" if create.group(2).lower() in {"minute", "minutes", "min", "mins"} else "hours"
        return f"remind me in {create.group(1)} {unit} to {create.group(3).strip()}"
    return value


def is_reminder_request(request: str) -> bool:
    value = _normalize_hinglish_reminder(request)
    return bool(re.match(r"^\s*(?:hey\s+vice[, :]\s*)?(?:please\s+)?remind\s+me\b", value, re.I))


def parse_natural_reminder(request: str) -> dict | None:
    """Return {schedule, content} only for an explicit one-time reminder request."""
    text = _normalize_hinglish_reminder(request)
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




def parse_reminder_management_request(request: str) -> dict | None:
    """Parse explicit reminder-list and cancellation sentences without guessing IDs."""
    text = _normalize_hinglish_reminder(request)
    if not text or len(text) > 200:
        return None
    if re.fullmatch(
        r"(?:what are|list|show|check)\s+(?:my\s+)?reminders?\s*[?.!]*",
        text, re.I,
    ):
        return {"kind": "list"}
    match = re.fullmatch(
        r"(?:cancel|stop)\s+(?:(?P<recurring>recurring)\s+)?"
        r"reminder\s+#?(?P<reminder_id>\d+)\s*[?.!]*",
        text, re.I,
    )
    if match:
        return {
            "kind": "cancel",
            "recurring": bool(match.group("recurring")),
            "reminder_id": int(match.group("reminder_id")),
        }
    edit = re.fullmatch(
        r"(?:edit|update|change)\s+(?:(?P<recurring>recurring)\s+)?"
        r"reminder\s+#?(?P<reminder_id>\d+)\s+(?:to\s+)?(?P<details>.+)",
        text, re.I,
    )
    if edit:
        return {
            "kind": "edit",
            "recurring": bool(edit.group("recurring")),
            "reminder_id": int(edit.group("reminder_id")),
            "details": str(edit.group("details") or "").strip(),
        }
    if re.fullmatch(r"(?:cancel|stop)\s+(?:my\s+)?reminders?\s*[?.!]*", text, re.I):
        return {"kind": "cancel_needs_id"}
    return None


_TIMER_REQUEST = re.compile(
    r"^\s*(?:hey\s+vice[, :]\s*)?(?:please\s+)?"
    r"(?:set|start|create)\s+(?:a\s+)?timer\s+(?:for|in)\s+"
    r"(?P<amount>\d{1,5})\s+(?P<unit>minutes?|mins?|hours?|hrs?)"
    r"(?:\s+to\s+(?P<label>.+?))?\s*[.!?]*\s*$",
    re.I,
)
_ALARM_REQUEST = re.compile(
    r"^\s*(?:hey\s+vice[, :]\s*)?(?:please\s+)?"
    r"(?:set|create|start)\s+(?:an\s+)?alarm\s+(?:for\s+|at\s+)"
    r"(?:(?P<day>today|tomorrow)\s+at\s+)?"
    r"(?P<clock>\d{1,2}(?::\d{2})?\s*(?:am|pm))"
    r"(?:\s+to\s+(?P<label>.+?))?\s*[.!?]*\s*$",
    re.I,
)
_TIMER_ALARM_PREFIX = re.compile(
    r"^\s*(?:hey\s+vice[, :]\s*)?(?:please\s+)?"
    r"(?:set|start|create)\s+(?:a|an)?\s*(?:timer|alarm)\b",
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

