"""Context-aware user-facing response formatting for VICE.

Execution details remain in the action state/diagnostic log. This module turns
verified outcomes into concise chat/voice responses without exposing tool traces.
"""
from __future__ import annotations

import ntpath
import re
from urllib.parse import urlparse

_DETAIL_REQUEST = re.compile(
    r"\b(?:explain|details?|detailed|step[- ]by[- ]step|what happened|what did you do|"
    r"why did|how did|show (?:me )?(?:the )?(?:steps|logs|report|breakdown)|"
    r"full report|breakdown)\b",
    re.IGNORECASE,
)
_DIAGNOSTIC_PREFIX = re.compile(
    r"^(?:traceback|[\w.]+(?:Error|Exception):|During handling of the above exception)",
    re.IGNORECASE,
)
_CONTENT_OPERATIONS = frozenset({
    "read_file", "summarize_file", "search_files", "read_public_webpage", "ocr_image",
})
_WINDOW_ACTIONS = {
    "close": ("close", "closed"),
    "minimize": ("minimize", "minimized"),
    "maximize": ("maximize", "maximized"),
    "restore": ("restore", "restored"),
    "activate": ("focus", "focused"),
    "focus": ("focus", "focused"),
}


def wants_detailed_response(request: str) -> bool:
    """Return True only when the user explicitly asks for an explanation/report."""
    return bool(_DETAIL_REQUEST.search(str(request or "")))


