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

    def is_domain_allowed(self, domain):
        return domain in self.allowed

    def navigate(self, url):
        self.current_url = url
        self.closed = False
        from urllib.parse import urlparse
        self.allowed.add(urlparse(url).hostname or "")
        self.navigations.append(url)
        return {
            "url": url, "title": "Example", "status": 200,
            "destination_verified": self.destination_verified,
        }

    def history(self, operation):
        return {
            "url": self.current_url,
            "title": "Example",
            "destination_verified": self.destination_verified,
        }

    def inspect_optional(self):
        return self.inspect() if self.current_url and not self.closed else None

    def inspect(self):
        return {
            "url": self.current_url,
            "title": "Example",
            "text": "Visible page content",
            "elements": [],
        }

    def status(self):
        return {
            "open": bool(self.current_url) and not self.closed,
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
        self.response = response
        self.calls = []

    def chat_json(self, messages, system):
        self.calls.append((messages, system))
        return self.response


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
            "vice.supplied_ui.browser_ui_service.BrowserAutomation", FakeBrowser
        )
        self.url_validator = patch(
            "vice.browser.validate_public_url", side_effect=lambda value: value
        )
        self.db_init.start()
        self.db_log.start()
        self.browser_factory.start()
        self.url_validator.start()
        self.addCleanup(self.url_validator.stop)
        self.addCleanup(self.browser_factory.stop)
        self.addCleanup(self.db_log.stop)
        self.addCleanup(self.db_init.stop)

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

    def test_read_only_page_summary_can_be_verified_from_a_fresh_inspection(self):
        client = FakePlannerClient({
            "operation": "done", "target": "", "element_id": "",
            "text": "", "explanation": "The page contains visible documentation text.",
        })
        service = BrowserWorkspaceService(planner_client=client)
        service.browser = FakeBrowser()
        service.browser.navigate("https://www.youtube.com/")
        try:
            result = service.run_workflow("summarize this page")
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
