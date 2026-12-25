"""Thread-affine browser workspace service for the supplied VICE UI.

All real-browser bridge and PolicyBroker operations are serialized on one worker
thread. The UI receives bounded proposal metadata and inspected page data.
"""
from __future__ import annotations

import queue
import re
import threading
from time import monotonic

from PySide6.QtCore import QThread, Signal


_ALLOWED_BROWSER_OPERATIONS = frozenset({
    "status", "reconnect", "propose_navigate", "propose_allow_domain", "propose_click",
    "propose_type", "propose_sensitive_type", "propose_search", "propose_history", "propose_select",
    "propose_toggle", "propose_scroll", "propose_keypress", "propose_wait", "propose_submit", "propose_close",
    "propose_persistence", "propose_clear_profile", "inspect", "run_workflow",
    "approve", "reject", "emergency_stop", "resume",
    "propose_new_tab", "propose_switch_tab", "propose_close_tab",
})

_SENSITIVE_SEARCH_TEXT = re.compile(
    r"\b(?:password|passcode|otp|one[- ]time code|api key|private key|secret|"
    r"cvv|security code|ssn|social security|aadhaar|pan number|passport number|"
    r"bank account|account number|medical record|diagnosis|patient id)\b|"
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b|"
    r"(?<!\d)(?:\+?\d[\d ().-]{8,}\d)(?!\d)",
    re.IGNORECASE,
)
_SENSITIVE_LINK_ACTION = re.compile(
    r"\b(?:delete|remove|logout|log out|sign out|unsubscribe|purchase|buy|pay|"
    r"checkout|confirm|submit|cancel|authorize|connect|download|export|reset|"
    r"enable|disable|revoke)\b",
    re.IGNORECASE,
)

from vice import database
from vice.browser_bridge_adapter import BrowserBridgeBrowser
from vice.policy import PolicyBroker
from vice.cancellation import EmergencyStopCoordinator


