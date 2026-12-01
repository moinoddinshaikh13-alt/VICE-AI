"""Risk-based confirmation rules for explicitly requested VICE actions.

This module classifies actions only after VICE has parsed a direct user request.
It does not authorize actions by itself; PolicyBroker still validates, expires,
and consumes every action proposal, and Emergency Stop remains authoritative.
"""

# These operations are low-impact when they are the direct subject of the
# user's request. They may execute without a second confirmation dialog.
DIRECT_USER_ACTIONS = frozenset({
    "open_application",
    "open_url",
    "read_public_webpage",
    "browser_read_page",
    "search_files",
    "read_file",
    "desktop_type_text",
    "desktop_hotkey",
    "create_folder",
    # Browser actions that are safe by construction: navigation to a user-
    # requested URL, inspected non-sensitive links/buttons, non-sensitive
    # field entry without submission, and verified public search forms.
    "browser_navigate",
    "browser_click",
    "browser_type",
    "browser_search",
})

# These operations change or remove existing user data and must keep an
# explicit confirmation checkpoint.
CONFIRMATION_REQUIRED = frozenset({
    "copy_file",
    "move_file",
    "rename_file",
    "recycle_file",
    # Sensitive operations reserved for future computer-use integrations.
    "browser_join_meeting",
    "enable_camera",
    "enable_microphone",
    "share_screen",
    "send_email",
    "send_message",
    "submit_form",
    "make_payment",
    "install_software",
    "delete_file",
})


def requires_confirmation(operation: str, *, explicitly_requested: bool = True) -> bool:
    """Return whether an action needs a separate user confirmation.

    A model-generated action that is not grounded in an explicit user request
    is never treated as pre-authorized. Unknown operations default to asking.
    """
    name = str(operation or "").strip().lower()
    if not explicitly_requested:
        return True
    if name in DIRECT_USER_ACTIONS:
        return False
    if name in CONFIRMATION_REQUIRED:
        return True
    return True


def confirmation_reason(operation: str) -> str:
    """Human-readable reason for retaining a confirmation checkpoint."""
    name = str(operation or "").strip().lower()
    reasons = {
        "copy_file": "This creates a copy of an existing file.",
        "move_file": "This moves an existing file to another location.",
        "rename_file": "This changes an existing file name.",
        "recycle_file": "This removes a file from its current location.",
        "browser_join_meeting": "Joining a meeting is an external interaction.",
        "enable_camera": "This gives the meeting access to your camera.",
        "enable_microphone": "This gives the meeting access to your microphone.",
        "share_screen": "This exposes your screen to other people.",
        "send_email": "This sends a message to another person.",
        "send_message": "This sends a message to another person.",
        "submit_form": "This submits information to an external service.",
        "make_payment": "This initiates a financial transaction.",
        "install_software": "This changes the software installed on your device.",
        "delete_file": "This deletes user data.",
    }
    return reasons.get(name, "This action needs an additional safety check.")
