import ctypes
import threading
import time
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import Mock, patch

from vice.application_resolver import (
    application_identity_token,
    normalize_application_query,
    resolve_application,
    resolve_application_choice,
    resolve_application_identity,
)
from vice.task_planner import (
    NaturalLanguageTaskPlanner,
    TaskStep,
    InterpretedRequest,
    looks_like_action_request,
    normalize_action_verb,
    validate_task_plan_constraints,
)
from vice.windows_control import DesktopControlUnavailable, parse_media_command, type_text


class _FakePlannerClient:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def chat_json(self, messages, system):
        self.calls.append((messages, system))
        if isinstance(self.payload, list):
            return self.payload.pop(0)
        return self.payload


class _FakeOllama:
    def __init__(self, payloads=None):
        self._client = _FakePlannerClient(payloads or [])

    def respond(self, history, **kwargs):
        return "ordinary conversation response"


def _duplicate_inventory():
    return [
        {
            "name": "Example App", "id": "vendor-one", "publisher": "Vendor One",
            "cmd": [r"C:\VendorOne\example.exe"], "executable": r"C:\VendorOne\example.exe",
        },
        {
            "name": "Example App", "id": "vendor-two", "publisher": "Vendor Two",
            "cmd": [r"C:\VendorTwo\example.exe"], "executable": r"C:\VendorTwo\example.exe",
        },
    ]


class LanguageNormalizationTests(unittest.TestCase):
    def test_spoken_letters_and_number_words_normalize_generically(self):
        self.assertEqual(normalize_application_query("F C twenty six"), "fc 26")
        self.assertEqual(normalize_application_query("EA Sports F C twenty-six"), "ea sports fc 26")
        self.assertEqual(normalize_application_query("F.C. 26"), "fc 26")
        inventory = [
            {"name": "EA SPORTS FC 26", "id": "fc26", "cmd": [r"C:\Games\FC26.exe"]},
            {"name": "Visual Studio Code", "id": "vscode", "cmd": [r"C:\Tools\Code.exe"]},
        ]
        for query in ("F C twenty six", "EA Sports FC twenty six", "EA Sports F C 26"):
            with self.subTest(query=query):
                result = resolve_application(query, inventory, aliases={})
                self.assertEqual(result.status, "matched")
                self.assertEqual(result.application["name"], "EA SPORTS FC 26")
        this_code = resolve_application("this code", inventory, aliases={})
        self.assertEqual(this_code.status, "matched")
        self.assertEqual(this_code.application["name"], "Visual Studio Code")

    def test_duplicate_application_choices_resolve_by_ordinal_and_descriptor(self):
        inventory = _duplicate_inventory()
        ambiguous = resolve_application("Example App", inventory, aliases={})
        self.assertEqual(ambiguous.status, "ambiguous")
        self.assertEqual(len(set(ambiguous.candidate_labels)), 2)
        pending = {
            "kind": "application_selection",
            "candidates": [
                {"identity": application_identity_token(item.application), "label": label}
                for item, label in zip(ambiguous.matches, ambiguous.candidate_labels)
            ],
        }
        first = resolve_application_choice("first one", pending, inventory)
        self.assertEqual(first.status, "matched")
        self.assertEqual(first.application["publisher"], "Vendor One")
        second = resolve_application_choice("the Vendor Two one", pending, inventory)
        self.assertEqual(second.status, "matched")
        self.assertEqual(second.application["publisher"], "Vendor Two")
        stale = resolve_application_choice("first one", pending, inventory[:1])
        self.assertEqual(stale.status, "stale")

    def test_stable_identity_resolution_rejects_unknown_tokens(self):
        inventory = _duplicate_inventory()
        first = resolve_application("Example App", inventory, aliases={}).matches[0].application
        resolved = resolve_application_identity(application_identity_token(first), inventory)
        self.assertEqual(resolved.status, "matched")
        self.assertEqual(resolved.application["cmd"], first["cmd"])
        self.assertEqual(resolve_application_identity("not-a-real-identity", inventory).status, "not_found")