class BrowserWorkspaceService:
    def __init__(self, coordinator=None, planner_client=None):
        database.initialize()
        self.coordinator = coordinator or EmergencyStopCoordinator()
        self.browser = None
        self.policy = PolicyBroker(coordinator=self.coordinator)
        self._pending = {}
        self._paused_workflow = None
        self._planner_client = planner_client

    def _ensure_browser(self):
        if self.browser is None:
            self.browser = BrowserBridgeBrowser(cancellation_event=self.coordinator.snapshot().event)
        return self.browser

    @staticmethod
    def _proposal_payload(proposal):
        return {
            "action_id": proposal.action_id,
            "fingerprint": proposal.fingerprint,
            "operation": proposal.operation,
            "target": proposal.target,
            "parameters": list(proposal.parameters),
            "expires_at": proposal.expires_at,
        }

    def _remember(self, proposal):
        now = monotonic()
        for action_id, pending in tuple(self._pending.items()):
            if now >= pending.expires_at:
                self._pending.pop(action_id, None)
        while len(self._pending) >= 64:
            self._pending.pop(next(iter(self._pending)))
        self._pending[proposal.action_id] = proposal
        return self._proposal_payload(proposal)

    def status(self):
        # Start the bridge on first use, but never silently reconnect after the
        # user explicitly disconnected it.
        browser = self._ensure_browser()
        status = browser.status()
        if status.get("bridge_connected") and "tabs" not in status:
            try:
                status["tabs"] = browser.list_tabs()
            except Exception:
                status["tabs"] = []
        else:
            status.setdefault("tabs", [])
        return status

    def reconnect(self):
        if self.browser is not None:
            try:
                self.browser.shutdown()
            except Exception:
                pass
            self.browser = None
        browser = self._ensure_browser()
        return browser.status()

    def _execute_direct(self, proposal):
        """Consume a validated proposal when the user directly invoked a safe browser control."""
        payload = self._remember(proposal)
        result = self.approve(payload["action_id"], payload["fingerprint"], resume_workflow=False)
        result["auto_executed"] = True
        return result

    def propose_navigate(self, url):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_navigate(str(url), browser)
        return self._execute_direct(proposal)

    def propose_new_tab(self, url):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_navigate(str(url), browser, new_tab=True)
        return self._execute_direct(proposal)

    def propose_switch_tab(self, tab_id):
        browser = self._ensure_browser()
        return self._execute_direct(self.policy.propose_browser_switch_tab(tab_id, browser))

    def propose_new_blank_tab(self):
        browser = self._ensure_browser()
        return self._execute_direct(self.policy.propose_browser_new_blank_tab())

    def propose_close_tab(self, tab_id):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_close_tab(tab_id, browser)
        if len(proposal.parameters) > 1 and proposal.parameters[1] == "vice_created":
            return self._execute_direct(proposal)
        return self._remember(proposal)

    def propose_allow_domain(self, domain):
        self._ensure_browser()
        return self._remember(self.policy.propose_browser_allow_domain(str(domain)))

    def propose_click(self, element_id):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_click(str(element_id), browser)
        label = proposal.parameters[2] if len(proposal.parameters) > 2 else ""
        href = proposal.parameters[3] if len(proposal.parameters) > 3 else ""
        # A verified, allowlisted informational link is ordinary navigation.
        # Sensitive destinations/actions and controls remain approval-gated.
        requires_approval = len(proposal.parameters) > 4 and proposal.parameters[4] == "approval"
        if not requires_approval and not _SENSITIVE_LINK_ACTION.search(f"{label} {href}"):
            return self._execute_direct(proposal)
        return self._remember(proposal)

    def propose_type(self, element_id, text):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_type(str(element_id), str(text), browser)
        return self._execute_direct(proposal)

    def propose_sensitive_type(self, element_id, text):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_sensitive_type(str(element_id), str(text), browser)
        return self._remember(proposal)

    def propose_search(self, element_id, text):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_search(str(element_id), str(text), browser)
        query = proposal.parameters[-1] if proposal.parameters else str(text)
        if _SENSITIVE_SEARCH_TEXT.search(str(query)):
            return self._remember(proposal)
        return self._execute_direct(proposal)

    def propose_history(self, operation):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_history(str(operation), browser)
        return self._execute_direct(proposal)

    def propose_submit(self, element_id):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_submit(str(element_id), browser)
        return self._remember(proposal)

    def propose_select(self, element_id, value):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_select(str(element_id), str(value), browser)
        if len(proposal.parameters) > 4 and proposal.parameters[4] == "approval":
            return self._remember(proposal)
        return self._execute_direct(proposal)

    def propose_toggle(self, element_id, checked):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_toggle(str(element_id), bool(checked), browser)
        if len(proposal.parameters) > 4 and proposal.parameters[4] == "approval":
            return self._remember(proposal)
        return self._execute_direct(proposal)

    def propose_scroll(self, direction, amount=600):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_scroll(str(direction), int(amount), browser)
        return self._execute_direct(proposal)

    def propose_keypress(self, key):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_keypress(str(key), browser)
        return self._execute_direct(proposal)

    def propose_wait(self, milliseconds=1000):
        browser = self._ensure_browser()
        proposal = self.policy.propose_browser_wait(int(milliseconds), browser)
        return self._execute_direct(proposal)

    def propose_persistence(self, enabled):
        return self._remember(self.policy.propose_browser_persistence(bool(enabled)))

    def propose_clear_profile(self):
        browser = self._ensure_browser()
        return self._remember(self.policy.propose_browser_clear_profile(browser))

    def propose_close(self):
        if self.browser is None:
            raise RuntimeError("No connected VICE browser extension is available to disconnect.")
        status = self.browser.status()
        if not status.get("bridge_connected", status.get("open")):
            raise RuntimeError("No connected VICE browser extension is available to disconnect.")
        proposal = self.policy.propose_browser_close()
        return self._execute_direct(proposal)

    def inspect(self):
        if self.browser is None or not self.browser.status().get("open"):
            raise RuntimeError("Connect the VICE extension and open a website in your normal browser first.")
        return self.browser.inspect()

    def run_workflow(self, request, context_messages=None, _completed_actions=None, _page=None):
        """Execute a bounded, inspect-after-each-step browser workflow."""
        if self._planner_client is None:
            raise RuntimeError("Natural-language browser planning is unavailable in this session.")
        from urllib.parse import parse_qs, urlparse
        from vice.browser_planner import (
            BrowserWorkflowPlanner,
            MAX_BROWSER_WORKFLOW_STEPS,
            resolve_browser_search_url,
            resolve_known_website_request,
        )

        planner = BrowserWorkflowPlanner(self._planner_client)
        browser = self._ensure_browser()
        completed = list(_completed_actions or [])
        search_url = resolve_browser_search_url(str(request))
        if search_url:
            search_values = [
                value
                for values in parse_qs(urlparse(search_url).query).values()
                for value in values
            ]
            if any(_SENSITIVE_SEARCH_TEXT.search(value) for value in search_values):
                return {
                    "state": "stopped",
                    "verified": False,
                    "message": (
                        "VICE did not send this search because the query appears to contain "
                        "sensitive personal information or credentials. Remove those details and try again."
                    ),
                    "completed_actions": completed,
                }

        browser_status = browser.status()
        connected = bool(browser_status.get(
            "bridge_connected", browser_status.get("open")
        ))
        launched_default_browser = False
        if not connected:
            website_request, website_url = resolve_known_website_request(str(request))
            direct_url = re.fullmatch(
                r"\s*(?:please\s+)?(?:open|visit|go\s+to|navigate\s+to)\s+"
                r"(?P<url>https?://[^\s]+|www\.[^\s]+)\s*[.!?]*\s*$",
                str(request), re.I,
            )
            blank_tab_request = bool(re.fullmatch(
                r"\s*(?:please\s+)?open\s+(?:a\s+)?new\s+tab\s*[.!?]*\s*$",
                str(request), re.I,
            ))
            bootstrap_target = website_url or search_url
            if not bootstrap_target and direct_url:
                bootstrap_target = direct_url.group("url")
                if bootstrap_target.startswith("www."):
                    bootstrap_target = "https://" + bootstrap_target
            if not bootstrap_target and not blank_tab_request:
                return {
                    "state": "stopped",
                    "verified": False,
                    "message": (
                        "VICE's browser extension is not connected. Open your selected default "
                        "Chrome or Edge profile and enable the VICE Real Browser Control extension."
                    ),
                    "completed_actions": completed,
                }
            if bootstrap_target:
                try:
                    browser._validate_navigation_url(bootstrap_target)
                except Exception as exc:
                    return {
                        "state": "stopped",
                        "verified": False,
                        "message": safe_user_error(exc),
                        "completed_actions": completed,
                    }
            import webbrowser
            try:
                opened = bool(webbrowser.open("about:blank", new=2))
            except Exception:
                opened = False
            if not opened:
                return {
                    "state": "stopped",
                    "verified": False,
                    "message": "VICE could not open your system-default browser. Open Chrome or Edge and try again.",
                    "completed_actions": completed,
                }
            waiter = getattr(browser, "wait_for_connection", None)
            if not callable(waiter) or not waiter(timeout=20):
                return {
                    "state": "stopped",
                    "verified": False,
                    "message": (
                        "Your default browser was opened, but its VICE extension did not connect. "
                        "Load the VICE extension in that browser, enable it, and approve website access."
                    ),
                    "completed_actions": completed,
                }
            launched_default_browser = True
            page = browser.inspect_optional()
            if page is None:
                return {
                    "state": "stopped",
                    "verified": False,
                    "message": "The extension connected, but VICE could not identify the active browser tab.",
                    "completed_actions": completed,
                }
            completed.append({
                "operation": "open_default_browser",
                "result": {"connection_verified": True, "url": str(page.get("url") or "")},
            })
            if bootstrap_target:
                try:
                    navigation_result = browser.navigate(bootstrap_target)
                except Exception as exc:
                    return {
                        "state": "stopped",
                        "verified": False,
                        "message": safe_user_error(exc),
                        "completed_actions": completed,
                    }
                if not navigation_result.get("destination_verified"):
                    return {
                        "state": "stopped",
                        "verified": False,
                        "message": "The default browser connected, but VICE could not verify the requested website.",
                        "completed_actions": completed,
                    }
                completed.append({
                    "operation": "navigate",
                    "target": bootstrap_target,
                    "result": {
                        key: navigation_result[key]
                        for key in ("url", "title", "destination_verified", "query_verified", "result_count")
                        if key in navigation_result
                    },
                })
                page = browser.inspect_optional()
                if page is None:
                    return {
                        "state": "stopped",
                        "verified": False,
                        "message": "VICE opened the requested website but could not inspect the resulting browser tab.",
                        "completed_actions": completed,
                    }
            if blank_tab_request and str(page.get("url") or "") == "about:blank":
                return {
                    "state": "verified",
                    "verified": True,
                    "message": "Opened a new blank tab in your system-default Chrome or Edge browser.",
                    "url": "about:blank",
                    "title": str(page.get("title") or "Blank tab"),
                    "completed_actions": completed,
                }
        else:
            page = _page if _page is not None else browser.inspect_optional()
        if page is None:
            return {
                "state": "stopped",
                "verified": False,
                "message": "VICE could not inspect the active tab in your connected browser.",
                "completed_actions": completed,
            }
        for _index in range(MAX_BROWSER_WORKFLOW_STEPS):
            self.coordinator.require_running()
            try:
                action = planner.next_action(
                    str(request), page, completed,
                    conversation_context=context_messages,
                )
            except ValueError as exc:
                # Planner-side privacy and schema validation are user-safe
                # workflow stops, not uncaught worker exceptions.
                return {
                    "state": "stopped",
                    "verified": False,
                    "message": str(exc),
                    "completed_actions": completed,
                }
            # Emergency Stop may be pressed while the local model is planning.
            # Recheck before any planner-produced action or completion is accepted.
            self.coordinator.require_running()
            if action.operation in {"done", "unsupported"}:
                if action.operation == "done" and page is not None:
                    last_result = completed[-1].get("result", {}) if completed else {}
                    request_text = str(request)
                    page_text = str(page.get("text") or "")
                    private_content_hidden = bool(re.search(
                        r"private email content is hidden|private or local-network address|"
                        r"browser page is restricted by chrome or edge",
                        page_text, re.I,
                    ))
                    read_only_intent = bool(re.search(
                        r"\b(?:read|summarize|describe|inspect)\b|"
                        r"\bwhat(?:'s|\s+is)\s+on\s+(?:this|the|current)\s+page\b",
                        request_text, re.I,
                    ))
                    private_mail_intent = bool(re.search(
                        r"\b(?:read|summarize|show|list|search|find|reply|send|compose|archive|delete)\b"
                        r".{0,80}\b(?:emails?|e-mails?|mail|messages?|inbox)\b",
                        request_text, re.I,
                    ))
                    if private_content_hidden and (read_only_intent or private_mail_intent):
                        return {
                            "state": "unsupported",
                            "verified": False,
                            "message": (
                                "VICE can open this mail site, but its privacy guard does not expose private "
                                "email content to the browser agent. I cannot read or summarize this page."
                            ),
                            "url": page.get("url", ""),
                            "title": page.get("title", ""),
                            "completed_actions": completed,
                        }
                    read_only_request = bool(
                        read_only_intent and page_text.strip() and not private_content_hidden
                    )
                    requires_playback = bool(re.search(
                        r"\b(?:play|playing|listen\s+to|watch)\b",
                        request_text, re.I,
                    ))
                    requires_location = bool(re.search(
                        r"\b(?:find|get|show|tell\s+me)\b.{0,50}\b(?:my\s+)?coordinates\b|"
                        r"\bwhere\s+am\s+i\b|\bmy\s+current\s+location\b",
                        request_text, re.I,
                    ))
                    explicit_interaction_request = bool(re.search(
                        r"\b(?:click|tap|press|fill|type|enter|select|choose|toggle|"
                        r"turn\s+on|turn\s+off|scroll|switch\s+tab|close\s+tab|wait)\b",
                        request_text, re.I,
                    ))
                    action_results = [
                        item.get("result", {}) for item in completed
                        if isinstance(item.get("result"), dict)
                    ]
                    requires_search = bool(
                        re.search(
                            r"\bsearch\s+for\b|\bsearch\s+(?:google|youtube|bing|duckduckgo)\b",
                            request_text, re.I,
                        )
                        or (
                            re.search(r"\blook\s+up\b", request_text, re.I)
                            and not requires_location
                        )
                    )
                    requires_submission = bool(re.search(
                        r"\b(?:submit(?:\s+(?:the\s+)?form)?|send\s+(?:the\s+)?(?:message|email)|"
                        r"book|reserve|place\s+(?:the\s+)?order|purchase|pay|apply(?:\s+for)?)\b",
                        request_text, re.I,
                    ))
                    requires_tab_close = bool(re.search(
                        r"\bclose\b.{0,60}\btabs?\b", request_text, re.I
                    ))
                    terminal_evidence = any(
                        item.get("destination_verified")
                        or item.get("query_verified")
                        or item.get("media_playing")
                        or item.get("location_verified")
                        or item.get("tab_closed")
                        or item.get("submission_confirmed")
                        or item.get("interaction_verified")
                        for item in action_results
                    )
                    required_evidence = []
                    if requires_playback:
                        required_evidence.append(any(item.get("media_playing") for item in action_results))
                    if requires_location:
                        required_evidence.append(any(item.get("location_verified") for item in action_results))
                    if requires_search:
                        required_evidence.append(any(item.get("query_verified") for item in action_results))
                    if requires_submission:
                        required_evidence.append(any(item.get("submission_confirmed") for item in action_results))
                    if requires_tab_close:
                        required_evidence.append(any(item.get("tab_closed") for item in action_results))
                    verified = bool(
                        (terminal_evidence and all(required_evidence))
                        or (read_only_request and not completed)
                    )
                    completion_message = action.explanation
                    location_result = next(
                        (item for item in reversed(action_results) if item.get("location_verified")), {}
                    )
                    playback_verified = any(item.get("media_playing") for item in action_results)
                    tab_close_verified = any(item.get("tab_closed") for item in action_results)
                    submission_verified = any(item.get("submission_confirmed") for item in action_results)
                    if verified and location_result:
                        completion_message += (
                            f" Coordinates: {location_result.get('latitude')}, {location_result.get('longitude')} "
                            f"(accuracy approximately {location_result.get('accuracy_meters')} metres)."
                        )
                    if verified and requires_playback and playback_verified:
                        completion_message += " Audio/video playback is active in your browser."
                    if verified and requires_tab_close and tab_close_verified:
                        completion_message += " The requested browser tab(s) were closed."
                    if verified and requires_submission and submission_verified:
                        completion_message += " The page displayed a submission confirmation."
                    return {
                        "state": "verified" if verified else "unverified",
                        "verified": verified,
                        "message": (
                            completion_message if verified else
                            "The planner believes the goal is complete, but VICE could not independently verify the final action."
                        ),
                        "url": page.get("url", ""),
                        "title": page.get("title", ""),
                        "completed_actions": completed,
                    }
                return {
                    "state": "stopped",
                    "verified": False,
                    "message": action.explanation or "VICE could not safely continue the browser workflow.",
                    "completed_actions": completed,
                }

            try:
                if action.operation == "navigate":
                    result = self.propose_navigate(action.target)
                elif action.operation == "new_tab":
                    result = (
                        self.propose_new_blank_tab()
                        if action.target == "about:blank"
                        else self.propose_new_tab(action.target)
                    )
                elif action.operation == "switch_tab":
                    result = self.propose_switch_tab(action.target)
                elif action.operation == "close_tab":
                    result = self.propose_close_tab(action.target)
                elif action.operation == "history":
                    result = self.propose_history(action.target)
                elif action.operation == "locate":
                    result = self._execute_direct(
                        self.policy.propose_browser_geolocate(self._ensure_browser())
                    )
                elif action.operation == "click":
                    result = self.propose_click(action.element_id)
                elif action.operation == "search":
                    result = self.propose_search(action.element_id, action.text)
                elif action.operation == "type":
                    result = self.propose_type(action.element_id, action.text)
                elif action.operation == "type_sensitive":
                    if action.text not in str(request):
                        raise PermissionError(
                            "Sensitive contact details must appear verbatim in the current user request. "
                            "VICE will not reuse them from earlier messages or memory."
                        )
                    result = self.propose_sensitive_type(action.element_id, action.text)
                elif action.operation == "select":
                    result = self.propose_select(action.element_id, action.text)
                elif action.operation == "submit":
                    result = self.propose_submit(action.element_id)
                elif action.operation == "toggle":
                    result = self.propose_toggle(action.element_id, action.target == "on")
                elif action.operation == "scroll":
                    result = self.propose_scroll(action.target, int(action.text or 600))
                elif action.operation == "keypress":
                    result = self.propose_keypress(action.target)
                elif action.operation == "wait":
                    result = self.propose_wait(int(action.target))
                else:
                    return {
                        "state": "stopped",
                        "verified": False,
                        "message": "VICE's browser planner returned an unsupported operation.",
                        "completed_actions": completed,
                    }
            except PermissionError as exc:
                target_host = ""
                if action.operation in {"navigate", "new_tab"}:
                    target_host = urlparse(action.target).hostname or ""
                elif action.operation == "click":
                    item = self._ensure_browser().describe_element(action.element_id) or {}
                    target_host = urlparse(str(item.get("href") or "")).hostname or ""
                if target_host:
                    proposal = self.propose_allow_domain(target_host)
                    self._paused_workflow = {
                        "request": str(request),
                        "context_messages": context_messages,
                        "completed": list(completed),
                        "resume_mode": "replan",
                        "pending_action": None,
                    }
                    return {
                        "state": "approval_required",
                        "verified": False,
                        "message": f"{exc} Approve this domain and VICE will continue the workflow automatically.",
                        "proposal": proposal,
                        "completed_actions": completed,
                    }
                raise

            if not result.get("auto_executed"):
                self._paused_workflow = {
                    "request": str(request),
                    "context_messages": context_messages,
                    "completed": list(completed),
                    "resume_mode": "after_action",
                    "pending_action": {
                        "operation": action.operation,
                        "target": action.target,
                        "element_id": action.element_id,
                        "explanation": action.explanation,
                    },
                }
                return {
                    "state": "approval_required",
                    "verified": False,
                    "message": "VICE paused because this browser action requires your explicit approval.",
                    "proposal": result,
                    "completed_actions": completed,
                }

            raw_result = (
                result.get("result")
                if isinstance(result, dict) and isinstance(result.get("result"), dict)
                else result
            )
            if action.operation == "click" and raw_result.get("external_redirect_host"):
                evidence = {
                    key: raw_result[key]
                    for key in (
                        "url", "title", "navigation_attempted", "destination_verified",
                        "external_redirect_host",
                    )
                    if key in raw_result
                }
                completed.append({
                    "operation": action.operation,
                    "target": action.target,
                    "element_id": action.element_id,
                    "explanation": action.explanation,
                    "result": evidence,
                })
                redirect_host = str(raw_result["external_redirect_host"])
                proposal = self.propose_allow_domain(redirect_host)
                self._paused_workflow = {
                    "request": str(request),
                    "context_messages": context_messages,
                    "completed": list(completed),
                    "resume_mode": "replan",
                    "pending_action": None,
                }
                return {
                    "state": "approval_required",
                    "verified": False,
                    "message": (
                        "The clicked link redirected to another website. "
                        "VICE paused before inspecting that destination."
                    ),
                    "proposal": proposal,
                    "completed_actions": completed,
                }
            if action.operation == "submit" and raw_result.get("external_redirect_host"):
                evidence = {
                    key: raw_result[key]
                    for key in (
                        "url", "title", "submission_attempted", "navigation_observed",
                        "form_method", "form_action", "external_redirect_host",
                    )
                    if key in raw_result
                }
                completed.append({
                    "operation": action.operation,
                    "target": action.target,
                    "element_id": action.element_id,
                    "explanation": action.explanation,
                    "result": evidence,
                })
                redirect_host = str(raw_result["external_redirect_host"])
                proposal = self.propose_allow_domain(redirect_host)
                self._paused_workflow = {
                    "request": str(request),
                    "context_messages": context_messages,
                    "completed": list(completed),
                    "resume_mode": "replan",
                    "pending_action": None,
                }
                return {
                    "state": "approval_required",
                    "verified": False,
                    "message": (
                        "The approved form submission redirected to another website. "
                        "VICE paused before inspecting that destination."
                    ),
                    "proposal": proposal,
                    "completed_actions": completed,
                }
            navigation_needs_verification = (
                action.operation in {"navigate", "new_tab", "switch_tab", "history"}
                or (
                    action.operation == "click"
                    and bool(raw_result.get("navigation_attempted"))
                )
            )
            if action.operation == "submit" and not raw_result.get("submission_attempted"):
                return {
                    "state": "stopped",
                    "verified": False,
                    "message": "VICE did not receive confirmation that the approved form submission was attempted.",
                    "completed_actions": completed,
                }
            if navigation_needs_verification and not raw_result.get("destination_verified"):
                return {
                    "state": "stopped",
                    "verified": False,
                    "message": "VICE could not verify the requested destination and stopped before taking another browser action.",
                    "url": str(raw_result.get("url") or ""),
                    "completed_actions": completed,
                }
            evidence = {
                key: raw_result[key]
                for key in (
                    "url", "title", "status", "query_verified",
                    "result_count", "destination_verified", "navigation_attempted",
                    "media_playing", "media_count", "interaction_verified",
                    "selected", "selected_label", "selected_value", "checked", "toggled",
                    "scroll_y", "scroll_height", "direction", "key_pressed",
                    "waited_ms", "wait_verified", "submission_attempted",
                    "navigation_observed", "form_method", "form_action", "external_redirect_host",
                    "entered", "submitted", "sensitive_field", "location_verified", "latitude", "longitude", "accuracy_meters",
                    "tab_closed",
                )
                if isinstance(raw_result, dict) and key in raw_result
            }
            completed.append({
                "operation": action.operation,
                "target": action.target,
                "element_id": action.element_id,
                "explanation": action.explanation,
                "result": evidence,
            })
            page = self.inspect()
        return {
            "state": "stopped",
            "verified": False,
            "message": "VICE reached the browser workflow step limit before confirming the requested goal.",
            "completed_actions": completed,
            "url": page.get("url", "") if page else "",
        }

    def approve(self, action_id, fingerprint, resume_workflow=True):
        proposal = self._pending.pop(str(action_id), None)
        if proposal is None:
            raise PermissionError("This browser proposal is missing, expired, or already used.")
        approved = self.policy.approve(proposal.action_id, str(fingerprint))
        operation = approved.operation
        params = approved.parameters
        browser = self._ensure_browser()
        disconnected_status = None

        if operation == "browser_navigate":
            result = browser.open_new_tab(params[1]) if params[0] == "new_tab" else browser.navigate(params[1])
        elif operation == "browser_tab_new":
            result = browser.open_new_tab("about:blank")
        elif operation == "browser_tab_activate":
            result = browser.switch_tab(params[0])
        elif operation == "browser_tab_close":
            result = browser.close_tab(params[0])
        elif operation == "browser_geolocate":
            result = browser.geolocate()
        elif operation == "browser_click":
            result = browser.click(params[1], params[2], params[3])
        elif operation == "browser_type":
            result = browser.type_text(params[1], params[2], params[3])
        elif operation == "browser_sensitive_type":
            result = browser.type_sensitive_text(params[1], params[2], params[3])
        elif operation == "browser_search":
            result = browser.search(params[1], params[2], params[3])
        elif operation == "browser_select":
            result = browser.select_option(params[1], params[2], params[3])
        elif operation == "browser_submit":
            result = browser.submit_form(params[1], params[2])
        elif operation == "browser_toggle":
            result = browser.toggle_control(params[1], params[2], params[3] == "on")
        elif operation == "browser_scroll":
            result = browser.scroll(params[0], int(params[1]))
        elif operation == "browser_keypress":
            result = browser.press_key(params[0])
        elif operation == "browser_wait":
            result = browser.wait_for_page(int(params[0]))
        elif operation == "browser_history":
            result = browser.history(params[0])
        elif operation == "browser_allow_domain":
            result = {"allowed_domain": browser.allow_domain(params[0])}
        elif operation == "browser_session_persistence":
            result = {"persistent": browser.set_persistence(params[1] == "on")}
        elif operation == "browser_session_clear":
            result = {"cleared_profile": browser.clear_persistent_profile()}
        elif operation == "browser_close":
            disconnected_status = browser.status()
            browser.shutdown()
            disconnected_status.update({
                "open": False,
                "bridge_connected": False,
                "connected_browser": "",
                "url": "",
                "tabs": [],
            })
            result = {"message": "VICE disconnected. Your Chrome/Edge browser and tabs remain open. Use Reconnect Extension to pair again."}
        else:
            raise PermissionError("Unsupported browser operation.")
        response = {
            "operation": operation,
            "result": result,
            "status": disconnected_status if disconnected_status is not None else self.status(),
        }
        paused = self._paused_workflow if resume_workflow else None
        if operation == "browser_submit" and paused is None:
            if isinstance(result, dict) and result.get("external_redirect_host"):
                redirect_host = str(result["external_redirect_host"])
                proposal = self.propose_allow_domain(redirect_host)
                response["result"]["message"] = (
                    f"The approved form submission redirected to {redirect_host}. "
                    "VICE paused before inspecting that destination."
                )
                response["workflow"] = {
                    "state": "approval_required",
                    "verified": False,
                    "message": response["result"]["message"],
                    "proposal": proposal,
                    "completed_actions": [],
                }
                return response
            browser.wait_for_page(1000)
            page = self.inspect()
            confirmation = bool(re.search(
                r"thank you|successfully submitted|submission received|response has been recorded|"
                r"order confirmed|booking confirmed|application submitted|message sent|changes saved|"
                r"your order has been placed|your message was sent|successfully sent",
                str(page.get("text") or ""), re.I,
            ))
            response["result"]["submission_confirmed"] = confirmation
            response["result"]["message"] = (
                "VICE submitted the form and verified the page's confirmation."
                if confirmation else
                "VICE attempted the form submission but could not find a recognizable confirmation. "
                "It did not claim the submission succeeded."
            )
            response["status"] = self.status()
            response["workflow"] = {
                "state": "verified" if confirmation else "unverified",
                "verified": confirmation,
                "message": response["result"]["message"],
                "url": page.get("url", ""),
                "title": page.get("title", ""),
                "completed_actions": [{
                    "operation": "submit",
                    "result": {
                        "submission_attempted": bool(result.get("submission_attempted")),
                        "submission_confirmed": confirmation,
                    },
                }],
            }
            return response
        if paused is not None:
            self._paused_workflow = None
            completed = list(paused.get("completed") or [])
            if paused.get("resume_mode") == "after_action":
                evidence = {
                    key: result[key]
                    for key in (
                        "url", "title", "status", "query_verified", "result_count",
                        "destination_verified", "navigation_attempted", "media_playing",
                        "media_count", "interaction_verified", "selected", "selected_label",
                        "selected_value", "checked", "toggled", "scroll_y", "scroll_height",
                        "direction", "key_pressed", "waited_ms", "wait_verified",
                        "submission_attempted", "submission_confirmed", "navigation_observed", "form_method", "form_action",
                        "external_redirect_host", "entered", "submitted", "sensitive_field", "location_verified", "latitude", "longitude",
                        "accuracy_meters", "tab_closed",
                    )
                    if isinstance(result, dict) and key in result
                }
                pending_action = dict(paused.get("pending_action") or {})
                completed.append({**pending_action, "result": evidence})
                if isinstance(result, dict) and result.get("external_redirect_host"):
                    redirect_host = str(result["external_redirect_host"])
                    proposal = self.propose_allow_domain(redirect_host)
                    self._paused_workflow = {
                        "request": paused["request"],
                        "context_messages": paused.get("context_messages"),
                        "completed": list(completed),
                        "resume_mode": "replan",
                        "pending_action": None,
                    }
                    response["workflow"] = {
                        "state": "approval_required",
                        "verified": False,
                        "message": (
                            "The approved form submission redirected to another website. "
                            "VICE paused before inspecting that destination."
                        ),
                        "proposal": proposal,
                        "completed_actions": completed,
                    }
                    return response
            pending_submission = next((
                item for item in reversed(completed)
                if item.get("operation") == "submit"
                and isinstance(item.get("result"), dict)
                and item["result"].get("submission_attempted")
                and not item["result"].get("submission_confirmed")
            ), None)
            if pending_submission is not None:
                browser.wait_for_page(1000)
            page = self.inspect()
            if pending_submission is not None:
                confirmation = bool(re.search(
                    r"thank you|successfully submitted|submission received|response has been recorded|"
                    r"order confirmed|booking confirmed|application submitted|message sent|changes saved|"
                    r"your order has been placed|your message was sent|successfully sent",
                    str(page.get("text") or ""), re.I,
                ))
                pending_submission["result"]["submission_confirmed"] = confirmation
                if not confirmation:
                    response["workflow"] = {
                        "state": "unverified",
                        "verified": False,
                        "message": (
                            "The form submission was attempted, but VICE could not find a recognizable "
                            "confirmation on the resulting page. It stopped before taking another action."
                        ),
                        "url": page.get("url", ""),
                        "title": page.get("title", ""),
                        "completed_actions": completed,
                    }
                    return response
            response["workflow"] = self.run_workflow(
                paused["request"], paused.get("context_messages"),
                _completed_actions=completed, _page=page,
            )
        return response

    def reject(self, action_id):
        self._pending.pop(str(action_id), None)
        self._paused_workflow = None
        self.policy.reject(str(action_id))
        return {"message": "Browser action rejected. No browser action was executed."}

    def emergency_stop(self):
        self.policy.stop()
        self._pending.clear()
        self._paused_workflow = None
        if self.browser is not None:
            self.browser.cancel()
        return {"message": "Browser actions stopped by VICE Emergency Stop."}

    def resume(self):
        self.policy.resume()
        if self.browser is not None:
            self.browser.resume()
            self.browser.set_cancellation_event(self.coordinator.snapshot().event)
        return {"message": "Browser actions resumed."}

    def shutdown(self):
        self.policy.stop()
        if self.browser is not None:
            try:
                self.browser.shutdown()
            finally:
                self.browser = None
                self._pending.clear()
                self._paused_workflow = None


