import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from vice.request_outcome import RequestOutcome
from vice.memory import is_memory_request
from vice.supplied_ui.vice_backend import (
    WindowsActionBroker,
    _clear_superseded_pending_question,
    _is_clarification_acknowledgement,
    _persist_task_clarification,
    _supersedes_pending_clarification,
)


class RequestOutcomeTests(unittest.TestCase):
    def test_request_outcome_preserves_legacy_two_value_tuple_contract(self):
        outcome = RequestOutcome("answer", "Volume is 40%.", "System controls")
        self.assertIsInstance(outcome, tuple)
        self.assertEqual(len(outcome), 2)
        reply, note = outcome
        self.assertEqual((reply, note), ("Volume is 40%.", "System controls"))
        self.assertEqual(outcome.kind, "answer")
        self.assertEqual(outcome.message, reply)
        self.assertEqual(outcome.action_note, note)

    def test_legacy_broker_notes_map_to_explicit_request_outcome_kinds(self):
        cases = (
            ("Hello there.", "", "chat"),
            ("Here is the current setting.", "System controls", "answer"),
            ("Prepared actions.", "TASK_PLAN:[{}]", "action_plan"),
            ("Opening Notepad.", "APP_LAUNCH:Notepad", "action_plan"),
            ("Opening Settings.", 'SELF_UI:{"action_id":"navigate_workspace","parameters":{"workspace":"settings"}}', "self_interface"),
            ("Which file should I use?", "CLARIFICATION_REQUIRED", "clarification"),
            ("This command is unsupported.", "Unknown command", "unsupported_capability"),
            ("VICE blocked this under policy.", "Action not executed", "policy_blocked"),
            ("Notification service unavailable.", "Notification status unavailable", "unavailable_service"),
            ("The request was cancelled.", "TASK_CANCELLED", "cancelled"),
            ("The operation failed.", "Reminder not saved", "error"),
            ("VICE could not find a unique matching target. Multiple installed applications match: Chrome and Chromium. Choose one exact application name; VICE will not guess.", "Action not executed", "clarification"),
        )
        for message, note, expected in cases:
            with self.subTest(note=note, expected=expected):
                self.assertEqual(RequestOutcome.from_legacy(message, note).kind, expected)

    def test_unconfirmed_planner_unsupported_result_is_not_promoted_to_capability_fact(self):
        # An unsupported planner result falls back to ordinary conversation; it
        # is not proof that the product capability itself is unavailable.
        outcome = RequestOutcome.from_legacy("Let me explain what I can do.", "")
        self.assertEqual(outcome.kind, "chat")


    def test_legacy_ambiguous_target_maps_to_ambiguous_action_status(self):
        outcome = RequestOutcome.from_legacy(
            "VICE could not find a unique matching target. Multiple installed applications match: Chrome and Chromium.",
            "Action not executed",
        )
        self.assertEqual(outcome.kind, "clarification")
        self.assertEqual(outcome.reason_code, "ambiguous_target")
        self.assertEqual(outcome.action_status.value, "AMBIGUOUS")

    def test_reason_code_is_stable_and_machine_readable(self):
        outcome = RequestOutcome.from_legacy("Which app?", "Application name needs clarification")
        self.assertEqual(outcome.kind, "clarification")
        self.assertEqual(outcome.reason_code, "application_name_needs_clarification")
        self.assertEqual(outcome.as_dict(), {
            "kind": "clarification",
            "message": "Which app?",
            "action_note": "Application name needs clarification",
            "reason_code": "application_name_needs_clarification",
        })

    def test_worker_exception_maps_to_typed_error_or_cancellation(self):
        self.assertEqual(RequestOutcome.from_exception(InterruptedError("cancelled")).kind, "cancelled")
        self.assertEqual(RequestOutcome.from_exception(ConnectionError("connection refused")).kind, "unavailable_service")
        self.assertEqual(RequestOutcome.from_exception(PermissionError("policy denied")).kind, "policy_blocked")
        self.assertEqual(RequestOutcome.from_exception(ValueError("invalid result")).kind, "error")

    def test_broker_public_api_wraps_legacy_result_without_breaking_unpacking(self):
        broker = object.__new__(WindowsActionBroker)
        broker._process_request_legacy = lambda *args, **kwargs: (
            "The current capability details are available.",
            "Capability information",
        )
        outcome = broker.process_request("what can you do?", None, [])
        self.assertIsInstance(outcome, RequestOutcome)
        self.assertEqual(outcome.kind, "answer")
        self.assertEqual(tuple(outcome), (
            "The current capability details are available.",
            "Capability information",
        ))

    def test_ui_worker_preserves_and_routes_typed_request_outcomes(self):
        source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertIn("preserve_request_outcome=True", source)
        self.assertIn("callback(reply, action_note, outcome)", source)
        self.assertIn("callback(error, outcome)", source)
        self.assertIn("def _apply_request_outcome_status", source)


    def test_action_plan_payload_is_not_copied_into_reason_code(self):
        outcome = RequestOutcome.from_legacy(
            "Prepared actions.",
            'TASK_PLAN:[{"target":"C:/Users/Test/Private/secret.txt"}]',
        )
        self.assertEqual(outcome.kind, "action_plan")
        self.assertEqual(outcome.reason_code, "action_plan")
        self.assertNotIn("secret", outcome.reason_code)
        self.assertNotIn("C:/Users", outcome.reason_code)

    def test_app_launch_reason_code_is_stable_and_payload_free(self):
        outcome = RequestOutcome.from_legacy(
            "Opening the selected app.",
            "APP_LAUNCH:C:/Program Files/Private/App.exe",
        )
        self.assertEqual(outcome.kind, "action_plan")
        self.assertEqual(outcome.reason_code, "app_launch")


