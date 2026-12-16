"""Risk-based confirmation rules for VICE actions.

This module never grants authority to model output. A low-impact operation can
skip a second dialog only when its operation and target are visibly grounded in
the user's own current request. PolicyBroker remains mandatory for every action.
"""
import re

# Explicit risk tiers for known operations. Low-risk actions still skip the
# confirmation dialog only when the exact target is grounded in direct user
# intent. Unknown operations default to high risk and require confirmation.
LOW_RISK_ACTIONS = frozenset({
    "open_app", "open_application", "search_files", "read_file",
    "browser_open_url", "browser_read_page", "window_action",
    # Reversible local controls; direct target-bound intent is still required.
    "system_volume", "system_brightness", "close_window",
})

HIGH_RISK_ACTIONS = frozenset({
    "copy_file", "move_file", "rename_file", "recycle_file", "create_folder",
    "desktop_type_text", "desktop_hotkey",
    "browser_navigate", "browser_click", "browser_type",
    "browser_search", "browser_history", "browser_allow_domain",
    "browser_session_persistence", "browser_close",
    "browser_join_meeting", "enable_camera", "enable_microphone", "share_screen",
    "send_email", "send_message", "submit_form", "make_payment",
    "install_software", "delete_file", "browser_download", "browser_upload",
})

ACTION_RISK_LEVELS = {
    **{name: "low" for name in LOW_RISK_ACTIONS},
    **{name: "high" for name in HIGH_RISK_ACTIONS},
}

# Backwards-compatible names used by existing callers and tests.
DIRECT_USER_ACTIONS = LOW_RISK_ACTIONS
CONFIRMATION_REQUIRED = HIGH_RISK_ACTIONS


def is_explicitly_requested(request: str, operation: str, target: str) -> bool:
    """Check direct user text, not model reasoning or page/document content."""
    text = " ".join(str(request or "").casefold().split())
    value = " ".join(str(target or "").casefold().split())
    if not text or not value or len(value) > 2048:
        return False
    if re.search(r"\b(?:don't|do not|never|how do i|how to|what is|explain)\b", text):
        return False
    verbs = {
        "open_app": r"\b(?:open|launch|start)\b",
        "open_application": r"\b(?:open|launch|start)\b",
        "search_files": r"\b(?:find|search(?:\s+for)?|locate)\b",
        "read_file": r"\bread\b",
        "open_url": r"\b(?:open|visit|go to|navigate to)\b",
        "browser_open_url": r"\b(?:open|visit|go to|navigate to)\b",
        "read_public_webpage": r"\b(?:read|fetch)\b",
        "browser_read_page": r"\b(?:read|fetch)\b",
        # Window actions supported by PolicyBroker are reversible; exact target
        # matching below still requires the user to name the intended window.
        "window_action": r"\b(?:minimi[sz]e|restore|maximi[sz]e|activate|focus|switch to)\b",
        "close_window": r"\b(?:close|quit|exit)\b",
    }.get(str(operation or "").strip().lower())
    if not verbs:
        return False
    target_pattern = re.compile(r"(?<![a-z0-9])" + re.escape(value) + r"(?![a-z0-9])")
    # The planner may normalize a user's short app alias to its full inventory
    # label (for example, "Explorer" -> "File Explorer"). Preserve provenance
    # for that uniquely resolved app without granting authority to other targets.
    app_alias_pattern = None
    if str(operation or "").strip().lower() in {"open_app", "open_application"}:
        target_tokens = re.findall(r"[a-z0-9]+", value)
        if len(target_tokens) >= 2:
            suffix = " ".join(target_tokens[-(2 if len(target_tokens) >= 3 else 1):])
            app_alias_pattern = re.compile(
                r"(?<![a-z0-9])" + re.escape(suffix) + r"(?![a-z0-9])"
            )
    clauses = re.split(r"\s+(?:and then|then|and)\s+|[,;]\s*", text)
    for clause in clauses:
        if (target_pattern.search(clause) or (app_alias_pattern and app_alias_pattern.search(clause))) and re.search(verbs, clause):
            if not re.search(r"\b(?:don't|do not|never)\b", clause):
                return True
    return False


def requires_confirmation(operation: str, *, explicitly_requested: bool = False) -> bool:
    """Require confirmation unless a known low-risk action was directly requested."""
    name = str(operation or "").strip().lower()
    risk = ACTION_RISK_LEVELS.get(name, "high")
    return not (explicitly_requested and risk == "low")


def confirmation_reason(operation: str) -> str:
    reasons = {
        "copy_file": "This creates a copy of an existing file.",
        "move_file": "This moves an existing file to another location.",
        "rename_file": "This changes an existing file name.",
        "recycle_file": "This moves a file to the Recycle Bin.",
        "create_folder": "This changes the filesystem.",
        "desktop_type_text": "This types into the currently focused application.",
        "desktop_hotkey": "This sends a keyboard shortcut to another application.",
        "browser_navigate": "This loads an external page in VICE's isolated browser session.",
        "browser_click": "A page control may trigger an external or state-changing action.",
        "browser_type": "This enters text into a website field.",
        "browser_search": "This submits a search request to an external website.",
        "browser_history": "This changes the page or session navigation state.",
        "browser_allow_domain": "This expands the isolated browser session's allowed website scope.",
        "browser_session_persistence": "This changes whether the isolated browser session retains local state.",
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
        "window_action": "This changes the state or focus of an exact desktop window.",
        "close_window": "This asks the exact application window to close; the application may present an unsaved-work prompt.",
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
