"""Consistent, reason-coded feedback for VICE action failures."""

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
