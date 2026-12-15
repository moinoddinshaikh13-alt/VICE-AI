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
            "gfg_mode": False,
        }

    def history(self, operation):
        self.history_actions.append(operation)
        return {"operation": operation, "url": self.current_url}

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
        self.service = BrowserWorkspaceService()

    def tearDown(self):
        self.service.shutdown()

    def test_navigation_requires_one_use_policy_approval(self):
        proposal = self.service.propose_navigate("https://example.com/")
        self.assertEqual(proposal["operation"], "browser_navigate")
        self.assertEqual(self.service.browser.current_url, "")
        result = self.service.approve(proposal["action_id"], proposal["fingerprint"])
        self.assertEqual(self.service.browser.current_url, "https://example.com/")
        self.assertTrue(result["status"]["open"])

    def test_rejected_navigation_never_reaches_browser(self):
        proposal = self.service.propose_navigate("https://example.com/")
        self.service.reject(proposal["action_id"])
        self.assertEqual(self.service.browser.current_url, "")

    def test_emergency_stop_blocks_new_proposals_until_resume(self):
        self.service.emergency_stop()
        with self.assertRaises(PermissionError):
            self.service.propose_navigate("https://example.com/")
        self.service.resume()
        proposal = self.service.propose_navigate("https://example.com/")
        self.assertEqual(proposal["operation"], "browser_navigate")

    def test_history_navigation_is_approval_gated(self):
        proposal = self.service.propose_navigate("https://example.com/")
        self.service.approve(proposal["action_id"], proposal["fingerprint"])
        history = self.service.propose_history("back")
        result = self.service.approve(history["action_id"], history["fingerprint"])
        self.assertEqual(self.service.browser.history_actions, ["back"])
        self.assertEqual(result["operation"], "browser_history")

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

    def test_worker_rejects_operations_outside_the_browser_workspace_allowlist(self):
        from vice.supplied_ui.browser_ui_service import BrowserTaskWorker
        worker = BrowserTaskWorker()
        with self.assertRaises(ValueError):
            worker.submit("bad", "shutdown")
        with self.assertRaises(ValueError):
            worker.submit("bad", "__class__")

    def test_close_is_also_approval_gated(self):
        proposal = self.service.propose_navigate("https://example.com/")
        self.service.approve(proposal["action_id"], proposal["fingerprint"])
        close = self.service.propose_close()
        self.service.approve(close["action_id"], close["fingerprint"])
        self.assertIsNotNone(self.service.browser)
        self.assertFalse(self.service.status()["open"])
        with self.assertRaises(RuntimeError):
            self.service.propose_close()


if __name__ == "__main__":
    unittest.main()
