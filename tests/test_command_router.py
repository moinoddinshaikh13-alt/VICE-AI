import unittest
from unittest.mock import patch

from vice.command_router import parse_slash_command
from vice.supplied_ui.vice_backend import WindowsActionBroker


class SlashCommandRouterTests(unittest.TestCase):
    def test_help_lists_only_commands_available_in_supplied_interface(self):
        result = parse_slash_command("/help")
        self.assertEqual(result["kind"], "reply")
        self.assertIn("/reminders", result["reply"])
        self.assertIn("Legacy commands not listed here are not migrated", result["reply"])

    def test_slash_commands_rewrite_to_shared_natural_language_router(self):
        cases = {
            "/apps": "list installed applications",
            "/windows": "list open windows",
            "/processes": "show running processes",
            "/gpu": "show GPU usage and VRAM status",
            "/time": "what time is it",
            "/reminders": "what are my reminders",
            "/cancelreminder 2": "cancel reminder 2",
            "/volume 50": "set volume to 50",
            "/brightness 70": "set brightness to 70",
            "/readweb https://example.com": "read public webpage https://example.com",
            "/plan open Notepad then Calculator": "open Notepad then Calculator",
            "/copy C:/safe/a.txt | C:/safe/b.txt": "copy C:/safe/a.txt to C:/safe/b.txt",
            "/move C:/safe/a.txt | C:/safe/b.txt": "move C:/safe/a.txt to C:/safe/b.txt",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["request"], expected)

    def test_unknown_legacy_command_is_not_forwarded_to_the_model(self):
        result = parse_slash_command("/bluetooth")
        self.assertEqual(result["kind"], "unknown")

    def test_read_only_system_aliases_reject_unexpected_arguments(self):
        for command in ("/processes extra", "/gpu extra", "/time extra"):
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["kind"], "invalid")

    def test_memory_commands_route_through_explicit_memory_intents(self):
        cases = {
            "/remember preference | I prefer dark mode": "remember I prefer dark mode as preference",
            "/memories": "show my saved memories",
            "/recall VICE UI": "what do you remember about VICE UI",
            "/forget 12": "forget memory 12",
            "/edit-memory 12 | Use concise responses | preference": "update memory #12 to Use concise responses as preference",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["request"], expected)

    def test_memory_commands_validate_categories_and_ids(self):
        for command in ("/remember unknown | value", "/forget all", "/edit-memory x | value", "/edit-memory 2 | value | invalid"):
            with self.subTest(command=command):
                result = parse_slash_command(command)
                self.assertIn(result["kind"], {"invalid", "reply"})

    def test_approved_desktop_command_aliases_use_shared_action_router(self):
        cases = {
            "/folder C:/safe/Reports": "create folder C:/safe/Reports",
            "/rename C:/safe/old.txt | new.txt": "rename C:/safe/old.txt to new.txt",
            "/recycle C:/safe/old.txt": "recycle C:/safe/old.txt",
            "/type hello world": "type hello world",
            "/hotkey ctrl+c": "press ctrl+c",
            "/cancelrepeat 4": "cancel recurring reminder 4",
            "/repeatreminders": "what are my reminders",
        }
        for command, expected in cases.items():
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["request"], expected)

    def test_desktop_command_aliases_reject_malformed_arguments(self):
        for command in ("/folder", "/rename C:/safe/a.txt", "/recycle", "/type", "/hotkey", "/cancelrepeat x"):
            with self.subTest(command=command):
                self.assertEqual(parse_slash_command(command)["kind"], "invalid")

    def test_tile_command_is_explicitly_unavailable(self):
        result = parse_slash_command("/tile left")
        self.assertEqual(result["kind"], "reply")
        self.assertIn("not available", result["reply"])

    def test_backend_handles_help_without_calling_ollama(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = type("Policy", (), {"emergency_stopped": False})()
        ollama = type("Ollama", (), {"chat": lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("model called"))})()
        reply, note = broker.process_request("/help", ollama, [], conversation_id="42")
        self.assertIn("Commands available", reply)
        self.assertEqual(note, "Command help")


if __name__ == "__main__":
    unittest.main()
