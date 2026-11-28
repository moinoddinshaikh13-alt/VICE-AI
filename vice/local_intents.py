"""Deterministic natural-language routing for local, read-only VICE reports.

This deliberately handles only clear device-status and inventory requests.
Ambiguous requests fall through to the normal local assistant/task planner.
"""
from __future__ import annotations

import re

from .system_intelligence import (
    system_report, storage_report, battery_report, process_report,
    network_report,
)
from .desktop_inspection import list_windows
from .diagnostics import run_diagnostics, format_diagnostics
from .apps import discover_applications


_RULES = (
    ("battery", re.compile(
        r"\\b(?:battery|power)\\b.*\\b(?:status|level|remaining|left|charge|charging)\\b"
        r"|\\bhow much battery\\b|\\bbattery status\\b|\\bcheck battery\\b", re.I)),
    ("storage", re.compile(
        r"\\b(?:storage|disk space|drive space|free space)\\b.*\\b(?:status|left|free|available|usage|space)\\b"
        r"|\\bhow much (?:disk )?space\\b|\\bcheck storage\\b|\\bstorage status\\b", re.I)),
    ("processes", re.compile(
        r"\\b(?:running processes|process list|top processes|what(?:'s| is) using (?:the most )?(?:memory|cpu)|"
        r"which (?:apps|processes) are using (?:the most )?(?:memory|cpu))\\b", re.I)),
    ("network", re.compile(
        r"\\b(?:show|list|check)\\b.*\\b(?:network|adapters?|interfaces?)\\b"
        r"|\\b(?:network|adapters?|interfaces?)\\b.*\\b(?:status|show|list|check)\\b", re.I)),
    ("windows", re.compile(
        r"\\b(?:open windows|currently open windows|window list|show open windows)\\b", re.I)),
    ("system", re.compile(
        r"\\b(?:system info|system information|pc specs|computer specs|system status|"
        r"hardware information|hardware specs|show (?:my )?(?:pc|computer|system) details)\\b", re.I)),
    ("apps", re.compile(
        r"\\b(?:list|show|find|discover)\\b.*\\b(?:installed )?(?:apps|applications)\\b"
        r"|\\b(?:installed )?(?:apps|applications)\\b.*\\b(?:list|show)\\b", re.I)),
    ("diagnostics", re.compile(
        r"\\b(?:run|start|perform)\\b.*\\b(?:local )?diagnostics\\b"
        r"|\\b(?:check|show)\\b.*\\b(?:vice )?diagnostics\\b"
        r"|\\bdiagnostics\\b", re.I)),
)


def resolve_local_query(request: str) -> str | None:
    """Return a local report for a clearly matched read-only request, else None."""
    text = str(request).strip()
    if not text or len(text) > 500:
        return None
    # Avoid interpreting educational/how-to questions as requests to inspect this PC.
    if re.search(r"\\b(?:how do i|how to|what is|explain|define|meaning of)\\b", text, re.I):
        # "What is using the most memory/CPU?" is a device-status question,
        # not an educational question about the concept of memory or CPU.
        if not re.search(r"\\bwhat is using (?:the most )?(?:memory|cpu)\\b", text, re.I):
            return None
    for intent, pattern in _RULES:
        if pattern.search(text):
            if intent == "battery":
                return battery_report()
            if intent == "storage":
                return storage_report()
            if intent == "processes":
                return process_report()
            if intent == "network":
                return network_report()
            if intent == "windows":
                return list_windows()
            if intent == "apps":
                apps = discover_applications()
                return (
                    "Discovered applications (launch requires approval):\\n"
                    + "\\n".join(f"- {name}" for name in apps)
                    if apps else "No applications discovered."
                )
            if intent == "diagnostics":
                return format_diagnostics(run_diagnostics())
            return system_report()
    return None
