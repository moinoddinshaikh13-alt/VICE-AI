"""Conservative recovery assessment for interrupted VICE workflows.

This module never executes or retries an old action. It classifies recorded
checkpoints so the user can decide what to inspect before issuing a fresh task.
"""

from collections import Counter


_COMPLETED = {"completed"}
_FAILED = {"failed", "rejected", "cancelled", "verification_failed"}
_UNCERTAIN = {"proposed", "approved", "uncertain"}


def assess_workflow_recovery(task):
    """Return a bounded, deterministic recovery summary for a stored workflow."""
    if not isinstance(task, dict) or not task.get("id"):
        raise ValueError("A stored workflow with an ID is required.")

    steps = task.get("steps", [])
    if not isinstance(steps, list):
        raise ValueError("Workflow steps must be a list.")

    counts = Counter()
    completed = []
    failed = []
    uncertain = []
    unknown = []

    for step in steps:
        if not isinstance(step, dict):
            raise ValueError("Workflow contains a malformed step.")
        status = str(step.get("status", "")).lower()
        counts[status or "unknown"] += 1
        summary = {
            "id": step.get("id"),
            "operation": str(step.get("operation", "unknown"))[:60],
            "target": str(step.get("target", ""))[:500],
            "status": status or "unknown",
        }
        if status in _COMPLETED:
            completed.append(summary)
        elif status in _FAILED:
            failed.append(summary)
        elif status in _UNCERTAIN:
            uncertain.append(summary)
        else:
            unknown.append(summary)

    run_status = str(task.get("status", "unknown")).lower()
    if run_status == "completed":
        disposition = "already_completed"
    elif uncertain or unknown:
        disposition = "inspect_before_retry"
    elif failed or run_status in {"failed", "cancelled", "needs_attention", "running"}:
        disposition = "fresh_request_required"
    else:
        disposition = "no_recorded_actions"

    return {
        "workflow_id": int(task["id"]),
        "workflow_status": run_status,
        "disposition": disposition,
        "counts": dict(counts),
        "completed": completed,
        "failed": failed,
        "uncertain": uncertain,
        "unknown": unknown,
        "automatic_retry_allowed": False,
    }
