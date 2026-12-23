import json
import unittest
from unittest.mock import patch

from vice.request_outcome import RequestOutcome
from vice.supplied_ui.vice_backend import WindowsActionBroker


_action_state_test_patch = patch(
    "vice.supplied_ui.vice_backend.database.get_conversation_action_state",
    return_value=None,
)


def setUpModule():
    _action_state_test_patch.start()


def tearDownModule():
    _action_state_test_patch.stop()

from vice.request_outcome import RequestOutcome
from vice.supplied_ui.vice_backend import WindowsActionBroker


class FakePolicy:
    def __init__(self, emergency_stopped=False):
        self.emergency_stopped = emergency_stopped


class SelfInterfaceRoutingTests(unittest.TestCase):
    def setUp(self):
        self.broker = WindowsActionBroker.__new__(WindowsActionBroker)
        self.broker._policy = FakePolicy()

    def test_natural_self_interface_command_returns_typed_payload(self):
        outcome = self.broker.process_request(
            "open your settings", None, [], conversation_id="42", mode="auto"
        )
        self.assertIsInstance(outcome, RequestOutcome)
        self.assertEqual(outcome.kind, "self_interface")
        self.assertTrue(outcome.action_note.startswith("SELF_UI:"))
        payload = json.loads(outcome.action_note.split(":", 1)[1])
        self.assertEqual(payload, {
            "action_id": "navigate_workspace",
            "parameters": {"workspace": "settings"},
        })

    def test_self_inventory_query_and_slash_alias_do_not_call_model(self):
        natural = self.broker.process_request(
            "what can you control in your own interface?", None, [], conversation_id="42"
        )
        slash = self.broker.process_request("/self", None, [], conversation_id="42")
        self.assertIn("stable command IDs", natural[0])
        self.assertIn("stable command IDs", slash[0])
        self.assertEqual(natural[1], "Self-interface capabilities")
        self.assertEqual(slash[1], "Self-interface capabilities")

    def test_chat_search_returns_only_bounded_local_matches(self):
        matches = [{"id": 7, "title": "Python project", "updated_at": "2026-12-20", "snippet": "We discussed Python."}]
        with patch("vice.database.search_conversations", return_value=matches) as search:
            outcome = self.broker.process_request(
                "find the chat where we discussed Python", None, [], conversation_id="42", mode="auto"
            )
        search.assert_called_once_with("Python", limit=10)
        self.assertEqual(outcome.kind, "self_interface")
        payload = json.loads(outcome.action_note.split(":", 1)[1])
        self.assertEqual(payload["action_id"], "show_chat_search_results")
        self.assertEqual(payload["parameters"]["matches"], [
            {"id": 7, "title": "Python project", "snippet": "We discussed Python."},
        ])
        self.assertNotIn("updated_at", payload["parameters"]["matches"][0])

    def test_parameterized_self_interface_previews_evaluate_only_selected_command(self):
        cases = (
            ("open your settings", "Opening the settings workspace."),
            ("switch to Study Mode", "Switching to Study Mode."),
            ("make your responses shorter", "Setting response style to concise."),
        )
        for request, expected in cases:
            with self.subTest(request=request):
                outcome = self.broker.process_request(
                    request, None, [], conversation_id="42", mode="auto"
                )
                self.assertEqual(outcome.kind, "self_interface")
                self.assertEqual(outcome.message, expected)

        matches = [{"id": 7, "title": "Python project", "snippet": "We discussed Python."}]
        with patch("vice.database.search_conversations", return_value=matches):
            outcome = self.broker.process_request(
                "find the chat where we discussed Python",
                None, [], conversation_id="42", mode="auto",
            )
        self.assertEqual(outcome.kind, "self_interface")
        self.assertEqual(outcome.message, "I found 1 matching conversation(s).")

    def test_chat_search_no_match_returns_truthful_answer(self):
        with patch("vice.database.search_conversations", return_value=[]):
            outcome = self.broker.process_request(
                "find the chat about Python", None, [], conversation_id="42", mode="auto"
            )
        self.assertEqual(outcome.kind, "answer")
        self.assertIn("couldn't find", outcome.message)

    def test_chat_rename_and_delete_are_bound_to_originating_conversation(self):
        for request in ("rename this chat to Project Notes", "delete this conversation"):
            with self.subTest(request=request):
                outcome = self.broker.process_request(request, None, [], conversation_id="42", mode="auto")
                payload = json.loads(outcome.action_note.split(":", 1)[1])
                self.assertEqual(payload["parameters"]["conversation_id"], "42")

    def test_emergency_stop_blocks_start_capture_and_mode_change_but_allows_stops(self):
        self.broker._policy.emergency_stopped = True
        blocked = self.broker.process_request(
            "enable wake-word listening", None, [], conversation_id="42", mode="auto"
        )
        self.assertEqual(blocked.kind, "policy_blocked")
        stopped = self.broker.process_request(
            "disable wake-word listening", None, [], conversation_id="42", mode="auto"
        )
        self.assertEqual(stopped.kind, "self_interface")
        safe_stop = self.broker.process_request(
            "stop speaking", None, [], conversation_id="42", mode="auto"
        )
        self.assertEqual(safe_stop.kind, "self_interface")


if __name__ == "__main__":
    unittest.main()
