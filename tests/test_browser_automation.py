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

    def status(self):
        return {"allowed_domains": sorted(self.allowed)}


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

    def test_new_tab_on_unapproved_domain_requires_approval(self):
        self.browser.current_url = "https://example.com/"
        self.browser.allowed = {"example.com"}
        with patch("vice.browser.validate_public_url", return_value="https://outside.example/"):
            with self.assertRaises(PermissionError):
                self.broker.propose_browser_navigate(
                    "https://outside.example/", self.browser, new_tab=True
                )

    def test_navigation_to_new_domain_requires_approval_even_with_blank_active_tab(self):
        self.browser.current_url = ""
        self.browser.allowed = {"example.com"}
        with patch("vice.browser.validate_public_url", return_value="https://outside.example/"):
            with self.assertRaises(PermissionError):
                self.broker.propose_browser_navigate("https://outside.example/", self.browser)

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

    def test_generic_browser_typing_rejects_credentials_and_personal_data(self):
        for value in ("user@example.com", "password123", "4111 1111 1111 1111", "1234567890"):
            with self.subTest(value=value):
                with self.assertRaises(PermissionError):
                    self.broker.propose_browser_type("v2", value, self.browser)

    def test_text_length_is_bounded(self):
        with self.assertRaises(ValueError):
            self.broker.propose_browser_type("v2", "x" * 501, self.browser)

    def test_stale_browser_preference_temps_are_cleaned_without_touching_recent_or_unrelated_files(self):
        import time
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp) / "browser-profile"
            profile.mkdir()
            old = Path(temp) / "browser_settings.tmp"
            stale = Path(temp) / (".browser_settings-" + "a" * 32 + ".tmp")
            recent = Path(temp) / (".browser_settings-" + "b" * 32 + ".tmp")
            unrelated = Path(temp) / "other.tmp"
            for item in (old, stale, recent, unrelated):
                item.write_text("temp", encoding="utf-8")
            old_time = time.time() - 3 * 24 * 60 * 60
            os.utime(old, (old_time, old_time))
            os.utime(stale, (old_time, old_time))
            with patch.object(BrowserAutomation, "_default_profile_path", return_value=profile):
                browser = BrowserAutomation()
            self.assertFalse(old.exists())
            self.assertFalse(stale.exists())
            self.assertTrue(recent.exists())
            self.assertTrue(unrelated.exists())
            browser._save_persistence_preference(True)
            self.assertTrue((Path(temp) / "browser_settings.json").is_file())
            self.assertEqual(list(Path(temp).glob(".browser_settings-*.tmp")), [recent])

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



class BrowserSessionSafetyTests(unittest.TestCase):
    def test_browser_launch_keeps_pinned_proxy_network_guards(self):
        browser = BrowserAutomation()
        args = browser._browser_launch_args()
        self.assertIn("--disable-quic", args)
        self.assertIn("--force-webrtc-ip-handling-policy=disable_non_proxied_udp", args)
        self.assertEqual(len(args), 2)

    def test_unsolicited_popup_is_closed(self):
        browser = BrowserAutomation()
        popup = Mock()
        browser._handle_popup(popup)
        popup.close.assert_called_once_with()

    def test_websocket_connections_are_closed_without_server_forwarding(self):
        browser = BrowserAutomation()
        websocket_route = Mock()
        browser._block_websocket(websocket_route)
        websocket_route.close.assert_called_once_with(
            code=1008,
            reason="VICE browser policy blocks WebSocket connections.",
        )
        websocket_route.connect_to_server.assert_not_called()

    def test_mutating_browser_request_is_blocked(self):
        browser = BrowserAutomation()
        request = SimpleNamespace(
            redirected_from=None,
            url="https://example.com/account/update",
            resource_type="document",
            method="POST",
            is_navigation_request=lambda: True,
            frame=SimpleNamespace(parent_frame=None),
        )
        route = Mock()
        route.request = request
        with patch("vice.browser_automation.validate_public_url", return_value=request.url):
            browser._guard_route(route)
        route.abort.assert_called_once_with()
        route.continue_.assert_not_called()

    def test_browser_status_contains_only_general_session_state(self):
        browser = BrowserAutomation()
        with patch.object(browser, "_assert_owner"):
            status = browser.status()
        self.assertIn("open", status)
        self.assertIn("persistent", status)
        self.assertIn("allowed_domains", status)
        self.assertNotIn("unexpected_popups", status)


class BrowserVerificationRegressionTests(unittest.TestCase):
    def test_domain_allowlist_treats_only_curated_www_aliases_as_equivalent(self):
        browser = BrowserAutomation()
        browser._allowed_domains.add("youtube.com")
        self.assertTrue(browser.is_domain_allowed("www.youtube.com"))
        self.assertFalse(browser.is_domain_allowed("www.youtube.attacker.example"))

    def test_common_canonical_redirect_hosts_remain_in_the_explicit_domain_group(self):
        browser = BrowserAutomation()
        browser._allowed_domains.add("youtube.com")
        self.assertTrue(browser.is_domain_allowed("www.youtube.com"))
        self.assertFalse(browser.is_domain_allowed("youtube.attacker.example"))
        self.assertFalse(browser.is_domain_allowed("google.com"))

    def test_main_frame_canonical_redirect_is_allowed_only_for_known_alias(self):
        browser = BrowserAutomation()
        browser._allowed_domains.add("youtube.com")
        request = SimpleNamespace(
            redirected_from=None,
            url="https://www.youtube.com/",
            resource_type="document",
            method="GET",
            is_navigation_request=lambda: True,
            frame=SimpleNamespace(parent_frame=None),
        )
        route = Mock()
        route.request = request
        with patch("vice.browser_automation.validate_public_url", return_value=request.url):
            browser._guard_route(route)
        route.continue_.assert_called_once_with()
        route.abort.assert_not_called()

    def test_search_verification_requires_exact_query_and_visible_results(self):
        browser = BrowserAutomation()
        page = Mock()
        page.url = "https://www.google.com/search?q=Manchester+United"
        page.locator.return_value.count.return_value = 7
        browser._page = page
        with patch("vice.browser_automation.validate_public_url", return_value=page.url):
            result = browser._verify_search_results("Manchester United")
        self.assertEqual(result["result_count"], 7)
        page.wait_for_selector.assert_called_once()

    def test_search_verification_rejects_wrong_query_even_when_results_exist(self):
        browser = BrowserAutomation()
        page = Mock()
        page.url = "https://www.google.com/search?q=unrelated"
        browser._page = page
        with patch("vice.browser_automation.validate_public_url", return_value=page.url):
            with self.assertRaisesRegex(BrowserAutomationError, "exact requested search query"):
                browser._verify_search_results("Manchester United")
        page.wait_for_selector.assert_not_called()

    def test_search_verification_rejects_empty_results(self):
        browser = BrowserAutomation()
        page = Mock()
        page.url = "https://www.youtube.com/results?search_query=Manchester+United"
        page.locator.return_value.count.return_value = 0
        browser._page = page
        with patch("vice.browser_automation.validate_public_url", return_value=page.url):
            with self.assertRaisesRegex(BrowserAutomationError, "no visible results"):
                browser._verify_search_results("Manchester United")


if __name__ == "__main__":
    unittest.main()
