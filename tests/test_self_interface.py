import unittest

from vice.self_interface import (
    format_self_interface_inventory,
    is_safe_during_emergency_stop,
    parse_self_interface_request,
    validate_self_interface_command,
)


class SelfInterfaceCommandTests(unittest.TestCase):
    def test_navigation_and_notification_panel_commands(self):
        expected = {
            "open your settings": ("navigate_workspace", {"workspace": "settings"}),
            "open voice settings": ("navigate_workspace", {"workspace": "personalization"}),
            "show recent chats": ("navigate_workspace", {"workspace": "chats"}),
            "open notification panel": ("open_notifications", {}),
            "open notifications": ("open_notifications", {}),
            "go back to home screen": ("navigate_workspace", {"workspace": "voice"}),
            "open browser workspace": ("navigate_workspace", {"workspace": "browser"}),
            "open documents workspace": ("navigate_workspace", {"workspace": "documents"}),
        }
        for text, (action_id, parameters) in expected.items():
            with self.subTest(text=text):
                parsed = parse_self_interface_request(text)
                self.assertEqual(parsed["action_id"], action_id)
                self.assertEqual(parsed["parameters"], parameters)

    def test_notifications_history_and_external_app_launch_are_not_misrouted(self):
        self.assertIsNone(parse_self_interface_request("show my notifications"))
        self.assertIsNone(parse_self_interface_request("show notifications"))
        self.assertIsNone(parse_self_interface_request("open Chrome"))
        self.assertIsNone(parse_self_interface_request("open browser"))

    def test_chat_management_and_local_message_search_commands(self):
        self.assertEqual(parse_self_interface_request("start a new chat")["action_id"], "new_chat")
        self.assertEqual(parse_self_interface_request("open previous conversation")["action_id"], "select_previous_chat")
        rename = parse_self_interface_request("rename this chat to Project Notes")
        self.assertEqual(rename["action_id"], "rename_current_chat")
        self.assertEqual(rename["parameters"]["title"], "Project Notes")
        self.assertEqual(parse_self_interface_request("delete this conversation")["action_id"], "delete_current_chat")
        search = parse_self_interface_request("find the chat where we discussed Python")
        self.assertEqual(search["action_id"], "search_chats")
        self.assertEqual(search["parameters"]["query"], "Python")

    def test_mode_and_preference_commands_are_typed(self):
        self.assertEqual(parse_self_interface_request("switch to Study Mode")["parameters"], {"mode": "study"})
        self.assertEqual(parse_self_interface_request("turn Think mode off")["parameters"], {"enabled": False})
        self.assertEqual(parse_self_interface_request("make your responses shorter")["parameters"], {"style": "concise"})
        self.assertEqual(parse_self_interface_request("speak faster")["parameters"], {"delta": 1})
        self.assertEqual(parse_self_interface_request("turn off voice responses")["parameters"], {"enabled": False})

    def test_voice_and_window_commands_have_explicit_meaning(self):
        self.assertEqual(parse_self_interface_request("enable wake-word listening")["parameters"], {"enabled": True})
        self.assertEqual(parse_self_interface_request("stop listening")["action_id"], "stop_voice_capture")
        self.assertEqual(parse_self_interface_request("stop speaking")["action_id"], "stop_speaking")
        self.assertEqual(parse_self_interface_request("start voice capture")["action_id"], "start_voice_capture")
        self.assertEqual(parse_self_interface_request("switch to push-to-talk")["parameters"], {"mode": "push_to_talk"})
        self.assertEqual(parse_self_interface_request("minimize VICE")["action_id"], "minimize_window")
        self.assertEqual(parse_self_interface_request("restore VICE")["action_id"], "restore_window")
        self.assertEqual(parse_self_interface_request("move the Orb to the bottom right")["action_id"], "move_orb_bottom_right")
        self.assertEqual(parse_self_interface_request("make the Orb smaller")["parameters"], {"delta": -10})

    def test_state_queries_and_ambiguous_requests(self):
        self.assertEqual(parse_self_interface_request("what mode are you in?")["parameters"], {"target": "mode"})
        self.assertEqual(parse_self_interface_request("are you listening?")["parameters"], {"target": "voice"})
        self.assertEqual(parse_self_interface_request("is Think mode on?")["parameters"], {"target": "think"})
        self.assertEqual(parse_self_interface_request("is the Orb visible?")["parameters"], {"target": "orb"})
        self.assertEqual(parse_self_interface_request("start listening")["kind"], "clarification")
        self.assertEqual(parse_self_interface_request("mute yourself")["kind"], "clarification")
        self.assertEqual(parse_self_interface_request("close VICE")["kind"], "clarification")
        self.assertEqual(parse_self_interface_request("change your voice to Ava")["kind"], "unsupported")

    def test_validation_rejects_unknown_or_unbounded_commands(self):
        with self.assertRaisesRegex(ValueError, "Unknown"):
            validate_self_interface_command({"action_id": "click_coordinate", "parameters": {"x": 4, "y": 5}})
        with self.assertRaisesRegex(ValueError, "unsupported parameters"):
            validate_self_interface_command({"action_id": "navigate_workspace", "parameters": {"workspace": "settings", "path": "C:/secret"}})
        with self.assertRaisesRegex(ValueError, "supported navigation"):
            validate_self_interface_command({"action_id": "navigate_workspace", "parameters": {"workspace": "arbitrary"}})
        with self.assertRaisesRegex(ValueError, "100"):
            validate_self_interface_command({"action_id": "rename_current_chat", "parameters": {"title": "x" * 101}})

    def test_emergency_stop_allows_safe_controls_but_blocks_new_capture_and_modes(self):
        self.assertTrue(is_safe_during_emergency_stop({"action_id": "stop_speaking"}))
        self.assertTrue(is_safe_during_emergency_stop({"action_id": "set_wake_word", "parameters": {"enabled": False}}))
        self.assertTrue(is_safe_during_emergency_stop({"action_id": "set_capture_mode", "parameters": {"mode": "push_to_talk"}}))
        self.assertFalse(is_safe_during_emergency_stop({"action_id": "set_wake_word", "parameters": {"enabled": True}}))
        self.assertFalse(is_safe_during_emergency_stop({"action_id": "start_voice_capture"}))
        self.assertFalse(is_safe_during_emergency_stop({"action_id": "set_mode", "parameters": {"mode": "gaming"}}))

    def test_inventory_is_explicit_and_disallows_coordinate_clicking(self):
        inventory = format_self_interface_inventory()
        self.assertIn("stable command IDs", inventory)
        self.assertIn("deletion requires confirmation", inventory)
        self.assertIn("arbitrary coordinate clicks", inventory)


if __name__ == "__main__":
    unittest.main()
