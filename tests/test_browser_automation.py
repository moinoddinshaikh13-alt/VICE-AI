import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from types import SimpleNamespace

from vice.browser_automation import BrowserAutomation, BrowserAutomationError
from vice.policy import PolicyBroker
from vice.database import initialize


class FakeBrowser:
    def __init__(self):
        self.current_url = "https://example.com/"
        self.allowed = {"example.com"}
        self.items = {
            "v1": {
                "id": "v1", "label": "Documentation", "href": "https://example.com/docs",
                "click_allowed": True, "type_allowed": False
            },
            "v2": {
                "id": "v2", "label": "Search", "href": "",
                "click_allowed": False, "type_allowed": True
            },
            "v3": {
                "id": "v3", "label": "Password", "href": "",
                "click_allowed": False, "type_allowed": False
            },
        }

    def describe_element(self, element_id):
        item = self.items.get(str(element_id))
        return dict(item) if item else None

    def is_domain_allowed(self, domain):
        return domain in self.allowed


class BrowserPolicyTests(unittest.TestCase):
    def setUp(self):
        self.db_temp = tempfile.TemporaryDirectory()
        self.db_patch = patch(
            "vice.database.database_path",
            return_value=Path(self.db_temp.name) / "browser-tests.db"
        )
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.db_temp.cleanup)
        initialize()
        self.broker = PolicyBroker()
        self.browser = FakeBrowser()

    def test_navigation_proposal_is_bound_to_validated_url(self):
        with patch("vice.browser.validate_public_url", return_value="https://example.com/"):
            proposal = self.broker.propose_browser_navigate("https://example.com/", self.browser)
        self.assertEqual(proposal.operation, "browser_navigate")
        self.assertEqual(proposal.parameters, ("navigate", "https://example.com/"))

    def test_click_requires_latest_safe_inventory_and_allowlisted_host(self):
        # This policy unit test must not depend on live DNS or internet access.
        with patch("vice.browser.validate_public_url", return_value="https://example.com/docs"):
            proposal = self.broker.propose_browser_click("v1", self.browser)
        self.assertEqual(proposal.operation, "browser_click")
        with self.assertRaises(PermissionError):
            self.broker.propose_browser_click("v3", self.browser)
        self.browser.allowed.clear()
        with patch("vice.browser.validate_public_url", return_value="https://example.com/docs"):
            with self.assertRaises(PermissionError):
                self.broker.propose_browser_click("v1", self.browser)

    def test_type_proposal_binds_exact_text_and_field(self):
        proposal = self.broker.propose_browser_type("v2", "weather tomorrow", self.browser)
        self.assertEqual(proposal.operation, "browser_type")
        self.assertEqual(proposal.parameters, ("type", "v2", "Search", "weather tomorrow"))
        with self.assertRaises(PermissionError):
            self.broker.propose_browser_type("v3", "secret", self.browser)

    def test_text_length_is_bounded(self):
        with self.assertRaises(ValueError):
            self.broker.propose_browser_type("v2", "x" * 501, self.browser)

    def test_explicit_persistent_profile_preference_survives_restart(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"LOCALAPPDATA": temp}):
                first = BrowserAutomation()
                self.assertFalse(first._persistent)
                first._save_persistence_preference(True)
                second = BrowserAutomation()
                self.assertTrue(second._persistent)
                second._save_persistence_preference(False)
                third = BrowserAutomation()
                self.assertFalse(third._persistent)



class GFGManualAuthenticationSafetyTests(unittest.TestCase):

    def test_gfg_mode_clears_permissions_and_blocks_media_capture(self):
        browser = BrowserAutomation()
        browser._context = Mock()
        browser._page = Mock()
        browser._page.is_closed.return_value = False
        browser.set_gfg_mode(True)
        browser._context.clear_permissions.assert_called_once_with()
        script = browser._context.add_init_script.call_args.args[0]
        self.assertIn("getUserMedia", script)
        self.assertIn("getDisplayMedia", script)
        browser._page.evaluate.assert_called_once_with(script)

    def test_gfg_domain_scope_excludes_lookalike_hosts(self):
        self.assertTrue(BrowserAutomation._is_gfg_host("geeksforgeeks.org"))
        self.assertTrue(BrowserAutomation._is_gfg_host("auth.geeksforgeeks.org"))
        self.assertFalse(BrowserAutomation._is_gfg_host("geeksforgeeks.org.evil.example"))
        self.assertFalse(BrowserAutomation._is_gfg_host("evil-geeksforgeeks.org"))

    def test_manual_login_requires_recognized_password_post_endpoint(self):
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._page = Mock()
        browser._page.url = "https://www.geeksforgeeks.org/account/password/"
        browser._page.is_closed.return_value = False
        browser._page.evaluate.return_value = {
            "action": "/account/password/change", "host": "www.geeksforgeeks.org"
        }
        browser._context = Mock()
        with self.assertRaisesRegex(BrowserAutomationError, "recognized sign-in endpoint"):
            browser.enable_gfg_manual_auth()
        browser._context.add_init_script.assert_not_called()

    def test_manual_login_enables_only_recognized_signin_form(self):
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._page = Mock()
        browser._page.url = "https://www.geeksforgeeks.org/user/login/"
        browser._page.is_closed.return_value = False
        browser._page.evaluate.return_value = {
            "action": "/user/login/", "host": "www.geeksforgeeks.org"
        }
        browser._context = Mock()
        result = browser.enable_gfg_manual_auth()
        self.assertEqual(result["path"], "/user/login/")
        self.assertFalse(result["credentials_read_by_vice"])
        self.assertTrue(browser._gfg_manual_auth_enabled)
        browser._context.add_init_script.assert_called_once()

    def test_post_route_requires_exact_trusted_signin_action(self):
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._gfg_manual_auth_enabled = True
        browser._page = Mock()
        browser._page.url = "https://www.geeksforgeeks.org/user/login/"
        approved = "https://www.geeksforgeeks.org/user/login/"
        browser._page.evaluate.return_value = approved
        request = SimpleNamespace(url=approved)
        self.assertTrue(browser._consume_gfg_auth_approval(
            request, "www.geeksforgeeks.org", True, "POST"
        ))
        request.url = "https://www.geeksforgeeks.org/account/password/change"
        browser._page.evaluate.return_value = request.url
        self.assertFalse(browser._consume_gfg_auth_approval(
            request, "www.geeksforgeeks.org", True, "POST"
        ))

    def test_gfg_popup_is_reported_without_auto_closing(self):
        browser = BrowserAutomation()
        browser._popup_policy = "report"
        popup = Mock()
        popup.url = "https://ads.example/path?token=secret"
        browser._handle_popup(popup)
        popup.close.assert_not_called()
        self.assertEqual(browser._unexpected_popups, [{"url": "https://ads.example/path"}])


if __name__ == "__main__":
    unittest.main()
