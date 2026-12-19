import unittest

from vice.permission_policy import (
    CONFIRMATION_REQUIRED, DIRECT_USER_ACTIONS, confirmation_reason,
    is_explicitly_requested, requires_confirmation, requires_confirmation_for_request,
)


class PermissionPolicyTests(unittest.TestCase):
    def test_direct_user_actions_can_skip_only_the_second_dialog(self):
        self.assertIn("open_app", DIRECT_USER_ACTIONS)
        self.assertIn("open_application", DIRECT_USER_ACTIONS)
        for operation in DIRECT_USER_ACTIONS - {"window_action"}:
            with self.subTest(operation=operation):
                self.assertFalse(requires_confirmation(operation, explicitly_requested=True))
                self.assertTrue(requires_confirmation(operation))
        self.assertTrue(requires_confirmation("window_action", explicitly_requested=True))
        for action in ("minimize", "maximize", "restore", "activate", "close"):
            with self.subTest(action=action):
                self.assertFalse(requires_confirmation(
                    "window_action", explicitly_requested=True, action=action
                ))
        self.assertTrue(requires_confirmation(
            "window_action", explicitly_requested=True, action="unknown"
        ))

    def test_state_changing_and_external_actions_always_require_confirmation(self):
        for operation in CONFIRMATION_REQUIRED - {"window_action"}:
            with self.subTest(operation=operation):
                self.assertTrue(requires_confirmation(operation, explicitly_requested=True))
        self.assertTrue(requires_confirmation("window_action", explicitly_requested=False))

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

    def test_target_matching_uses_word_boundaries(self):
        self.assertFalse(is_explicitly_requested(
            "Open Chromebook", "open_application", "Chrome"
        ))
        self.assertTrue(is_explicitly_requested(
            "Open Chrome", "open_application", "Chrome"
        ))

    def test_explicit_authority_is_checked_per_clause_not_globally(self):
        from vice.permission_policy import requires_confirmation_for_request
        cases = (
            ("don't open Notepad, open Calculator", "Calculator", True),
            ("don't open Notepad, open Calculator", "Notepad", False),
            ("open Notepad then explain Chrome", "Notepad", True),
            ("open Notepad then explain Chrome", "Chrome", False),
            ("how to open Notepad; open Calculator", "Notepad", False),
            ("how to open Notepad; open Calculator", "Calculator", True),
        )
        for request, target, expected in cases:
            with self.subTest(request=request, target=target):
                self.assertEqual(is_explicitly_requested(request, "open_app", target), expected)
        self.assertFalse(requires_confirmation_for_request(
            "don't open Notepad, open Calculator", "open_app", "Calculator"
        ))
        self.assertTrue(requires_confirmation_for_request(
            "don't open Notepad, open Calculator", "open_app", "Notepad"
        ))

    def test_normalized_direct_app_requests_share_target_and_approval_provenance(self):
        from vice.permission_policy import requires_confirmation_for_request
        cases = (
            ("bro open notepad now", "open_app", "Notepad"),
            ("notepad kholo", "open_app", "Notepad"),
            ("open vscode", "open_app", "Visual Studio Code"),
            ("open calc", "open_app", "Calculator"),
            ("open explorer", "open_app", "File Explorer"),
        )
        for request, operation, target in cases:
            with self.subTest(request=request):
                self.assertTrue(is_explicitly_requested(request, operation, target))
                self.assertFalse(requires_confirmation_for_request(request, operation, target))
        self.assertTrue(requires_confirmation_for_request("how do i open Notepad", "open_app", "Notepad"))
        self.assertTrue(requires_confirmation_for_request("don't open Notepad", "open_app", "Notepad"))
        self.assertTrue(requires_confirmation_for_request("open Notepad then Calculator", "open_app", "Calculator"))

    def test_browser_clicks_and_form_entry_remain_confirmed(self):
        for operation in ("browser_click", "browser_type"):
            with self.subTest(operation=operation):
                self.assertTrue(requires_confirmation(operation, explicitly_requested=True))



    def test_explicit_local_desktop_input_skips_confirmation(self):
        self.assertFalse(requires_confirmation_for_request(
            "type hello into Notepad", "desktop_type_text",
            "Untitled - Notepad", action="hello"
        ))
        self.assertFalse(requires_confirmation_for_request(
            "press Ctrl+S in Notepad", "desktop_hotkey",
            "Untitled - Notepad", action="Ctrl+S"
        ))
        self.assertFalse(requires_confirmation_for_request(
            "paste the word draft into VS Code", "desktop_type_text",
            "main.py - Visual Studio Code", action="draft"
        ))

    def test_sensitive_or_external_desktop_input_still_requires_confirmation(self):
        cases = (
            ("type my password into Notepad", "desktop_type_text", "Untitled - Notepad", "my password"),
            ("type hello into Chrome", "desktop_type_text", "Google Chrome", "hello"),
            ("type hello into Google Docs", "desktop_type_text", "Untitled - Google Docs", "hello"),
            ("press Ctrl+V in Gmail", "desktop_hotkey", "Gmail - Inbox", "Ctrl+V"),
            ("press Enter in Notepad", "desktop_hotkey", "Untitled - Notepad", "Enter"),
        )
        for request, operation, target, action in cases:
            with self.subTest(operation=operation, request=request):
                self.assertTrue(requires_confirmation_for_request(
                    request, operation, target, action=action
                ))

    def test_desktop_input_requires_exact_target_and_input_provenance(self):
        self.assertTrue(requires_confirmation_for_request(
            "type hello into Notepad", "desktop_type_text",
            "Google Chrome", action="hello"
        ))
        self.assertTrue(requires_confirmation_for_request(
            "type hello into Notepad", "desktop_type_text",
            "Untitled - Notepad", action="goodbye"
        ))

    def test_explicit_exact_target_window_actions_skip_only_the_second_dialog(self):
        from vice.permission_policy import requires_confirmation_for_request
        allowed = (
            ("minimize Chrome", "Chrome", "minimize"),
            ("maximize Chrome", "Chrome", "maximize"),
            ("restore Chrome", "Chrome", "restore"),
            ("focus Chrome", "Chrome", "activate"),
            ("minimize Chrome then explain Calculator", "Chrome", "minimize"),
        )
        for request, target, action in allowed:
            with self.subTest(request=request, target=target, action=action):
                self.assertFalse(requires_confirmation_for_request(
                    request, "window_action", target, action=action
                ))

        blocked = (
            ("how do I minimize Chrome?", "Chrome"),
            ("don't minimize Chrome", "Chrome"),
            ("minimize Chrome then explain Calculator", "Calculator"),
            ("close Notepad", "Chrome"),
        )
        for request, target in blocked:
            with self.subTest(request=request, target=target):
                self.assertTrue(
                    requires_confirmation_for_request(request, "window_action", target, action="minimize")
                )
        for request, target, action in (
            ("minimize Chrome", "Chrome", ""),
            ("minimize Chrome", "Chrome", "unknown"),
            ("close Chrome", "Chrome", "minimize"),
        ):
            with self.subTest(request=request, target=target, action=action):
                self.assertTrue(requires_confirmation_for_request(
                    request, "window_action", target, action=action
                ))

    def test_window_action_matches_app_name_at_the_start_of_vice_window_title(self):
        from vice.permission_policy import requires_confirmation_for_request
        for action in ("minimize", "maximize", "restore", "activate"):
            with self.subTest(action=action):
                self.assertFalse(requires_confirmation_for_request(
                    f"{action} VICE", "window_action", "VICE AI", action=action
                ))
                self.assertFalse(requires_confirmation_for_request(
                    f"{action} VICE", "window_action", "VICE AI — Voice Workspace", action=action
                ))
        self.assertFalse(requires_confirmation_for_request(
            "close VICE", "window_action", "VICE AI", action="close"
        ))
        self.assertTrue(requires_confirmation_for_request(
            "minimize VICE", "window_action", "Device Manager", action="minimize"
        ))
        self.assertTrue(requires_confirmation_for_request(
            "close Voice", "window_action", "VICE AI — Voice Workspace", action="close"
        ))
        self.assertTrue(requires_confirmation_for_request(
            "minimize AI", "window_action", "VICE AI", action="minimize"
        ))

    def test_window_action_permission_must_match_the_requested_verb(self):
        from vice.permission_policy import requires_confirmation_for_request
        cases = (
            ("minimize Chrome", "minimize", False),
            ("close Chrome", "close", False),
            ("restore Chrome", "restore", False),
            ("minimize Chrome", "close", True),
            ("close Chrome", "minimize", True),
            ("restore Chrome", "maximize", True),
            ("don't minimize Chrome", "minimize", True),
            ("how do I close Chrome?", "close", True),
            ("close Chrome", "", True),
            ("minimize Chrome", "unknown", True),
        )
        for request, action, expected in cases:
            with self.subTest(request=request, action=action):
                self.assertEqual(
                    requires_confirmation_for_request(
                        request, "window_action", "Google Chrome", action=action
                    ),
                    expected,
                )

    def test_task_plan_confirmation_groups_only_read_only_low_risk_steps(self):
        from vice.permission_policy import task_plan_requires_per_step_approval
        self.assertFalse(task_plan_requires_per_step_approval(
            ["open_app", "search_files", "read_file", "open_url"]
        ))
        self.assertFalse(task_plan_requires_per_step_approval(
            ["open_app", "read_file", "copy_file", "move_file", "rename_file",
             "create_folder", "window_action", "system_volume", "media_key"]
        ))
        for operations in (
            ["read_file", "recycle_file"],
            ["open_app", "desktop_type_text"],
            ["read_file", "submit_form"],
            ["unknown_operation"],
            [],
        ):
            with self.subTest(operations=operations):
                self.assertTrue(task_plan_requires_per_step_approval(operations))


    def test_explicit_window_close_does_not_add_a_redundant_confirmation(self):
        from vice.permission_policy import requires_confirmation_for_request
        self.assertFalse(requires_confirmation_for_request(
            "close Notepad", "window_action", "Untitled - Notepad", action="close"
        ))
        self.assertTrue(requires_confirmation_for_request(
            "close Notepad", "window_action", "Task Manager", action="close"
        ))


    def test_explicit_routine_local_actions_and_controls_do_not_prompt(self):
        cases = (
            ("copy notes.txt to backup", "copy_file", "C:/Docs/notes.txt", "C:/Docs/backup"),
            ("move notes.txt to Archive", "move_file", "C:/Docs/notes.txt", "C:/Docs/Archive"),
            ("rename notes.txt to old.txt", "rename_file", "C:/Docs/notes.txt", "old.txt"),
            ("create folder Projects", "create_folder", "C:/Docs/Projects", ""),
            ("set volume to 35%", "system_volume", "Windows master volume 35%", ""),
            ("set brightness to 70%", "system_brightness", "Primary display brightness 70%", ""),
            ("pause music", "media_key", "Windows media action play_pause", ""),
            ("open https://example.com", "browser_navigate", "https://example.com", ""),
            ("go back", "browser_history", "https://example.com", ""),
            ("close browser", "browser_close", "VICE isolated browser session", ""),
        )
        for request, operation, target, destination in cases:
            with self.subTest(operation=operation, request=request):
                self.assertTrue(is_explicitly_requested(
                    request, operation, target, action=destination
                ))
                self.assertFalse(requires_confirmation_for_request(
                    request, operation, target, action=destination
                ))


    def test_local_file_mutations_require_both_source_and_destination_in_request(self):
        self.assertTrue(requires_confirmation_for_request(
            "move notes.txt to Archive", "move_file",
            "C:/Docs/notes.txt", action="C:/Docs/Downloads"
        ))
        self.assertTrue(requires_confirmation_for_request(
            "move notes.txt to Archive", "move_file",
            "C:/Docs/notes.txt", action=""
        ))
        self.assertTrue(requires_confirmation_for_request(
            "rename notes.txt to old.txt", "rename_file",
            "C:/Docs/notes.txt", action="new.txt"
        ))

    def test_sensitive_operations_still_require_confirmation_when_explicit(self):
        for operation in (
            "capture_screenshot", "ocr_image", "recycle_file", "delete_file",
            "browser_click", "browser_type", "browser_upload", "send_email",
            "send_message", "submit_form", "make_payment", "enable_camera",
            "enable_microphone", "share_screen", "install_software",
        ):
            with self.subTest(operation=operation):
                self.assertTrue(requires_confirmation(operation, explicitly_requested=True))

    def test_routine_actions_require_confirmation_when_not_grounded_in_request(self):
        self.assertTrue(requires_confirmation_for_request(
            "tell me about moving files", "move_file", "C:/Docs/notes.txt"
        ))
        self.assertTrue(requires_confirmation_for_request(
            "increase volume", "system_volume", "Windows master volume 35%"
        ))
        self.assertTrue(requires_confirmation_for_request(
            "mute volume", "system_volume", "Windows master volume 35%"
        ))

    def test_screenshot_and_ocr_always_require_specific_explicit_approval(self):
        for operation in ("capture_screenshot", "ocr_image"):
            with self.subTest(operation=operation):
                self.assertIn(operation, CONFIRMATION_REQUIRED)
                self.assertTrue(requires_confirmation(operation, explicitly_requested=True))
                self.assertIn("image", confirmation_reason(operation).lower())


    def test_explicit_wireless_status_checks_are_read_only_and_do_not_require_approval(self):
        from vice.permission_policy import requires_confirmation_for_request
        cases = (
            ("show Wi-Fi status", "wifi_status", "current Wi-Fi status"),
            ("list saved Wi-Fi profiles", "wifi_profiles", "saved Wi-Fi profiles"),
            ("show Bluetooth devices", "bluetooth_devices", "Bluetooth devices"),
            ("check Bluetooth status", "bluetooth_status", "Bluetooth device status"),
        )
        for request, operation, target in cases:
            with self.subTest(operation=operation):
                self.assertFalse(requires_confirmation_for_request(request, operation, target))

    def test_wireless_state_changes_always_require_approval(self):
        from vice.permission_policy import requires_confirmation_for_request
        cases = (
            ("connect to Home WiFi", "wifi_connect_saved_profile", "Home WiFi"),
            ("disconnect from Wi-Fi", "wifi_disconnect", "current Wi-Fi connection"),
            ("turn off my Sony WH-1000XM5 Bluetooth", "bluetooth_set_enabled", "Sony WH-1000XM5"),
        )
        for request, operation, target in cases:
            with self.subTest(operation=operation):
                self.assertTrue(requires_confirmation_for_request(request, operation, target))


if __name__ == "__main__":
    unittest.main()
