import unittest
from unittest.mock import Mock, patch

from vice.cancellation import EmergencyStopCoordinator
from vice.supplied_ui.browser_ui_service import BrowserWorkspaceService


class FakeBrowser:
    def __init__(self, *, cancellation_event=None):
        self.cancellation_event = cancellation_event
        self.current_url = ""
        self.allowed = set()
        self.destination_verified = True
        self.closed = False
        self.navigations = []
        self.elements = []
        self.page_text = "Visible page content"
        self.external_redirect_host = ""
        self.inspect_count = 0
        self.media_playing = False
        self.submit_confirmation = True
        self._tabs = [{"id": 10, "title": "Starting page", "url": "",
                       "active": True, "vice_created": False}]
        self._active_tab_id = 10
        self._next_tab_id = 11
        self._vice_created_tab_ids = set()

    def is_domain_allowed(self, domain):
        return domain in self.allowed

    @staticmethod
    def _validate_navigation_url(url):
        from vice.browser import validate_public_url
        return validate_public_url(url)

    def wait_for_connection(self, timeout=20):
        if not self.current_url:
            self.current_url = "about:blank"
            self.closed = False
            active = next((tab for tab in self._tabs if tab["id"] == self._active_tab_id), None)
            if active is not None:
                active["url"] = "about:blank"
                active["title"] = "Blank tab"
        return True

    def navigate(self, url):
        self.current_url = url
        self.closed = False
        from urllib.parse import urlparse
        self.allowed.add(urlparse(url).hostname or "")
        self.navigations.append(url)
        active = next((tab for tab in self._tabs if tab["id"] == self._active_tab_id), None)
        if active is not None:
            active["url"] = url
            active["title"] = "Example"
        return {
            "url": url, "title": "Example", "status": 200,
            "destination_verified": self.destination_verified,
        }

    def open_new_tab(self, url="about:blank"):
        self.current_url = url
        self.closed = False
        from urllib.parse import urlparse
        if urlparse(url).hostname:
            self.allowed.add(urlparse(url).hostname)
        self.navigations.append(url)
        tab_id = self._next_tab_id
        self._next_tab_id += 1
        for tab in self._tabs:
            tab["active"] = False
        self._tabs.append({
            "id": tab_id, "title": "New tab", "url": url,
            "active": True, "vice_created": True,
        })
        self._active_tab_id = tab_id
        self._vice_created_tab_ids.add(tab_id)
        return {"url": url, "title": "New tab", "tab_id": tab_id,
                "destination_verified": True}

    def list_tabs(self):
        return [dict(tab) for tab in self._tabs]

    def is_vice_created_tab(self, tab_id):
        return int(tab_id) in self._vice_created_tab_ids

    def switch_tab(self, tab_id):
        target = int(tab_id)
        tab = next((item for item in self._tabs if item["id"] == target), None)
        if tab is None:
            raise RuntimeError("unknown fake tab")
        for item in self._tabs:
            item["active"] = item["id"] == target
        self._active_tab_id = target
        self.current_url = tab["url"]
        self.closed = False
        return {"tab_id": target, "url": self.current_url, "destination_verified": True}

    def close_tab(self, tab_id):
        target = int(tab_id)
        self._tabs = [item for item in self._tabs if item["id"] != target]
        self._vice_created_tab_ids.discard(target)
        if target == self._active_tab_id:
            active = self._tabs[-1] if self._tabs else None
            self._active_tab_id = active["id"] if active else None
            self.current_url = active["url"] if active else ""
            if active:
                active["active"] = True
        return {"tab_id": target, "closed": True, "tab_closed": True}

    def allow_domain(self, domain):
        self.allowed.add(domain)
        return domain

    def describe_element(self, element_id):
        return next((item for item in self.elements if item.get("id") == element_id), None)

    def click(self, element_id, expected_label, expected_href):
        item = self.describe_element(element_id)
        if not item or item.get("label") != expected_label or item.get("href") != expected_href:
            raise RuntimeError("stale fake element")
        if expected_href:
            self.current_url = expected_href
            self.navigations.append(expected_href)
        return {
            "url": self.current_url,
            "title": "Example result",
            "destination_verified": bool(expected_href),
            "navigation_attempted": bool(expected_href),
            "interaction_verified": True,
            "media_playing": self.media_playing,
            "media_count": 1,
        }

    def geolocate(self):
        return {
            "location_verified": True,
            "latitude": 18.5204,
            "longitude": 73.8567,
            "accuracy_meters": 20,
        }

    def history(self, operation):
        return {
            "url": self.current_url,
            "title": "Example",
            "destination_verified": self.destination_verified,
        }

    def submit_form(self, element_id, expected_label):
        self.page_text = (
            "Thank you. Your response has been recorded."
            if self.submit_confirmation else "The request was sent. No confirmation was displayed."
        )
        if self.external_redirect_host:
            self.current_url = "https://" + self.external_redirect_host + "/checkout"
        return {
            "submission_attempted": True, "navigation_observed": True,
            "url": self.current_url, "title": "Submission complete",
            "form_method": "post", "form_action": "https://example.com/form",
            "external_redirect_host": self.external_redirect_host,
            "interaction_verified": False,
        }

    def select_option(self, element_id, expected_label, value):
        return {"selected": True, "selected_label": value, "selected_value": value,
                "interaction_verified": True}

    def type_text(self, element_id, expected_label, text):
        return {"entered": True, "interaction_verified": True, "submitted": False}
    def type_sensitive_text(self, element_id, expected_label, text):
        return {"entered": True, "sensitive_field": True, "interaction_verified": True}

    def toggle_control(self, element_id, expected_label, checked):
        return {"checked": bool(checked), "toggled": True, "interaction_verified": True}

    def scroll(self, direction, amount=600):
        return {"scroll_y": 900, "scroll_height": 2400, "direction": direction,
                "interaction_verified": True}

    def press_key(self, key):
        return {"key_pressed": key, "interaction_verified": True}

    def wait_for_page(self, milliseconds=1000):
        return {"waited_ms": milliseconds, "wait_verified": True,
                "interaction_verified": True}

    def inspect_optional(self):
        return self.inspect() if self.current_url and not self.closed else None

    def inspect(self):
        self.inspect_count += 1
        return {
            "url": self.current_url,
            "title": "Example",
            "text": self.page_text,
            "elements": list(self.elements),
            "tabs": self.list_tabs(),
        }

    def status(self):
        return {
            "open": bool(self.current_url) and not self.closed,
            "bridge_connected": bool(self.current_url) and not self.closed,
            "url": self.current_url if not self.closed else "",
            "persistent": False,
            "allowed_domains": sorted(self.allowed),
            "navigations": len(self.navigations),
        }

    def cancel(self):
        pass

    def resume(self):
        pass

    def set_cancellation_event(self, event):
        self.cancellation_event = event

    def shutdown(self):
        self.closed = True
        self.current_url = ""


