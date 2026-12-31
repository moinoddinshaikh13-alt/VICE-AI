import unittest
from unittest.mock import patch
from urllib.parse import urlparse

from vice.supplied_ui.browser_ui_service import BrowserWorkspaceService


class FakeBrowser:
    def __init__(self, *, cancellation_event=None):
        self.cancellation_event = cancellation_event
        self.current_url = ""
        self.allowed = set()
        self.closed = False
        self.cancelled = False
        self.persistent = False
        self.history_actions = []
        self.profile_cleared = False
        self.searches = []
        self.clicks = []

    def is_domain_allowed(self, domain):
        return domain in self.allowed

    def navigate(self, url):
        self.closed = False
        self.current_url = url
        self.allowed.add((urlparse(url).hostname or "").lower())
        return {"url": url, "message": "fake page loaded"}

    def allow_domain(self, domain):
        self.allowed.add(domain)
        return domain

    def status(self):
        return {
            "open": bool(self.current_url) and not self.closed,
            "url": self.current_url,
            "persistent": self.persistent,
            "allowed_domains": sorted(self.allowed),
            "navigations": 1 if self.current_url else 0,
            "unexpected_popups": [],
        }

    def history(self, operation):
        self.history_actions.append(operation)
        return {"operation": operation, "url": self.current_url}

    def describe_element(self, element_id):
        if element_id == "safe-link":
            return {"click_allowed": True, "label": "About", "href": "https://example.com/about"}
        if element_id == "submit-button":
            return {"click_allowed": True, "label": "Submit", "href": ""}
        if element_id == "danger-link":
            return {"click_allowed": True, "label": "Delete account", "href": "https://example.com/account/delete"}
        return {"search_allowed": True, "label": "Search"}

    def click(self, element_id, label, href):
        self.clicks.append((element_id, label, href))
        return {"message": "link opened", "href": href}

    def search(self, element_id, label, text):
        self.searches.append(text)
        return {"message": "search submitted", "query": text}

    def set_persistence(self, enabled):
        self.shutdown()
        self.persistent = bool(enabled)
        return self.persistent

    def clear_persistent_profile(self):
        if self.persistent or self.current_url:
            raise ValueError("Close the browser and turn persistence off first.")
        self.profile_cleared = True
        return "fake-profile"

    def cancel(self):
        self.cancelled = True

    def resume(self):
        self.cancelled = False

    def set_cancellation_event(self, event):
        self.cancellation_event = event

    def shutdown(self):
        self.closed = True
        self.current_url = ""


