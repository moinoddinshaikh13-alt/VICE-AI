import unittest

from vice.internal_commands import parse_internal_command, parse_task_control, resolve_settings_choice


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

    def test_plain_settings_request_asks_which_settings_to_open(self):
        for phrase in ("open settings", "show settings", "go to settings"):
            with self.subTest(phrase=phrase):
                self.assertEqual(parse_internal_command(phrase).action, "clarify_settings")
        self.assertIsNone(parse_internal_command("open Windows settings"))

    def test_settings_clarification_accepts_only_clear_destination(self):
        self.assertEqual(resolve_settings_choice("VICE"), "vice")
        self.assertEqual(resolve_settings_choice("device settings"), "vice")
        self.assertEqual(resolve_settings_choice("open VICE settings"), "vice")
        self.assertEqual(resolve_settings_choice("Windows Settings"), "windows")
        self.assertEqual(resolve_settings_choice("open Windows Settings"), "windows")
        self.assertEqual(resolve_settings_choice("system settings"), "windows")
        self.assertIsNone(resolve_settings_choice("the other one"))
        self.assertIsNone(resolve_settings_choice("not Windows, VICE"))

    def test_questions_remain_conversation(self):
        for phrase in ("What is a wake word?", "How do I open settings?", "Tell me about think mode"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parse_internal_command(phrase))

    def test_ambiguous_rename_requests_clarification(self):
        command = parse_internal_command("rename this chat")
        self.assertEqual(command.action, "rename_chat")
        self.assertEqual(command.value, "")


    def test_workspace_navigation_and_close_commands(self):
        cases = {
            "open applications": "open_applications",
            "show installed apps": "open_applications",
            "go to apps": "open_applications",
            "open voice core": "open_voice_core",
            "show home screen": "open_voice_core",
            "close chats": "close_chats",
            "hide applications": "close_applications",
            "close VICE settings": "close_settings",
            "hide settings panel": "close_settings",
        }
        for phrase, expected in cases.items():
            with self.subTest(phrase=phrase):
                command = parse_internal_command(phrase)
                self.assertIsNotNone(command)
                self.assertEqual(command.action, expected)

    def test_navigation_questions_are_not_executed(self):
        for phrase in (
            "How do I open applications?",
            "What is the Voice Core?",
            "Why should I close settings?",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parse_internal_command(phrase))


    def test_task_followups_are_explicit_and_bounded(self):
        cases = {
            "stop": "stop_current",
            "cancel": "stop_current",
            "stop current task": "stop_current",
            "cancel the current request": "stop_current",
            "never mind": "dismiss_pending",
            "cancel that": "dismiss_pending",
            "cancel pending actions": "dismiss_pending",
            "repeat the last request": "repeat_last",
            "run again last task": "repeat_last",
            "undo that": "undo",
        }
        for phrase, expected in cases.items():
            with self.subTest(phrase=phrase):
                command = parse_task_control(phrase)
                self.assertIsNotNone(command)
                self.assertEqual(command.action, expected)

    def test_task_followup_questions_and_ambiguous_phrases_are_not_actions(self):
        for phrase in (
            "How do I stop a task?",
            "What does undo mean?",
            "repeat after me",
            "cancel my reminder",
            "x" * 121,
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parse_task_control(phrase))


if __name__ == "__main__":
    unittest.main()