class NegationAndPayloadTests(unittest.TestCase):
    def test_negative_leading_clause_keeps_only_the_positive_requested_action(self):
        self.assertEqual(normalize_action_verb("Don't close it; minimize it"), "minimize it")
        self.assertTrue(looks_like_action_request("Don't close it; minimize it"))
        self.assertFalse(looks_like_action_request("Don't close it"))
        self.assertEqual(normalize_action_verb("open Chrome, not Edge"), "open Chrome, not Edge")

    def test_plan_cannot_include_an_explicitly_excluded_application(self):
        inventory = [
            {"name": "Google Chrome", "id": "chrome", "cmd": [r"C:\Chrome\chrome.exe"]},
            {"name": "Microsoft Edge", "id": "edge", "cmd": [r"C:\Edge\msedge.exe"]},
        ]
        with patch("vice.application_resolver.get_application_aliases", return_value={}):
            with self.assertRaisesRegex(ValueError, "explicitly excluded"):
                validate_task_plan_constraints(
                    "open Chrome, not Edge",
                    (TaskStep("open_app", "Microsoft Edge"),),
                    inventory,
                )
            self.assertTrue(validate_task_plan_constraints(
                "open Chrome, not Edge",
                (TaskStep("open_app", "Google Chrome"),),
                inventory,
            ))

    def test_plan_cannot_include_a_negated_window_operation(self):
        with self.assertRaisesRegex(ValueError, "explicitly excluded"):
            validate_task_plan_constraints(
                "minimize it, not close it",
                (TaskStep("window_action", "Untitled - Notepad", destination="close"),),
            )
        with self.assertRaisesRegex(ValueError, "explicitly excluded"):
            validate_task_plan_constraints(
                "Don't close it; minimize it",
                (TaskStep("window_action", "Untitled - Notepad", destination="close"),),
            )

    def test_planner_preserves_unicode_and_boundary_spaces_in_literal_text(self):
        literal = "  नमस्ते 🌍  "
        planner = NaturalLanguageTaskPlanner(_FakePlannerClient({
            "kind": "plan",
            "steps": [{"operation": "desktop_type_text", "target": literal}],
        }))
        result = planner.interpret("Type the exact quoted text into the active window.")
        self.assertEqual(result.kind, "plan")
        self.assertEqual(result.steps[0].target, literal)

    def test_planner_rejects_control_keys_inside_literal_text(self):
        planner = NaturalLanguageTaskPlanner(_FakePlannerClient({
            "kind": "plan",
            "steps": [{"operation": "desktop_type_text", "target": "hello\nworld"}],
        }))
        with self.assertRaisesRegex(ValueError, "control keys"):
            planner.interpret("Type the exact text.")

    def test_planner_returns_a_structured_clarification_slot(self):
        planner = NaturalLanguageTaskPlanner(_FakePlannerClient({
            "kind": "clarification",
            "steps": [],
            "explanation": "Which folder should I search?",
            "slot": "target",
        }))
        result = planner.interpret("find my assignment PDF")
        self.assertEqual(result, InterpretedRequest(
            "clarification", (), "Which folder should I search?", "target"
        ))


