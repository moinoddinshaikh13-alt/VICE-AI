import unittest

from vice.permission_policy import (
    ACTION_RISK_LEVELS, CONFIRMATION_REQUIRED, DIRECT_USER_ACTIONS,
    is_explicitly_requested, requires_confirmation,
)


class PermissionPolicyTests(unittest.TestCase):
    def test_direct_user_actions_can_skip_only_the_second_dialog(self):
        self.assertIn("open_app", DIRECT_USER_ACTIONS)
        self.assertIn("open_application", DIRECT_USER_ACTIONS)
        for operation in DIRECT_USER_ACTIONS:
            with self.subTest(operation=operation):
                self.assertFalse(requires_confirmation(operation, explicitly_requested=True))
                self.assertTrue(requires_confirmation(operation))

    def test_state_changing_and_external_actions_always_require_confirmation(self):
        for operation in CONFIRMATION_REQUIRED:
            with self.subTest(operation=operation):
                self.assertTrue(requires_confirmation(operation, explicitly_requested=True))

    def test_central_risk_tiers_and_unknown_action_default(self):
        self.assertEqual(ACTION_RISK_LEVELS["open_application"], "low")
        self.assertEqual(ACTION_RISK_LEVELS["window_action"], "low")
        self.assertEqual(ACTION_RISK_LEVELS["system_volume"], "low")
        self.assertEqual(ACTION_RISK_LEVELS["system_brightness"], "low")
        self.assertEqual(ACTION_RISK_LEVELS["delete_file"], "high")
        self.assertEqual(ACTION_RISK_LEVELS["make_payment"], "high")
        self.assertNotIn("unknown_action", ACTION_RISK_LEVELS)
        self.assertTrue(requires_confirmation("unknown_action", explicitly_requested=True))

    def test_reversible_system_controls_still_require_direct_user_intent(self):
        self.assertFalse(requires_confirmation("system_volume", explicitly_requested=True))
        self.assertFalse(requires_confirmation("system_brightness", explicitly_requested=True))
        self.assertTrue(requires_confirmation("system_volume"))
        self.assertTrue(requires_confirmation("system_brightness"))

    def test_unknown_actions_default_to_confirmation(self):
        for operation in ("send_email", "make_payment", "browser_allow_domain",
                          "browser_submit_form", "browser_download", "unknown_action"):
            with self.subTest(operation=operation):
                self.assertTrue(requires_confirmation(operation, explicitly_requested=True))

    def test_exact_user_request_provenance_for_low_risk_operations(self):
        cases = (
            ("Please open Notepad", "open_application", "Notepad"),
            ("Open File Explorer", "open_app", "File Explorer"),
            ("Launch Microsoft Edge", "open_app", "Microsoft Edge"),
            ("Open Explorer", "open_app", "File Explorer"),
            ("Launch Edge", "open_app", "Microsoft Edge"),
            ("Open FC 26", "open_app", "EA SPORTS FC 26"),
            ("Find my resume PDF", "search_files", "resume"),
            ("Read C:/Users/Test/notes.txt", "read_file", "C:/Users/Test/notes.txt"),
            ("Open https://example.com", "open_url", "https://example.com"),
            ("Fetch https://example.com", "read_public_webpage", "https://example.com"),
            ("Open https://example.com", "browser_open_url", "https://example.com"),
            ("Fetch https://example.com", "browser_read_page", "https://example.com"),
        )
        for request, operation, target in cases:
            with self.subTest(operation=operation, request=request):
                self.assertTrue(is_explicitly_requested(request, operation, target))

    def test_inferred_or_ambiguous_targets_do_not_inherit_user_authorization(self):
        cases = (
            ("How do I open Notepad?", "open_application", "Notepad"),
            ("Don't open Notepad", "open_application", "Notepad"),
            ("Open Notepad then explain Chrome", "open_application", "Chrome"),
            ("Find my resume", "search_files", "tax return"),
            ("Tell me about https://example.com", "browser_open_url", "https://example.com"),
        )
        for request, operation, target in cases:
            with self.subTest(operation=operation, request=request):
                self.assertFalse(is_explicitly_requested(request, operation, target))

    def test_explicit_reversible_window_actions_do_not_prompt_again(self):
        cases = (
            ("Minimize Notepad", "Notepad"),
            ("Restore VICE", "VICE"),
            ("Maximize Chrome", "Chrome"),
            ("Focus File Explorer", "File Explorer"),
            ("Switch to Calculator", "Calculator"),
        )
        for request, target in cases:
            with self.subTest(request=request):
                self.assertTrue(is_explicitly_requested(request, "window_action", target))
                self.assertFalse(requires_confirmation("window_action", explicitly_requested=True))
        self.assertTrue(requires_confirmation("window_action"))

    def test_window_action_authorization_requires_direct_intent_and_exact_target(self):
        cases = (
            ("How do I minimize Notepad?", "Notepad"),
            ("Don't restore VICE", "VICE"),
            ("Minimize Chrome", "Notepad"),
            ("Explain how to maximize Calculator", "Calculator"),
        )
        for request, target in cases:
            with self.subTest(request=request):
                self.assertFalse(is_explicitly_requested(request, "window_action", target))

    def test_target_matching_uses_word_boundaries(self):
        self.assertFalse(is_explicitly_requested(
            "Open Chromebook", "open_application", "Chrome"
        ))
        self.assertTrue(is_explicitly_requested(
            "Open Chrome", "open_application", "Chrome"
        ))

    def test_close_window_is_low_risk_only_for_exact_direct_user_intent(self):
        self.assertEqual(ACTION_RISK_LEVELS["close_window"], "low")
        self.assertTrue(is_explicitly_requested("Close Untitled - Notepad", "close_window", "Untitled - Notepad"))
        self.assertFalse(requires_confirmation("close_window", explicitly_requested=True))
        self.assertFalse(is_explicitly_requested("How do I close Notepad?", "close_window", "Notepad"))
        self.assertFalse(is_explicitly_requested("Close Chrome", "close_window", "Notepad"))
        self.assertTrue(requires_confirmation("close_window"))

    def test_browser_clicks_and_desktop_input_remain_confirmed(self):
        for operation in ("browser_click", "browser_type", "desktop_type_text", "desktop_hotkey"):
            with self.subTest(operation=operation):
                self.assertTrue(requires_confirmation(operation, explicitly_requested=True))


if __name__ == "__main__":
    unittest.main()
