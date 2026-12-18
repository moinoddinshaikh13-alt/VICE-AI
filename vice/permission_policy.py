"""Risk-based confirmation rules for VICE actions.

This module never grants authority to model output. A low-impact operation can
skip a second dialog only when its operation and target are visibly grounded in
the user's own current request. PolicyBroker remains mandatory for every action.
"""
import re

DIRECT_USER_ACTIONS = frozenset({
    "open_app", "open_application", "search_files", "read_file",
    "browser_open_url", "browser_read_page", "window_action",
})

# These window-state changes are low impact. Closing a window can discard
# unsaved work, so it always remains behind an explicit confirmation.
SAFE_DIRECT_WINDOW_ACTIONS = frozenset({"minimize", "maximize", "restore", "activate"})

CONFIRMATION_REQUIRED = frozenset({
    "copy_file", "move_file", "rename_file", "recycle_file", "create_folder", "capture_screenshot", "ocr_image",
    "desktop_type_text", "desktop_hotkey", "system_volume", "system_brightness",
    "media_key", "browser_navigate", "browser_click", "browser_type",
    "browser_search", "browser_history", "browser_allow_domain",
    "browser_session_persistence", "browser_session_clear", "browser_close",
    "browser_join_meeting", "enable_camera", "enable_microphone", "share_screen",
    "send_email", "send_message", "submit_form", "make_payment",
    "install_software", "delete_file", "browser_download", "browser_upload",
})


def _request_clauses(request: str) -> list[str]:
    """Split independent user-request clauses without splitting ordinary targets."""
    raw = str(request or "").strip()
    if not raw:
        return []
    separator = re.compile(
        r"\s*(?:;|\n|\b(?:and\s+then|then|but|however)\b|"
        r",(?=\s*(?:don't|do not|never|open|launch|start|close|find|search|read|visit|go to|set|please|hey|bro|yo)\b)|"
        r"\band(?=\s*(?:open|launch|start|close|find|search|read|visit|go to|set)\b))\s*",
        re.I,
    )
    return [part.strip() for part in separator.split(raw) if part.strip()]


def is_explicitly_requested(request: str, operation: str, target: str, *, action: str = "") -> bool:
    """Check each direct user clause, never borrowing permission across clauses."""
    raw_text = str(request or "")
    value = " ".join(str(target or "").casefold().split())
    if not raw_text.strip() or not value or len(value) > 2048:
        return False

    explanatory_or_negative = re.compile(
        r"\b(?:don't|do not|never|how do i|how to|what is|explain)\b",
        re.I,
    )
    operation_name = str(operation or "").strip().lower()
    clauses = _request_clauses(raw_text)
    try:
        from .task_planner import normalize_action_verb
    except Exception:
        normalize_action_verb = lambda value: str(value or "")

    if operation_name == "window_action":
        requested_action = str(action or "").strip().lower()
        if requested_action not in SAFE_DIRECT_WINDOW_ACTIONS:
            return False
        action_verbs = {
            "minimize": r"\bminimi[sz]e\b",
            "maximize": r"\bmaximi[sz]e\b",
            "restore": r"\b(?:restore|unminimize|show|bring back)\b",
            "activate": r"\b(?:activate|focus|switch to|bring up)\b",
        }
        window_verbs = re.compile(action_verbs[requested_action], re.I)
        target_values = {value}
        target_tokens = re.findall(r"[a-z0-9]+", value)
        # A window title is not always formatted as "<document> - <app>".
        # Match the first title token and final app suffix, not arbitrary
        # words in the middle of a document title.
        if target_tokens and len(target_tokens[0]) >= 3:
            target_values.add(target_tokens[0])
        if target_tokens and len(target_tokens[-1]) >= 3:
            target_values.add(target_tokens[-1])
        if len(target_tokens) >= 2:
            target_values.add(" ".join(target_tokens[-2:]))
        target_patterns = [
            re.compile(r"(?<![a-z0-9])" + re.escape(candidate) + r"(?![a-z0-9])", re.I)
            for candidate in target_values if candidate
        ]
        for clause in clauses:
            if explanatory_or_negative.search(clause):
                continue
            text = " ".join(normalize_action_verb(clause).casefold().split())
            if window_verbs.search(text) and any(pattern.search(text) for pattern in target_patterns):
                return True
        return False

    if operation_name in {"open_app", "open_application"}:
        try:
            from .task_planner import resolve_explicit_app_launch
        except Exception:
            return False
        for clause in clauses:
            if explanatory_or_negative.search(clause):
                continue
            try:
                resolved = resolve_explicit_app_launch(clause, [target])
            except Exception:
                continue
            if resolved and resolved.casefold() == value:
                return True
        return False

    verbs = {
        "search_files": r"\b(?:find|search(?:\s+for)?|locate)\b",
        "read_file": r"\bread\b",
        "open_url": r"\b(?:open|visit|go to|navigate to)\b",
        "browser_open_url": r"\b(?:open|visit|go to|navigate to)\b",
        "read_public_webpage": r"\b(?:read|fetch)\b",
        "browser_read_page": r"\b(?:read|fetch)\b",
    }.get(operation_name)
    if not verbs:
        return False

    target_pattern = re.compile(
        r"(?<![a-z0-9])" + re.escape(value) + r"(?![a-z0-9])",
        re.I,
    )
    for clause in clauses:
        if explanatory_or_negative.search(clause):
            continue
        text = " ".join(normalize_action_verb(clause).casefold().split())
        if target_pattern.search(text) and re.search(verbs, text, re.I):
            return True
    return False


