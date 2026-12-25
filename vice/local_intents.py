"""Deterministic natural-language routing for local, read-only VICE reports.

This deliberately handles only clear device-status and inventory requests.
Ambiguous requests fall through to the normal local assistant/task planner.
"""
from __future__ import annotations
from datetime import datetime
import re
from .system_intelligence import system_report, storage_report, battery_report, process_report, network_report, gpu_report
from .backup import list_backups
from .startup import startup_status
from .desktop_inspection import list_windows
from .diagnostics import run_diagnostics, format_diagnostics
from .app_catalog import discover_applications

_CLOCK_QUESTION = re.compile(
    r"\b(?:what time is it|what(?:'s| is) the time|current time|time now|"
    r"tell me the time|today'?s date|what date is it|what day is it|current date|date today|"
    r"what time|time kya hua hai|abhi kitne baje hain|abhi kya time hai|"
    r"aaj ka date kya hai|aaj ki tareekh kya hai|aaj kaun sa din hai|"
    r"aaj ki date batao|abhi time batao)\b",
    re.I,
)
_DATE_ONLY_QUESTION = re.compile(
    r"\b(?:today'?s date|what date is it|current date|date today|"
    r"aaj ka date kya hai|aaj ki tareekh kya hai|aaj ki date batao)\b",
    re.I,
)
_DAY_ONLY_QUESTION = re.compile(r"\b(?:what day is it|aaj kaun sa din hai)\b", re.I)
_COMBINED_DATE_TIME_QUESTION = re.compile(r"\b(?:date and time|time and date)\b", re.I)
_CLOCK_DETAIL_QUESTION = re.compile(
    r"\b(?:seconds?|milliseconds?|time ?zone|timezone|utc(?:\s+offset)?|offset|"
    r"full timestamp|exact time|full date and time)\b",
    re.I,
)

_RULES = (
    ("clock", _CLOCK_QUESTION),
    ("battery", re.compile(
        r"\b(?:battery|power)\b.*\b(?:status|level|remaining|left|charge|charging|percentage|percent)\b"
        r"|\bhow much battery\b|\bbattery status\b|\bcheck battery\b"
        r"|\bwhat(?:'s| is) (?:my )?battery(?: percentage| level| status)?\b"
        r"|\btell me (?:my )?battery(?: percentage| level| status)?\b"
        r"|\bbattery percentage\b", re.I)),
    ("storage", re.compile(
        r"\b(?:storage|disk space|drive space|free space)\b.*\b(?:status|left|free|available|usage|space)\b"
        r"|\bhow much (?:disk )?space\b|\bcheck storage\b|\bstorage status\b", re.I)),
    ("processes", re.compile(
        r"\b(?:running processes|process list|top processes|what(?:'s| is) using (?:the most )?(?:memory|cpu)|"
        r"which (?:apps|processes) are using (?:the most )?(?:memory|cpu))\b", re.I)),
    ("gpu", re.compile(
        r"\b(?:gpu|graphics card|graphics processor|vram|video memory)\b.*\b(?:status|usage|utilization|memory|specs|details|report|free|used)\b"
        r"|\b(?:gpu|graphics card|graphics processor|vram|video memory)\s*(?:status|usage|report|details)?\b", re.I)),
    ("backups", re.compile(
        r"\b(?:list|show|check)\b.*\b(?:vice )?backups?\b"
        r"|\b(?:vice )?backups?\b.*\b(?:list|status|show)\b", re.I)),
    ("startup", re.compile(
        r"\b(?:show|check|what is|is)\b.*\b(?:windows )?startup\b"
        r"|\b(?:windows )?startup\b.*\b(?:status|enabled|disabled)\b", re.I)),
    ("network", re.compile(
        r"\b(?:is|are)\s+(?:my\s+)?(?:wi-?fi|wifi)\s+(?:connected|on|enabled)\b"
        r"|\b(?:wi-?fi|wifi)\s+(?:status|connection)\b", re.I)),
    ("network", re.compile(
        r"\b(?:show|list|check)\b.*\b(?:network|adapters?|interfaces?)\b"
        r"|\b(?:network|adapters?|interfaces?)\b.*\b(?:status|show|list|check)\b", re.I)),
    # "open windows settings" is an application-navigation request, not a
    # request to enumerate windows. Avoid matching the generic "open windows".
    ("windows", re.compile(
        r"\b(?:currently open windows|window list|show open windows|list open windows)\b",
        re.I
    )),
    ("system", re.compile(
        r"\b(?:system info|system information|pc specs|computer specs|system status|"
        r"hardware information|hardware specs|show (?:my )?(?:pc|computer|system) details)\b", re.I)),
    # A running-app request is a window inventory, not an installed-app scan.
    # Keep this before the generic apps rule so "list running apps" cannot
    # accidentally enumerate Start Menu/registry installations.
    ("running_apps", re.compile(
        r"\b(?:list|show|find|tell me|what are|which are)\b.*\b(?:running|open|currently open)\b.*\b(?:apps|applications|programs)\b"
        r"|\b(?:running|open|currently open)\b.*\b(?:apps|applications|programs)\b"
        r"|\bwhat (?:apps|applications|programs) are (?:running|open)\b"
        r"|\bwhich (?:apps|applications|programs) are (?:currently )?(?:running|open)\b", re.I)),
    ("apps", re.compile(
        r"\b(?:list|show|find|discover)\b.*\b(?:installed )?(?:apps|applications)\b"
        r"|\b(?:installed )?(?:apps|applications)\b.*\b(?:list|show)\b", re.I)),
    ("diagnostics", re.compile(
        r"\b(?:run|start|perform)\b.*\b(?:local )?diagnostics\b"
        r"|\b(?:check|show)\b.*\b(?:vice )?diagnostics\b", re.I)),
)


