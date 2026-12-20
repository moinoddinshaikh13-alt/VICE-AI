"""Conservative retry guidance for interrupted VICE workflows.

This module never executes, approves, or automatically retries an action.
It classifies whether a fresh user request can safely repeat an operation or
whether the current desktop/filesystem state must be inspected first.
"""

READ_ONLY_REPEATABLE_OPERATIONS = frozenset({
    "search_files",
    "read_file",
    "read_public_webpage",
})

STATE_CHANGING_OPERATIONS = frozenset({
    "copy_file",
    "move_file",
    "rename_file",
    "create_folder",
    "recycle_file",
    "system_volume",
    "system_brightness",
    "window_action",
})

NON_IDEMPOTENT_OPERATIONS = frozenset({
    "open_app",
    "open_application",
    "open_url",
    "browser_open_url",
    "browser_navigate",
    "browser_click",
    "browser_type",
    "browser_search",
    "browser_history",
    "desktop_type_text",
    "desktop_hotkey",
    "ui_control_action",
    "ui_visual_click",
})


def recovery_guidance(operation):
    """Return safe, user-facing guidance without authorizing a retry.

    Read-only operations may be requested again, but they are evaluated against
    current data and must pass through the normal approval path. Mutating or
    non-idempotent operations require manual state inspection before a new
    request. Unknown operations fail closed.
    """
    name = str(operation or "").strip().lower()
    if not name or len(name) > 60:
        name = "unknown"

    if name in READ_ONLY_REPEATABLE_OPERATIONS:
        return {
            "category": "read_only_repeatable",
            "automatic_retry_allowed": False,
            "requires_state_inspection": False,
            "requires_fresh_request": True,
            "message": (
                f"{name} is read-only. If you still need it, issue a fresh request; "
                "VICE will use current data and follow its normal approval rules."
            ),
        }

    if name in STATE_CHANGING_OPERATIONS:
        return {
            "category": "inspect_before_repeat",
            "automatic_retry_allowed": False,
            "requires_state_inspection": True,
            "requires_fresh_request": True,
            "message": (
                f"{name} can change local state. Inspect the current source, destination, "
                "or setting first. If the intended result is already present, do not repeat it; "
                "otherwise issue a fresh request for a new approval."
            ),
        }

    if name in NON_IDEMPOTENT_OPERATIONS:
        return {
            "category": "non_idempotent_manual_review",
            "automatic_retry_allowed": False,
            "requires_state_inspection": True,
            "requires_fresh_request": True,
            "message": (
                f"{name} is not safe to repeat blindly. Inspect the affected application, "
                "page, or focused window first, then issue a fresh request if still required."
            ),
        }

    return {
        "category": "unknown_manual_review",
        "automatic_retry_allowed": False,
        "requires_state_inspection": True,
        "requires_fresh_request": True,
        "message": (
            f"{name} has no approved retry classification. Inspect the result manually; "
            "VICE will not replay or retry this action."
        ),
    }
