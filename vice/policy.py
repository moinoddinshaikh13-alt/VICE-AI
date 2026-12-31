from dataclasses import dataclass
from hashlib import sha256
from time import monotonic
from uuid import uuid4
from pathlib import Path
import re
import json
from . import database
from .cancellation import EmergencyStopCoordinator

READABLE_EXTENSIONS = {
    ".txt", ".md", ".csv", ".json", ".log", ".py", ".html", ".htm",
    ".xml", ".yaml", ".yml", ".pdf", ".docx", ".xlsx"
}
MAX_READ_BYTES = 10_000_000
MAX_TEXT_CHARS = 80_000

@dataclass(frozen=True)
class ActionProposal:
    action_id: str
    operation: str
    target: str
    parameters: tuple
    fingerprint: str
    expires_at: float
    generation: int = 0
    identity: str = ""
    launch_mode: str = "default"
    working_directory: str = ""

def _fingerprint(operation, target, parameters, identity="", launch_mode="default", working_directory=""):
    canonical = json.dumps(
        {"operation": operation, "target": target, "parameters": list(parameters), "identity": str(identity or ""), "launch_mode": str(launch_mode or "default"), "working_directory": str(working_directory or "")},
        sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return sha256(canonical).hexdigest()

def _resolve_allowed(path_text, roots, must_exist=True):
    raw = Path(path_text).expanduser()
    if raw.is_symlink():
        raise PermissionError("Symbolic-link files are not allowed.")
    try:
        resolved = raw.resolve(strict=must_exist)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"Path cannot be resolved: {path_text}") from exc
    allowed = []
    for root in roots:
        try:
            allowed.append(Path(root).expanduser().resolve(strict=True))
        except (OSError, RuntimeError):
            continue
    if not any(resolved == base or base in resolved.parents for base in allowed):
        raise PermissionError("Path is outside Vice's configured search roots.")
    return resolved

