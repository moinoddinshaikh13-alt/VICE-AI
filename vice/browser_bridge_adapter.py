"""Browser adapter that controls the user's real Chrome/Edge tabs via the VICE extension."""
from __future__ import annotations

from urllib.parse import parse_qsl, urlparse
import re
import threading
import time

from .browser import validate_public_url
from .browser_bridge import BrowserBridgeServer
from .permission_policy import contains_sensitive_input
from .browser_automation import (
    BrowserAutomationError, MAX_NAVIGATIONS, MAX_TYPED_CHARS,
    _HOST_REDIRECT_ALIASES, _SEARCH_ENGINE_QUERY_KEYS,
)


class _CombinedCancellationEvent:
    def __init__(self, *events):
        self.events = events

    def is_set(self):
        return any(event is not None and event.is_set() for event in self.events)


class BrowserBridgeBrowser:
    """Implements the BrowserAutomation surface without opening a separate browser."""

    def __init__(self, *, cancellation_event=None):
        self.bridge = BrowserBridgeServer().start()
        self._cancel = threading.Event()
        self._shared_cancel_event = cancellation_event
        self._allowed_domains = set()
        self._inventory = {}
        self._current_url = ""
        self._active_tab_id = None
        self._active_restricted = False
        self._navigation_count = 0
        self._owner_thread = None

    def _assert_owner(self):
        current = threading.get_ident()
        if self._owner_thread is None:
            self._owner_thread = current
        elif self._owner_thread != current:
            raise BrowserAutomationError("Browser bridge was called from an unexpected thread.")

    def _check_cancelled(self):
        if self._cancel.is_set() or (
            self._shared_cancel_event is not None and self._shared_cancel_event.is_set()
        ):
            raise BrowserAutomationError("Browser action cancelled by VICE Emergency Stop.")

    def set_cancellation_event(self, event):
        self._shared_cancel_event = event

    def cancel(self):
        self._cancel.set()

    def resume(self):
        self._cancel.clear()

    @property
    def current_url(self):
        return self._current_url

    @staticmethod
    def _host_alias_group(host):
        normalized = str(host or "").strip().lower().rstrip(".")
        for canonical, aliases in _HOST_REDIRECT_ALIASES.items():
            if normalized in aliases:
                return canonical
        return normalized

    def is_domain_allowed(self, domain):
        group = self._host_alias_group(domain)
        return bool(group) and any(self._host_alias_group(item) == group for item in self._allowed_domains)

    def _call(self, operation, *, timeout=20, **params):
        self._assert_owner()
        self._check_cancelled()
        return self.bridge.execute(
            operation, timeout=timeout,
            cancel_event=_CombinedCancellationEvent(self._cancel, self._shared_cancel_event),
            **params
        )

    def _active_tab(self):
        response = self._call("tabs.list", timeout=8)
        tabs = response.get("tabs") or []
        # Respect the actual active tab, including about:blank and restricted
        # browser pages. Never silently switch VICE to a different user tab.
        # The active tab flag is scoped to each browser window. Select only
        # the active tab in the last-focused window; otherwise fail closed
        # rather than acting on another window's tab.
        active = next((
            item for item in tabs
            if item.get("active") and item.get("focused")
        ), None)
        if active is None:
            self._active_tab_id = None
            self._current_url = ""
            self._inventory.clear()
            return None
        next_tab_id = int(active["id"])
        raw_url = str(active.get("url") or "")
        if next_tab_id != self._active_tab_id or raw_url != self._current_url:
            # A user may switch tabs or navigate outside VICE. Never reuse
            # element IDs inspected on the previous tab or page.
            self._inventory.clear()
        self._active_tab_id = next_tab_id
        self._active_restricted = bool(active.get("restricted"))
        if raw_url.startswith(("http://", "https://")):
            try:
                self._current_url = validate_public_url(raw_url)
            except Exception:
                # Existing private/loopback tabs may remain open, but VICE must
                # not inspect their content or pass their address to the planner.
                self._current_url = ""
                self._active_restricted = True
        elif raw_url == "about:blank":
            self._current_url = "about:blank"
            self._active_restricted = False
        else:
            # Never expose file:, chrome:, edge:, extension: or other
            # browser-internal addresses or titles to the planner/UI.
            self._current_url = ""
            self._active_restricted = True
        return active

    def status(self):
        bridge_status = self.bridge.status()
        connected = bool(bridge_status.get("connected"))
        tabs = []
        if connected:
            try:
                tabs = self.list_tabs()
            except Exception:
                # A heartbeat can expire between status and tab enumeration.
                # Treat that race as a disconnect and clear all stale page state.
                connected = False
        focused = next((
            item for item in tabs
            if item.get("active") and item.get("focused")
        ), None)
        if focused is not None:
            focused_id = int(focused["id"])
            focused_url = str(focused.get("url") or "")
            if focused_id != self._active_tab_id or focused_url != self._current_url:
                self._inventory.clear()
            self._active_tab_id = focused_id
            self._active_restricted = bool(focused.get("restricted"))
            if focused_url.startswith(("http://", "https://")):
                try:
                    self._current_url = validate_public_url(focused_url)
                except Exception:
                    self._current_url = ""
                    self._active_restricted = True
            elif focused_url == "about:blank":
                self._current_url = "about:blank"
                self._active_restricted = False
            else:
                self._current_url = ""
                self._active_restricted = True
        else:
            self._active_tab_id = None
            self._current_url = ""
            self._active_restricted = False
            self._inventory.clear()
        return {
            "open": connected,
            "url": self._current_url,
            "tabs": tabs,
            "persistent": False,
            "allowed_domains": sorted(self._allowed_domains),
            "navigations": self._navigation_count,
            "browser_mode": "real_browser",
            "bridge_connected": connected,
            "connected_browser": str(bridge_status.get("browser") or ""),
            "bridge_port": self.bridge.port,
            "setup_token": self.bridge.token,
        }

    def wait_for_connection(self, timeout=20):
        """Wait briefly for the extension in the user's default browser to connect."""
        self._assert_owner()
        deadline = time.monotonic() + max(1.0, min(45.0, float(timeout)))
        while time.monotonic() < deadline:
            self._check_cancelled()
            if self.bridge.status().get("connected"):
                return True
            time.sleep(0.25)
        return False

    @staticmethod
    def _validate_navigation_url(url):
        safe = validate_public_url(url)
        parsed = urlparse(safe)
        query_items = parse_qsl(parsed.query, keep_blank_values=True)
        if any(
            re.search(r"token|auth|code|password|secret|session|state|key|credential|email|phone|mobile|address|username|account", key, re.I)
            or re.search(r"\b(?:\d[ -]*?){13,19}\b", value)
            or re.search(r"\\b(?:\\d[ -]*?){13,19}\\b", value)
            for key, value in query_items
        ):
            raise BrowserAutomationError(
                "This URL contains a sensitive query parameter. VICE will not copy it into browser task context."
            )
        return safe

    def navigate(self, url):
        self._assert_owner()
        self._check_cancelled()
        safe = self._validate_navigation_url(url)
        host = (urlparse(safe).hostname or "").lower().rstrip(".")
        if self._allowed_domains and not self.is_domain_allowed(host):
            raise PermissionError(
                f"{host} is not on this browser session's domain allowlist. Approve {host} first."
            )
        if not self._allowed_domains:
            self._allowed_domains.add(host)
        if self._navigation_count >= MAX_NAVIGATIONS:
            raise BrowserAutomationError("Browser navigation limit reached.")
        active = self._active_tab()
        if active is None:
            result = self._call("tabs.create", url=safe, active=True)
        else:
            result = self._call("tabs.navigate", tabId=self._active_tab_id, url=safe)
        self._check_cancelled()
        final_url = self._validate_navigation_url(str(result.get("url") or ""))
        final_host = (urlparse(final_url).hostname or "").lower().rstrip(".")
        if self._host_alias_group(final_host) != self._host_alias_group(host):
            raise BrowserAutomationError("The browser redirected outside the requested approved website.")
        self._active_tab_id = int(result.get("tabId") or self._active_tab_id)
        self._current_url = final_url
        self._navigation_count += 1
        self._inventory.clear()
        evidence = self._search_evidence(final_url, safe)
        return {
            "url": final_url, "title": str(result.get("title") or "")[:300],
            "status": result.get("status"), "destination_verified": True,
            **evidence,
            "message": "Opened in your connected Chrome or Edge tab.",
        }

    def list_tabs(self):
        response = self._call("tabs.list", timeout=8)
        tabs = response.get("tabs") or []
        safe_tabs = []
        for item in tabs:
            if not isinstance(item, dict) or not str(item.get("id", "")).isdigit():
                continue
            entry = dict(item)
            raw_url = str(entry.get("url") or "")
            if raw_url.startswith(("http://", "https://")):
                try:
                    entry["url"] = self._validate_navigation_url(raw_url)
                except Exception:
                    entry["url"] = ""
                    entry["title"] = "Restricted tab"
                    entry["restricted"] = True
            elif raw_url == "about:blank":
                entry["url"] = "about:blank"
                entry["title"] = "Blank tab"
            else:
                # Do not expose file:// paths, browser-internal URLs, extension
                # pages, data URLs, or their document titles to VICE's planner/UI.
                entry["url"] = ""
                entry["title"] = "Restricted tab"
                entry["restricted"] = True
            entry["vice_created"] = int(item.get("id", -1)) in getattr(self, "_vice_opened_tab_ids", set())
            safe_tabs.append(entry)
        return safe_tabs

    def is_vice_created_tab(self, tab_id):
        return int(tab_id) in getattr(self, "_vice_opened_tab_ids", set())

    def switch_tab(self, tab_id):
        target = int(tab_id)
        known = next((item for item in self.list_tabs() if int(item["id"]) == target), None)
        if known is None:
            raise BrowserAutomationError("That browser tab is no longer open.")
        self._call("tabs.activate", tabId=target)
        self._check_cancelled()
        self._active_tab_id = target
        self._current_url = ""
        self._active_restricted = False
        self._inventory.clear()
        active = self._active_tab()
        return {
            "tab_id": target, "url": self._current_url,
            "restricted": bool(self._active_restricted),
            "destination_verified": bool(active and int(active.get("id", -1)) == target),
        }

    def close_tab(self, tab_id):
        target = int(tab_id)
        known = next((item for item in self.list_tabs() if int(item["id"]) == target), None)
        if known is None:
            raise BrowserAutomationError("That browser tab is no longer open.")
        result = self._call("tabs.close", tabId=target)
        self._check_cancelled()
        getattr(self, "_vice_opened_tab_ids", set()).discard(target)
        if self._active_tab_id == target:
            self._active_tab_id = None
            self._current_url = ""
            self._inventory.clear()
            try:
                self._active_tab()
            except Exception:
                pass
        return {"tab_id": target, "closed": bool(result.get("closed")),
                "tab_closed": bool(result.get("closed"))}

    def open_new_tab(self, url="about:blank"):
        self._assert_owner()
        self._check_cancelled()
        if not hasattr(self, "_vice_opened_tab_ids"):
            self._vice_opened_tab_ids = set()
        target = str(url or "about:blank")
        if target != "about:blank" and self._navigation_count >= MAX_NAVIGATIONS:
            raise BrowserAutomationError("Browser navigation limit reached.")
        if target != "about:blank":
            target = self._validate_navigation_url(target)
            host = (urlparse(target).hostname or "").lower().rstrip(".")
            # The current user explicitly requested a new top-level destination.
            # validate_public_url rejects private/local targets; redirects remain host-bound.
            self._allowed_domains.add(host)
        result = self._call("tabs.create", url=target, active=True)
        self._check_cancelled()
        self._active_tab_id = int(result["tabId"])
        self._vice_opened_tab_ids.add(self._active_tab_id)
        self._current_url = str(result.get("url") or target)
        self._inventory.clear()
        if target != "about:blank":
            final_url = self._validate_navigation_url(self._current_url)
            final_host = (urlparse(final_url).hostname or "").lower().rstrip(".")
            requested_host = (urlparse(target).hostname or "").lower().rstrip(".")
            if self._host_alias_group(final_host) != self._host_alias_group(requested_host):
                raise BrowserAutomationError("The new tab redirected outside the requested website.")
            self._current_url = final_url
            self._navigation_count += 1
        evidence = self._search_evidence(self._current_url, target) if target != "about:blank" else {}
        return {"url": self._current_url, "title": str(result.get("title") or ""),
                "tab_id": self._active_tab_id, "destination_verified": True, **evidence}

    def _search_evidence(self, final_url, requested_url):
        requested = urlparse(requested_url)
        host = (requested.hostname or "").lower().rstrip(".")
        key = _SEARCH_ENGINE_QUERY_KEYS.get(self._host_alias_group(host))
        if not key:
            return {}
        from urllib.parse import parse_qs
        requested_values = parse_qs(requested.query, keep_blank_values=True).get(key, [])
        if not requested_values:
            return {}
        actual_values = parse_qs(urlparse(final_url).query, keep_blank_values=True).get(key, [])
        if not actual_values or requested_values[0] != actual_values[0]:
            raise BrowserAutomationError("The browser did not preserve the exact requested search query.")
        snapshot = self.inspect()
        visible_results = sum(
            1 for item in snapshot.get("elements", [])
            if item.get("click_allowed") and item.get("href")
        )
        if visible_results < 1:
            raise BrowserAutomationError("The search page loaded but VICE could not verify visible results.")
        return {"query_verified": True, "result_count": visible_results}

    def inspect_optional(self):
        self._assert_owner()
        if not self.bridge.status().get("connected"):
            return None
        active = self._active_tab()
        if active is None:
            return {
                "url": "", "title": "", "text": "", "elements": [],
                "tabs": self.list_tabs(), "truncated": False,
            }
        return self.inspect()

    def inspect(self):
        self._assert_owner()
        self._check_cancelled()
        active = self._active_tab()
        if active is None:
            return {
                "url": "", "title": "", "text": "", "headings": [],
                "tables": [], "forms": [], "elements": [],
                "tabs": self.list_tabs(), "truncated": False,
            }
        if self._current_url == "about:blank" and not self._active_restricted:
            self._inventory.clear()
            return {
                "url": "about:blank", "title": "Blank tab", "text": "",
                "headings": [], "tables": [], "forms": [], "elements": [],
                "tabs": self.list_tabs(), "truncated": False,
            }
        if self._active_restricted:
            self._inventory.clear()
            return {
                "url": "", "title": "Restricted tab",
                "text": "This tab is restricted because it is private or local-network, local-file, or browser-internal. VICE will not inspect it.",
                "headings": [], "tables": [], "forms": [], "elements": [],
                "tabs": self.list_tabs(), "truncated": False,
            }
        if not str(active.get("url") or "").startswith(("http://", "https://")):
            self._inventory.clear()
            self._current_url = ""
            return {
                "url": "",
                "title": "Restricted tab",
                "text": "This tab is restricted because it is private or local-network, local-file, or browser-internal. VICE will not inspect it.",
                "headings": [], "tables": [], "forms": [], "elements": [],
                "tabs": self.list_tabs(), "truncated": False,
            }
        snapshot = self._call("page.inspect", tabId=self._active_tab_id)
        self._current_url = str(snapshot.get("url") or active.get("url") or "")
        self._inventory = {
            str(item.get("id")): dict(item)
            for item in (snapshot.get("elements") or []) if isinstance(item, dict)
        }
        return {
            "url": self._current_url,
            "title": str(snapshot.get("title") or "")[:300],
            "text": str(snapshot.get("text") or "")[:12000],
            "headings": list(snapshot.get("headings") or [])[:30],
            "tables": list(snapshot.get("tables") or [])[:8],
            "forms": list(snapshot.get("forms") or [])[:20],
            "elements": list(self._inventory.values()),
            "tabs": self.list_tabs(),
            "truncated": len(self._inventory) >= 80,
        }

    def describe_element(self, element_id):
        item = self._inventory.get(str(element_id))
        return dict(item) if item else None

    def allow_domain(self, domain):
        host = str(domain).strip().lower().rstrip(".")
        if not host or len(host) > 253 or "/" in host or ":" in host or "@" in host:
            raise BrowserAutomationError("Enter a hostname only, such as example.com.")
        safe = validate_public_url("https://" + host + "/")
        canonical = (urlparse(safe).hostname or "").lower().rstrip(".")
        self._allowed_domains.add(canonical)
        return canonical

    def click(self, element_id, expected_label, expected_href):
        self._assert_owner()
        self._check_cancelled()
        active = self._active_tab()
        if active is None:
            raise BrowserAutomationError("No active browser tab is available.")
        item = self._inventory.get(str(element_id))
        if not item or not item.get("click_allowed"):
            raise BrowserAutomationError("That element is not in the latest safe-click inventory. Inspect again.")
        if item.get("label") != expected_label or item.get("href", "") != expected_href:
            raise BrowserAutomationError("The inspected element changed. Inspect and approve it again.")
        if expected_href:
            safe = self._validate_navigation_url(expected_href)
            host = (urlparse(safe).hostname or "").lower().rstrip(".")
            if not self.is_domain_allowed(host):
                raise BrowserAutomationError(f"{host} is not approved yet.")
        result = self._call("page.click", tabId=self._active_tab_id, elementId=str(element_id),
                            expectedLabel=expected_label, expectedHref=expected_href)
        self._check_cancelled()
        self._inventory.clear()
        external_redirect_host = ""
        if expected_href:
            self._current_url = str(result.get("url") or self._current_url)
            expected = urlparse(validate_public_url(expected_href))
            actual = urlparse(self._validate_navigation_url(self._current_url))
            expected_group = self._host_alias_group(expected.hostname or "")
            actual_group = self._host_alias_group(actual.hostname or "")
            if result.get("navigation_observed") and expected_group != actual_group:
                external_redirect_host = (actual.hostname or "").lower()
            destination_verified = bool(
                result.get("navigation_observed")
                and expected_group == actual_group
                and expected.path.rstrip("/") == actual.path.rstrip("/")
                and expected.query == actual.query
            )
            self._navigation_count += 1
        else:
            destination_verified = False
        return {"url": self._current_url, "title": str(result.get("title") or ""),
                "interaction_verified": bool(result.get("clicked")),
                "destination_verified": destination_verified,
                "navigation_attempted": bool(expected_href),
                "external_redirect_host": external_redirect_host,
                "media_playing": bool(result.get("media_playing")),
                "media_count": int(result.get("media_count") or 0)}

    def type_text(self, element_id, expected_label, text):
        self._assert_owner()
        self._check_cancelled()
        if self._active_tab() is None:
            raise BrowserAutomationError("No active browser tab is available.")
        value = str(text)
        if not value or len(value) > MAX_TYPED_CHARS:
            raise BrowserAutomationError(f"Text must contain 1–{MAX_TYPED_CHARS} characters.")
        item = self._inventory.get(str(element_id))
        if not item or not item.get("type_allowed") or item.get("label") != expected_label:
            raise BrowserAutomationError("That field is not in the latest safe text-field inventory.")
        self._call("page.type", tabId=self._active_tab_id, elementId=str(element_id),
                   expectedLabel=expected_label, text=value)
        self._check_cancelled()
        self._inventory.clear()
        return {
            "entered": True,
            "interaction_verified": True,
            "submitted": False,
            "message": f"Text entered into '{expected_label}'. VICE did not submit the form.",
        }

    def type_sensitive_text(self, element_id, expected_label, text):
        self._assert_owner()
        self._check_cancelled()
        if self._active_tab() is None:
            raise BrowserAutomationError("No active browser tab is available.")
        value = str(text)
        if not value or len(value) > MAX_TYPED_CHARS:
            raise BrowserAutomationError(f"Text must contain 1–{MAX_TYPED_CHARS} characters.")
        item = self._inventory.get(str(element_id))
        if (not item or not item.get("sensitive_type_allowed")
                or item.get("label") != expected_label):
            raise BrowserAutomationError("That sensitive field is not in the latest approved contact-field inventory.")
        self._call(
            "page.type_sensitive", tabId=self._active_tab_id,
            elementId=str(element_id), expectedLabel=expected_label, text=value,
        )
        self._check_cancelled()
        self._inventory.clear()
        return {"entered": True, "sensitive_field": True, "interaction_verified": True}

    def search(self, element_id, expected_label, text):
        self._assert_owner()
        self._check_cancelled()
        if self._active_tab() is None:
            raise BrowserAutomationError("No active browser tab is available.")
        value = str(text).strip()
        item = self._inventory.get(str(element_id))
        if not item or not item.get("search_allowed") or item.get("label") != expected_label:
            raise BrowserAutomationError("Only a verified public search field may be submitted.")
        result = self._call("page.search", tabId=self._active_tab_id, elementId=str(element_id),
                            expectedLabel=expected_label, text=value, timeout=25)
        self._check_cancelled()
        self._current_url = str(result.get("url") or self._current_url)
        self._inventory.clear()
        from urllib.parse import parse_qs
        parsed = urlparse(self._current_url)
        key = _SEARCH_ENGINE_QUERY_KEYS.get(self._host_alias_group(parsed.hostname or ""))
        actual = parse_qs(parsed.query, keep_blank_values=True).get(key, []) if key else []
        if not actual or actual[0] != value:
            raise BrowserAutomationError("The search did not reach a results page containing the exact requested query.")
        snapshot = self.inspect()
        count = sum(1 for item in snapshot.get("elements", []) if item.get("click_allowed") and item.get("href"))
        if count < 1:
            raise BrowserAutomationError("The search page loaded but visible results could not be verified.")
        return {"url": self._current_url, "title": str(result.get("title") or ""),
                "query_verified": True, "result_count": count}

    def submit_form(self, element_id, expected_label):
        self._assert_owner()
        self._check_cancelled()
        if self._active_tab() is None:
            raise BrowserAutomationError("No active browser tab is available.")
        item = self._inventory.get(str(element_id))
        if not item or not item.get("submit_allowed") or item.get("label") != expected_label:
            raise BrowserAutomationError("That form submit control is not in the latest eligible inventory.")
        action_url = self._validate_navigation_url(item.get("form_action") or self._current_url)
        if self._host_alias_group(urlparse(action_url).hostname or "") != self._host_alias_group(
            urlparse(self._current_url).hostname or ""
        ):
            raise BrowserAutomationError("VICE only permits same-site form submission.")
        result = self._call(
            "page.submit", tabId=self._active_tab_id,
            elementId=str(element_id), expectedLabel=expected_label, timeout=25,
        )
        self._check_cancelled()
        raw_final_url = str(result.get("url") or self._current_url)
        final_url = self._validate_navigation_url(raw_final_url) if raw_final_url.startswith(("http://", "https://")) else ""
        action_host = urlparse(action_url).hostname or ""
        final_host = urlparse(final_url).hostname or ""
        external_redirect_host = (
            final_host if final_url and self._host_alias_group(final_host) != self._host_alias_group(action_host)
            else ""
        )
        self._current_url = final_url or self._current_url
        self._inventory.clear()
        return {
            "submission_attempted": bool(result.get("submission_attempted")),
            "navigation_observed": bool(result.get("navigation_observed")),
            "destination_verified": bool(final_url and not external_redirect_host),
            "external_redirect_host": external_redirect_host,
            "url": self._current_url,
            "title": str(result.get("title") or ""),
            "form_method": str(result.get("form_method") or item.get("form_method") or ""),
            "form_action": action_url,
            "interaction_verified": False,
        }

    def select_option(self, element_id, expected_label, value):
        self._assert_owner()
        self._check_cancelled()
        if self._active_tab() is None:
            raise BrowserAutomationError("No active browser tab is available.")
        item = self._inventory.get(str(element_id))
        if not item or not item.get("select_allowed") or item.get("label") != expected_label:
            raise BrowserAutomationError("That dropdown is not in the latest safe selection inventory.")
        option = next((entry for entry in item.get("options", [])
                       if not entry.get("disabled") and
                       (str(entry.get("value")) == str(value) or str(entry.get("label")) == str(value))), None)
        if option is None:
            raise BrowserAutomationError("The requested option is not present in the inspected dropdown.")
        result = self._call(
            "page.select", tabId=self._active_tab_id, elementId=str(element_id),
            expectedLabel=expected_label, value=str(option["value"]),
        )
        self._check_cancelled()
        self._inventory.clear()
        return {
            "selected": bool(result.get("selected")),
            "interaction_verified": bool(result.get("selected")),
            "selected_label": str(result.get("selected_label") or option["label"]),
            "selected_value": str(result.get("selected_value") or option["value"]),
        }

    def toggle_control(self, element_id, expected_label, checked):
        self._assert_owner()
        self._check_cancelled()
        if self._active_tab() is None:
            raise BrowserAutomationError("No active browser tab is available.")
        item = self._inventory.get(str(element_id))
        if not item or not item.get("toggle_allowed") or item.get("label") != expected_label:
            raise BrowserAutomationError("That checkbox or radio control is not in the latest safe inventory.")
        desired = bool(checked)
        if item.get("type") == "radio" and not desired:
            raise BrowserAutomationError("A radio button cannot be unchecked independently.")
        result = self._call(
            "page.toggle", tabId=self._active_tab_id, elementId=str(element_id),
            expectedLabel=expected_label, checked=desired,
        )
        self._check_cancelled()
        self._inventory.clear()
        return {"checked": bool(result.get("checked")), "toggled": bool(result.get("toggled")),
                "interaction_verified": bool(result.get("toggled"))}

    def scroll(self, direction, amount=600):
        self._assert_owner()
        self._check_cancelled()
        if direction not in {"up", "down", "top", "bottom"}:
            raise BrowserAutomationError("Scroll direction must be up, down, top or bottom.")
        active = self._active_tab()
        if active is None:
            raise BrowserAutomationError("No active browser tab is available.")
        result = self._call(
            "page.scroll", tabId=self._active_tab_id, direction=direction,
            amount=max(100, min(1200, int(amount))),
        )
        self._check_cancelled()
        self._inventory.clear()
        return {
            "scroll_y": int(result.get("scroll_y") or 0),
            "scroll_height": int(result.get("scroll_height") or 0),
            "direction": direction,
            "interaction_verified": True,
        }

    def press_key(self, key):
        self._assert_owner()
        self._check_cancelled()
        allowed = {"Tab", "Escape", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End"}
        if key not in allowed:
            raise BrowserAutomationError("That key is not permitted for automatic browser navigation.")
        active = self._active_tab()
        if active is None:
            raise BrowserAutomationError("No active browser tab is available.")
        result = self._call("page.keypress", tabId=self._active_tab_id, key=key)
        self._check_cancelled()
        self._inventory.clear()
        return {
            "key_pressed": str(result.get("key_pressed") or key),
            "focus_changed": bool(result.get("focus_changed")),
            "interaction_verified": bool(result.get("interaction_verified")),
        }

    def wait_for_page(self, milliseconds=1000):
        self._assert_owner()
        self._check_cancelled()
        duration = max(250, min(10000, int(milliseconds)))
        active = self._active_tab()
        if active is None:
            raise BrowserAutomationError("No active browser tab is available.")
        result = self._call(
            "page.wait", tabId=self._active_tab_id,
            milliseconds=duration, timeout=(duration / 1000) + 5,
        )
        self._check_cancelled()
        self._inventory.clear()
        return {
            "waited_ms": int(result.get("waited_ms") or duration),
            "wait_verified": bool(result.get("wait_verified")),
            "url": str(result.get("url") or ""),
            "title": str(result.get("title") or ""),
            "interaction_verified": bool(result.get("wait_verified")),
        }

    def geolocate(self):
        active = self._active_tab()
        if active is None:
            raise BrowserAutomationError("Open Google Maps or another location-aware page first.")
        result = self._call("page.geolocate", tabId=self._active_tab_id, timeout=20)
        self._check_cancelled()
        if not result.get("location_verified"):
            raise BrowserAutomationError("The browser did not verify your location.")
        return {
            "latitude": float(result["latitude"]),
            "longitude": float(result["longitude"]),
            "accuracy_meters": float(result.get("accuracy_meters") or 0),
            "location_verified": True,
            "message": "Coordinates returned by the browser's location permission system.",
        }

    def history(self, operation):
        if operation not in {"back", "forward", "reload"}:
            raise BrowserAutomationError("Unsupported browser history operation.")
        active = self._active_tab()
        if active is None:
            raise BrowserAutomationError("No active browser tab is available.")
        result = self._call("page.history", tabId=self._active_tab_id, direction=operation)
        self._check_cancelled()
        self._current_url = str(result.get("url") or "")
        self._inventory.clear()
        return {"url": self._current_url, "title": str(result.get("title") or ""),
                "destination_verified": bool(result.get("destination_verified"))}

    def set_persistence(self, enabled):
        raise BrowserAutomationError("VICE uses your existing browser profile; separate profile persistence does not apply.")

    def clear_persistent_profile(self):
        raise BrowserAutomationError("VICE never deletes your personal browser profile or cookies.")

    def shutdown(self):
        self._inventory.clear()
        self.bridge.shutdown()
