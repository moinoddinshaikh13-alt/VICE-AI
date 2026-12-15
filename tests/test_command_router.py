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