class BrowserWorkspaceServiceTests(unittest.TestCase):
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
        self.addCleanup(self.url_validator.stop)
        self.addCleanup(self.browser_factory.stop)
        self.addCleanup(self.db_log.stop)
        self.addCleanup(self.db_init.stop)
        self.service = BrowserWorkspaceService()

    def tearDown(self):
        self.service.shutdown()

    def test_explicit_navigation_executes_without_a_second_approval(self):
        result = self.service.propose_navigate("https://example.com/")
        self.assertEqual(result["operation"], "browser_navigate")
        self.assertTrue(result["auto_executed"])
        self.assertEqual(self.service.browser.current_url, "https://example.com/")
        self.assertTrue(result["status"]["open"])
        self.assertEqual(self.service.policy.pending_actions(), [])

    def test_invalid_navigation_is_rejected_before_browser_execution(self):
        with patch("vice.browser.validate_public_url", side_effect=ValueError("unsafe URL")):
            with self.assertRaises(ValueError):
                self.service.propose_navigate("file:///private.txt")
        self.assertEqual(self.service.browser.current_url, "")

    def test_emergency_stop_blocks_new_proposals_until_resume(self):
        self.service.emergency_stop()
        with self.assertRaises(PermissionError):
            self.service.propose_navigate("https://example.com/")
        self.service.resume()
        proposal = self.service.propose_navigate("https://example.com/")
        self.assertEqual(proposal["operation"], "browser_navigate")

    def test_history_navigation_executes_without_a_second_approval(self):
        self.service.propose_navigate("https://example.com/")
        result = self.service.propose_history("back")
        self.assertTrue(result["auto_executed"])
        self.assertEqual(self.service.browser.history_actions, ["back"])
        self.assertEqual(result["operation"], "browser_history")



    def test_verified_allowlisted_link_click_executes_without_extra_approval(self):
        self.service.propose_navigate("https://example.com/")
        result = self.service.propose_click("safe-link")
        self.assertTrue(result["auto_executed"])
        self.assertEqual(
            self.service.browser.clicks,
            [("safe-link", "About", "https://example.com/about")],
        )
        self.assertEqual(self.service.policy.pending_actions(), [])


    def test_sensitive_anchor_action_still_requires_approval(self):
        self.service.propose_navigate("https://example.com/")
        proposal = self.service.propose_click("danger-link")
        self.assertIn("action_id", proposal)
        self.assertNotIn("auto_executed", proposal)
        self.assertEqual(self.service.browser.clicks, [])
        self.service.reject(proposal["action_id"])

    def test_state_changing_browser_button_click_remains_approval_gated(self):
        self.service.propose_navigate("https://example.com/")
        proposal = self.service.propose_click("submit-button")
        self.assertIn("action_id", proposal)
        self.assertNotIn("auto_executed", proposal)
        self.assertEqual(self.service.browser.clicks, [])
        self.service.reject(proposal["action_id"])

    def test_ordinary_browser_search_executes_without_a_second_approval(self):
        self.service.propose_navigate("https://example.com/")
        result = self.service.propose_search("search-field", "weather in Pune")
        self.assertTrue(result["auto_executed"])
        self.assertEqual(self.service.browser.searches, ["weather in Pune"])
        self.assertEqual(self.service.policy.pending_actions(), [])

    def test_sensitive_browser_search_remains_approval_gated(self):
        self.service.propose_navigate("https://example.com/")
        proposal = self.service.propose_search(
            "search-field", "my bank account number is 1234567890"
        )
        self.assertIn("action_id", proposal)
        self.assertNotIn("auto_executed", proposal)
        self.assertEqual(self.service.browser.searches, [])
        self.service.reject(proposal["action_id"])

    def test_session_persistence_requires_approval_and_can_be_cleared(self):
        enable = self.service.propose_persistence(True)
        enabled = self.service.approve(enable["action_id"], enable["fingerprint"])
        self.assertTrue(enabled["status"]["persistent"])
        with self.assertRaises(ValueError):
            self.service.propose_clear_profile()

        disable = self.service.propose_persistence(False)
        disabled = self.service.approve(disable["action_id"], disable["fingerprint"])
        self.assertFalse(disabled["status"]["persistent"])
        clear = self.service.propose_clear_profile()
        result = self.service.approve(clear["action_id"], clear["fingerprint"])
        self.assertEqual(result["operation"], "browser_session_clear")
        self.assertTrue(self.service.browser.profile_cleared)

    def test_worker_accepts_every_visible_browser_workspace_operation(self):
        from vice.supplied_ui.browser_ui_service import BrowserTaskWorker
        worker = BrowserTaskWorker()
        operations = (
            "propose_navigate", "propose_new_tab", "propose_switch_tab",
            "propose_close_tab", "propose_allow_domain", "propose_click",
            "propose_type", "propose_sensitive_type", "propose_search",
            "propose_select", "propose_toggle", "propose_submit",
            "propose_scroll", "propose_keypress", "propose_wait",
            "propose_history", "propose_close", "inspect", "run_workflow",
        )
        for index, operation in enumerate(operations):
            with self.subTest(operation=operation):
                worker.submit(f"browser-ui-{index}", operation)

    def test_worker_rejects_operations_outside_the_browser_workspace_allowlist(self):
        from vice.supplied_ui.browser_ui_service import BrowserTaskWorker
        worker = BrowserTaskWorker()
        with self.assertRaises(ValueError):
            worker.submit("bad", "shutdown")
        with self.assertRaises(ValueError):
            worker.submit("bad", "__class__")

    def test_closing_browser_session_does_not_add_a_second_approval(self):
        self.service.propose_navigate("https://example.com/")
        result = self.service.propose_close()
        self.assertTrue(result["auto_executed"])
        self.assertIsNotNone(self.service.browser)
        self.assertFalse(self.service.status()["open"])
        with self.assertRaises(RuntimeError):
            self.service.propose_close()


if __name__ == "__main__":
    unittest.main()
