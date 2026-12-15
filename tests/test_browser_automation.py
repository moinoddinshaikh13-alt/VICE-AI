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



class GFGJoinAutomationTests(unittest.TestCase):
    def _browser(self, candidate):
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._page = Mock()
        browser._page.url = "https://www.geeksforgeeks.org/courses/python-dsa/queues/"
        browser._page.is_closed.return_value = False
        browser._page.title.return_value = "Queues - Live Class"
        body = Mock()
        body.inner_text.return_value = "Queues - Live Class on 15 Dec 2026"
        controls = Mock()
        controls.evaluate_all.return_value = [candidate]
        control = Mock()
        controls.nth.return_value = control
        browser._page.locator.side_effect = lambda selector: body if selector == "body" else controls
        browser._page.evaluate.return_value = True
        browser._page.wait_for_load_state.return_value = None
        browser._page.wait_for_timeout.return_value = None
        browser._current_url = browser._page.url
        return browser, controls, control

    def test_gfg_join_uses_one_exact_visible_button_and_one_use_post(self):
        candidate = {
            "index": 0, "tag": "button", "type": "submit", "label": "Join Class",
            "href": "", "disabled": False, "visible": True, "targetBlank": False,
            "formMethod": "post",
            "formAction": "https://www.geeksforgeeks.org/api/class/join",
        }
        browser, controls, control = self._browser(candidate)
        request = SimpleNamespace(url="https://www.geeksforgeeks.org/api/class/join")
        control.click.side_effect = lambda **_kwargs: self.assertTrue(
            browser._consume_gfg_join_approval(request, "www.geeksforgeeks.org", "POST")
        )
        result = browser.join_gfg_class("Queues - Live Class")
        self.assertTrue(result["clicked"])
        self.assertEqual(result["label"], "Join Class")
        control.click.assert_called_once()
        self.assertIsNone(browser._gfg_join_approval)

    def test_gfg_join_rejects_ambiguous_controls_without_clicking(self):
        candidate = {
            "index": 0, "tag": "button", "type": "button", "label": "Join",
            "href": "", "disabled": False, "visible": True, "targetBlank": False,
            "formMethod": "", "formAction": None,
        }
        browser, controls, control = self._browser(candidate)
        controls.evaluate_all.return_value = [candidate, dict(candidate, index=1)]
        with self.assertRaisesRegex(BrowserAutomationError, "More than one class-scoped Join control"):
            browser.join_gfg_class("Queues - Live Class")
        control.click.assert_not_called()

    def test_gfg_join_rejects_non_gfg_form_action(self):
        candidate = {
            "index": 0, "tag": "button", "type": "submit", "label": "Join Class",
            "href": "", "disabled": False, "visible": True, "targetBlank": False,
            "formMethod": "post", "formAction": "https://evil.example/api/class/join",
        }
        browser, _controls, control = self._browser(candidate)
        with self.assertRaisesRegex(BrowserAutomationError, "outside the HTTPS"):
            browser.join_gfg_class("Queues - Live Class")
        control.click.assert_not_called()

    def test_gfg_join_post_approval_is_same_site_path_scoped_and_single_use(self):
        import time
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._gfg_join_approval = {
            "form_action": None, "expires_at": time.monotonic() + 5,
        }
        request = SimpleNamespace(url="https://www.geeksforgeeks.org/api/attendance/join")
        self.assertTrue(browser._consume_gfg_join_approval(
            request, "www.geeksforgeeks.org", "POST"
        ))
        self.assertFalse(browser._consume_gfg_join_approval(
            request, "www.geeksforgeeks.org", "POST"
        ))

    def test_gfg_join_post_approval_rejects_other_host_and_unrelated_path(self):
        import time
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._gfg_join_approval = {
            "form_action": None, "expires_at": time.monotonic() + 5,
        }
        request = SimpleNamespace(url="https://evil.example/api/class/join")
        self.assertFalse(browser._consume_gfg_join_approval(
            request, "evil.example", "POST"
        ))
        request.url = "https://www.geeksforgeeks.org/api/account/update"
        self.assertFalse(browser._consume_gfg_join_approval(
            request, "www.geeksforgeeks.org", "POST"
        ))



    def test_gfg_media_guard_is_injected_without_host_filter_for_cross_origin_frames(self):
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._context = Mock()
        browser._page = None
        browser._apply_gfg_privacy_guards()
        script = browser._context.add_init_script.call_args.args[0]
        self.assertIn("getUserMedia", script)
        self.assertIn("getDisplayMedia", script)
        self.assertNotIn("geeksforgeeks", script.casefold())

    def test_gfg_launch_profile_denies_all_permission_prompts(self):
        browser = BrowserAutomation()
        normal_args = browser._browser_launch_args()
        self.assertNotIn("--deny-permission-prompts", normal_args)
        self.assertIn("--disable-quic", normal_args)
        self.assertIn("--force-webrtc-ip-handling-policy=disable_non_proxied_udp", normal_args)
        browser._gfg_mode = True
        gfg_args = browser._browser_launch_args()
        self.assertIn("--deny-permission-prompts", gfg_args)
        self.assertIn("--disable-quic", gfg_args)
        self.assertIn("--force-webrtc-ip-handling-policy=disable_non_proxied_udp", gfg_args)

    def test_gfg_privacy_check_requires_the_page_deny_guard_marker(self):
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._gfg_permission_prompts_denied = True
        browser._page = Mock()
        browser._page.is_closed.return_value = False
        browser._page.evaluate.return_value = True
        result = browser.inspect_gfg_privacy()
        self.assertFalse(result["camera_enabled"])
        self.assertTrue(result["microphone_muted"])
        self.assertTrue(result["screen_capture_blocked"])


    def test_gfg_privacy_fails_when_chromium_permission_prompts_were_not_denied(self):
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._gfg_permission_prompts_denied = False
        browser._page = Mock()
        browser._page.is_closed.return_value = False
        browser._page.evaluate.return_value = True
        result = browser.inspect_gfg_privacy()
        self.assertTrue(result["camera_enabled"])
        self.assertFalse(result["microphone_muted"])
        self.assertFalse(result["media_access_blocked"])

    def test_gfg_end_signal_is_ignored_when_scheduled_title_is_not_visible(self):
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._page = Mock()
        browser._page.url = "https://www.geeksforgeeks.org/classroom/123/"
        browser._page.is_closed.return_value = False
        body = Mock()
        body.inner_text.return_value = "Another course — class has ended."
        browser._page.locator.return_value = body
        browser._page.evaluate.return_value = {
            "roomVisible": True, "sessionIndicator": False, "playerActive": False,
            "playerCompleted": True, "joinVisible": False, "endedMessage": True,
        }
        result = browser.inspect_gfg_session("Queues - Live Class")
        self.assertFalse(result["title_match"])
        self.assertFalse(result["class_ended_message"])
        self.assertFalse(result["session_ended"])
        self.assertFalse(result["player_completed"])
        self.assertFalse(result["page_completed"])

    def test_gfg_session_inspection_returns_explicit_join_and_end_evidence(self):
        browser = BrowserAutomation()
        browser._gfg_mode = True
        browser._page = Mock()
        browser._page.url = "https://www.geeksforgeeks.org/classroom/123/"
        browser._page.is_closed.return_value = False
        body = Mock()
        body.inner_text.return_value = "Queues - Live Class"
        browser._page.locator.return_value = body
        browser._page.evaluate.return_value = {
            "roomVisible": True, "sessionIndicator": True, "playerActive": True,
            "playerCompleted": False, "joinVisible": False, "endedMessage": False,
        }
        result = browser.inspect_gfg_session("Queues - Live Class")
        self.assertTrue(result["room_visible"])
        self.assertTrue(result["session_indicator"])
        self.assertTrue(result["player_active"])
        self.assertFalse(result["class_ended_message"])




