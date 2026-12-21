"""Risk-based confirmation rules for VICE actions.

This module never grants authority to model output. Routine actions avoid extra
confirmation only when their operation and target are grounded in the user's
current request. PolicyBroker remains mandatory for every action.
"""
import re

# Ordinary, bounded local operations are low impact when the current user
# request explicitly names the operation and target. Closing uses the normal
# application close path; any unsaved-work prompt remains owned by that app.
SAFE_DIRECT_WINDOW_ACTIONS = frozenset({
    "minimize", "maximize", "restore", "activate", "close",
})
SAFE_DIRECT_HOTKEYS = frozenset({
    "ctrl+c", "ctrl+v", "ctrl+x", "ctrl+a", "ctrl+f", "ctrl+s",
    "ctrl+z", "ctrl+y", "alt+tab", "win+d", "esc", "tab", "shift+tab",
})
_SENSITIVE_INPUT_PATTERN = re.compile(
    r"\b(?:password|passcode|otp|one[- ]time code|api key|private key|secret|"
    r"cvv|security code|ssn|social security|aadhaar|pan number|passport number|"
    r"bank account|account number|medical record|diagnosis|patient id)\b|"
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b|"
    r"(?<!\d)(?:\+?\d[\d ().-]{8,}\d)(?!\d)",
    re.IGNORECASE,
)
_SENSITIVE_INPUT_TARGET = re.compile(
    r"\b(?:chrome|edge|firefox|brave|opera|browser|gmail|outlook|mail|"
    r"whatsapp|telegram|discord|slack|messenger|teams|signal|bank|banking|"
    r"payment|paypal|checkout|terminal|powershell|command prompt|cmd|"
    r"google docs|google sheets|notion|onedrive|sharepoint|dropbox|"
    r"1password|bitwarden|lastpass|keepass)\b",
    re.IGNORECASE,
)


def contains_sensitive_input(value: str) -> bool:
    """Detect credential or personal-data patterns that generic desktop typing must not enter."""
    return bool(_SENSITIVE_INPUT_PATTERN.search(str(value or "")))

DIRECT_USER_ACTIONS = frozenset({
    "open_app", "open_application", "search_files", "read_file", "summarize_file",
    "copy_file", "move_file", "rename_file", "create_folder",
    "open_url", "browser_open_url", "browser_read_page", "read_public_webpage",
    "browser_navigate", "browser_history", "browser_close",
    "system_volume", "system_brightness", "media_key", "window_action",
    "desktop_type_text", "desktop_hotkey",
    "wifi_status", "wifi_profiles", "bluetooth_devices", "bluetooth_status",
})