class FakePlannerClient:
    def __init__(self, response):
        self.responses = list(response) if isinstance(response, list) else [response]
        self.calls = []

    def chat_json(self, messages, system):
        self.calls.append((messages, system))
        return self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]


class StoppingPlannerClient:
    def __init__(self, coordinator, response):
        self.coordinator = coordinator
        self.response = response

    def chat_json(self, messages, system):
        self.coordinator.stop()
        return self.response


class BrowserWorkflowIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.db_init = patch("vice.supplied_ui.browser_ui_service.database.initialize")
        self.db_log = patch("vice.policy.database.log_event")
        self.browser_factory = patch(
            "vice.supplied_ui.browser_ui_service.BrowserBridgeBrowser", FakeBrowser
        )
        self.url_validator = patch(
            "vice.browser.validate_public_url", side_effect=lambda value: value
        )
        self.db_init.start()
        self.db_log.start()
        self.browser_factory.start()
        self.url_validator.start()
        self.webbrowser_open = patch("webbrowser.open", return_value=True)
        self.webbrowser_open.start()
        self.addCleanup(self.webbrowser_open.stop)
        self.addCleanup(self.url_validator.stop)
        self.addCleanup(self.browser_factory.stop)
        self.addCleanup(self.db_log.stop)
        self.addCleanup(self.db_init.stop)

    def test_unapproved_new_tab_domain_pauses_and_resumes_after_approval(self):
        client = FakePlannerClient([
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The new tab is open."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.current_url = "https://example.com/"
        service.browser.allowed.add("example.com")
        try:
            paused = service.run_workflow("Open a new tab for outside.example")
            self.assertEqual(paused["state"], "approval_required", msg=str(paused))
            self.assertEqual(paused["proposal"]["operation"], "browser_allow_domain")
            approved = service.approve(
                paused["proposal"]["action_id"], paused["proposal"]["fingerprint"]
            )
            self.assertEqual(approved["workflow"]["state"], "verified")
            self.assertIn("https://outside.example/", service.browser.navigations)
        finally:
            service.shutdown()

    def test_disconnect_can_be_reconnected_without_restarting_vice(self):
        service = BrowserWorkspaceService(planner_client=FakePlannerClient([]))
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/")
        try:
            disconnected = service.propose_close()
            self.assertFalse(disconnected["status"]["bridge_connected"])
            self.assertIsNotNone(service.browser)
            self.assertFalse(service.status()["bridge_connected"])

            replacement = FakeBrowser()
            replacement.current_url = "about:blank"
            with patch(
                "vice.supplied_ui.browser_ui_service.BrowserBridgeBrowser",
                return_value=replacement,
            ):
                reconnected = service.reconnect()
            self.assertTrue(reconnected["bridge_connected"])
            self.assertIs(service.browser, replacement)
        finally:
            service.shutdown()

    def test_workflow_fails_fast_with_clear_message_when_extension_is_disconnected(self):
        client = FakePlannerClient({
            "operation": "done", "target": "", "element_id": "",
            "text": "", "explanation": "Nothing should run.",
        })
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.status = lambda: {"bridge_connected": False, "tabs": []}
        service.browser.wait_for_connection = lambda timeout=20: False
        try:
            result = service.run_workflow("Open Google")
            self.assertEqual(result["state"], "stopped")
            self.assertIn("extension did not connect", result["message"])
            self.assertEqual(client.calls, [])
        finally:
            service.shutdown()

    def test_natural_website_request_runs_and_requires_inspected_completion(self):
        client = FakePlannerClient({
            "operation": "done",
            "target": "",
            "element_id": "",
            "text": "",
            "explanation": "The requested website is open.",
        })
        service = BrowserWorkspaceService(planner_client=client)
        try:
            result = service.run_workflow("open youtube")
            self.assertEqual(result["state"], "verified")
            self.assertTrue(result["verified"])
            self.assertEqual(result["url"], "https://www.youtube.com/")
            self.assertEqual(len(client.calls), 1)
        finally:
            service.shutdown()

    def test_unknown_website_name_stops_without_guessing_or_navigation(self):
        client = FakePlannerClient({})
        service = BrowserWorkspaceService(planner_client=client)
        try:
            result = service.run_workflow("open unknown-example website")
            self.assertEqual(result["state"], "stopped")
            self.assertFalse(result["verified"])
            self.assertEqual(service.browser.status()["navigations"], 0)
            self.assertEqual(client.calls, [])
        finally:
            service.shutdown()

    def test_unverified_navigation_stops_before_planner_continues(self):
        client = FakePlannerClient({
            "operation": "done", "target": "", "element_id": "",
            "text": "", "explanation": "The page appears complete.",
        })
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.destination_verified = False
        try:
            result = service.run_workflow("open youtube")
            self.assertEqual(result["state"], "stopped")
            self.assertFalse(result["verified"])
            self.assertEqual(client.calls, [])
        finally:
            service.shutdown()

    def test_planner_done_without_execution_evidence_is_not_marked_verified(self):
        client = FakePlannerClient({
            "operation": "done", "target": "", "element_id": "",
            "text": "", "explanation": "The page looks complete.",
        })
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://www.youtube.com/")
        try:
            result = service.run_workflow("click the first result")
            self.assertEqual(result["state"], "unverified")
            self.assertFalse(result["verified"])
        finally:
            service.shutdown()

    def test_multi_tab_workflow_opens_switches_and_closes_only_the_requested_tabs(self):
        client = FakePlannerClient([
            {"operation": "new_tab", "target": "https://www.google.com/",
             "element_id": "", "text": "", "explanation": "Open Google in a new tab."},
            {"operation": "new_tab", "target": "https://www.youtube.com/",
             "element_id": "", "text": "", "explanation": "Open YouTube in another tab."},
            {"operation": "switch_tab", "target": "11",
             "element_id": "", "text": "", "explanation": "Switch to the Google tab."},
            {"operation": "close_tab", "target": "12",
             "element_id": "", "text": "", "explanation": "Close the YouTube tab VICE opened."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The requested tabs are ready."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://start.example/")
        service.browser.allowed.update({"www.google.com", "www.youtube.com"})
        try:
            result = service.run_workflow(
                "Open Google and YouTube in separate tabs, switch to Google, then close the YouTube tab."
            )
            self.assertEqual(result["state"], "verified")
            self.assertEqual(
                [item["operation"] for item in result["completed_actions"]],
                ["new_tab", "new_tab", "switch_tab", "close_tab"],
            )
            self.assertEqual(service.browser._active_tab_id, 11)
            self.assertEqual(
                [tab["id"] for tab in service.browser.list_tabs()],
                [10, 11],
            )
            self.assertEqual(service.browser.current_url, "https://www.google.com/")
        finally:
            service.shutdown()

    def test_compound_workflow_preserves_navigation_then_click_order(self):
        client = FakePlannerClient([
            {
                "operation": "click", "target": "", "element_id": "v1",
                "text": "", "explanation": "Open the first verified video result.",
            },
            {
                "operation": "done", "target": "", "element_id": "",
                "text": "", "explanation": "The requested result is open.",
            },
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.elements = [{
            "id": "v1", "tag": "a", "label": "Manchester United",
            "href": "https://www.youtube.com/watch?v=example",
            "click_allowed": True, "type_allowed": False, "search_allowed": False,
        }]
        try:
            result = service.run_workflow("open youtube")
            self.assertEqual(result["state"], "verified")
            self.assertEqual(
                service.browser.navigations,
                [
                    "https://www.youtube.com/",
                    "https://www.youtube.com/watch?v=example",
                ],
            )
            self.assertEqual(
                [item["operation"] for item in result["completed_actions"]],
                ["open_default_browser", "navigate", "click"],
            )
            self.assertEqual(len(client.calls), 2)
        finally:
            service.shutdown()

    def test_read_only_page_summary_can_be_verified_from_a_fresh_inspection(self):
        client = FakePlannerClient({
            "operation": "done", "target": "", "element_id": "",
            "text": "", "explanation": "The page contains visible documentation text.",
        })
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://www.youtube.com/")
        try:
            result = service.run_workflow("please summarize this page")
            self.assertEqual(result["state"], "verified")
            self.assertTrue(result["verified"])
        finally:
            service.shutdown()

    def test_browser_history_workflow_executes_and_reinspects(self):
        client = FakePlannerClient({
            "operation": "done", "target": "", "element_id": "",
            "text": "", "explanation": "The browser moved back.",
        })
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://www.youtube.com/")
        try:
            result = service.run_workflow("go back")
            self.assertEqual(result["state"], "verified")
            self.assertTrue(result["verified"])
            self.assertEqual(service.browser.current_url, "https://www.youtube.com/")
        finally:
            service.shutdown()

    def test_external_form_redirect_requires_domain_approval_before_inspection(self):
        client = FakePlannerClient([
            {"operation": "submit", "target": "", "element_id": "v6",
             "text": "", "explanation": "Submit the reviewed form."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The destination confirms completion."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/form")
        service.browser.external_redirect_host = "payments.example.net"
        service.browser.elements = [{
            "id": "v6", "label": "Submit application", "tag": "button",
            "type": "submit", "submit_allowed": True,
            "form_action": "https://example.com/form", "form_method": "post",
        }]
        try:
            paused = service.run_workflow("Submit the form")
            first = service.approve(paused["proposal"]["action_id"], paused["proposal"]["fingerprint"])
            self.assertEqual(first["workflow"]["state"], "approval_required")
            self.assertEqual(first["workflow"]["proposal"]["operation"], "browser_allow_domain")
            self.assertEqual(service.browser.inspect_count, 1)
            second_proposal = first["workflow"]["proposal"]
            second = service.approve(
                second_proposal["action_id"], second_proposal["fingerprint"]
            )
            self.assertEqual(second["workflow"]["state"], "verified")
            self.assertEqual(service.browser.inspect_count, 2)
        finally:
            service.shutdown()

    def test_play_request_is_not_verified_until_media_is_actually_playing(self):
        client = FakePlannerClient([
            {"operation": "click", "target": "", "element_id": "v1",
             "text": "", "explanation": "Press the video play control."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The song should now be playing."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.current_url = "https://www.youtube.com/watch?v=example"
        service.browser.allowed.add("youtube.com")
        service.browser.elements = [{
            "id": "v1", "label": "Play", "href": "",
            "click_allowed": True, "requires_approval": False,
        }]
        try:
            result = service.run_workflow("Open YouTube and play a song")
            self.assertEqual(result["state"], "unverified")
            self.assertFalse(result["verified"])
        finally:
            service.shutdown()

    def test_compound_playback_and_location_goals_require_both_results(self):
        client = FakePlannerClient([
            {"operation": "click", "target": "", "element_id": "v1",
             "text": "", "explanation": "Start the song."},
            {"operation": "locate", "target": "", "element_id": "",
             "text": "", "explanation": "Find the current coordinates."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "Both goals are complete."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.current_url = "https://www.youtube.com/watch?v=example"
        service.browser.allowed.add("youtube.com")
        service.browser.media_playing = True
        service.browser.elements = [{
            "id": "v1", "label": "Play", "href": "",
            "click_allowed": True, "requires_approval": False,
        }]
        try:
            result = service.run_workflow("Play a song and find my coordinates")
            self.assertEqual(result["state"], "verified")
            self.assertTrue(result["verified"])
            self.assertTrue(any(
                item["result"].get("media_playing")
                for item in result["completed_actions"]
            ))
            self.assertTrue(any(
                item["result"].get("location_verified")
                for item in result["completed_actions"]
            ))
        finally:
            service.shutdown()

    def test_private_webmail_content_is_not_reported_as_summarized(self):
        client = FakePlannerClient([
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "Here is the summary."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.current_url = "https://mail.google.com/"
        service.browser.page_text = "Private email content is hidden by VICE's browser privacy guard."
        try:
            result = service.run_workflow("Open Gmail and summarize this page")
            self.assertEqual(result["state"], "unsupported")
            self.assertFalse(result["verified"])
            self.assertIn("privacy guard", result["message"])
        finally:
            service.shutdown()

    def test_approved_submission_without_confirmation_stops_before_next_action(self):
        client = FakePlannerClient([
            {"operation": "submit", "target": "", "element_id": "v6",
             "text": "", "explanation": "Submit the reviewed form."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "Continue after the submission."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/form")
        service.browser.submit_confirmation = False
        service.browser.elements = [{
            "id": "v6", "label": "Submit application", "tag": "button",
            "type": "submit", "submit_allowed": True,
            "form_action": "https://example.com/form", "form_method": "post",
        }]
        try:
            paused = service.run_workflow("Submit the form")
            result = service.approve(
                paused["proposal"]["action_id"], paused["proposal"]["fingerprint"]
            )
            self.assertEqual(result["workflow"]["state"], "unverified")
            self.assertFalse(result["workflow"]["verified"])
            self.assertIn("confirmation", result["workflow"]["message"])
            self.assertEqual(len(client.calls), 1)
        finally:
            service.shutdown()

    def test_play_request_verifies_when_media_playback_is_observed(self):
        client = FakePlannerClient([
            {"operation": "click", "target": "", "element_id": "v1",
             "text": "", "explanation": "Press the video play control."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The song is playing."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.current_url = "https://www.youtube.com/watch?v=example"
        service.browser.allowed.add("youtube.com")
        service.browser.media_playing = True
        service.browser.elements = [{
            "id": "v1", "label": "Play", "href": "",
            "click_allowed": True, "requires_approval": False,
        }]
        try:
            result = service.run_workflow("Open YouTube and play a song")
            self.assertEqual(result["state"], "verified")
            self.assertTrue(result["verified"])
        finally:
            service.shutdown()

    def test_form_submission_requires_approval_then_verifies_visible_confirmation(self):
        client = FakePlannerClient([
            {"operation": "submit", "target": "", "element_id": "v6",
             "text": "", "explanation": "Submit the reviewed application."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The application submission is confirmed."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/form")
        service.browser.elements = [{
            "id": "v6", "label": "Submit application", "tag": "button",
            "type": "submit", "submit_allowed": True,
            "form_action": "https://example.com/form", "form_method": "post",
        }]
        try:
            paused = service.run_workflow("Submit the form")
            self.assertEqual(paused["state"], "approval_required")
            approved = service.approve(
                paused["proposal"]["action_id"], paused["proposal"]["fingerprint"]
            )
            self.assertEqual(approved["workflow"]["state"], "verified")
            self.assertTrue(
                approved["workflow"]["completed_actions"][0]["result"]["submission_attempted"]
            )
            self.assertIn("submission confirmation", approved["workflow"]["message"].lower())
        finally:
            service.shutdown()

    def test_manual_ui_form_submission_is_verified_before_reporting_success(self):
        service = BrowserWorkspaceService(planner_client=FakePlannerClient([]))
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/form")
        service.browser.elements = [{
            "id": "v6", "label": "Submit application", "tag": "button",
            "type": "submit", "submit_allowed": True,
            "form_action": "https://example.com/form", "form_method": "post",
        }]
        try:
            proposal = service.propose_submit("v6")
            result = service.approve(proposal["action_id"], proposal["fingerprint"])
            self.assertEqual(result["workflow"]["state"], "verified")
            self.assertTrue(result["result"]["submission_confirmed"])
            self.assertIn("verified", result["result"]["message"])
        finally:
            service.shutdown()

    def test_manual_ui_submission_pauses_before_inspecting_external_redirect(self):
        service = BrowserWorkspaceService(planner_client=FakePlannerClient([]))
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/form")
        service.browser.external_redirect_host = "payments.example.net"
        service.browser.elements = [{
            "id": "v6", "label": "Submit application", "tag": "button",
            "type": "submit", "submit_allowed": True,
            "form_action": "https://example.com/form", "form_method": "post",
        }]
        try:
            proposal = service.propose_submit("v6")
            result = service.approve(proposal["action_id"], proposal["fingerprint"])
            self.assertEqual(result["workflow"]["state"], "approval_required")
            self.assertEqual(result["workflow"]["proposal"]["operation"], "browser_allow_domain")
            self.assertEqual(service.browser.inspect_count, 0)
        finally:
            service.shutdown()

    def test_sensitive_contact_entry_cannot_reuse_values_from_prior_messages(self):
        client = FakePlannerClient([
            {"operation": "type_sensitive", "target": "", "element_id": "v5",
             "text": "user@example.com", "explanation": "Reuse the previously supplied email."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/form")
        service.browser.elements = [{
            "id": "v5", "label": "Email address", "tag": "input",
            "type": "email", "sensitive_type_allowed": True,
        }]
        try:
            result = service.run_workflow("Fill the email field with the address I gave you earlier")
            self.assertEqual(result["state"], "stopped")
            self.assertFalse(result["verified"])
            self.assertIn("verbatim in the current user request", result["message"])
        finally:
            service.shutdown()

    def test_sensitive_contact_entry_pauses_then_resumes_after_approval(self):
        client = FakePlannerClient([
            {"operation": "type_sensitive", "target": "", "element_id": "v5",
             "text": "user@example.com", "explanation": "Enter the supplied email."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The email field was filled."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/form")
        service.browser.elements = [{
            "id": "v5", "label": "Email address", "tag": "input",
            "type": "email", "sensitive_type_allowed": True,
        }]
        try:
            paused = service.run_workflow("Fill the email field with user@example.com")
            self.assertEqual(paused["state"], "approval_required")
            approved = service.approve(
                paused["proposal"]["action_id"], paused["proposal"]["fingerprint"]
            )
            self.assertEqual(approved["workflow"]["state"], "verified")
            evidence = approved["workflow"]["completed_actions"][0]["result"]
            self.assertTrue(evidence["sensitive_field"])
            self.assertNotIn("user@example.com", str(evidence))
        finally:
            service.shutdown()

    def test_safe_informational_button_executes_without_approval(self):
        service = BrowserWorkspaceService(planner_client=FakePlannerClient([]))
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/")
        service.browser.elements = [{
            "id": "v1", "label": "Play", "href": "",
            "click_allowed": True, "requires_approval": False,
        }]
        try:
            result = service.propose_click("v1")
            self.assertTrue(result["auto_executed"])
            self.assertTrue(result["result"]["interaction_verified"])
        finally:
            service.shutdown()

    def test_risky_button_requires_approval(self):
        service = BrowserWorkspaceService(planner_client=FakePlannerClient([]))
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/")
        service.browser.elements = [{
            "id": "v1", "label": "Delete account", "href": "",
            "click_allowed": True, "requires_approval": True,
        }]
        try:
            result = service.propose_click("v1")
            self.assertNotIn("auto_executed", result)
            self.assertEqual(result["operation"], "browser_click")
        finally:
            service.shutdown()

    def test_approval_resumes_the_original_multi_step_browser_workflow(self):
        client = FakePlannerClient([
            {"operation": "click", "target": "", "element_id": "v1",
             "text": "", "explanation": "Open the details panel."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The details panel is open."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/")
        service.browser.elements = [{
            "id": "v1", "label": "Show details", "href": "",
            "click_allowed": True, "requires_approval": True,
        }]
        try:
            paused = service.run_workflow("Open the details panel")
            self.assertEqual(paused["state"], "approval_required")
            proposal = paused["proposal"]
            approved = service.approve(proposal["action_id"], proposal["fingerprint"])
            self.assertIn("workflow", approved)
            self.assertEqual(approved["workflow"]["state"], "verified")
            self.assertEqual(len(approved["workflow"]["completed_actions"]), 1)
            self.assertEqual(len(client.calls), 2)
        finally:
            service.shutdown()

    def test_workflow_fills_safe_text_field_without_submitting(self):
        client = FakePlannerClient([
            {"operation": "type", "target": "", "element_id": "v7",
             "text": "nature wallpaper", "explanation": "Enter the search phrase."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The field is filled."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/")
        service.browser.elements = [{
            "id": "v7", "label": "Search term", "type_allowed": True,
        }]
        try:
            result = service.run_workflow("Fill the search field with nature wallpaper")
            self.assertEqual(result["state"], "verified")
            self.assertTrue(result["completed_actions"][0]["result"]["entered"])
            self.assertFalse(result["completed_actions"][0]["result"]["submitted"])
        finally:
            service.shutdown()

    def test_workflow_can_scroll_then_select_a_dropdown_option(self):
        client = FakePlannerClient([
            {"operation": "scroll", "target": "down", "element_id": "",
             "text": "600", "explanation": "Scroll to the form."},
            {"operation": "select", "target": "", "element_id": "v2",
             "text": "India", "explanation": "Choose India."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The country was selected."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/")
        service.browser.elements = [{
            "id": "v2", "label": "Country", "tag": "select",
            "select_allowed": True, "options": [
                {"label": "India", "value": "IN", "disabled": False},
            ],
        }]
        try:
            result = service.run_workflow("Select India in the country dropdown")
            self.assertEqual(result["state"], "verified")
            self.assertEqual([item["operation"] for item in result["completed_actions"]],
                             ["scroll", "select"])
            self.assertTrue(result["completed_actions"][-1]["result"]["interaction_verified"])
        finally:
            service.shutdown()

    def test_workflow_waits_for_dynamic_content_and_reinspects(self):
        client = FakePlannerClient([
            {"operation": "wait", "target": "1500", "element_id": "",
             "text": "", "explanation": "Wait for dynamic content."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "The page has finished loading."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/")
        try:
            result = service.run_workflow("Wait for the page to load")
            self.assertEqual(result["state"], "verified")
            self.assertEqual(result["completed_actions"][0]["operation"], "wait")
            self.assertEqual(result["completed_actions"][0]["result"]["waited_ms"], 1500)
        finally:
            service.shutdown()

    def test_workflow_can_toggle_a_safe_checkbox(self):
        client = FakePlannerClient([
            {"operation": "toggle", "target": "on", "element_id": "v3",
             "text": "", "explanation": "Enable dark mode."},
            {"operation": "done", "target": "", "element_id": "",
             "text": "", "explanation": "Dark mode was enabled."},
        ])
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://example.com/")
        service.browser.elements = [{
            "id": "v3", "label": "Dark mode", "tag": "input",
            "type": "checkbox", "toggle_allowed": True,
        }]
        try:
            result = service.run_workflow("Enable dark mode")
            self.assertEqual(result["state"], "verified")
            self.assertTrue(result["completed_actions"][-1]["result"]["checked"])
        finally:
            service.shutdown()

    def test_emergency_stop_during_planning_prevents_any_following_action(self):
        coordinator = EmergencyStopCoordinator()
        client = StoppingPlannerClient(coordinator, {
            "operation": "done", "target": "", "element_id": "",
            "text": "", "explanation": "The page appears complete.",
        })
        service = BrowserWorkspaceService(coordinator=coordinator, planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://www.youtube.com/")
        try:
            with self.assertRaises(PermissionError):
                service.run_workflow("click the first result")
            self.assertEqual(len(service.browser.navigations), 1)
        finally:
            service.shutdown()

    def test_workflow_requires_planner_client(self):
        service = BrowserWorkspaceService()
        try:
            with self.assertRaisesRegex(RuntimeError, "planning is unavailable"):
                service.run_workflow("open youtube")
        finally:
            service.shutdown()

    def test_emergency_stop_prevents_workflow_from_starting(self):
        coordinator = EmergencyStopCoordinator()
        service = BrowserWorkspaceService(
            coordinator=coordinator,
            planner_client=FakePlannerClient({}),
        )
        try:
            coordinator.stop()
            with self.assertRaises(PermissionError):
                service.run_workflow("open youtube")
        finally:
            service.shutdown()


if __name__ == "__main__":
    unittest.main()