def _display_target(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        return "the requested item"
    if text.startswith(("http://", "https://")):
        host = urlparse(text).hostname or text
        return host.removeprefix("www.")
    if ntpath.isabs(text) or "\\" in text or "/" in text:
        return ntpath.basename(text.rstrip("\\/")) or text
    return text


def describe_action(operation: str, target: object = "", action: str = "", destination: object = ""):
    """Return an infinitive and past-tense description from action facts."""
    op = str(operation or "").strip().casefold()
    item = _display_target(target)
    dest = _display_target(destination) if destination else ""
    if op == "window_action":
        infinitive, past = _WINDOW_ACTIONS.get(str(action or "").casefold(), ("control", "controlled"))
        return f"{infinitive} {item}", f"{past} {item}"
    if op == "open_app":
        return f"open {item}", f"opened {item}"
    if op in {"close_window", "close_app"}:
        return f"close {item}", f"closed {item}"
    if op in {"minimize_window", "minimize_app"}:
        return f"minimize {item}", f"minimized {item}"
    if op in {"maximize_window", "maximize_app"}:
        return f"maximize {item}", f"maximized {item}"
    if op in {"restore_window", "restore_app"}:
        return f"restore {item}", f"restored {item}"
    if op in {"activate_window", "focus_window"}:
        return f"focus {item}", f"focused {item}"
    if op == "system_volume":
        value = str(target or "").strip().rstrip("%")
        return f"set system volume to {value}%", f"set system volume to {value}%"
    if op == "system_brightness":
        value = str(target or "").strip().rstrip("%")
        return f"set screen brightness to {value}%", f"set screen brightness to {value}%"
    if op == "media_key":
        label = str(target or "").replace("_", " ").strip() or "the requested media control"
        return f"send {label}", f"sent {label}"
    if op == "desktop_type_text":
        return "type the requested text in the active window", "typed the requested text in the active window"
    if op == "desktop_hotkey":
        shortcut = str(target or "").strip()
        return f"press {shortcut}", f"pressed {shortcut}"
    if op == "create_folder":
        return f"create folder {item}", f"created folder {item}"
    if op == "copy_file":
        return f"copy {item} to {dest or 'the requested destination'}", f"copied {item} to {dest or 'the requested destination'}"
    if op == "move_file":
        return f"move {item} to {dest or 'the requested destination'}", f"moved {item} to {dest or 'the requested destination'}"
    if op == "rename_file":
        return f"rename {item} to {dest or 'the requested name'}", f"renamed {item} to {dest or 'the requested name'}"
    if op == "recycle_file":
        return f"move {item} to the Recycle Bin", f"moved {item} to the Recycle Bin"
    if op == "search_files":
        return f"search for {str(target or 'the requested files').strip()}", f"searched for {str(target or 'the requested files').strip()}"
    if op == "read_file":
        return f"read {item}", f"read {item}"
    if op == "summarize_file":
        return f"summarize {item}", f"summarized {item}"
    if op == "capture_screenshot":
        return "capture a screenshot", "captured a screenshot"
    if op == "ocr_image":
        return f"extract text from {item}", f"extracted text from {item}"
    if op == "open_url":
        return f"open {item}", f"opened {item}"
    if op == "read_public_webpage":
        return f"read {item}", f"read {item}"
    humanized = op.replace("_", " ") or "complete the requested action"
    return (f"{humanized} {item}".strip(), f"{humanized} {item}".strip())


def safe_user_error(error: object, *, fallback: str = "I couldn't complete that request. The technical details were kept in VICE's local diagnostics.") -> str:
    """Remove stack traces and diagnostic payloads while retaining safe explanations."""
    raw = str(error or "").strip()
    if not raw:
        return fallback
    if "Technical detail:" in raw:
        raw = raw.split("Technical detail:", 1)[0].strip()
    if _DIAGNOSTIC_PREFIX.search(raw) or "Traceback (most recent call last)" in raw:
        return fallback
    lowered = raw.casefold()
    if any(token in lowered for token in ("timed out", "timeout expired", "deadline exceeded")):
        return "That request took too long to finish. You can try again."
    if any(token in lowered for token in ("connection refused", "could not connect", "ollama is unavailable", "failed to connect")):
        return "VICE couldn't reach the local AI service. Check that Ollama is running and try again."
    if any(token in lowered for token in ("cancelled by user", "canceled by user", "request was cancelled")):
        return "The request was cancelled. No further steps were run."
    if len(raw) <= 280 and not _DIAGNOSTIC_PREFIX.search(raw):
        return raw
    return fallback


def format_action_outcome(
    request: str,
    operation: str,
    target: object = "",
    *,
    status: str = "success",
    verified: bool = False,
    detail: object = "",
    reason: object = "",
    action: str = "",
    destination: object = "",
) -> str:
    """Build a concise response from a verified action outcome and user intent."""
    infinitive, past = describe_action(operation, target, action, destination)
    if status == "success" and verified:
        detail_text = str(detail or "").strip()
        if detail_text and (wants_detailed_response(request) or str(operation).casefold() in _CONTENT_OPERATIONS):
            return detail_text[:12000]
        return f"Done — {past}."
    if status == "cancelled":
        return "The action was cancelled before it completed."
    if status == "unverified" or (status == "success" and not verified):
        return f"I attempted to {infinitive}, but I couldn't verify that it completed."
    safe_reason = safe_user_error(reason, fallback="")
    if safe_reason:
        return f"I couldn't {infinitive}. {safe_reason}"
    return f"I couldn't {infinitive}. The action wasn't confirmed."


def format_task_plan_outcome(
    request: str,
    steps: list[dict],
    results: list[object],
    *,
    completed_count: int,
    failed_index: int | None = None,
    stopped: bool = False,
    failure_reason: object = "",
) -> str:
    """Summarize a multi-step execution without returning internal step logs."""
    total = len(steps)
    completed = max(0, min(int(completed_count), total))
    detailed = wants_detailed_response(request) or any(
        str(step.get("operation", "")).casefold() in _CONTENT_OPERATIONS
        for step in steps[:completed]
    )
    if detailed:
        sections = []
        for index, step in enumerate(steps[:completed]):
            _, past = describe_action(
                step.get("operation", ""),
                step.get("target", ""),
                step.get("action", ""),
                step.get("destination", ""),
            )
            section = f"{index + 1}. {past[:1].upper() + past[1:]}."
            result = str(results[index] or "").strip() if index < len(results) else ""
            operation = str(step.get("operation", "")).casefold()
            if result and (wants_detailed_response(request) or operation in _CONTENT_OPERATIONS):
                section += "\n" + result[:12000]
            sections.append(section)
        if failed_index is not None:
            sections.append("The next action could not be completed; the remaining steps were not run.")
        elif stopped:
            sections.append("The task was stopped; remaining steps were not run.")
        return "\n\n".join(sections) if sections else "No task steps were completed."
    if stopped:
        if completed:
            return f"Stopped after {completed} of {total} steps. The remaining steps were not run."
        return f"Stopped before any of the {total} steps ran."
    if failed_index is not None:
        step = steps[failed_index] if 0 <= failed_index < total else {}
        infinitive, _ = describe_action(
            step.get("operation", ""),
            step.get("target", ""),
            step.get("action", ""),
            step.get("destination", ""),
        )
        reason = safe_user_error(failure_reason, fallback="")
        message = f"Completed {completed} of {total} steps. I couldn't {infinitive}; the remaining steps were not run."
        return f"{message} {reason}" if reason else message
    if total == 1:
        step = steps[0]
        return format_action_outcome(
            request,
            step.get("operation", ""),
            step.get("target", ""),
            status="success",
            verified=True,
            detail=results[0] if results else "",
            action=step.get("action", ""),
            destination=step.get("destination", ""),
        )
    return f"Completed all {completed} requested steps."


def approval_prompt(kind: str, target: str = "") -> str:
    """Short voice guidance when an approval dialog needs the user's attention."""
    if kind == "open_app" and target:
        return f"Please approve opening {target} on your screen."
    return "Please review the proposed steps on your screen before I proceed."