_LIVE_WEATHER_QUESTION = re.compile(
    r"\b(?:weather|forecast|temperature outside|temperature today|"
    r"is it raining|will it rain|rain today|humidity outside|wind speed today)\b",
    re.I,
)
_EDUCATIONAL_LIVE_FACT = re.compile(
    r"\b(?:define(?: the term)?|definition of|what is weather|"
    r"how does weather work|how is (?:weather|rain) formed|"
    r"what is the meaning of weather|explain how weather works)\b",
    re.I,
)



def is_unavailable_live_fact_request(request: str) -> bool:
    """Classify explicit live-weather questions that need an external source."""
    text = str(request or "").strip()
    if not text or len(text) > 500:
        return False
    return bool(_LIVE_WEATHER_QUESTION.search(text)) and not bool(
        _EDUCATIONAL_LIVE_FACT.search(text)
    )


def resolve_unavailable_live_fact(request: str) -> str | None:
    """Refuse to guess current weather when no verified live source is configured."""
    text = str(request or "").strip()
    if not text or len(text) > 500:
        return None
    if not _LIVE_WEATHER_QUESTION.search(text):
        return None
    if _EDUCATIONAL_LIVE_FACT.search(text):
        return None
    return (
        "VICE does not currently have a connected, verified live weather source, "
        "so I can't confirm current conditions or a forecast. I won't guess. "
        "Check a trusted weather service for the latest local conditions."
    )



def is_local_query_request(request: str) -> bool:
    """Return whether a request matches a deterministic local-report fast path."""
    text = str(request or "").strip()
    if not text or len(text) > 500:
        return False
    if _CLOCK_QUESTION.search(text):
        return True
    battery_question = re.search(r"\bwhat(?:'s| is) (?:my )?battery\b", text, re.I)
    educational_instruction = re.search(
        r"\b(?:how do i|how to|explain|define|meaning of)\b", text, re.I
    )
    definition_question = re.search(r"\bwhat (?:is|are)\b", text, re.I)
    explicit_report_question = (
        battery_question
        or re.search(r"\bwhat is using (?:the most )?(?:memory|cpu)\b", text, re.I)
        or re.search(
            r"\b(?:my )?(?:storage|disk space|drive space|free space|gpu|graphics card|"
            r"graphics processor|vram|video memory|network|wi-?fi|wifi|startup)\b"
            r".*\b(?:status|usage|utilization|memory|free|used|available|left|space|"
            r"connected|connection|enabled|disabled)\b",
            text, re.I,
        )
        or re.search(r"\b(?:running processes|process list|top processes)\b", text, re.I)
    )
    if educational_instruction or (definition_question and not explicit_report_question):
        return False
    return any(pattern.search(text) for _intent, pattern in _RULES)