class ClarificationContinuityTests(unittest.TestCase):
    def test_combined_acknowledgements_do_not_become_missing_slot_values(self):
        for phrase in (
            "Thanks, got it",
            "Got it, thanks!",
            "Thank you, got it.",
            "Okay, got it",
            "Understood, thanks",
            "Thanks, VICE",
            "One second, please",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(_is_clarification_acknowledgement(phrase))

    def test_actual_clarification_answers_are_not_acknowledgements(self):
        for phrase in (
            "Downloads",
            "Documents",
            "The second folder",
            "C:/Users/Test/Documents",
            "Actually, use Downloads instead",
            "Thanks, use Downloads",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(_is_clarification_acknowledgement(phrase))

    def test_task_clarification_persistence_keeps_bounded_original_request(self):
        calls = []

        def save(conversation_id, updates):
            calls.append((conversation_id, updates))
            return True

        self.assertTrue(_persist_task_clarification(
            save, 42, "  find a file  ", "folder", "Which folder should I search?", 123.5
        ))
        self.assertEqual(len(calls), 1)
        conversation_id, updates = calls[0]
        self.assertEqual(conversation_id, 42)
        self.assertEqual(updates["pending_question"], {
            "kind": "task_clarification",
            "request": "find a file",
            "slot": "folder",
            "question": "Which folder should I search?",
            "created_at": 123.5,
        })

    def test_task_clarification_persistence_reports_storage_failure(self):
        self.assertFalse(_persist_task_clarification(
            lambda *_args, **_kwargs: False, 42, "find a file", "folder", "Which folder?", 123.5
        ))

        def fail(*_args, **_kwargs):
            raise OSError("database unavailable")

        self.assertFalse(_persist_task_clarification(
            fail, 42, "find a file", "folder", "Which folder?", 123.5
        ))

    def test_new_questions_supersede_pending_clarifications_before_fast_paths(self):
        for phrase in (
            "What time is it?",
            "Where is my Downloads folder?",
            "Tell me the weather",
            "/help",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(_supersedes_pending_clarification(phrase))

    def test_local_notification_and_reminder_commands_supersede_pending_clarification(self):
        for phrase in (
            "Show my PC specs",
            "Show notification history",
            "List my reminders",
            "Remind me in 10 minutes to stretch",
            "Set a timer for 10 minutes",
            "Show open windows",
            "Weather in Pune",
            "Please speak slower",
            "volume up",
            "show saved Wi-Fi networks",
            "set volume to 40%",
            "pause music",
            "open settings",
            "remember my project is VICE as project",
            "show my saved memories",
            "Does VICE support offline use?",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(_supersedes_pending_clarification(phrase))

    def test_explicit_new_action_supersedes_pending_clarification(self):
        self.assertTrue(_supersedes_pending_clarification(
            "open Calculator", lambda _text: True
        ))

    def test_memory_recall_story_is_not_mistaken_for_an_explicit_memory_write(self):
        phrase = "Remember when we started VICE?"
        self.assertFalse(is_memory_request(phrase))
        # It is still a new conversational question, so it supersedes the old
        # task clarification without being treated as a memory-save command.
        self.assertTrue(_supersedes_pending_clarification(
            phrase, lambda _text: False
        ))

    def test_short_slot_answers_do_not_supersede_pending_clarification(self):
        for phrase in ("Downloads", "Documents", "the second folder", "C:/Temp"):
            with self.subTest(phrase=phrase):
                self.assertFalse(_supersedes_pending_clarification(
                    phrase, lambda _text: False
                ))

    def test_supersession_classifier_does_not_match_question_word_substrings(self):
        self.assertFalse(_supersedes_pending_clarification(
            "somewhat unusual folder", lambda _text: False
        ))

    def test_action_reference_pending_creation_requires_saved_expiring_state(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "vice_backend.py"
        ).read_text(encoding="utf-8")
        entry = source.index("def _process_request_legacy")
        creation = source.index('"kind": "action_reference"', entry)
        save = source.rfind("saved = self._save_action_state", entry, creation)
        timestamp = source.index('"created_at": time.time()', creation)
        save_check = source.index("if not saved:", creation)
        self.assertGreaterEqual(save, entry)
        self.assertLess(save, creation)
        self.assertLess(creation, timestamp)
        self.assertLess(timestamp, save_check)
        self.assertIn("Nothing was prepared or executed", source[save_check:save_check + 500])


    def test_pending_state_is_cleared_before_fast_path_handlers(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "vice_backend.py"
        ).read_text(encoding="utf-8")
        entry = source.index("def _process_request_legacy")
        clear = source.index("# Resolve stale clarification ownership", entry)
        fast_paths = (
            "parse_slash_command(request)",
            "is_self_interface_inventory_request(request)",
            "parse_self_interface_request(request)",
            "parse_notification_request(request)",
            "resolve_capability_query(request, capability_context)",
            "parse_voice_command(request)",
            "resolve_memory_request(request)",
            "parse_media_command(request)",
            "parse_wireless_command(request)",
            "parse_system_control_command(request)",
            "resolve_unavailable_live_fact(request)",
            "resolve_local_query(request)",
            "parse_reminder_management_request(request)",
            "is_timer_alarm_request(request)",
            "is_reminder_request(request)",
            "resolve_known_website_request(request)",
        )
        for marker in fast_paths:
            with self.subTest(fast_path=marker):
                self.assertLess(clear, source.index(marker, entry))
        self.assertIn('"Pending clarification could not be cleared"', source[clear:source.index("parse_slash_command(request)", entry)])

    def test_new_local_question_clears_every_known_pending_context_kind_before_fast_path_returns(self):
        pending_questions = (
            {
                "kind": "task_clarification",
                "request": "find a file",
                "slot": "folder",
                "question": "Which folder should I search?",
                "created_at": 123.5,
            },
            {
                "kind": "application_selection",
                "request": "open the editor",
                "candidates": [{"name": "Notepad"}],
                "created_at": 123.5,
            },
            {
                "kind": "action_reference",
                "request": "close it",
                "created_at": 123.5,
            },
        )
        for pending in pending_questions:
            with self.subTest(pending_kind=pending["kind"]):
                state = {"pending_question": pending}
                broker = WindowsActionBroker.__new__(WindowsActionBroker)
                broker._policy = Mock(emergency_stopped=False, _pending={})
                broker._load_action_state_strict = lambda _conversation_id: dict(state)

                def save(_conversation_id, updates):
                    state.update(updates)
                    return True

                broker._save_action_state = save
                with patch("vice.capabilities.build_runtime_capability_context", return_value="RUNTIME FACTS"), \
                     patch("vice.capabilities.resolve_capability_query", return_value=None), \
                     patch("vice.local_intents.resolve_unavailable_live_fact", return_value=None), \
                     patch("vice.local_intents.resolve_local_query", return_value="It's 3:00 PM.") as local_query:
                    outcome = broker.process_request(
                        "What time is it?", Mock(), [],
                        conversation_id=42, mode="auto",
                    )
                self.assertEqual(outcome.message, "It's 3:00 PM.")
                self.assertIsNone(state["pending_question"])
                local_query.assert_called_once_with("What time is it?")

    def test_failed_pending_clear_blocks_fast_path_answer_and_action_routing(self):
        pending_questions = (
            {"kind": "task_clarification"},
            {"kind": "application_selection"},
            {"kind": "action_reference"},
        )
        for pending in pending_questions:
            with self.subTest(pending_kind=pending["kind"]):
                state = {"pending_question": pending}
                broker = WindowsActionBroker.__new__(WindowsActionBroker)
                broker._policy = Mock(emergency_stopped=False, _pending={})
                broker._load_action_state_strict = lambda _conversation_id: dict(state)
                broker._save_action_state = lambda _conversation_id, _updates: False
                with patch("vice.local_intents.resolve_local_query") as local_query:
                    outcome = broker.process_request(
                        "What time is it?", unittest.mock.Mock(), [],
                        conversation_id=42, mode="auto",
                    )
                self.assertEqual(outcome.kind, "clarification")
                self.assertIn("couldn't safely check or clear", outcome.message)
                local_query.assert_not_called()

    def test_slash_fast_path_clears_pending_context_before_reply(self):
        state = {"pending_question": {
            "kind": "application_selection",
            "request": "open the editor",
            "created_at": 123.5,
        }}
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._load_action_state_strict = lambda _conversation_id: dict(state)
        broker._save_action_state = lambda _conversation_id, updates: state.update(updates) or True
        with patch(
            "vice.command_router.parse_slash_command",
            return_value={"kind": "reply", "reply": "Help is available.", "note": "Help"},
        ):
            outcome = broker.process_request("/help", Mock(), [], conversation_id=42)
        self.assertEqual(outcome.message, "Help is available.")
        self.assertIsNone(state["pending_question"])

    def test_unreadable_pending_state_blocks_fast_path_answer(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        with patch(
            "vice.supplied_ui.vice_backend.database.get_conversation_action_state",
            side_effect=OSError("database unavailable"),
        ), patch("vice.local_intents.resolve_local_query") as local_query:
            outcome = broker.process_request(
                "What time is it?", Mock(), [],
                conversation_id=42, mode="auto",
            )
        self.assertEqual(outcome.kind, "clarification")
        self.assertIn("couldn't safely check or clear", outcome.message)
        local_query.assert_not_called()

    def test_save_action_state_never_overwrites_when_existing_state_cannot_be_read(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        with patch(
            "vice.supplied_ui.vice_backend.database.get_conversation_action_state",
            side_effect=OSError("database unavailable"),
        ), patch(
            "vice.supplied_ui.vice_backend.database.save_conversation_action_state"
        ) as save:
            self.assertFalse(broker._save_action_state(42, {"pending_question": None}))
        save.assert_not_called()


    def test_meta_questions_about_pending_context_do_not_supersede_it(self):
        for question in (
            "What do you mean by folder?",
            "Why do you need the folder?",
            "Can you explain the options?",
            "Which one do you mean?",
            "Which option is best?",
            "Explain the options.",
            "Tell me more about the choices.",
            "How should I choose?",
            "Kya matlab?",
            "Kaunsa option choose karu?",
        ):
            with self.subTest(question=question):
                self.assertFalse(_supersedes_pending_clarification(question))
        self.assertTrue(_supersedes_pending_clarification("What time is it?"))

    def test_task_clarification_meta_question_explains_and_retains_pending_state(self):
        pending = {
            "kind": "task_clarification",
            "request": "find a file",
            "slot": "folder",
            "question": "Which folder should I search?",
            "created_at": time.time(),
        }
        state = {"pending_question": pending}
        saves = []
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._load_action_state_strict = lambda _conversation_id: dict(state)
        broker._save_action_state = lambda _conversation_id, updates: saves.append(updates) or True
        with patch("vice.capabilities.build_runtime_capability_context", return_value="RUNTIME"), \
             patch("vice.capabilities.resolve_capability_query", return_value=None), \
             patch("vice.local_intents.resolve_unavailable_live_fact", return_value=None), \
             patch("vice.local_intents.resolve_local_query", return_value=None):
            outcome = broker.process_request(
                "Why do you need the folder?", Mock(), [],
                conversation_id=42, mode="auto",
            )
        self.assertIn("search only the location you intend", outcome.message)
        self.assertIn("original request is still pending", outcome.message)
        self.assertEqual(state["pending_question"], pending)
        self.assertEqual(saves, [])

    def test_application_selection_meta_question_repeats_options_and_retains_state(self):
        pending = {
            "kind": "application_selection",
            "request": "open the editor",
            "candidates": [{"label": "Notepad", "identity": "notepad"}],
            "created_at": time.time(),
        }
        state = {"pending_question": pending}
        saves = []
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._load_action_state_strict = lambda _conversation_id: dict(state)
        broker._save_action_state = lambda _conversation_id, updates: saves.append(updates) or True
        broker.discover_apps = Mock(side_effect=AssertionError("A meta-question is not an app selection"))
        with patch("vice.capabilities.build_runtime_capability_context", return_value="RUNTIME"), \
             patch("vice.capabilities.resolve_capability_query", return_value=None), \
             patch("vice.local_intents.resolve_unavailable_live_fact", return_value=None), \
             patch("vice.local_intents.resolve_local_query", return_value=None):
            outcome = broker.process_request(
                "What are the options?", Mock(), [],
                conversation_id=42, mode="auto",
            )
        self.assertIn("Choosing by number or publisher", outcome.message)
        self.assertIn("1. Notepad", outcome.message)
        self.assertEqual(state["pending_question"], pending)
        self.assertEqual(saves, [])
        broker.discover_apps.assert_not_called()

    def test_action_reference_meta_question_explains_and_retains_state(self):
        pending = {
            "kind": "action_reference",
            "request": "close it",
            "created_at": time.time(),
        }
        state = {"pending_question": pending}
        saves = []
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._load_action_state_strict = lambda _conversation_id: dict(state)
        broker._save_action_state = lambda _conversation_id, updates: saves.append(updates) or True
        with patch("vice.capabilities.build_runtime_capability_context", return_value="RUNTIME"), \
             patch("vice.capabilities.resolve_capability_query", return_value=None), \
             patch("vice.local_intents.resolve_unavailable_live_fact", return_value=None), \
             patch("vice.local_intents.resolve_local_query", return_value=None):
            outcome = broker.process_request(
                "What do you mean by target?", Mock(), [],
                conversation_id=42, mode="auto",
            )
        self.assertIn("specific application, window or file", outcome.message)
        self.assertEqual(state["pending_question"], pending)
        self.assertEqual(saves, [])


    def test_clear_pending_question_requires_matching_state_and_durable_save(self):
        pending = {"kind": "task_clarification", "request": "find a file"}
        state = {"pending_question": pending}
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._load_action_state_strict = lambda _conversation_id: dict(state)
        with patch(
            "vice.supplied_ui.vice_backend.database.save_conversation_action_state",
            return_value=False,
        ) as save:
            self.assertFalse(broker._clear_pending_question(
                42, state, expected_pending=pending
            ))
        save.assert_called_once()
        self.assertEqual(state["pending_question"], pending)

        with patch(
            "vice.supplied_ui.vice_backend.database.save_conversation_action_state",
            return_value=True,
        ):
            self.assertTrue(broker._clear_pending_question(
                42, state, expected_pending=pending
            ))
        self.assertIsNone(state["pending_question"])

        broker._load_action_state_strict = lambda _conversation_id: {
            "pending_question": {"kind": "different_pending_question"}
        }
        with patch(
            "vice.supplied_ui.vice_backend.database.save_conversation_action_state"
        ) as save:
            self.assertFalse(broker._clear_pending_question(
                42, state, expected_pending=pending
            ))
        save.assert_not_called()

    def test_action_reference_acknowledgement_does_not_become_target(self):
        pending = {
            "kind": "action_reference",
            "request": "close it",
            "created_at": time.time(),
        }
        state = {"pending_question": pending}
        saves = []
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._load_action_state_strict = lambda _conversation_id: dict(state)
        broker._save_action_state = lambda _conversation_id, updates: saves.append(updates) or True
        with patch("vice.task_planner.resolve_action_reference") as resolve:
            outcome = broker.process_request(
                "Thanks, got it.", Mock(), [],
                conversation_id=42, mode="auto",
            )
        self.assertIn("still need the application, window or file", outcome.message)
        self.assertEqual(state["pending_question"], pending)
        self.assertEqual(saves, [])
        resolve.assert_not_called()

    def test_action_reference_cancel_clears_pending_state(self):
        pending = {
            "kind": "action_reference",
            "request": "close it",
            "created_at": time.time(),
        }
        state = {"pending_question": pending}
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._load_action_state_strict = lambda _conversation_id: state
        broker._save_action_state = lambda _conversation_id, updates: True
        with patch(
            "vice.supplied_ui.vice_backend.database.save_conversation_action_state",
            return_value=True,
        ):
            outcome = broker.process_request(
                "cancel", Mock(), [],
                conversation_id=42, mode="auto",
            )
        self.assertIn("cancelled the pending target clarification", outcome.message)
        self.assertIsNone(state["pending_question"])

    def test_expired_action_reference_is_cleared_before_resolving_a_target(self):
        pending = {"kind": "action_reference", "request": "close it", "created_at": 0}
        state = {"pending_question": pending}
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._load_action_state_strict = lambda _conversation_id: state
        broker._save_action_state = lambda _conversation_id, updates: True
        with patch(
            "vice.supplied_ui.vice_backend.database.save_conversation_action_state",
            return_value=True,
        ), patch("vice.task_planner.resolve_action_reference") as resolve:
            outcome = broker.process_request(
                "Notepad", Mock(), [],
                conversation_id=42, mode="auto",
            )
        self.assertIn("target clarification expired", outcome.message)
        self.assertIsNone(state["pending_question"])
        resolve.assert_not_called()

    def test_task_clarification_answer_is_not_planned_if_clear_fails(self):
        pending = {
            "kind": "task_clarification",
            "request": "find a file",
            "slot": "folder",
            "question": "Which folder should I search?",
            "created_at": time.time(),
        }
        state = {"pending_question": pending}
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._load_action_state_strict = lambda _conversation_id: dict(state)
        broker._save_action_state = lambda _conversation_id, updates: True
        broker._clear_pending_question = Mock(return_value=False)
        broker.prepare_task_plan = Mock()
        with patch("vice.capabilities.build_runtime_capability_context", return_value="RUNTIME"), \
             patch("vice.capabilities.resolve_capability_query", return_value=None), \
             patch("vice.local_intents.resolve_unavailable_live_fact", return_value=None), \
             patch("vice.local_intents.resolve_local_query", return_value=None):
            outcome = broker.process_request(
                "Downloads", Mock(), [],
                conversation_id=42, mode="auto",
            )
        self.assertIn("couldn't safely clear", outcome.message)
        broker.prepare_task_plan.assert_not_called()

    def test_application_selection_is_not_prepared_if_clear_fails(self):
        pending = {
            "kind": "application_selection",
            "request": "open the editor",
            "candidates": [{"label": "Notepad", "identity": "notepad"}],
            "created_at": time.time(),
        }
        state = {"pending_question": pending}
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._load_action_state_strict = lambda _conversation_id: dict(state)
        broker._save_action_state = lambda _conversation_id, updates: True
        broker._clear_pending_question = Mock(return_value=False)
        broker.discover_apps = Mock(return_value=[])
        broker.prepare_task_plan = Mock()
        with patch(
            "vice.supplied_ui.vice_backend.resolve_catalog_choice",
            return_value=Mock(status="matched", application={"name": "Notepad"}),
        ), patch(
            "vice.application_resolver.application_identity_token",
            return_value="notepad",
        ), patch("vice.capabilities.build_runtime_capability_context", return_value="RUNTIME"), \
             patch("vice.capabilities.resolve_capability_query", return_value=None), \
             patch("vice.local_intents.resolve_unavailable_live_fact", return_value=None), \
             patch("vice.local_intents.resolve_local_query", return_value=None):
            outcome = broker.process_request(
                "Notepad", Mock(), [],
                conversation_id=42, mode="auto",
            )
        self.assertIn("couldn't safely clear", outcome.message)
        broker.prepare_task_plan.assert_not_called()

    def test_action_reference_is_not_planned_if_clear_fails(self):
        pending = {
            "kind": "action_reference",
            "request": "close it",
            "created_at": time.time(),
        }
        state = {"pending_question": pending}
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._load_action_state_strict = lambda _conversation_id: dict(state)
        broker._save_action_state = lambda _conversation_id, updates: True
        broker._clear_pending_question = Mock(return_value=False)
        broker.prepare_task_plan = Mock()
        with patch(
            "vice.task_planner.resolve_action_reference",
            return_value=("close Notepad", True),
        ), patch("vice.capabilities.build_runtime_capability_context", return_value="RUNTIME"), \
             patch("vice.capabilities.resolve_capability_query", return_value=None), \
             patch("vice.local_intents.resolve_unavailable_live_fact", return_value=None), \
             patch("vice.local_intents.resolve_local_query", return_value=None):
            outcome = broker.process_request(
                "Notepad", Mock(), [],
                conversation_id=42, mode="auto",
            )
        self.assertIn("couldn't safely clear", outcome.message)
        broker.prepare_task_plan.assert_not_called()


    def test_pending_context_transition_clears_all_known_superseded_question_kinds(self):
        for kind in ("task_clarification", "application_selection", "action_reference"):
            with self.subTest(pending_kind=kind):
                state = {"pending_question": {"kind": kind, "request": "open it"}}
                saves = []

                def save(conversation_id, updates):
                    saves.append((conversation_id, updates))
                    state.update(updates)
                    return True

                self.assertEqual(_clear_superseded_pending_question(
                    lambda _conversation_id: state, save, 42, "What time is it?"
                ), "cleared")
                self.assertEqual(saves, [(42, {"pending_question": None})])
                self.assertIsNone(state["pending_question"])

    def test_pending_context_transition_retains_valid_answers_for_all_known_question_kinds(self):
        cases = (
            ("task_clarification", "Downloads"),
            ("application_selection", "Notepad"),
            ("action_reference", "Notepad"),
        )
        for kind, answer in cases:
            with self.subTest(pending_kind=kind):
                state = {"pending_question": {"kind": kind, "request": "open it"}}
                saves = []
                status = _clear_superseded_pending_question(
                    lambda _conversation_id: state,
                    lambda *args: saves.append(args) or True,
                    42,
                    answer,
                    lambda _text: False,
                )
                self.assertEqual(status, "retained")
                self.assertEqual(saves, [])
                self.assertIsNotNone(state["pending_question"])

    def test_pending_context_transition_fails_closed_when_state_cannot_be_loaded_or_cleared(self):
        state = {"pending_question": {"kind": "task_clarification"}}
        self.assertEqual(_clear_superseded_pending_question(
            lambda _conversation_id: state,
            lambda *_args: False,
            42,
            "What time is it?",
        ), "failed")
        self.assertEqual(_clear_superseded_pending_question(
            lambda _conversation_id: state,
            lambda *_args: (_ for _ in ()).throw(OSError("database unavailable")),
            42,
            "What time is it?",
        ), "failed")
        self.assertEqual(_clear_superseded_pending_question(
            lambda _conversation_id: (_ for _ in ()).throw(OSError("database unavailable")),
            lambda *_args: True,
            42,
            "What time is it?",
        ), "failed")

    def test_pending_context_transition_ignores_unrelated_pending_kinds(self):
        state = {"pending_question": {"kind": "other_pending_state"}}
        saves = []
        self.assertEqual(_clear_superseded_pending_question(
            lambda _conversation_id: state,
            lambda *args: saves.append(args) or True,
            42,
            "What time is it?",
        ), "none")
        self.assertEqual(saves, [])

    def test_backend_does_not_claim_pending_clarification_after_save_failure(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "vice_backend.py"
        ).read_text(encoding="utf-8")
        self.assertIn("if not _persist_task_clarification(", source)
        self.assertIn("Clarification could not be saved", source)
        self.assertIn("Nothing was prepared or executed.", source)


if __name__ == "__main__":
    unittest.main()