class HinglishAndUnicodeInputTests(unittest.TestCase):
    def test_hinglish_volume_controls_use_existing_media_key_operations(self):
        self.assertEqual(parse_media_command("thoda volume kam karo"), "volume_down")
        self.assertEqual(parse_media_command("thoda volume badhao"), "volume_up")
        self.assertEqual(parse_media_command("awaaz ghatao"), "volume_down")

    def test_unicode_keyboard_input_uses_sendinput_without_changing_clipboard(self):
        value = "नमस्ते 🌍"

        class FakeSendInput:
            def __init__(self):
                self.count = 0

            def __call__(self, count, events, size):
                self.count = int(count)
                return int(count)

        send_input = FakeSendInput()
        def get_cursor(pointer):
            pointer._obj.x, pointer._obj.y = 100, 100
            return 1
        user32 = SimpleNamespace(
            SendInput=send_input,
            GetCursorPos=get_cursor,
            GetSystemMetrics=lambda metric: {76: 0, 77: 0, 78: 1920, 79: 1080}[metric],
        )
        with patch("vice.windows_control.sys.platform", "win32"), \
             patch("vice.windows_control._require_active_window", return_value="Notepad"), \
             patch("ctypes.WinDLL", return_value=user32, create=True):
            result = type_text(
                value, "Notepad", expected_hwnd=101, expected_pid=202
            )
        expected_units = len(value.encode("utf-16-le")) // 2
        self.assertEqual(send_input.count, expected_units * 2)
        self.assertIn(f"Typed {len(value)} characters", result)

    def test_unicode_keyboard_input_rejects_enter_and_other_control_characters(self):
        with patch("vice.windows_control.sys.platform", "win32"):
            with self.assertRaisesRegex(ValueError, "control characters"):
                type_text("first line\nsecond line", "Notepad")

    def test_keyboard_input_fails_closed_off_windows(self):
        with patch("vice.windows_control.sys.platform", "linux"):
            with self.assertRaises(DesktopControlUnavailable):
                type_text("hello", "Notepad")


class _FakePolicy:
    emergency_stopped = False


