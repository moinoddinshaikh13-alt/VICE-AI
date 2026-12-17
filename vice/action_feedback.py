"""Consistent, reason-coded feedback for VICE action failures."""

import json

_FAILURES = {
    "emergency_stop": (
        "Emergency Stop is active.",
        "Press Resume in VICE before requesting another action.",
    ),
    "confirmation_required": (
        "VICE needs your explicit confirmation before this action can run.",
        "Review the exact target and approve the action in VICE.",
    ),
    "not_understood": (
        "VICE could not understand the requested computer action.",
        "Restate the operation and name the exact target.",
    ),
    "target_not_found": (
        "VICE could not find a unique matching target.",
        "Use the application's or file's exact displayed name.",
    ),
    "policy_blocked": (
        "VICE blocked the action because it did not pass the safety policy.",
        "Review the target and permissions, then submit a new request.",
    ),
    "preparation_failed": (
        "VICE could not prepare a safe action plan.",
        "No action was executed; clarify the target and try again.",
    ),
    "execution_failed": (
        "VICE could not complete the approved action.",
        "Completion has not been confirmed; inspect the target before retrying.",
    ),
    "verification_failed": (
        "VICE could not verify that the requested action completed.",
        "Check the target's current state before asking VICE to try again.",
    ),
    "unsupported": (
        "That operation is not currently supported by VICE.",
        "Ask for a supported operation or use the relevant VICE page.",
    ),
    "local_report_failed": (
        "VICE could not retrieve the requested local system information.",
        "Check that the relevant Windows service or permission is available.",
    ),
    "reminder_failed": (
        "VICE could not save the reminder.",
        "Check the date and time, then try again.",
    ),
    "workflow_failed": (
        "VICE could not complete the requested workflow operation.",
        "Check the workflow and scheduler status; no successful completion is confirmed.",
    ),
    "summary_failed": (
        "VICE could not update the conversation summary.",
        "Your existing conversation history is unchanged; check local storage and try again.",
    ),
}


def build_action_failure(reason_code, *, detail="", suggestion=None):
    """Build a concise, consistent failure message without implying success."""
    code = str(reason_code or "").strip().casefold()
    heading, default_suggestion = _FAILURES.get(
        code, _FAILURES["execution_failed"]
    )
    parts = [heading]
    safe_detail = str(detail or "").strip()
    if safe_detail:
        parts.append(safe_detail[:500])
    next_step = str(suggestion or default_suggestion).strip()
    if next_step:
        parts.append(next_step[:300])
    return " ".join(parts)


# These descriptions are presentation-only. They are built from the exact
# operation/target already approved by the broker; they never choose or execute
# an operation and never expose proposal IDs, inventory data or executor logs.
_PROGRESS_VERBS = {
    "open_app": ("open", "opened"),
    "open_application": ("open", "opened"),
    "close_app": ("close", "closed"),
    "close_window": ("close", "closed"),
    "minimize_window": ("minimize", "minimized"),
    "maximize_window": ("maximize", "maximized"),
    "restore_window": ("restore", "restored"),
    "focus_window": ("switch to", "switched to"),
    "activate_window": ("switch to", "switched to"),
    "open_url": ("open", "opened"),
    "search_files": ("search for", "searched for"),
    "read_file": ("read", "read"),
    "summarize_file": ("summarize", "summarized"),
    "copy_file": ("copy", "copied"),
    "move_file": ("move", "moved"),
    "rename_file": ("rename", "renamed"),
    "recycle_file": ("move to the Recycle Bin", "moved to the Recycle Bin"),
    "create_folder": ("create", "created"),
}


def _describe_plan_step(item, *, past=False):
    if not isinstance(item, dict):
        return ""
    operation = str(item.get("operation") or "").strip().casefold()
    verbs = _PROGRESS_VERBS.get(operation)
    target = str(item.get("target") or "").strip()
    if not verbs or not target or len(target) > 180:
        return ""
    return f"{verbs[1 if past else 0]} {target}"


def build_action_progress(action_note, *, user_request=""):
    """Create concise user-facing progress from a broker-owned control result."""
    note = str(action_note or "")
    if note.startswith("APP_LAUNCH:"):
        target = note.split(":", 1)[1].strip()
        if target and len(target) <= 180:
            return f"Opening {target}."
        return "I'm preparing the application you requested."
    if not note.startswith("TASK_PLAN:"):
        return None
    try:
        plan = json.loads(note.split(":", 1)[1])
    except (TypeError, ValueError):
        return "I have the requested steps ready for review."
    if not isinstance(plan, list) or not plan or any(not isinstance(item, dict) for item in plan):
        return "I have the requested steps ready for review."
    descriptions = [_describe_plan_step(item) for item in plan]
    if any(not value for value in descriptions):
        return "I have the requested steps ready for review."
    if len(descriptions) == 1:
        return f"I'll {descriptions[0]}."
    if len(descriptions) == 2:
        return f"I'll {descriptions[0]} and then {descriptions[1]}."
    return f"I'll carry out the {len(descriptions)} requested steps in order."


def build_task_plan_outcome(plan, result):
    """Summarize verified routine steps; preserve failures and useful data results."""
    if not isinstance(plan, list) or not plan:
        return None
    raw = str(result or "").strip()
    if not raw:
        return None
    lowered = raw.casefold()
    if any(token in lowered for token in (
        "could not complete", "emergency stop", "cancelled", "cancellation",
        "not confirmed", "not executed", "failed", "error:",
    )):
        return None
    # File contents and search results are the requested deliverable, not
    # implementation noise. Keep them intact rather than replacing with "Done".
    if any(str(item.get("operation") or "").casefold() in {
        "read_file", "search_files", "summarize_file"
    } for item in plan if isinstance(item, dict)):
        return None
    completed = [line for line in raw.splitlines() if line.startswith("Step ") and ": " in line]
    if len(completed) != len(plan):
        return None
    descriptions = [_describe_plan_step(item, past=True) for item in plan]
    if any(not value for value in descriptions):
        return None
    if len(descriptions) == 1:
        return f"Done — {descriptions[0]}."
    if len(descriptions) == 2:
        return f"Done — {descriptions[0]}, then {descriptions[1]}."
    return f"Done — all {len(descriptions)} requested steps are complete."