class PolicyBroker:
    """In-process policy gate. Approvals are one-use, short-lived and action-bound."""
    def __init__(self, approval_ttl_seconds=60, *, coordinator=None):
        if approval_ttl_seconds <= 0:
            raise ValueError("Approval lifetime must be positive.")
        self.coordinator = coordinator or EmergencyStopCoordinator()
        self.approval_ttl_seconds = approval_ttl_seconds
        self._pending = {}

    @property
    def emergency_stopped(self):
        return self.coordinator.stopped

    def _expire_pending(self, now=None):
        current = monotonic() if now is None else now
        generation = self.coordinator.generation
        for action_id, proposal in tuple(self._pending.items()):
            if proposal.generation != generation:
                self._pending.pop(action_id, None)
                database.log_event(action_id, "cancelled_by_emergency_stop", proposal.target)
            elif current >= proposal.expires_at:
                self._pending.pop(action_id, None)
                database.log_event(action_id, "expired", proposal.target)

    def _create(self, operation, target, parameters, *, identity="", launch_mode="default", working_directory=""):
        snapshot = self.coordinator.snapshot()
        self.coordinator.require_running(snapshot)
        now = monotonic()
        self._expire_pending(now)
        params = tuple(str(x) for x in parameters)
        proposal = ActionProposal(
            action_id=str(uuid4()), operation=operation, target=str(target),
            parameters=params,
            fingerprint=_fingerprint(operation, str(target), params, identity, launch_mode, working_directory),
            expires_at=now + self.approval_ttl_seconds,
            generation=snapshot.generation,
            identity=str(identity or ""),
            launch_mode=str(launch_mode or "default"),
            working_directory=str(working_directory or "").strip(),
        )
        self.coordinator.require_running(snapshot)
        self._pending[proposal.action_id] = proposal
        database.log_event(proposal.action_id, "proposed", f"{operation}: {target}")
        return proposal

    def propose_open(self, app_name, app_command, *, application_id="", launch_kind="", launch_mode="default", working_directory=""):
        if not app_name.strip() or not app_command:
            raise ValueError("Application name and launch command are required.")
        mode = str(launch_mode or "default").strip().casefold()
        if mode not in {"default", "new_window"}:
            raise ValueError("Unsupported application launch mode.")
        command = [str(x) for x in app_command]
        identity = "|".join((str(application_id or "").strip(), str(launch_kind or "").strip()))
        return self._create("open_application", app_name.strip(), command, identity=identity, launch_mode=mode, working_directory=working_directory)

    def propose_wireless_action(self, operation, target, parameters=()):
        """Create a bounded proposal after rechecking the current Windows inventory."""
        name = str(operation or "").strip().lower()
        value = str(target or "").strip()
        params = tuple(str(item) for item in (parameters or ()))
        fixed_targets = {
            "wifi_status": "current Wi-Fi status",
            "wifi_profiles": "saved Wi-Fi profiles",
            "bluetooth_devices": "Bluetooth devices",
            "bluetooth_status": "Bluetooth device status",
            "wifi_disconnect": "current Wi-Fi connection",
        }
        if name in {"wifi_status", "wifi_profiles", "bluetooth_devices", "bluetooth_status"}:
            if value != fixed_targets[name] or params:
                raise PermissionError("Wireless read-only proposal is invalid.")
        elif name == "wifi_connect_saved_profile":
            if len(params) != 1:
                raise PermissionError("Wi-Fi connection proposal is invalid.")
            from .wireless_controls import wifi_profiles, _safe_name
            profile = _safe_name(value, "Wi-Fi profile name")
            if profile not in wifi_profiles():
                raise PermissionError("The exact saved Wi-Fi profile is no longer available.")
            if params[0]:
                _safe_name(params[0], "Wi-Fi interface name")
        elif name == "wifi_disconnect":
            if value != fixed_targets[name] or len(params) != 1:
                raise PermissionError("Wi-Fi disconnect proposal is invalid.")
            if params[0]:
                from .wireless_controls import _safe_name
                _safe_name(params[0], "Wi-Fi interface name")
        elif name == "bluetooth_set_enabled":
            if len(params) != 2 or params[1] not in {"enable", "disable"}:
                raise PermissionError("Bluetooth device-state proposal is invalid.")
            from .wireless_controls import bluetooth_devices, _safe_name
            instance_id = _safe_name(params[0], "Bluetooth device instance ID")
            matches = [
                item for item in bluetooth_devices()
                if item.get("instance_id") == instance_id and item.get("name") == value
            ]
            if len(matches) != 1:
                raise PermissionError("The exact Bluetooth device is no longer available.")
        else:
            raise ValueError("Unsupported wireless operation.")
        return self._create(name, value, params)

    def propose_search_files(self, query, roots):
        term = str(query).strip()
        if not term or len(term) > 200:
            raise ValueError("Search phrase must contain 1–200 characters.")
        valid_roots = []
        for root_text in roots:
            try:
                base = Path(root_text).expanduser().resolve(strict=True)
                if base.is_dir():
                    valid_roots.append(str(base))
            except (OSError, RuntimeError):
                continue
        if not valid_roots:
            raise ValueError("No configured search folder is currently available.")
        return self._create("search_files", term, [term, *valid_roots])

    def propose_read_file(self, path_text, roots, *, include_anchors=False):
        path = _resolve_allowed(path_text, roots, must_exist=True)
        if not path.is_file():
            raise ValueError("The selected path is not a file.")
        if path.suffix.lower() not in READABLE_EXTENSIONS:
            raise ValueError(f"Unsupported document format: {path.suffix or '(no extension)'}")
        if path.stat().st_size > MAX_READ_BYTES:
            raise ValueError("File exceeds the 10 MB reading limit.")
        parameters = [str(path)]
        if include_anchors:
            parameters.append("__include_citation_anchors__")
        return self._create("read_file", str(path), parameters)

    def propose_file_operation(self, operation, source_text, destination_text, roots):
        if operation not in {"copy_file", "move_file"}:
            raise ValueError("Unsupported file operation.")
        source = _resolve_allowed(source_text, roots, must_exist=True)
        destination = _resolve_allowed(destination_text, roots, must_exist=False)
        if not source.is_file():
            raise ValueError("Source must be a regular file.")
        if destination.exists():
            raise FileExistsError("Destination already exists. Vice never overwrites by default.")
        if not destination.parent.exists() or not destination.parent.is_dir():
            raise ValueError("Destination folder must already exist.")
        if source == destination:
            raise ValueError("Source and destination are identical.")
        return self._create(operation, str(source), [str(source), str(destination)])

    def propose_browser_open(self, url):
        from urllib.parse import urlparse
        parsed = urlparse(url.strip())
        if parsed.scheme not in {"https", "http"} or not parsed.hostname:
            raise ValueError("Only valid HTTP/HTTPS URLs are supported.")
        if parsed.username or parsed.password:
            raise ValueError("URLs containing embedded credentials are not allowed.")
        return self._create("browser_open_url", url.strip(), [url.strip()])

    def propose_browser_read(self, url):
        from .browser import validate_public_url
        safe_url = validate_public_url(url)
        return self._create("browser_read_page", safe_url, [safe_url])

    def propose_browser_navigate(self, url, browser, *, new_tab=False):
        from urllib.parse import urlparse
        from .browser import validate_public_url
        safe = validate_public_url(url)
        host = (urlparse(safe).hostname or "").lower().rstrip(".")
        allowed_domains = browser.status().get("allowed_domains") or []
        if allowed_domains and not browser.is_domain_allowed(host):
            raise PermissionError(
                f"{host} is not on the browser session allowlist. Use /browser allow {host} first."
            )
        return self._create("browser_navigate", safe, ["new_tab" if new_tab else "navigate", safe])

    def propose_browser_new_blank_tab(self):
        return self._create("browser_tab_new", "New blank browser tab", ["new_blank"])

    def propose_browser_switch_tab(self, tab_id, browser):
        target = str(int(tab_id))
        if not any(str(item.get("id")) == target for item in browser.list_tabs()):
            raise PermissionError("That browser tab is no longer available.")
        return self._create("browser_tab_activate", target, [target])

    def propose_browser_close_tab(self, tab_id, browser):
        target = str(int(tab_id))
        tab = next((item for item in browser.list_tabs() if str(item.get("id")) == target), None)
        if tab is None:
            raise PermissionError("That browser tab is no longer available.")
        return self._create(
            "browser_tab_close", str(tab.get("title") or tab.get("url") or target),
            [target, "vice_created" if tab.get("vice_created") else "user_tab"]
        )

    def propose_browser_click(self, element_id, browser):
        item = browser.describe_element(element_id)
        if not item or not item.get("click_allowed"):
            raise PermissionError("Element is not in the latest safe-click inventory.")
        if item.get("href"):
            from urllib.parse import urlparse
            from .browser import validate_public_url
            safe = validate_public_url(item["href"])
            host = (urlparse(safe).hostname or "").lower().rstrip(".")
            if not browser.is_domain_allowed(host):
                raise PermissionError(
                    f"{host} is not allowed yet. Use /browser allow {host} and approve it first."
                )
        return self._create(
            "browser_click", browser.current_url,
            ["click", str(element_id), item.get("label", ""), item.get("href", ""),
             "approval" if item.get("requires_approval") else "safe"]
        )

    def propose_browser_type(self, element_id, text, browser):
        value = str(text)
        if not value or len(value) > 500:
            raise ValueError("Text must contain 1–500 characters.")
        from .permission_policy import contains_sensitive_input
        if contains_sensitive_input(value) or re.search(
            r"(?:password|passcode|one[- ]time[- ]?code|otp)[^\s]{0,40}|"
            r"\b(?:credit\s+card|card\s+number|routing\s+number|iban|swift|"
            r"pin\s+code|security\s+code|credential|api\s+key)\b",
            value, re.I,
        ):
            raise PermissionError(
                "Sensitive values must not be entered through generic browser typing. "
                "Use an explicitly approved contact-field action when applicable."
            )
        item = browser.describe_element(element_id)
        if not item or not item.get("type_allowed"):
            raise PermissionError("Field is not in the latest safe text-field inventory.")
        return self._create(
            "browser_type", browser.current_url,
            ["type", str(element_id), item.get("label", ""), value]
        )

    def propose_browser_sensitive_type(self, element_id, text, browser):
        value = str(text)
        if not value or len(value) > 500:
            raise ValueError("Text must contain 1–500 characters.")
        item = browser.describe_element(element_id)
        if not item or not item.get("sensitive_type_allowed"):
            raise PermissionError("This contact field is not eligible for approved text entry.")
        return self._create(
            "browser_sensitive_type", browser.current_url,
            ["type_sensitive", str(element_id), item.get("label", ""), value],
        )

    def propose_browser_search(self, element_id, text, browser):
        value = str(text).strip()
        if not value or len(value) > 300:
            raise ValueError("Search text must contain 1–300 characters.")
        item = browser.describe_element(element_id)
        if not item or not item.get("search_allowed"):
            raise PermissionError("Only verified search fields on supported search engines can be submitted.")
        return self._create(
            "browser_search", browser.current_url,
            ["search", str(element_id), item.get("label", ""), value]
        )

    def propose_browser_submit(self, element_id, browser):
        item = browser.describe_element(element_id)
        if not item or not item.get("submit_allowed"):
            raise PermissionError("This form submit control is not eligible for approved submission.")
        action_url = str(item.get("form_action") or "")
        if not action_url:
            raise PermissionError("The form destination could not be verified.")
        return self._create(
            "browser_submit", action_url,
            ["submit", str(element_id), item.get("label", ""),
             action_url, str(item.get("form_method") or "get")],
        )

    def propose_browser_select(self, element_id, value, browser):
        selected = str(value)
        if not selected or len(selected) > 160:
            raise ValueError("Dropdown option must contain 1–160 characters.")
        item = browser.describe_element(element_id)
        if not item or not item.get("select_allowed"):
            raise PermissionError("Dropdown is not in the latest safe selection inventory.")
        if not any(
            not option.get("disabled") and
            (str(option.get("value")) == selected or str(option.get("label")) == selected)
            for option in item.get("options", [])
        ):
            raise PermissionError("The requested dropdown option is not in the inspected options.")
        return self._create(
            "browser_select", browser.current_url,
            ["select", str(element_id), item.get("label", ""), selected,
             "approval" if item.get("requires_approval") else "safe"],
        )

    def propose_browser_toggle(self, element_id, checked, browser):
        item = browser.describe_element(element_id)
        if not item or not item.get("toggle_allowed"):
            raise PermissionError("Checkbox or radio control is not in the latest safe inventory.")
        desired = bool(checked)
        if item.get("type") == "radio" and not desired:
            raise ValueError("A radio button cannot be unchecked independently.")
        return self._create(
            "browser_toggle", browser.current_url,
            ["toggle", str(element_id), item.get("label", ""), "on" if desired else "off",
             "approval" if item.get("requires_approval") else "safe"],
        )

    def propose_browser_scroll(self, direction, amount=600, browser=None):
        if direction not in {"up", "down", "top", "bottom"}:
            raise ValueError("Unsupported browser scroll direction.")
        if browser is not None and not browser.current_url:
            raise ValueError("No active browser page is available.")
        distance = max(100, min(1200, int(amount)))
        return self._create(
            "browser_scroll", browser.current_url if browser else "Current browser page",
            [direction, str(distance)],
        )

    def propose_browser_wait(self, milliseconds, browser):
        duration = max(250, min(10000, int(milliseconds)))
        if not browser.current_url:
            raise ValueError("No active browser page is available.")
        return self._create(
            "browser_wait", browser.current_url, [str(duration)]
        )

    def propose_browser_keypress(self, key, browser):
        allowed = {"Tab", "Escape", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End"}
        if key not in allowed:
            raise ValueError("That key may submit or change data and is not available for automatic use.")
        if not browser.current_url:
            raise ValueError("No active browser page is available.")
        return self._create("browser_keypress", browser.current_url, [key])

    def propose_browser_history(self, operation, browser):
        if operation not in {"back", "forward", "reload"}:
            raise ValueError("Unsupported browser navigation operation.")
        if not browser.current_url:
            raise ValueError("No VICE browser page is open.")
        return self._create("browser_history", browser.current_url, [operation])

    def propose_browser_geolocate(self, browser):
        if not browser.current_url:
            raise ValueError("Open a location-aware page before requesting coordinates.")
        return self._create(
            "browser_geolocate", "Current browser location", ["locate"]
        )

    def propose_browser_allow_domain(self, domain):
        from .browser import validate_public_url
        from urllib.parse import urlparse
        host = str(domain).strip().lower().rstrip(".")
        if not host or "/" in host or ":" in host or "@" in host:
            raise ValueError("Enter a hostname only, such as example.com.")
        safe = validate_public_url("https://" + host + "/")
        canonical = (urlparse(safe).hostname or "").lower().rstrip(".")
        return self._create("browser_allow_domain", canonical, [canonical])

    def propose_browser_persistence(self, enabled):
        value = bool(enabled)
        return self._create(
            "browser_session_persistence", "enabled" if value else "disabled",
            ["persistence", "on" if value else "off"]
        )

    def propose_browser_clear_profile(self, browser):
        status = browser.status()
        if status.get("open") or status.get("persistent"):
            raise ValueError(
                "Close the VICE browser and turn session persistence off before clearing its profile."
            )
        return self._create(
            "browser_session_clear",
            "Clear VICE isolated browser profile data",
            ["clear"],
        )

    def propose_browser_close(self):
        return self._create("browser_close", "Disconnect VICE from the browser extension", ["close"])

    def propose_create_folder(self, path_text, roots):
        target = _resolve_allowed(path_text, roots, must_exist=False)
        if target.exists():
            raise FileExistsError("The folder or file already exists.")
        if not target.parent.is_dir():
            raise ValueError("Parent folder must already exist.")
        return self._create("create_folder", str(target), [str(target)])

    def propose_rename_file(self, source_text, new_name, roots):
        source = _resolve_allowed(source_text, roots, must_exist=True)
        if not source.is_file():
            raise ValueError("Rename source must be a regular file.")
        name = str(new_name).strip()
        if not name or name in {".", ".."} or Path(name).name != name or any(ch in name for ch in '<>:"/\\\\|?*'):
            raise ValueError("Enter a simple new filename, not a path.")
        destination = source.with_name(name)
        destination = _resolve_allowed(str(destination), roots, must_exist=False)
        if destination.exists():
            raise FileExistsError("Destination already exists; VICE will not overwrite it.")
        return self._create("rename_file", str(source), [str(source), str(destination)])

    def propose_recycle_file(self, path_text, roots):
        target = _resolve_allowed(path_text, roots, must_exist=True)
        if not target.is_file():
            raise ValueError("Only regular files can be moved to the Recycle Bin in this release.")
        return self._create("recycle_file", str(target), [str(target)])

    def propose_screenshot(self, path_text, roots):
        target = _resolve_allowed(path_text, roots, must_exist=False)
        if target.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            raise ValueError("Screenshot filename must end in .png, .jpg or .jpeg.")
        if target.exists() or not target.parent.is_dir():
            raise ValueError("Screenshot destination must be a new file in an existing approved folder.")
        return self._create("capture_screenshot", str(target), [str(target)])

    def propose_ocr_image(self, path_text, roots):
        target = _resolve_allowed(path_text, roots, must_exist=True)
        if not target.is_file() or target.suffix.lower() not in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}:
            raise ValueError("OCR requires an existing supported image file.")
        if target.stat().st_size > 20 * 1024 * 1024:
            raise ValueError("Image exceeds the 20 MB OCR limit.")
        return self._create("ocr_image", str(target), [str(target)])

    def propose_desktop_type(self, text):
        value = str(text)
        if not value or len(value) > 500:
            raise ValueError("Desktop text must contain 1–500 characters.")
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("Desktop text cannot contain Enter, Tab or other control characters.")
        from .windows_control import active_window_identity
        identity = active_window_identity()
        if not identity:
            raise PermissionError("VICE cannot securely identify the active Windows window. No typing action was proposed.")
        title = identity["title"]
        return self._create(
            "desktop_type_text", title,
            [value, title, str(identity["hwnd"]), str(identity["pid"])]
        )

    def propose_desktop_hotkey(self, keys):
        allowed = {
            ("ctrl", "c"), ("ctrl", "v"), ("ctrl", "x"), ("ctrl", "a"),
            ("ctrl", "f"), ("ctrl", "s"), ("ctrl", "z"), ("ctrl", "y"),
            ("alt", "tab"), ("win", "d"), ("esc",), ("tab",), ("enter",), ("shift", "tab")
        }
        normalized = tuple(str(key).lower().strip() for key in keys)
        if normalized not in allowed:
            raise PermissionError("Shortcut is not in VICE's safe keyboard shortcut allowlist.")
        from .windows_control import active_window_identity
        identity = active_window_identity()
        if not identity:
            raise PermissionError("VICE cannot securely identify the active Windows window. No shortcut was proposed.")
        title = identity["title"]
        return self._create(
            "desktop_hotkey", title,
            [*normalized, "__WINDOW__", title, "__IDENTITY__",
             str(identity["hwnd"]), str(identity["pid"])]
        )

    def propose_media_key(self, action):
        allowed = {
            "play_pause", "next_track", "previous_track", "stop_media",
            "volume_mute", "volume_down", "volume_up",
        }
        value = str(action or "").strip().lower()
        if value not in allowed:
            raise ValueError("Unsupported Windows media action.")
        return self._create("media_key", f"Windows media action {value}", [value])

    def propose_system_volume(self, percent):
        value = int(percent)
        if not 0 <= value <= 100:
            raise ValueError("Volume must be between 0 and 100 percent.")
        return self._create("system_volume", f"Windows master volume {value}%", [str(value)])

    def propose_system_brightness(self, percent):
        value = int(percent)
        if not 0 <= value <= 100:
            raise ValueError("Brightness must be between 0 and 100 percent.")
        return self._create("system_brightness", f"Primary display brightness {value}%", [str(value)])

    def propose_window_action(self, action, title, window_identity=None):
        if action not in {"close", "minimize", "maximize", "restore", "activate", "new_tab", "close_tab", "fullscreen", "terminate"}:
            raise ValueError("Unsupported window action.")
        query = str(title).strip()
        if not query or len(query) > 180:
            raise ValueError("A valid application name or window title is required.")
        from .system_controls import resolve_visible_window
        identity = resolve_visible_window(query, preferred_identity=window_identity)
        resolved_title = str(identity["title"])
        return self._create(
            "window_action", resolved_title,
            [
                action, resolved_title, str(identity["hwnd"]), str(identity["pid"]),
                str(identity.get("process_path") or ""),
                str(identity.get("app_user_model_id") or ""),
            ],
        )

    def propose_ui_inspection(self, title):
        """Create an approval-bound read-only inspection of one visible window."""
        query = str(title or "").strip()
        if not query or len(query) > 180:
            raise ValueError("A valid visible application name or window title is required.")
        from .system_controls import resolve_visible_window
        identity = resolve_visible_window(query)
        resolved_title = str(identity["title"])
        return self._create(
            "inspect_ui_controls", resolved_title,
            [resolved_title, str(identity["hwnd"]), str(identity["pid"])],
        )

    def propose_ui_control_action(self, title, action, selector, value="", expected_text=""):
        """Bind one semantic UIA action to an exact visible window and control selector."""
        query = str(title or "").strip()
        action_name = str(action or "").strip().casefold()
        if not query or len(query) > 180:
            raise ValueError("A valid visible application name or window title is required.")
        if action_name not in {"invoke", "toggle", "select", "set_value"}:
            raise ValueError("Unsupported UI Automation action.")
        if not isinstance(selector, dict) or set(selector) - {"automation_id", "control_type", "name"}:
            raise ValueError("The UI control selector is invalid.")
        normalized = {key: str(selector.get(key) or "").strip() for key in ("automation_id", "control_type", "name")}
        if not normalized["control_type"].startswith("ControlType."):
            raise ValueError("A precise UI Automation control type is required.")
        if not normalized["automation_id"] and not normalized["name"]:
            raise ValueError("An Automation ID or exact control name is required.")
        if len(normalized["automation_id"]) > 100 or len(normalized["name"]) > 200:
            raise ValueError("The UI control selector exceeds its safe length.")
        literal = str(value or "")
        if action_name == "set_value":
            if not literal or len(literal) > 500 or any(ord(ch) < 32 or ord(ch) == 127 for ch in literal):
                raise ValueError("UI control text must contain 1–500 printable characters.")
            from .permission_policy import contains_sensitive_input
            if contains_sensitive_input(literal):
                raise PermissionError("VICE will not enter text that appears to contain credentials or personal data.")
            import re
            sensitive = re.compile(r"(?:password|passcode|one.?time|\botp\b|token|secret|credential|credit.?card|\bcvv\b|\bcvc\b|bank|account|username|e.?mail|phone|mobile|address)", re.I)
            if sensitive.search(" ".join((normalized["automation_id"], normalized["name"]))):
                raise PermissionError("VICE will not enter text into a control identified as a sensitive field.")
        elif literal:
            raise ValueError("Only set_value accepts a text value.")
        expected = str(expected_text or "").strip()
        if expected:
            if action_name != "invoke":
                raise ValueError("Expected visible text postconditions are supported only for invoke.")
            if len(expected) > 100 or any(ord(ch) < 32 or ord(ch) == 127 for ch in expected):
                raise ValueError("Expected visible text must contain 1–100 printable characters.")
            if expected.casefold() == normalized["name"].casefold():
                raise ValueError("Expected visible text must differ from the invoked control name.")
        from .system_controls import resolve_visible_window
        identity = resolve_visible_window(query)
        resolved_title = str(identity["title"])
        selector_json = json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return self._create(
            "ui_control_action", resolved_title,
            [action_name, resolved_title, str(identity["hwnd"]), str(identity["pid"]), selector_json, literal, expected],
        )

    def propose_ui_visual_click(self, title, visible_text, expected_text=""):
        """Propose an explicitly approved, local OCR click in one exact window."""
        query = str(title or "").strip()
        phrase = " ".join(str(visible_text or "").split())
        if not query or len(query) > 180:
            raise ValueError("A valid visible application name or window title is required.")
        if not phrase or len(phrase) > 100 or any(ord(ch) < 32 or ord(ch) == 127 for ch in phrase):
            raise ValueError("Visible text must contain 1–100 printable characters.")
        expected = " ".join(str(expected_text or "").split())
        if expected:
            if len(expected) > 100 or any(ord(ch) < 32 or ord(ch) == 127 for ch in expected):
                raise ValueError("Expected visible text must contain 1–100 printable characters.")
            if expected.casefold() == phrase.casefold():
                raise ValueError("Expected visible text must differ from the clicked text.")
        from .system_controls import resolve_visible_window
        identity = resolve_visible_window(query)
        resolved_title = str(identity["title"])
        return self._create(
            "ui_visual_click", resolved_title,
            [phrase, resolved_title, str(identity["hwnd"]), str(identity["pid"]), expected],
        )

    def pending_actions(self):
        """Return bounded, non-secret metadata for currently valid pending approvals."""
        now = monotonic()
        self._expire_pending(now)
        pending = []
        for proposal in tuple(self._pending.values()):
            remaining = proposal.expires_at - now
            if remaining <= 0:
                continue
            target = " ".join(str(proposal.target).replace("\r", " ").replace("\n", " ").split())
            pending.append({
                "action_id": proposal.action_id,
                "operation": proposal.operation,
                "target": target[:180],
                "expires_in_seconds": max(1, int(remaining)),
            })
        return pending

    def approve(self, action_id, expected_fingerprint):
        self.coordinator.require_running()
        proposal = self._pending.pop(action_id, None)
        if proposal is None:
            raise PermissionError("Approval is missing, expired, or already used.")
        if proposal.generation != self.coordinator.generation:
            database.log_event(action_id, "cancelled_by_emergency_stop", proposal.target)
            raise PermissionError("Approval was invalidated by VICE Emergency Stop. Propose the action again.")
        if monotonic() >= proposal.expires_at:
            database.log_event(action_id, "expired", proposal.target)
            raise PermissionError("Approval expired. Propose the action again.")
        if expected_fingerprint != proposal.fingerprint:
            database.log_event(action_id, "tampered", proposal.target)
            raise PermissionError("Action details changed. Approval was invalidated.")
        if _fingerprint(proposal.operation, proposal.target, proposal.parameters, proposal.identity, proposal.launch_mode, proposal.working_directory) != proposal.fingerprint:
            database.log_event(action_id, "tampered", proposal.target)
            raise PermissionError("Action integrity check failed.")
        database.log_event(action_id, "approved", f"{proposal.operation}: {proposal.target}")
        return proposal

    def reject(self, action_id):
        proposal = self._pending.pop(action_id, None)
        if proposal:
            database.log_event(action_id, "rejected", f"{proposal.operation}: {proposal.target}")

    def stop(self):
        self.coordinator.stop()
        for action_id, proposal in list(self._pending.items()):
            database.log_event(action_id, "cancelled_by_emergency_stop", proposal.target)
        self._pending.clear()

    def resume(self):
        self.coordinator.resume()