def resolve_local_query(request: str) -> str | None:
    """Return a local report for a clearly matched read-only request, else None."""
    text = str(request).strip()
    if not text or len(text) > 500:
        return None
    clock_question = _CLOCK_QUESTION.search(text)
    if clock_question:
        now = datetime.now()
        # Preserve an explicitly aware clock value (including deterministic
        # injected/test clocks); naive datetime.now() is the machine-local
        # wall clock and must be made offset-aware before formatting.
        if now.tzinfo is None or now.utcoffset() is None:
            now = now.astimezone()
        if _CLOCK_DETAIL_QUESTION.search(text):
            return (
                f"Your PC's local date and time: {now.strftime('%A, %d %B %Y at %I:%M:%S %p %Z')} "
                f"(UTC offset {now.strftime('%z')})."
            )
        display_time = now.strftime("%I:%M %p").lstrip("0")
        if _DAY_ONLY_QUESTION.search(text) and not _DATE_ONLY_QUESTION.search(text):
            return f"It's {now.strftime('%A')}."
        if _COMBINED_DATE_TIME_QUESTION.search(text):
            return f"It's {now.strftime('%A, %d %B %Y')}, {display_time}."
        if _DATE_ONLY_QUESTION.search(text):
            return f"Today is {now.strftime('%A, %d %B %Y')}."
        return f"It's {display_time}."
    battery_question = re.search(r"\bwhat(?:'s| is) (?:my )?battery\b", text, re.I)
    educational_instruction = re.search(
        r"\b(?:how do i|how to|explain|define|meaning of)\b", text, re.I
    )
    definition_question = re.search(r"\bwhat (?:is|are)\b", text, re.I)
    explicit_report_question = (
        battery_question
        or re.search(r"\bwhat is using (?:the most )?(?:memory|cpu)\b", text, re.I)
        or re.search(
            r"\b(?:my )?(?:storage|disk space|drive space|free space|gpu|graphics card|"
            r"graphics processor|vram|video memory|network|wi-?fi|wifi|startup)\b"
            r".*\b(?:status|usage|utilization|memory|free|used|available|left|space|"
            r"connected|connection|enabled|disabled)\b",
            text, re.I,
        )
        or re.search(r"\b(?:running processes|process list|top processes)\b", text, re.I)
    )
    if educational_instruction or (definition_question and not explicit_report_question):
        return None
    for intent, pattern in _RULES:
        if pattern.search(text):
            if intent == "battery":
                return battery_report()
            if intent == "storage":
                return storage_report()
            if intent == "processes":
                return process_report()
            if intent == "backups":
                backups = list_backups()
                if not backups:
                    return "No local VICE backups were found."
                lines = ["Local VICE backups:"]
                for backup in backups[:20]:
                    try:
                        lines.append(f"- {backup.name} ({backup.stat().st_size} bytes)")
                    except OSError:
                        lines.append(f"- {backup.name} (metadata unavailable)")
                if len(backups) > 20:
                    lines.append(f"- {len(backups) - 20} additional backup(s) omitted")
                return "\n".join(lines)
            if intent == "startup":
                try:
                    state = startup_status()
                except RuntimeError:
                    return "Windows sign-in startup status is available only on Windows."
                except Exception:
                    return "VICE could not read Windows sign-in startup status."
                return "VICE sign-in startup is enabled." if state.get("enabled") else "VICE sign-in startup is disabled."
            if intent == "network":
                return network_report()
            if intent == "gpu":
                return gpu_report()
            if intent in {"windows", "running_apps"}:
                return list_windows()
            if intent == "apps":
                apps = discover_applications()
                names = [str(item.get("name") or "") for item in apps if isinstance(item, dict)]
                return ("Discovered applications (launch requires approval):\n"
                        + "\n".join(f"- {name}" for name in names)
                        if names else "No applications discovered.")
            if intent == "diagnostics":
                return format_diagnostics(run_diagnostics())
            return system_report()
    return None