class GFGNativeChromeLaunchTests(unittest.TestCase):
    def test_persistent_gfg_profile_launches_installed_chrome_through_pinned_proxy(self):
        browser = BrowserAutomation()
        browser._persistent = True
        browser._gfg_mode = True

        page = Mock()
        page.is_closed.return_value = False
        context = Mock()
        context.pages = []
        context.new_page.return_value = page
        chromium = Mock()
        chromium.launch_persistent_context.return_value = context
        browser._playwright = SimpleNamespace(chromium=chromium)

        with patch("vice.browser_automation.PinnedHTTPProxy") as proxy_type, \
             patch.object(browser, "_apply_gfg_privacy_guards"):
            proxy = proxy_type.return_value
            proxy.start.return_value = "http://127.0.0.1:43123"
            browser._ensure_browser()

        kwargs = chromium.launch_persistent_context.call_args.kwargs
        self.assertEqual(kwargs["channel"], "chrome")
        self.assertEqual(kwargs["proxy"], {
            "server": "http://127.0.0.1:43123", "bypass": "",
        })
        self.assertEqual(
            chromium.launch_persistent_context.call_args.args[0],
            str(browser._profile_path),
        )
        self.assertIn("--disable-quic", kwargs["args"])
        self.assertIn(
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
            kwargs["args"],
        )
        self.assertIn("--deny-permission-prompts", kwargs["args"])
        context.route.assert_called_once_with("**/*", browser._guard_route)
        self.assertIs(browser._context, context)
        self.assertIsNone(browser._browser)

    def test_non_gfg_persistent_profile_does_not_force_google_chrome_channel(self):
        browser = BrowserAutomation()
        browser._persistent = True
        browser._gfg_mode = False

        page = Mock()
        page.is_closed.return_value = False
        context = Mock()
        context.pages = []
        context.new_page.return_value = page
        chromium = Mock()
        chromium.launch_persistent_context.return_value = context
        browser._playwright = SimpleNamespace(chromium=chromium)

        with patch("vice.browser_automation.PinnedHTTPProxy") as proxy_type, \
             patch.object(browser, "_apply_gfg_privacy_guards"):
            proxy_type.return_value.start.return_value = "http://127.0.0.1:43124"
            browser._ensure_browser()

        self.assertNotIn(
            "channel", chromium.launch_persistent_context.call_args.kwargs
        )



    def test_missing_google_chrome_falls_back_to_isolated_playwright_chromium(self):
        browser = BrowserAutomation()
        browser._persistent = True
        browser._gfg_mode = True

        page = Mock()
        page.is_closed.return_value = False
        context = Mock()
        context.pages = [page]
        chromium = Mock()
        chromium.launch_persistent_context.side_effect = [
            RuntimeError("Chromium distribution 'chrome' is not found at C:/Chrome/chrome.exe"),
            context,
        ]
        browser._playwright = SimpleNamespace(chromium=chromium)

        with patch("vice.browser_automation.PinnedHTTPProxy") as proxy_type, \
             patch.object(browser, "_apply_gfg_privacy_guards"):
            proxy_type.return_value.start.return_value = "http://127.0.0.1:43125"
            browser._ensure_browser()

        self.assertEqual(chromium.launch_persistent_context.call_count, 2)
        first_kwargs = chromium.launch_persistent_context.call_args_list[0].kwargs
        second_kwargs = chromium.launch_persistent_context.call_args_list[1].kwargs
        self.assertEqual(first_kwargs["channel"], "chrome")
        self.assertNotIn("channel", second_kwargs)
        self.assertEqual(browser._browser_engine, "chromium-fallback")
        self.assertEqual(browser.status()["browser_engine"], "chromium-fallback")
        self.assertEqual(second_kwargs["proxy"], {
            "server": "http://127.0.0.1:43125", "bypass": "",
        })


    def test_native_chrome_non_installation_error_does_not_silently_fallback(self):
        browser = BrowserAutomation()
        browser._persistent = True
        browser._gfg_mode = True
        chromium = Mock()
        chromium.launch_persistent_context.side_effect = RuntimeError("Proxy configuration rejected")
        browser._playwright = SimpleNamespace(chromium=chromium)

        with patch("vice.browser_automation.PinnedHTTPProxy") as proxy_type:
            proxy_type.return_value.start.return_value = "http://127.0.0.1:43127"
            with self.assertRaisesRegex(RuntimeError, "Proxy configuration rejected"):
                browser._ensure_browser()

        self.assertEqual(chromium.launch_persistent_context.call_count, 1)
        self.assertEqual(chromium.launch_persistent_context.call_args.kwargs["channel"], "chrome")
        self.assertIsNone(browser._context)
        self.assertIsNone(browser._network_proxy)

    def test_non_gfg_persistent_profile_reports_chromium_engine(self):
        browser = BrowserAutomation()
        browser._persistent = True
        context = Mock()
        page = Mock()
        page.is_closed.return_value = False
        context.pages = [page]
        chromium = Mock()
        chromium.launch_persistent_context.return_value = context
        browser._playwright = SimpleNamespace(chromium=chromium)

        with patch("vice.browser_automation.PinnedHTTPProxy") as proxy_type, \
             patch.object(browser, "_apply_gfg_privacy_guards"):
            proxy_type.return_value.start.return_value = "http://127.0.0.1:43126"
            browser._ensure_browser()

        self.assertEqual(browser.status()["browser_engine"], "chromium")


if __name__ == "__main__":
    unittest.main()