class BrowserTaskWorker(QThread):
    completed = Signal(str, object)
    failed = Signal(str, str)

    def __init__(self, parent=None, *, coordinator=None, planner_client=None):
        super().__init__(parent)
        self._coordinator = coordinator or EmergencyStopCoordinator()
        self._planner_client = planner_client
        self._queue = queue.Queue()
        self._service = None
        self._stopping = threading.Event()
        self._cancel_requested = threading.Event()
        self._busy = threading.Event()
        self._emergency_stop_requested = threading.Event()
        self._lifecycle_lock = threading.Lock()

    @property
    def busy(self):
        # Include queued operations so Gaming Mode cannot close VICE between jobs.
        return self._busy.is_set() or not self._queue.empty()

    def submit(self, request_id, operation, **kwargs):
        if self._stopping.is_set():
            raise RuntimeError("Browser worker is stopping.")
        selected = str(operation)
        if selected not in _ALLOWED_BROWSER_OPERATIONS:
            raise ValueError("Unsupported browser worker operation.")
        if selected not in {"emergency_stop", "resume"}:
            self._coordinator.require_running()
        with self._lifecycle_lock:
            if self._stopping.is_set():
                raise RuntimeError("Browser worker is stopping.")
            self._queue.put((str(request_id), selected, kwargs, self._coordinator.generation))

    def cancel_current(self):
        if not self._busy.is_set():
            return False
        self._cancel_requested.set()
        service = self._service
        # BrowserBridgeBrowser.cancel() is thread-safe; no bridge or browser
        # command is issued from the UI thread.
        if service is not None and service.browser is not None:
            service.browser.cancel()
        return True

    def emergency_stop(self):
        self._coordinator.stop()
        self._emergency_stop_requested.set()
        self.cancel_current()
        self.submit("browser-emergency-stop", "emergency_stop")

    def resume_actions(self):
        self.submit("browser-resume", "resume")

    def run(self):
        try:
            self._service = BrowserWorkspaceService(
                self._coordinator, planner_client=self._planner_client
            )
        except Exception as exc:
            # Startup can fail before the worker enters its normal request loop
            # (for example, when database initialization is unavailable). Close
            # submission atomically and fail every request already queued.
            with self._lifecycle_lock:
                self._stopping.set()
                queued = []
                while True:
                    try:
                        item = self._queue.get_nowait()
                    except queue.Empty:
                        break
                    if item is not None:
                        queued.append(item)
            message = (
                "Browser service could not start: "
                f"{type(exc).__name__}: {str(exc)[:400]}"
            )
            for request_id, _operation, _kwargs, _generation in queued:
                self.failed.emit(request_id, message)
            return
        try:
            while not self._stopping.is_set():
                try:
                    item = self._queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                if item is None:
                    break
                request_id, operation, kwargs, queued_generation = item
                self._busy.set()
                try:
                    if operation not in {"emergency_stop", "resume"}:
                        if queued_generation != self._coordinator.generation:
                            raise PermissionError("Browser request was invalidated by VICE Emergency Stop.")
                        self._coordinator.require_running()
                        if self._emergency_stop_requested.is_set():
                            raise PermissionError("Emergency stop is active.")
                    method = getattr(self._service, operation, None)
                    if method is None or operation.startswith("_"):
                        raise ValueError("Unsupported browser operation.")
                    operation_snapshot = self._coordinator.snapshot()
                    result = method(**kwargs)
                    if operation not in {"emergency_stop", "resume"} and self._coordinator.is_cancelled(operation_snapshot):
                        raise PermissionError("Browser result suppressed by VICE Emergency Stop.")
                    if operation == "resume":
                        self._emergency_stop_requested.clear()
                    self.completed.emit(request_id, result)
                except Exception as exc:
                    self.failed.emit(request_id, f"{type(exc).__name__}: {exc}")
                finally:
                    self._busy.clear()
                    if self._cancel_requested.is_set():
                        self._cancel_requested.clear()
                        if (
                            not self._service.policy.emergency_stopped
                            and not self._emergency_stop_requested.is_set()
                            and self._service.browser is not None
                        ):
                            try:
                                self._service.browser.resume()
                            except Exception:
                                pass
        finally:
            if self._service is not None:
                try:
                    self._service.shutdown()
                except Exception:
                    pass
                self._service = None

    def stop(self):
        with self._lifecycle_lock:
            self._stopping.set()
            self._queue.put(None)
        self.cancel_current()
