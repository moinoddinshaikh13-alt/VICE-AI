import unittest

from vice.internal_commands import parse_internal_command


class InternalCommandTests(unittest.TestCase):
    def test_explicit_ui_commands(self):
        cases = {
            "Enable the wake word": "wake_on",
            "turn off wake word": "wake_off",
            "open a new chat": "new_chat",
            "new chat": "new_chat",
            "show my chats": "open_chats",
            "open VICE settings": "open_settings",
            "open device settings": "open_settings",
            "stop speaking": "stop_speech",
            "switch to think mode": "think_on",
            "give me quick answers": "quick_on",
            "use quick mode": "quick_on",
            "switch to auto mode": "auto_on",
        }
        for phrase, expected in cases.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(parse_internal_command(phrase).action, expected)

    def test_chat_rename_extracts_title(self):
        command = parse_internal_command('Rename this chat to "VICE project ideas"')
        self.assertEqual(command.action, "rename_chat")
        self.assertEqual(command.value, "VICE project ideas")

    def test_plain_settings_request_is_not_intercepted_as_vice_ui_navigation(self):
        for phrase in ("open settings", "open Windows settings"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parse_internal_command(phrase))

    def test_questions_remain_conversation(self):
        for phrase in ("What is a wake word?", "How do I open settings?", "Tell me about think mode"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parse_internal_command(phrase))

    def test_ambiguous_rename_requests_clarification(self):
        command = parse_internal_command("rename this chat")
        self.assertEqual(command.action, "rename_chat")
        self.assertEqual(command.value, "")


if __name__ == "__main__":
    unittest.main()