# Additional approval is reserved for sensitive, destructive, externally
# consequential, privileged, or otherwise high-impact operations.
CONFIRMATION_REQUIRED = frozenset({
    "recycle_file", "capture_screenshot", "ocr_image", "ui_control_action", "ui_visual_click",
    "browser_click", "browser_type", "browser_search", "browser_allow_domain",
    "browser_session_persistence", "browser_session_clear",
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
            "close": r"\b(?:close|quit|exit|dismiss|band\s+karo)\b",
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

    if operation_name in {"desktop_type_text", "desktop_hotkey"}:
        # Desktop input is routine only when the exact local target and exact
        # input are named by the user. External/sensitive destinations, secrets,
        # ambiguous focus, and risky shortcuts stay behind approval.
        input_value = str(action or "").strip()
        if not input_value or _SENSITIVE_INPUT_PATTERN.search(raw_text) or _SENSITIVE_INPUT_PATTERN.search(input_value):
            return False
        if _SENSITIVE_INPUT_TARGET.search(value):
            return False
        if operation_name == "desktop_type_text":
            verbs = r"\b(?:type|write|enter|paste)\b"
            expected_input = " ".join(input_value.casefold().split())
        else:
            verbs = r"\b(?:press|use|send|hit)\b"
            shortcut = re.sub(r"\s+", "", input_value.casefold())
            if shortcut not in SAFE_DIRECT_HOTKEYS:
                return False
            expected_input = shortcut
        target_values = {value}
        target_tokens = re.findall(r"[a-z0-9]+", value)
        if target_tokens:
            target_values.add(target_tokens[-1])
        if len(target_tokens) >= 2:
            target_values.add(" ".join(target_tokens[-2:]))
        if "visual studio code" in value:
            target_values.update({"vs code", "vscode", "visual studio code"})
        if "google chrome" in value:
            target_values.add("chrome")
        if "microsoft edge" in value:
            target_values.add("edge")
        if "file explorer" in value:
            target_values.add("explorer")
        target_patterns = [
            re.compile(r"(?<![a-z0-9])" + re.escape(candidate) + r"(?![a-z0-9])", re.I)
            for candidate in target_values if candidate
        ]
        for clause in clauses:
            if explanatory_or_negative.search(clause):
                continue
            normalized = " ".join(normalize_action_verb(clause).casefold().split())
            if not re.search(verbs, normalized, re.I):
                continue
            if not any(pattern.search(normalized) for pattern in target_patterns):
                continue
            if operation_name == "desktop_type_text":
                if expected_input and expected_input in normalized:
                    return True
            else:
                compact_clause = re.sub(r"\s+", "", normalized)
                if expected_input and expected_input in compact_clause:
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

    operation_verbs = {
        "search_files": r"\b(?:find|search(?:\s+for)?|locate)\b",
        "read_file": r"\bread\b",
        "summarize_file": r"\b(?:summari[sz]e|analy[sz]e|read)\b",
        "copy_file": r"\b(?:copy|duplicate)\b",
        "move_file": r"\b(?:move|transfer)\b",
        "rename_file": r"\brename\b",
        "create_folder": r"\b(?:create|make)\b",
        "open_url": r"\b(?:open|visit|go to|navigate to)\b",
        "browser_open_url": r"\b(?:open|visit|go to|navigate to)\b",
        "browser_navigate": r"\b(?:open|visit|go to|navigate to|reload|refresh)\b",
        "read_public_webpage": r"\b(?:read|fetch)\b",
        "browser_read_page": r"\b(?:read|fetch)\b",
        "browser_history": r"\b(?:back|forward|reload|refresh)\b",
        "browser_close": r"\b(?:close|exit)\b",
        "system_volume": r"\b(?:volume|mute|unmute)\b",
        "system_brightness": r"\bbrightness\b",
        "wifi_status": r"\b(?:activate|show|check|what|tell)\b",
        "wifi_profiles": r"\b(?:list|show|view)\b",
        "bluetooth_devices": r"\b(?:activate|list|show|view)\b",
        "bluetooth_status": r"\b(?:show|check|what|tell)\b",
    }
    if operation_name == "media_key":
        action_name = value.rsplit(" ", 1)[-1].replace("-", "_")
        media_verbs = {
            "play_pause": r"\b(?:play|pause|resume|toggle)\b",
            "next_track": r"\b(?:next|skip)\b",
            "previous_track": r"\b(?:previous|prev)\b",
            "stop_media": r"\bstop\b",
            "volume_mute": r"\b(?:mute|unmute)\b",
            "volume_down": r"\b(?:volume down|lower volume)\b",
            "volume_up": r"\b(?:volume up|raise volume)\b",
        }
        verbs = media_verbs.get(action_name)
        target_required = False
    else:
        verbs = operation_verbs.get(operation_name)
        target_required = operation_name not in {
            "browser_history", "browser_close", "wifi_status", "wifi_profiles",
            "bluetooth_devices", "bluetooth_status",
        }
    if not verbs:
        return False

    target_values = {value}
    if operation_name in {
        "copy_file", "move_file", "rename_file", "create_folder", "read_file",
        "summarize_file",
    }:
        basename = re.split(r"[\\/]", value)[-1]
        if basename:
            target_values.add(basename)
            stem = re.sub(r"\.[^.]+$", "", basename)
            if stem:
                target_values.add(stem)
    elif operation_name in {"open_url", "browser_open_url", "browser_navigate"}:
        host = re.search(r"(?:https?://)?([^/\s]+)", value, re.I)
        if host:
            target_values.add(host.group(1).lower().removeprefix("www."))
    elif operation_name in {"system_volume", "system_brightness"}:
        amount = re.search(r"\b(\d{1,3})\s*%?\b", value)
        if amount:
            target_values.add(amount.group(1))
    elif operation_name == "browser_close":
        target_values.add("browser")

    target_patterns = [
        re.compile(r"(?<![a-z0-9])" + re.escape(candidate) + r"(?![a-z0-9])", re.I)
        for candidate in target_values if candidate
    ]
    for clause in clauses:
        if explanatory_or_negative.search(clause):
            continue
        text = " ".join(normalize_action_verb(clause).casefold().split())
        if not re.search(verbs, text, re.I):
            continue
        if not target_required:
            if operation_name in {"system_volume", "system_brightness"}:
                amount = re.search(r"\b(\d{1,3})\s*%?\b", value)
                if amount and re.search(r"(?<!\d)" + re.escape(amount.group(1)) + r"(?!\d)", text):
                    return True
                if operation_name == "system_volume":
                    if amount and amount.group(1) == "0" and re.search(r"\bmute\b", text):
                        return True
                    if amount and amount.group(1) == "100" and re.search(r"\bunmute\b", text):
                        return True
                continue
            return True
        if any(pattern.search(text) for pattern in target_patterns):
            if operation_name in {"copy_file", "move_file", "rename_file"}:
                destination = str(action or "").strip()
                if not destination:
                    continue
                destination_name = re.split(r"[\\/]", destination)[-1]
                destination_stem = re.sub(r"\.[^.]+$", "", destination_name)
                destination_candidates = {destination, destination_name, destination_stem}
                destination_patterns = [
                    re.compile(r"(?<![a-z0-9])" + re.escape(candidate.casefold()) + r"(?![a-z0-9])", re.I)
                    for candidate in destination_candidates if candidate
                ]
                if not any(pattern.search(text) for pattern in destination_patterns):
                    continue
            if operation_name in {"system_volume", "system_brightness"}:
                amount = re.search(r"\b(\d{1,3})\s*%?\b", value)
                if amount and not re.search(r"(?<!\d)" + re.escape(amount.group(1)) + r"(?!\d)", text):
                    continue
            return True
    return False


def requires_confirmation(
    operation: str, *, explicitly_requested: bool = False, action: str = ""
) -> bool:
    """Require approval for sensitive actions, not ordinary explicit PC operations."""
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
        "ui_control_action": "This interacts with a specific desktop control and may change application state.",
        "ui_visual_click": "This captures the approved window client area in memory and clicks a unique OCR-identified target locally.",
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


# Explicit routine operations can be grouped without a confirmation dialog.
# The UI still checks each step's provenance; this set never authorizes inference.
LOW_RISK_PLAN_OPERATIONS = frozenset({
    "open_app", "search_files", "read_file", "summarize_file",
    "copy_file", "move_file", "rename_file", "create_folder",
    "open_url", "read_public_webpage", "window_action",
    "system_volume", "system_brightness", "media_key",
    "wifi_status", "wifi_profiles", "bluetooth_devices", "bluetooth_status",
})


def task_plan_requires_per_step_approval(operations) -> bool:
    values = [str(item or "").strip().lower() for item in (operations or ())]
    return not values or any(item not in LOW_RISK_PLAN_OPERATIONS for item in values)