def requires_confirmation(
    operation: str, *, explicitly_requested: bool = False, action: str = ""
) -> bool:
    """Skip only the second dialog for explicitly requested low-impact actions."""
    name = str(operation or "").strip().lower()
    if name == "window_action":
        requested_action = str(action or "").strip().lower()
        return not (
            explicitly_requested
            and requested_action in SAFE_DIRECT_WINDOW_ACTIONS
        )
    return not (explicitly_requested and name in DIRECT_USER_ACTIONS)


def requires_confirmation_for_request(
    request: str, operation: str, target: str, *, action: str = ""
) -> bool:
    """Apply shared provenance and risk rules to one UI action request."""
    explicit = is_explicitly_requested(request, operation, target, action=action)
    return requires_confirmation(operation, explicitly_requested=explicit, action=action)


def confirmation_reason(operation: str, *, action: str = "") -> str:
    if str(operation or "").strip().lower() == "window_action" and str(action or "").strip().lower() == "close":
        return (
            "Closing this window may interrupt work or trigger an unsaved-changes prompt. "
            "VICE sends a normal close request and does not force-terminate the application."
        )
    reasons = {
        "copy_file": "This creates a copy of an existing file.",
        "move_file": "This moves an existing file to another location.",
        "rename_file": "This changes an existing file name.",
        "recycle_file": "This moves a file to the Recycle Bin.",
        "create_folder": "This changes the filesystem.",
        "capture_screenshot": "This captures the current desktop and writes a new local image file.",
        "ocr_image": "This reads text from the selected local image using the local OCR engine.",
        "desktop_type_text": "This types into the currently focused application.",
        "desktop_hotkey": "This sends a keyboard shortcut to another application.",
        "browser_navigate": "This loads an external page in VICE's isolated browser session.",
        "browser_click": "A page control may trigger an external or state-changing action.",
        "browser_type": "This enters text into a website field.",
        "browser_search": "This submits a search request to an external website.",
        "browser_history": "This changes the page or session navigation state.",
        "browser_allow_domain": "This expands the isolated browser session's allowed website scope.",
        "browser_session_persistence": "This changes whether the isolated browser session retains local state.",
        "browser_session_clear": "This permanently deletes stored cookies and site data from VICE's isolated browser profile.",
        "browser_close": "This closes the isolated browser session and its current page state.",
        "browser_join_meeting": "This joins an external meeting and may expose audio/video presence.",
        "enable_camera": "This grants an application access to the camera hardware.",
        "enable_microphone": "This grants an application access to the microphone hardware.",
        "share_screen": "This exposes the selected display content to another participant or service.",
        "browser_download": "This writes content from an external website to local storage.",
        "browser_upload": "This sends a local file to an external website.",
        "open_application": "This launches a local application and may expose its local data.",
        "open_url": "This opens an external website in the default browser.",
        "browser_open_url": "This opens an external website in VICE's isolated browser session.",
        "browser_read_page": "This retrieves readable text from an external public webpage.",
        "system_volume": "This changes the Windows master audio output level.",
        "system_brightness": "This changes the primary display brightness.",
        "media_key": "This sends a Windows media key that can change playback or audio output.",
        "window_action": "This changes the state or focus of an exact desktop window.",
        "desktop_type_text": "This types text into the currently identified application window.",
        "desktop_hotkey": "This sends a keyboard shortcut to the currently identified application window.",
        "send_email": "This sends a message to another person.",
        "send_message": "This sends a message to another person.",
        "submit_form": "This submits information to an external service.",
        "make_payment": "This initiates a financial transaction.",
        "install_software": "This changes the software installed on the device.",
        "delete_file": "This deletes user data.",
    }
    return reasons.get(str(operation or "").strip().lower(),
                       "This action needs an additional safety check.")


# Low-impact, non-mutating steps can be approved together as one coherent plan.
# Any mutation, desktop input, external submission, or unknown operation stays
# on the per-step confirmation path.
LOW_RISK_PLAN_OPERATIONS = frozenset({
    "open_app", "search_files", "read_file", "summarize_file",
    "open_url", "read_public_webpage",
})


def task_plan_requires_per_step_approval(operations) -> bool:
    values = [str(item or "").strip().lower() for item in (operations or ())]
    return not values or any(item not in LOW_RISK_PLAN_OPERATIONS for item in values)