class ClarificationAndApplicationSelectionFlowTests(unittest.TestCase):
    def _make_broker(self, inventory):
        from vice.supplied_ui.vice_backend import WindowsActionBroker

        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = _FakePolicy()
        broker._task_step_kinds = {}
        broker._task_step_actions = {}
        broker._task_step_destinations = {}
        broker._cancel_event = threading.Event()
        broker.discover_apps = lambda refresh=False: [dict(item) for item in inventory]
        state = {}
        broker._load_action_state_strict = lambda _conversation_id: dict(state)

        def save_state(_conversation_id, updates):
            state.update(updates)
            return True

        def clear_pending(_conversation_id, pending_state=None, expected_pending=None):
            if expected_pending is not None and state.get("pending_question") != expected_pending:
                return False
            state["pending_question"] = None
            if isinstance(pending_state, dict):
                pending_state["pending_question"] = None
            return True

        broker._save_action_state = save_state
        broker._clear_pending_question = clear_pending
        broker.prepare_task_plan = Mock(return_value=[{"action_id": "test-action"}])
        return broker, state

    def _patch_backend(self, stack, inventory):
        patches = (
            ("vice.capabilities.build_runtime_capability_context", "RUNTIME CAPABILITY FACTS: ready"),
            ("vice.capabilities.resolve_capability_query", None),
            ("vice.local_intents.resolve_local_query", None),
            ("vice.memory.resolve_memory_request", (False, "")),
            ("vice.windows_control.parse_media_command", None),
            ("vice.wireless_controls.parse_wireless_command", None),
            ("vice.natural_reminders.is_timer_alarm_request", False),
            ("vice.natural_reminders.is_reminder_request", False),
            ("vice.supplied_ui.vice_backend.discover_applications", inventory),
            ("vice.supplied_ui.vice_backend.discover_application_records", inventory),
            ("vice.supplied_ui.vice_backend.get_application_metadata", {}),
            ("vice.supplied_ui.vice_backend.get_discovered_game_names", set()),
            ("vice.application_resolver.get_application_aliases", {}),
        )
        for target, value in patches:
            stack.enter_context(patch(target, return_value=value))

    def test_direct_app_launch_uses_full_inventory_and_returns_stable_identity(self):
        inventory = [
            {"name": "Calculator", "cmd": [r"C:\Windows\System32\calc.exe"]},
            {"name": "Calc Pro Tools", "cmd": [r"C:\Apps\CalcPro.exe"]},
        ]
        broker, _state = self._make_broker(inventory)
        with ExitStack() as stack:
            self._patch_backend(stack, inventory)
            reply, note = broker.process_request(
                "open calc", _FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        self.assertEqual(reply, "Opening Calculator.")
        self.assertTrue(note.startswith("APP_LAUNCH:"))
        from vice.action_feedback import _app_launch_details
        name, identity = _app_launch_details(note)
        self.assertEqual(name, "Calculator")
        self.assertEqual(
            identity,
            application_identity_token(inventory[0]),
        )

    def test_ambiguous_app_choice_resumes_with_the_exact_selected_identity(self):
        inventory = _duplicate_inventory()
        broker, state = self._make_broker(inventory)
        with ExitStack() as stack:
            self._patch_backend(stack, inventory)
            first_reply, first_note = broker.process_request(
                "open Example App", _FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
            self.assertEqual(first_note, "Application name needs clarification")
            self.assertIn("1.", first_reply)
            self.assertIn("2.", first_reply)
            pending = state["pending_question"]
            self.assertEqual(pending["kind"], "application_selection")
            expected_identity = pending["candidates"][0]["identity"]

            second_reply, second_note = broker.process_request(
                "first one", _FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        self.assertTrue(second_note.startswith("TASK_PLAN:"))
        step = broker.prepare_task_plan.call_args.args[0][0]
        self.assertEqual(step.candidate_identity, expected_identity)
        self.assertEqual(step.target, "Example App")
        self.assertIsNone(state["pending_question"])

    def test_launch_rejects_identity_when_display_name_no_longer_matches(self):
        from unittest.mock import Mock
        from vice.application_resolver import application_identity_token
        from vice.supplied_ui.vice_backend import WindowsActionBroker

        selected = {
            "name": "Calculator",
            "cmd": [r"C:\Windows\System32\calc.exe"],
        }
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._coordinator = Mock(stopped=False)
        broker.discover_apps = lambda refresh=False: [selected]
        broker._policy = Mock(emergency_stopped=False)
        ok, message = broker.launch_app(
            "Notepad",
            approved=True,
            candidate_identity=application_identity_token(selected),
        )
        self.assertFalse(ok)
        self.assertIn("identity no longer matches", message)
        broker._policy.propose_open.assert_not_called()

    def test_spoken_alias_management_uses_selected_identity_with_duplicate_names(self):
        from unittest.mock import Mock
        from vice.application_resolver import application_identity_token, _stable_identity
        from vice.supplied_ui.vice_backend import WindowsActionBroker

        selected = {"name": "Calculator", "cmd": [r"C:\Apps\CalcOne.exe"]}
        duplicate = {"name": "Calculator", "cmd": [r"C:\Apps\CalcTwo.exe"]}
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker.discover_apps = lambda refresh=False: [selected, duplicate]
        identity = application_identity_token(selected)
        saved = {_stable_identity(selected): ["finance calc"]}

        with patch(
            "vice.supplied_ui.vice_backend.get_application_aliases",
            return_value=saved,
        ):
            self.assertEqual(
                broker.get_application_aliases(
                    "Calculator", candidate_identity=identity
                ),
                ("finance calc",),
            )

        with patch(
            "vice.supplied_ui.vice_backend.get_application_aliases",
            return_value={},
        ), patch(
            "vice.supplied_ui.vice_backend.persist_application_alias"
        ) as persist:
            ok, _message = broker.add_application_alias(
                "Calculator", "finance tool", candidate_identity=identity
            )
        self.assertTrue(ok)
        persist.assert_called_once()
        persisted_target = persist.call_args.args[0]
        self.assertEqual(persisted_target.get("name"), selected["name"])
        self.assertEqual(persisted_target.get("cmd"), selected["cmd"])
        self.assertEqual(persist.call_args.args[1], "finance tool")

    def test_generic_clarification_resumes_original_request_and_expires(self):
        inventory = []
        broker, state = self._make_broker(inventory)
        ollama = _FakeOllama([
            {
                "kind": "clarification", "steps": [],
                "explanation": "Which folder should I search?",
                "slot": "target",
            },
            {
                "kind": "plan", "explanation": "",
                "steps": [{"operation": "search_files", "target": "assignment PDF"}],
            },
        ])
        with ExitStack() as stack:
            self._patch_backend(stack, inventory)
            first_reply, first_note = broker.process_request(
                "find my assignment PDF", ollama, [],
                conversation_id="42", mode="auto",
            )
            self.assertEqual(first_reply, "Which folder should I search?")
            self.assertEqual(first_note, "CLARIFICATION_REQUIRED")
            self.assertEqual(state["pending_question"]["slot"], "target")

            second_reply, second_note = broker.process_request(
                "Downloads", ollama, [],
                conversation_id="42", mode="auto",
            )
        self.assertTrue(second_note.startswith("TASK_PLAN:"))
        planner_user_text = ollama._client.calls[1][0][-1]["content"]
        self.assertIn("find my assignment PDF", planner_user_text)
        self.assertIn("Downloads", planner_user_text)
        self.assertIn("missing target detail", planner_user_text)
        self.assertIsNone(state["pending_question"])
        self.assertIn("authorization_request", broker.prepare_task_plan.call_args.kwargs)

    def test_acknowledgement_does_not_consume_pending_task_clarification(self):
        broker, state = self._make_broker([])
        pending = {
            "kind": "task_clarification",
            "request": "find my assignment PDF",
            "slot": "target",
            "question": "Which folder should I search?",
            "created_at": time.time(),
        }
        state["pending_question"] = pending
        ollama = _FakeOllama([])
        with ExitStack() as stack:
            self._patch_backend(stack, [])
            reply, note = broker.process_request(
                "Thanks, got it.", ollama, [],
                conversation_id="42", mode="auto",
            )
        self.assertEqual(note, "Clarification still pending")
        self.assertIn("Which folder should I search?", reply)
        self.assertEqual(state["pending_question"], pending)
        self.assertEqual(ollama._client.calls, [])
        broker.prepare_task_plan.assert_not_called()

    def test_acknowledgement_keeps_pending_application_selection_intact(self):
        inventory = _duplicate_inventory()
        broker, state = self._make_broker(inventory)
        pending = {
            "kind": "application_selection",
            "request": "open Example App",
            "created_at": time.time(),
            "candidates": [],
        }
        state["pending_question"] = pending
        ollama = _FakeOllama([])
        with ExitStack() as stack:
            self._patch_backend(stack, inventory)
            reply, note = broker.process_request(
                "Thanks, got it.", ollama, [],
                conversation_id="42", mode="auto",
            )
        self.assertEqual(note, "Application choice still pending")
        self.assertIn("choose one of the numbered options", reply)
        self.assertEqual(state["pending_question"], pending)
        self.assertEqual(ollama._client.calls, [])
        broker.prepare_task_plan.assert_not_called()

    def test_expired_clarification_does_not_resume_or_prepare_actions(self):
        broker, state = self._make_broker([])
        state["pending_question"] = {
            "kind": "task_clarification",
            "request": "find my assignment PDF",
            "slot": "target",
            "question": "Which folder?",
            "created_at": 1,
        }
        ollama = _FakeOllama([])
        with ExitStack() as stack:
            self._patch_backend(stack, [])
            reply, note = broker.process_request(
                "Downloads", ollama, [],
                conversation_id="42", mode="auto",
            )
        self.assertEqual(note, "Clarification expired")
        self.assertIn("expired", reply)
        self.assertEqual(ollama._client.calls, [])
        broker.prepare_task_plan.assert_not_called()


if __name__ == "__main__":
    unittest.main()
