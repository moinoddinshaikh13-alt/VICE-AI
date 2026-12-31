import json
from pathlib import Path
import threading
import unittest
from unittest.mock import Mock, patch

from vice.supplied_ui.vice_backend import OllamaManager, WindowsActionBroker


ROOT = Path(__file__).resolve().parents[1]


_action_state_test_patch = patch(
    "vice.supplied_ui.vice_backend.database.get_conversation_action_state",
    return_value=None,
)


def setUpModule():
    _action_state_test_patch.start()


def tearDownModule():
    _action_state_test_patch.stop()

from vice.supplied_ui.vice_backend import OllamaManager, WindowsActionBroker


ROOT = Path(__file__).resolve().parents[1]


class FakePolicy:
    def __init__(self):
        self.emergency_stopped = False

    def stop(self):
        self.emergency_stopped = True

    def resume(self):
        self.emergency_stopped = False


class FakeOllama:
    def __init__(self):
        self.calls = []
        self._client = Mock()

    def respond(self, history, **kwargs):
        self.calls.append((history, kwargs))
        return "shared response"


class SharedConversationRoutingTests(unittest.TestCase):
    def setUp(self):
        # These routing tests use synthetic conversation IDs and exercise the
        # broker, not the persistent database. Keep them independent of any
        # developer/runner database (which may intentionally be SQLCipher).
        # Tests that verify strict storage behaviour patch this reader locally.
        self._action_state_read = patch(
            "vice.supplied_ui.vice_backend.database.get_conversation_action_state",
            return_value=None,
        )
        self._action_state_read.start()
        self.addCleanup(self._action_state_read.stop)

    def test_verified_launch_persists_live_process_and_package_identity(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._load_action_state = lambda _conversation_id: {}
        saved = {}
        broker._save_action_state = lambda _conversation_id, updates: saved.update(updates) or True
        proposal = Mock()
        proposal.target = "WhatsApp"
        proposal.parameters = ("explorer.exe", r"shell:AppsFolder\\Vendor.WhatsApp!App")
        window = {
            "title": "WhatsApp", "hwnd": 200, "pid": 100,
            "process_path": r"C:\\Program Files\\WhatsApp\\WhatsApp.exe",
            "app_user_model_id": "Vendor.WhatsApp!App",
        }
        with patch("vice.system_controls.list_visible_windows", return_value=[window]):
            self.assertTrue(broker._persist_verified_action_result(
                "42", "open_app", proposal,
                "Application window detected: WhatsApp (PID 100, HWND 200)",
            ))
        self.assertEqual(saved["last_app"]["hwnd"], 200)
        self.assertEqual(saved["last_app"]["pid"], 100)
        self.assertEqual(saved["last_app"]["process_path"], window["process_path"])
        self.assertEqual(saved["last_app"]["app_user_model_id"], window["app_user_model_id"])
        self.assertTrue(saved["last_app"]["verified"])

    def test_stale_recent_window_is_cleared_without_retargeting_restarted_process(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        recent = {
            "name": "Notepad", "title": "Untitled - Notepad",
            "hwnd": 11, "pid": 101, "verified": True,
            "process_path": r"C:\\Windows\\System32\\notepad.exe",
        }
        broker._load_action_state = lambda _conversation_id: {
            "last_app": recent, "previous_app": None, "recent_windows": [recent],
        }
        saved = {}
        broker._save_action_state = lambda _conversation_id, updates: saved.update(updates) or True
        broker._policy = Mock(emergency_stopped=False)
        broker._policy.propose_window_action.side_effect = RuntimeError(
            "The saved recent window is no longer available."
        )
        from vice.task_planner import TaskStep
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={"search_roots": []}):
            with self.assertRaisesRegex(RuntimeError, "no longer available"):
                broker.prepare_task_plan(
                    (TaskStep("window_action", "Untitled - Notepad", destination="close"),),
                    conversation_id="42",
                )
        self.assertIsNone(saved["last_app"])
        self.assertEqual(saved["recent_windows"], [])
        self.assertNotIn("recent process", str(saved).casefold())

    def test_task_plan_uses_exact_recent_window_when_titles_are_duplicated(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._load_action_state = lambda _conversation_id: {
            "last_app": {
                "name": "Notepad", "title": "Untitled - Notepad",
                "hwnd": 11, "pid": 101, "verified": True,
                "process_path": r"C:\\Windows\\System32\\notepad.exe",
            }
        }
        broker.discover_apps = lambda refresh=False: []
        broker._policy = Mock(emergency_stopped=False)
        broker._policy.propose_window_action.return_value = Mock(
            action_id="window-1", target="Untitled - Notepad",
            expires_at=__import__("time").monotonic() + 60,
        )
        from vice.task_planner import TaskStep
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={"search_roots": []}):
            broker.prepare_task_plan(
                (TaskStep("window_action", "Untitled - Notepad", destination="close"),),
                conversation_id="42",
            )
        broker._policy.propose_window_action.assert_called_once_with(
            "close", "Untitled - Notepad",
            window_identity=broker._load_action_state("42")["last_app"],
        )

    def test_verified_launch_tracks_multiple_windows_independently(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        first = {"name": "Chrome", "title": "Profile 1", "hwnd": 10, "pid": 100, "verified": True}
        broker._load_action_state = lambda _conversation_id: {"last_app": first, "recent_windows": [first]}
        saved = {}
        broker._save_action_state = lambda _conversation_id, updates: saved.update(updates) or True
        proposal = Mock()
        proposal.target = "Chrome"
        proposal.parameters = ("C:\\Program Files\\Chrome\\chrome.exe",)
        with patch("vice.system_controls.list_visible_windows", return_value=[{
            "title": "Profile 2", "hwnd": 11, "pid": 101,
            "process_path": "C:\\Program Files\\Chrome\\chrome.exe",
        }]):
            self.assertTrue(broker._persist_verified_action_result(
                "42", "open_app", proposal,
                "Application window detected: Profile 2 (PID 101, HWND 11)",
            ))
        self.assertEqual(
            {(item["hwnd"], item["pid"]) for item in saved["recent_windows"]},
            {(10, 100), (11, 101)},
        )
        self.assertEqual((saved["last_app"]["hwnd"], saved["last_app"]["pid"]), (11, 101))

    def test_verified_close_removes_only_the_exact_window_from_recent_history(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        first = {"name": "Chrome", "title": "Profile 1", "hwnd": 10, "pid": 100, "verified": True}
        second = {"name": "Chrome", "title": "Profile 2", "hwnd": 11, "pid": 101, "verified": True}
        broker._load_action_state = lambda _conversation_id: {
            "last_app": second, "previous_app": first, "recent_windows": [first, second],
        }
        saved = {}
        broker._save_action_state = lambda _conversation_id, updates: saved.update(updates) or True
        proposal = Mock()
        proposal.target = "Profile 2"
        proposal.parameters = ("close", "Profile 2", "11", "101", "", "")
        self.assertTrue(broker._persist_verified_action_result(
            "42", "window_action", proposal, "Window close verified for: Profile 2",
        ))
        self.assertEqual(
            [(item["hwnd"], item["pid"]) for item in saved["recent_windows"]],
            [(10, 100)],
        )
        self.assertEqual(saved["last_app"], first)

    def test_window_close_clears_only_matching_exact_recent_window(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        current = {
            "name": "WhatsApp", "title": "WhatsApp", "hwnd": 200, "pid": 100,
            "process_path": r"C:\\Program Files\\WhatsApp\\WhatsApp.exe",
            "verified": True,
        }
        broker._load_action_state = lambda _conversation_id: {
            "last_app": current, "previous_app": None,
        }
        saved = {}
        broker._save_action_state = lambda _conversation_id, updates: saved.update(updates) or True
        proposal = Mock()
        proposal.target = "WhatsApp"
        proposal.parameters = (
            "close", "WhatsApp", "200", "100",
            r"C:\\Program Files\\WhatsApp\\WhatsApp.exe", "",
        )
        self.assertTrue(broker._persist_verified_action_result(
            "42", "window_action", proposal, "Window close verified for: WhatsApp",
        ))
        self.assertIsNone(saved["last_app"])

    def test_desktop_shutdown_stops_policy_and_cancels_pending_tasks(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        broker._task_step_kinds = {}
        broker._cancel_event = threading.Event()
        with patch("vice.supplied_ui.vice_backend.save_config_updates") as save:
            broker.shutdown()
        self.assertTrue(broker.stopped)
        self.assertTrue(broker._cancel_event.is_set())
        save.assert_not_called()

    def test_emergency_stop_stops_actions_without_legacy_side_effects(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        broker._task_step_kinds = {}
        broker._cancel_event = threading.Event()
        with patch("vice.supplied_ui.vice_backend.save_config_updates") as save:
            message = broker.emergency_stop()
        self.assertTrue(broker.stopped)
        self.assertTrue(broker._cancel_event.is_set())
        save.assert_not_called()
        self.assertIsNone(message)
        broker.resume()
        self.assertFalse(broker._cancel_event.is_set())

    def test_chat_and_voice_broker_entry_point_does_not_mutate_transcript(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        ollama = FakeOllama()
        history = [{"role": "user", "content": "explain recursion"}]

        reply, note = broker.process_request(
            "explain recursion",
            ollama,
            history,
            conversation_id="42",
            mode="auto",
        )

        self.assertEqual((reply, note), ("shared response", ""))
        self.assertEqual(len(history), 1, "the UI must own transcript persistence")
        self.assertEqual(ollama.calls[0][1], {
            "request": "explain recursion",
            "conversation_id": "42",
            "mode": "auto",
            "on_chunk": None,
            "cancel_event": None,
        })

    def test_runtime_capability_facts_are_forwarded_without_becoming_authorization(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        ollama = FakeOllama()
        facts = "RUNTIME CAPABILITY FACTS: browser worker stopped"
        broker.process_request(
            "explain recursion",
            ollama,
            [{"role": "user", "content": "explain recursion"}],
            conversation_id="42",
            mode="auto",
            runtime_facts=facts,
        )
        self.assertEqual(ollama.calls[0][1]["runtime_facts"], facts)

    def test_runtime_surface_marker_is_added_by_chat_and_voice_callers(self):
        source = (ROOT / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertIn('self._runtime_capability_facts("voice")', source)
        self.assertIn('self._runtime_capability_facts("chat")', source)
        self.assertIn('VICE_OUTPUT_SURFACE: {surface.upper()}', source)

    def test_voice_response_surface_uses_concise_spoken_prompt_policy(self):
        manager = OllamaManager.__new__(OllamaManager)
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={}):
            prompt = manager._system_prompt("VICE_OUTPUT_SURFACE: VOICE")
        self.assertIn("VOICE RESPONSE SURFACE POLICY", prompt)
        self.assertIn("one to three short spoken sentences", prompt)
        self.assertIn("Preserve important caveats", prompt)
        self.assertNotIn("CHAT RESPONSE SURFACE POLICY", prompt)

    def test_chat_response_surface_keeps_written_presentation_policy(self):
        manager = OllamaManager.__new__(OllamaManager)
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={}):
            prompt = manager._system_prompt("VICE_OUTPUT_SURFACE: CHAT")
        self.assertIn("CHAT RESPONSE SURFACE POLICY", prompt)
        self.assertNotIn("VOICE RESPONSE SURFACE POLICY", prompt)

    def test_natural_statement_falls_through_to_conversation_without_action_planning(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        ollama = FakeOllama()
        history = [{"role": "user", "content": "I'm exhausted today"}]

        with patch("vice.task_planner.NaturalLanguageTaskPlanner.interpret") as interpret:
            reply, note = broker.process_request(
                "I'm exhausted today",
                ollama,
                history,
                conversation_id="42",
                mode="auto",
            )

        self.assertEqual(reply, "shared response")
        self.assertEqual(note, "")
        self.assertEqual(len(ollama.calls), 1)
        interpret.assert_not_called()

    def test_local_reports_bypass_the_chat_model_for_both_entry_points(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        ollama = FakeOllama()
        with patch("vice.local_intents.resolve_local_query", return_value="Local PC report"):
            reply, note = broker.process_request(
                "show my PC specs", ollama,
                [{"role": "user", "content": "show my PC specs"}],
                conversation_id="42", mode="auto",
            )
        self.assertEqual(reply, "Local PC report")
        self.assertEqual(note, "Local report")
        self.assertEqual(ollama.calls, [])

    def test_live_weather_without_source_never_uses_model_guessing(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        ollama = FakeOllama()
        reply, note = broker.process_request(
            "What's the weather in Pune today?",
            ollama,
            [{"role": "user", "content": "What's the weather in Pune today?"}],
            conversation_id="42",
            mode="auto",
        )
        self.assertIn("does not currently have a connected", reply)
        self.assertEqual(note, "Live source unavailable")
        self.assertEqual(ollama.calls, [])

    def test_timer_command_is_saved_through_existing_reminder_service(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        due = {"due_at": "2026-12-15T06:40:00+00:00", "local_display": "12:10 PM"}
        with patch("vice.natural_reminders.is_timer_alarm_request", return_value=True), \
             patch("vice.natural_reminders.parse_timer_alarm", return_value={
                 "kind": "timer", "schedule": "in 10 minutes", "content": "Timer finished"
             }), \
             patch("vice.schedule_parser.parse_schedule", return_value=due), \
             patch("vice.supplied_ui.vice_backend.create_reminder", return_value=8) as save:
            reply, note = broker.process_request(
                "set a timer for 10 minutes", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        save.assert_called_once_with("Timer finished", due["due_at"])
        self.assertIn("VICE must be running", reply)
        self.assertIn("not a guaranteed audible system alarm", reply)
        self.assertEqual(note, "Timer saved")

    def test_alarm_command_is_saved_with_next_occurrence_and_notification_limits(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        due = {"due_at": "2026-12-16T01:30:00+00:00", "local_display": "7:00 AM"}
        with patch("vice.natural_reminders.is_timer_alarm_request", return_value=True), \
             patch("vice.natural_reminders.parse_timer_alarm", return_value={
                 "kind": "alarm", "schedule": "tomorrow at 7am", "content": "Alarm: wake up"
             }), \
             patch("vice.schedule_parser.parse_schedule", return_value=due), \
             patch("vice.supplied_ui.vice_backend.create_reminder", return_value=9) as save:
            reply, note = broker.process_request(
                "set an alarm for 7am", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        save.assert_called_once_with("Alarm: wake up", due["due_at"])
        self.assertIn("Alarm saved for", reply)
        self.assertIn("not a guaranteed audible system alarm", reply)
        self.assertEqual(note, "Alarm saved")

    def test_reminder_creation_is_database_work_not_a_widget_callback(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        callback = Mock()
        history = [{"role": "user", "content": "remind me in 20 minutes to submit lab"}]
        parsed = {"schedule": "in 20 minutes", "content": "submit lab"}
        due = {"due_at": "2026-12-15T12:00:00+05:30", "local_display": "12:00 PM"}

        with patch("vice.natural_reminders.is_reminder_request", return_value=True), \
             patch("vice.natural_reminders.parse_natural_reminder", return_value=parsed), \
             patch("vice.schedule_parser.parse_schedule", return_value=due), \
             patch("vice.supplied_ui.vice_backend.create_reminder", return_value=7) as save:
            reply, note = broker.process_request(
                history[-1]["content"], FakeOllama(), history,
                conversation_id="42", mode="auto", reminder_callback=callback,
            )

        save.assert_called_once_with("submit lab", due["due_at"])
        callback.assert_not_called()
        self.assertEqual(note, "Reminder saved")
        self.assertIn("submit lab", reply)
        self.assertEqual(len(history), 1)

    def test_natural_reminder_list_returns_pending_and_recurring_items(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with patch("vice.natural_reminders.parse_reminder_management_request", return_value={"kind": "list"}), \
             patch("vice.supplied_ui.vice_backend.list_reminders", return_value=[
                 {"id": 2, "content": "study", "due_at": "2026-12-15T18:00:00+00:00", "status": "pending"},
                 {"id": 3, "content": "old", "due_at": "2026-12-14T18:00:00+00:00", "status": "cancelled"},
             ]), \
             patch("vice.supplied_ui.vice_backend.list_recurring_reminders", return_value=[
                 {"id": 7, "content": "exercise", "next_due_at": "2026-12-16T06:00:00+00:00", "status": "active", "paused": False},
             ]):
            reply, note = broker.process_request(
                "what are my reminders", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        self.assertIn("#2: study", reply)
        self.assertIn("Recurring #7: exercise", reply)
        self.assertNotIn("#3: old", reply)
        self.assertEqual(note, "Reminder list")

    def test_natural_reminder_cancel_only_cancels_the_named_pending_id(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with patch("vice.natural_reminders.parse_reminder_management_request", return_value={
            "kind": "cancel", "recurring": False, "reminder_id": 2,
        }), patch("vice.supplied_ui.vice_backend.cancel_reminder", return_value=True) as cancel:
            reply, note = broker.process_request(
                "cancel reminder 2", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        cancel.assert_called_once_with(2)
        self.assertEqual(reply, "Reminder #2 cancelled.")
        self.assertEqual(note, "Reminder cancelled")

    def test_cancel_reminder_without_id_asks_instead_of_cancelling_everything(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with patch("vice.natural_reminders.parse_reminder_management_request", return_value={"kind": "cancel_needs_id"}), \
             patch("vice.supplied_ui.vice_backend.cancel_reminder") as cancel:
            reply, note = broker.process_request(
                "cancel reminders", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        cancel.assert_not_called()
        self.assertIn("Which reminder number", reply)
        self.assertEqual(note, "Reminder cancellation needs an ID")

    def test_natural_reminder_cancel_reports_missing_or_delivered_id_without_success(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with patch("vice.natural_reminders.parse_reminder_management_request", return_value={
            "kind": "cancel", "recurring": False, "reminder_id": 88,
        }), patch("vice.supplied_ui.vice_backend.cancel_reminder", return_value=False) as cancel:
            reply, note = broker.process_request(
                "cancel reminder 88", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        cancel.assert_called_once_with(88)
        self.assertIn("not found or is no longer pending", reply)
        self.assertEqual(note, "Reminder not cancelled")

    def test_natural_reminder_edit_updates_only_the_named_pending_reminder(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        parsed = {"schedule": "tomorrow at 9am", "content": "study"}
        due = {"due_at": "2026-12-16T03:30:00+00:00", "local_display": "9:00 AM"}
        with patch("vice.natural_reminders.parse_reminder_management_request", return_value={
            "kind": "edit", "recurring": False, "reminder_id": 2,
            "details": "study tomorrow at 9am",
        }), patch("vice.natural_reminders.parse_natural_reminder", return_value=parsed), \
             patch("vice.schedule_parser.parse_schedule", return_value=due), \
             patch("vice.supplied_ui.vice_backend.update_reminder", return_value=True) as update:
            reply, note = broker.process_request(
                "edit reminder 2 to study tomorrow at 9am", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        update.assert_called_once_with(2, "study", due["due_at"])
        self.assertIn("Reminder #2 updated", reply)
        self.assertEqual(note, "Reminder updated")

    def test_summary_toggle_is_shared_and_controls_context_summarization(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        ollama = FakeOllama()
        with patch("vice.supplied_ui.vice_backend.save_config_updates") as save:
            reply, note = broker.process_request(
                "/summary on", ollama, [], conversation_id="42", mode="auto"
            )
        save.assert_called_once_with({"conversation_summaries_enabled": True})
        self.assertIn("enabled", reply)
        self.assertEqual(note, "Conversation summaries enabled")
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={"conversation_summaries_enabled": False}):
            reply, note = broker.process_request(
                "/summary status", ollama, [], conversation_id="42", mode="auto"
            )
        self.assertIn("OFF", reply)
        self.assertEqual(note, "Conversation summary status")

    def test_recurring_reminder_slash_commands_use_existing_reminder_store(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with patch("vice.supplied_ui.vice_backend.add_recurring_reminder", return_value=17) as add:
            reply, note = broker.process_request(
                "/repeatremind 60 | 2026-12-16T10:00:00+05:30 | study",
                FakeOllama(), [], conversation_id="42", mode="auto",
            )
        add.assert_called_once_with("study", "2026-12-16T10:00:00+05:30", 60)
        self.assertIn("Recurring reminder #17 created", reply)
        self.assertEqual(note, "Recurring reminder created")
        with patch("vice.supplied_ui.vice_backend.pause_recurring_reminder", return_value=True) as pause:
            reply, note = broker.process_request(
                "/pauserepeat 17", FakeOllama(), [], conversation_id="42", mode="auto"
            )
        pause.assert_called_once_with(17)
        self.assertIn("paused", reply)
        self.assertEqual(note, "Recurring reminder paused")
        with patch("vice.supplied_ui.vice_backend.resume_recurring_reminder", return_value=True) as resume:
            reply, note = broker.process_request(
                "/resumerepeat 17", FakeOllama(), [], conversation_id="42", mode="auto"
            )
        resume.assert_called_once_with(17)
        self.assertIn("resumed", reply)
        self.assertEqual(note, "Recurring reminder resumed")

    def test_workflow_commands_share_the_chat_router_and_do_not_auto_run(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with patch("vice.supplied_ui.vice_backend._ensure_db"), patch(
            "vice.supplied_ui.vice_backend.list_workflows",
            return_value=[{"id": 12, "status": "failed", "description": "Open editor"}],
        ):
            reply, note = broker.process_request("/tasks", FakeOllama(), [], conversation_id="42", mode="auto")
        self.assertIn("#12 [failed] Open editor", reply)
        self.assertEqual(note, "Task history")

        definition = {
            "id": 7, "name": "Study", "description": "Open editor",
            "steps": [{"operation": "open_app", "target": "notepad", "destination": None, "reason": "user saved"}],
        }
        with patch("vice.supplied_ui.vice_backend._ensure_db"), patch(
            "vice.supplied_ui.vice_backend.get_workflow_definition", return_value=definition
        ), patch.object(broker, "prepare_task_plan", return_value=("Approval required", "TASK_PLAN:{}")) as prepare:
            reply, note = broker.process_request("/workflow run 7", FakeOllama(), [], conversation_id="42", mode="auto")
        prepare.assert_called_once()
        self.assertEqual(reply, "Approval required")
        self.assertEqual(note, "TASK_PLAN:{}")

    def test_recovery_command_is_assessment_only(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        run = {"id": 12, "status": "failed", "description": "Copy report", "steps": []}
        with patch("vice.supplied_ui.vice_backend._ensure_db"), patch(
            "vice.supplied_ui.vice_backend.get_workflow", return_value=run
        ), patch(
            "vice.workflow_recovery.assess_workflow_recovery",
            return_value={"recoverable": False, "reason": "The source changed."},
        ) as assess:
            reply, note = broker.process_request("/recover 12", FakeOllama(), [], conversation_id="42", mode="auto")
        assess.assert_called_once_with(run)
        self.assertIn("No retry or action was executed", reply)
        self.assertEqual(note, "Task recovery assessment")

    def test_creative_request_that_starts_with_action_verb_remains_chat(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        ollama = FakeOllama()
        planner = Mock()
        planner.interpret.return_value = Mock(kind="chat")
        with patch("vice.task_planner.looks_like_action_request", return_value=True), \
             patch("vice.task_planner.resolve_explicit_app_launch", return_value=None), \
             patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[]), \
             patch("vice.task_planner.NaturalLanguageTaskPlanner", return_value=planner):
            reply, note = broker.process_request(
                "create a poem about the moon", ollama,
                [{"role": "user", "content": "create a poem about the moon"}],
                conversation_id="42", mode="auto",
            )
        self.assertEqual(reply, "shared response")
        self.assertEqual(note, "")


    def test_unresolved_open_it_again_asks_for_target_before_planning(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        broker._load_action_state_strict = lambda _conversation_id: {}
        broker._save_action_state = lambda _conversation_id, _updates: True
        ollama = FakeOllama()
        with patch("vice.task_planner.looks_like_action_request", return_value=True), \
             patch("vice.task_planner.resolve_compound_app_launch", return_value=(False, None)), \
             patch("vice.task_planner.resolve_explicit_app_launch", return_value=None), \
             patch("vice.task_planner.resolve_action_reference", return_value=("open it again", False)), \
             patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[]), \
             patch("vice.task_planner.NaturalLanguageTaskPlanner") as planner:
            reply, note = broker.process_request(
                "open it again", ollama, [],
                conversation_id="42", mode="auto",
            )
        self.assertIn("Which application or window", reply)
        self.assertEqual(note, "Action target needs clarification")
        planner.assert_not_called()
        ollama._client.chat_json.assert_not_called()

    def test_action_planner_receives_bounded_conversation_context_and_pending_state(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        broker._policy._pending = {"action-1": object()}
        ollama = FakeOllama()
        planner = Mock()
        planner.interpret.return_value = Mock(kind="chat")
        history = [
            {"role": "user", "content": "open the editor"},
            {"role": "assistant", "content": "Which editor?"},
        ]
        with patch("vice.task_planner.looks_like_action_request", return_value=True), \
             patch("vice.task_planner.resolve_explicit_app_launch", return_value=None), \
             patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[]), \
             patch("vice.task_planner.NaturalLanguageTaskPlanner", return_value=planner):
            broker.process_request(
                "find my resume PDF", ollama, history, conversation_id="42", mode="auto"
            )
        planner.interpret.assert_called_once_with(
            "find my resume PDF", context=history, pending_actions=True, last_plan=None
        )


    def test_hinglish_window_action_is_normalized_before_planner_interpretation(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        planner = Mock()
        planner.interpret.return_value = Mock(kind="chat")
        with patch("vice.task_planner.looks_like_action_request", return_value=True), \
             patch("vice.task_planner.normalize_action_verb", return_value="minimize Notepad") as normalize, \
             patch("vice.task_planner.resolve_compound_app_launch", return_value=(False, None)), \
             patch("vice.task_planner.resolve_explicit_app_launch", return_value=None), \
             patch("vice.task_planner.resolve_action_reference", side_effect=lambda value, *_args, **_kwargs: (value, False)), \
             patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[]), \
             patch("vice.task_planner.NaturalLanguageTaskPlanner", return_value=planner):
            broker.process_request(
                "Notepad chhota karo", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        normalize.assert_called_once_with("Notepad chhota karo")
        planner.interpret.assert_called_once_with(
            "minimize Notepad", context=[], pending_actions=False, last_plan=None
        )

    def test_explicit_app_action_returns_for_gui_approval_instead_of_chat(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with patch("vice.task_planner.looks_like_action_request", return_value=True), \
             patch("vice.task_planner.resolve_explicit_app_launch", return_value="Notepad"), \
             patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[{"name": "Notepad", "cmd": ["notepad.exe"]}]):
            reply, note = broker.process_request(
                "open notepad", FakeOllama(), [], conversation_id="42", mode="auto"
            )
        self.assertIn("Notepad", reply)
        from vice.action_feedback import _app_launch_details
        self.assertEqual(_app_launch_details(note)[0], "Notepad")
        self.assertTrue(_app_launch_details(note)[1])

    def test_known_website_request_creates_approval_plan_without_calling_model(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        prepared = [{"action_id": "website-once", "operation": "open_url",
                     "target": "https://www.youtube.com/", "preview": "Open YouTube",
                     "expires_in_seconds": 60}]
        with patch.object(broker, "prepare_task_plan", return_value=prepared) as prepare:
            reply, note = broker.process_request(
                "open youtube", FakeOllama(), [], conversation_id="42", mode="auto"
            )
        step = prepare.call_args.args[0][0]
        self.assertEqual((step.operation, step.target), ("open_url", "https://www.youtube.com/"))
        self.assertTrue(note.startswith("TASK_PLAN:"))
        self.assertIn("approve", reply.lower())

    def test_unknown_website_name_is_not_sent_to_model_for_domain_guessing(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        ollama = FakeOllama()
        reply, note = broker.process_request(
            "open example-unknown-site", ollama, [], conversation_id="42", mode="auto"
        )
        self.assertIn("exact HTTPS address", reply)
        self.assertEqual(note, "Website destination needs clarification")
        self.assertEqual(ollama.calls, [])

    def test_voice_settings_are_handled_by_the_shared_chat_voice_router(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with (
            patch("vice.voice_manager.parse_voice_command", return_value={"action": "rate", "rate": 190}),
            patch("vice.supplied_ui.vice_backend.load_config", return_value={"voice_rate": 175}),
            patch("vice.supplied_ui.vice_backend.save_config_updates") as save,
        ):
            reply, note = broker.process_request(
                "set speaking speed to 190", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        save.assert_called_once_with({"voice_rate": 190})
        self.assertEqual(note, "VOICE_SETTINGS_CHANGED")
        self.assertIn("190", reply)

    def test_voice_response_mode_command_is_returned_for_ui_application(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with patch("vice.voice_manager.parse_voice_command", return_value={"action": "response_mode", "mode": "quick"}):
            reply, note = broker.process_request(
                "switch to quick mode", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        self.assertEqual(note, "VOICE_MODE:quick")
        self.assertIn("Quick", reply)

    def test_open_settings_voice_command_is_routed_to_the_ui(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with patch("vice.voice_manager.parse_voice_command", return_value={"action": "open_settings"}):
            reply, note = broker.process_request(
                "VICE, open settings", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        self.assertTrue(note.startswith("SELF_UI:"))
        self.assertTrue(note.startswith("SELF_UI:"))
        payload = json.loads(note.split(":", 1)[1])
        self.assertEqual(payload, {
            "action_id": "navigate_workspace",
            "parameters": {"workspace": "settings"},
        })
        self.assertIn("settings", reply.casefold())

    def test_media_commands_return_a_confirmation_plan_not_immediate_execution(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        prepared = [{"action_id": "media-once", "operation": "media_key", "target": "play_pause", "preview": "Send play/pause", "expires_in_seconds": 60}]
        with patch("vice.windows_control.parse_media_command", return_value="play_pause"), \
             patch.object(broker, "prepare_task_plan", return_value=prepared) as prepare:
            reply, note = broker.process_request(
                "pause music", FakeOllama(), [], conversation_id="42", mode="auto"
            )
        step = prepare.call_args.args[0][0]
        self.assertEqual((step.operation, step.target), ("media_key", "play_pause"))
        self.assertTrue(note.startswith("TASK_PLAN:"))
        self.assertIn("approve", reply.lower())

    def test_volume_and_brightness_commands_return_approval_plans(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        prepared = [{"action_id": "control-once", "operation": "system_volume", "target": "35", "preview": "Set volume", "expires_in_seconds": 60}]
        with patch("vice.windows_control.parse_media_command", return_value=None), \
             patch("vice.system_controls.parse_system_control_command", return_value={"operation": "system_volume", "target": "35"}), \
             patch.object(broker, "prepare_task_plan", return_value=prepared) as prepare:
            reply, note = broker.process_request(
                "set volume to 35 percent", FakeOllama(), [], conversation_id="42", mode="auto"
            )
        step = prepare.call_args.args[0][0]
        self.assertEqual((step.operation, step.target), ("system_volume", "35"))
        self.assertTrue(note.startswith("TASK_PLAN:"))
        self.assertIn("approve", reply.lower())


    def test_compound_app_request_creates_ordered_plan_without_model_guessing(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        prepared = [
            {"action_id": "a1", "operation": "open_app", "target": "Notepad"},
            {"action_id": "a2", "operation": "open_app", "target": "Calculator"},
        ]
        inventory = [
            {"name": "Notepad", "cmd": ["notepad.exe"]},
            {"name": "Calculator", "cmd": ["calc.exe"]},
        ]
        with patch("vice.voice_manager.parse_voice_command", return_value=None), \
             patch("vice.windows_control.parse_media_command", return_value=None), \
             patch("vice.system_controls.parse_system_control_command", return_value=None), \
             patch("vice.local_intents.resolve_local_query", return_value=None), \
             patch("vice.natural_reminders.is_reminder_request", return_value=False), \
             patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=inventory), \
             patch.object(broker, "prepare_task_plan", return_value=prepared) as prepare:
            reply, note = broker.process_request(
                "open notepad and calculator", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        steps = prepare.call_args.args[0]
        self.assertEqual(
            [(step.operation, step.target) for step in steps],
            [("open_app", "Notepad"), ("open_app", "Calculator")],
        )
        from vice.application_resolver import application_identity_token
        self.assertEqual(
            [step.candidate_identity for step in steps],
            [application_identity_token(record) for record in inventory],
        )
        self.assertTrue(note.startswith("TASK_PLAN:"))
        self.assertIn("ordered plan", reply)

    def test_compound_app_search_is_attached_to_the_selected_browser_launch(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        inventory = [{"name": "Google Chrome", "cmd": [r"C:\Program Files\Google\Chrome\Application\chrome.exe"]}]
        prepared = [{"action_id": "a1", "operation": "open_app", "target": "Google Chrome"}]
        with patch("vice.voice_manager.parse_voice_command", return_value=None), patch("vice.windows_control.parse_media_command", return_value=None), patch("vice.system_controls.parse_system_control_command", return_value=None), patch("vice.local_intents.resolve_local_query", return_value=None), patch("vice.natural_reminders.is_reminder_request", return_value=False), patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=inventory), patch.object(broker, "prepare_task_plan", return_value=prepared) as prepare:
            reply, note = broker.process_request("open Google Chrome and search for cats on YouTube", FakeOllama(), [], conversation_id="42", mode="auto")
        steps = prepare.call_args.args[0]
        self.assertEqual(len(steps), 1)
        self.assertEqual(steps[0].operation, "open_app")
        self.assertEqual(steps[0].launch_url, "https://www.youtube.com/results?search_query=cats")
        self.assertTrue(note.startswith("TASK_PLAN:"))

    def test_compound_app_plan_preparation_failure_uses_reason_coded_feedback(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        with patch("vice.voice_manager.parse_voice_command", return_value=None), \
             patch("vice.windows_control.parse_media_command", return_value=None), \
             patch("vice.system_controls.parse_system_control_command", return_value=None), \
             patch("vice.local_intents.resolve_local_query", return_value=None), \
             patch("vice.natural_reminders.is_reminder_request", return_value=False), \
             patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[{"name": "Notepad", "cmd": ["notepad.exe"]}, {"name": "Calculator", "cmd": ["calc.exe"]}]), \
             patch.object(broker, "prepare_task_plan", side_effect=RuntimeError("broker unavailable")):
            reply, note = broker.process_request(
                "open notepad and calculator", FakeOllama(), [],
                conversation_id="42", mode="auto",
            )
        self.assertIn("could not prepare a safe action plan", reply)
        self.assertNotIn("broker unavailable", reply)
        self.assertIn("No application was opened", reply)
        self.assertEqual(note, "Application plan not executed")

    def test_response_uses_shared_context_and_adaptive_model_selection(self):
        manager = OllamaManager.__new__(OllamaManager)
        manager.config = {
            "model": "base-model",
            "ollama_base_url": "http://127.0.0.1:11434",
            "request_timeout_seconds": 30,
            "system_prompt": "VICE system prompt",
            "vice_ui_personalization": {"style": "concise", "instructions": ""},
        }
        manager._client = Mock()
        manager._client.model = "base-model"
        manager._summary_cache = {}
        manager.last_response_model = "base-model"
        selected_client = Mock()
        selected_client.chat.return_value = "answer"

        with patch("vice.supplied_ui.vice_backend.load_config", return_value=manager.config), \
             patch("vice.supplied_ui.vice_backend.build_conversation_context", return_value=[{"role": "user", "content": "why?"}]) as build, \
             patch("vice.supplied_ui.vice_backend.select_model_for_request", return_value="fast-model") as select, \
             patch("vice.supplied_ui.vice_backend.should_use_think", return_value=False) as think, \
             patch("vice.supplied_ui.vice_backend.OllamaClient", return_value=selected_client) as client_type:
            result = manager.respond(
                [{"role": "user", "content": "why?"}],
                request="why?",
                conversation_id="42",
                mode="auto",
                runtime_facts="RUNTIME SNAPSHOT",
            )

        self.assertEqual(result, "answer")
        self.assertEqual(manager.last_response_model, "fast-model")
        select.assert_called_once_with("why?", manager.config, manager._client, mode="auto")
        think.assert_called_once_with("why?", "auto")
        self.assertEqual(build.call_args.kwargs["conversation_id"], "42")
        client_type.assert_called_once_with(
            "http://127.0.0.1:11434", "fast-model", 30, num_ctx=8192
        )
        selected_client.chat.assert_called_once()
        chat_args, chat_kwargs = selected_client.chat.call_args
        self.assertEqual(chat_args[0], [{"role": "user", "content": "why?"}])
        self.assertIn("RUNTIME SNAPSHOT", chat_args[1])
        self.assertIn("CHAT RESPONSE SURFACE POLICY", chat_args[1])
        self.assertIn("Use readable written formatting", chat_args[1])
        self.assertFalse(chat_kwargs["think"])


    def test_compound_app_launch_is_split_locally_and_preserves_order(self):
        from vice.task_planner import resolve_compound_app_launch
        with patch("vice.task_planner.discover_applications", create=True):
            matched, names = resolve_compound_app_launch(
                "open notepad and calculator",
                ["Notepad", "Calculator", "Chrome"],
            )
        self.assertTrue(matched)
        self.assertEqual(names, ("Notepad", "Calculator"))

    def test_compound_app_launch_fails_closed_if_any_name_is_ambiguous(self):
        from vice.task_planner import resolve_compound_app_launch
        matched, names = resolve_compound_app_launch(
            "launch notepad and note",
            ["Notepad", "Notepad++", "Calculator"],
        )
        self.assertTrue(matched)
        self.assertIsNone(names)

    def test_chat_voice_and_apps_use_one_shared_confirmation_entry_point(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("app_name, candidate_identity = _app_launch_details(action_note)", source)
        self.assertIn('app_name, chat_obj, "chat",', source)
        self.assertIn('app_name, chat_obj, "voice",', source)
        self.assertIn("candidate_identity=candidate_identity", source)
        apps_start = source.index("    def _launch_selected_app(self, item=None):")
        apps_end = source.index("    def _add_reminder_text", apps_start)
        apps_method = source[apps_start:apps_end]
        self.assertIn("item.data(Qt.ItemDataRole.UserRole + 2)", apps_method)
        self.assertIn("item.data(Qt.ItemDataRole.UserRole + 3)", apps_method)
        self.assertIn("candidate_identity=candidate_identity", apps_method)
        self.assertIn('str(application.get("id") or "")', source)
        self.assertNotIn("application_resolver", source)
        self.assertIn("self._confirm_app_launch(", apps_method)
        self.assertIn('target, chat_obj, "apps",', apps_method)
        self.assertIn("self.apps_list.setFlow(QListView.Flow.LeftToRight)", source)
        self.assertNotIn("QMessageBox.question", apps_method)
        self.assertNotIn("self.broker.launch_app", apps_method)
        self.assertGreaterEqual(source.count("self.broker.process_request("), 2)

    def test_all_desktop_entry_points_share_the_same_broker_and_stop_coordinator(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("self._emergency_stop_coordinator = EmergencyStopCoordinator()", source)
        self.assertIn("self.broker = WindowsActionBroker(coordinator=self._emergency_stop_coordinator)", source)
        self.assertIn("self.broker.launch_app(", source)
        self.assertIn('conversation_id=chat_obj.get("id")', source)
        self.assertIn('target, chat_obj, "apps",', source)
        self.assertIn("candidate_identity=candidate_identity", source)


    def test_legacy_respond_injects_fallback_runtime_facts_when_missing(self):
        manager = OllamaManager.__new__(OllamaManager)
        manager.config = {
            "model": "base-model",
            "ollama_base_url": "http://127.0.0.1:11434",
            "request_timeout_seconds": 30,
            "system_prompt": "VICE system prompt",
            "vice_ui_personalization": {},
        }
        manager._client = Mock()
        manager._client.model = "base-model"
        manager._summary_cache = {}
        manager.last_response_model = "base-model"
        client = Mock()
        client.chat.return_value = "answer"
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=manager.config), \
             patch("vice.supplied_ui.vice_backend.build_conversation_context", return_value=[{"role": "user", "content": "hello"}]), \
             patch("vice.supplied_ui.vice_backend.select_model_for_request", return_value="base-model"), \
             patch("vice.supplied_ui.vice_backend.should_use_think", return_value=False), \
             patch("vice.supplied_ui.vice_backend.OllamaClient", return_value=client), \
             patch("vice.runtime_context.build_fallback_chat_runtime_facts", return_value="FALLBACK RUNTIME FACTS") as fallback:
            manager.respond(
                [{"role": "user", "content": "hello"}],
                request="hello", conversation_id=None, mode="auto",
            )
        fallback.assert_called_once_with(manager.config, model="base-model")
        self.assertIn("FALLBACK RUNTIME FACTS", manager._client.chat.call_args.args[1])


    def test_capability_questions_use_runtime_facts_even_when_actions_are_stopped(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        broker._policy.emergency_stopped = True
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={
            "search_roots": ["C:/Users/Test/Documents"],
            "model": "qwen3:4b",
        }):
            answer, note = broker.process_request(
                "Tum kya kar sakte ho?", None, [], runtime_facts=""
            )
        self.assertEqual(note, "Capability information")
        self.assertNotIn("RUNTIME CAPABILITY FACTS", answer)
        self.assertIn(
            "Current action state: Emergency Stop is active; new approved actions are blocked until resumed.",
            answer,
        )

    def test_live_emergency_stop_overrides_stale_runtime_snapshot(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        broker._policy.emergency_stopped = True
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={}):
            answer, note = broker.process_request(
                "What can you do?", None, [],
                runtime_facts="- Emergency Stop: not active.",
            )
        self.assertEqual(note, "Capability information")
        self.assertIn(
            "Current action state: Emergency Stop is active; new approved actions are blocked until resumed.",
            answer,
        )
        self.assertNotIn("Current action state: Emergency Stop is not active.", answer)


    def test_action_request_is_not_intercepted_as_capability_question(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        self.assertIsNone(
            __import__("vice.capabilities", fromlist=["resolve_capability_query"])
            .resolve_capability_query("Create a folder on my Desktop", "facts")
        )


class ApprovedUIRoutingContractTests(unittest.TestCase):
    def test_think_toggle_off_is_quick_and_auto_remains_an_explicit_mode(self):
        source = (ROOT / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertIn('self.response_mode = "quick"', source)
        toggle = source.split("    def _toggle_think(self):", 1)[1].split("\n    def ", 1)[0]
        self.assertIn("response_mode_for_think_toggle(self.think_mode)", toggle)
        self.assertIn('model_key = "reasoning_model" if self.think_mode else "fast_model"', toggle)
        failed_switch = source.split('elif job_id == "switch_model":', 1)[1].split('\n        elif ', 1)[0]
        self.assertIn('self.response_mode = "quick"', failed_switch)
        voice_mode = source.split('elif note.startswith("VOICE_MODE:"):', 1)[1].split('\n        elif ', 1)[0]
        self.assertIn('if mode in {"quick", "auto", "think"}:', voice_mode)
        self.assertIn("self.response_mode = mode", voice_mode)

    def test_chat_and_voice_present_concise_action_feedback_without_internal_routing(self):
        source = (ROOT / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        chat = source.split("    def _on_chat_reply(", 1)[1].split("\n    def ", 1)[0]
        voice = source.split("    def _on_voice_done(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn("build_action_progress(action_note", chat)
        self.assertIn("build_action_progress(action_note", voice)
        self.assertNotIn('meta += f" · {action_note}"', voice)
        self.assertIn('return str(message), ("Launch request accepted" if ok else "Launch blocked")', source)
        self.assertIn("user_request=latest_user_request", source)
        self.assertIn("build_task_plan_outcome(plan, result, user_request=latest_user_request)", source)

    def test_chat_and_voice_use_the_same_request_entry_point(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(source.count("self.broker.process_request("), 2)
        self.assertIn('conversation_id=chat_obj["id"]', source)
        self.assertIn('conversation_id=c["id"]', source)
        self.assertNotIn('self.voice_history.append(', source)

    def test_app_launch_confirmation_is_explicit_and_uses_approved_broker(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("def _confirm_app_launch(", source)
        self.assertIn("QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No", source)
        self.assertIn("self.broker.launch_app(", source)
        self.assertIn('conversation_id=chat_obj.get("id")', source)
        self.assertIn("app_name, candidate_identity = _app_launch_details(action_note)", source)
        self.assertIn("candidate_identity=candidate_identity", source)

    def test_busy_requests_are_not_silently_discarded(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("Your chat message has been kept.", source)
        self.assertIn("Your voice request has been kept.", source)
        self.assertIn("if self.active_inference and self.active_inference.isRunning():", source)


    def test_never_mind_rejects_every_pending_action_without_execution(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock()
        broker._policy.pending_actions.return_value = [
            {"action_id": "one"}, {"action_id": "two"}
        ]
        broker._task_step_kinds = {"one": "move_file", "two": "desktop_type_text"}
        rejected = broker.cancel_pending_actions()
        self.assertEqual(rejected, 2)
        self.assertEqual(broker._task_step_kinds, {})
        self.assertEqual(broker._policy.reject.call_count, 2)
        broker._policy.approve.assert_not_called()

    def test_chat_and_voice_ui_route_task_followups_before_busy_guards(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("def _handle_task_control_request(self, text: str, surface: str)", source)
        self.assertIn('self._handle_task_control_request(text, "chat")', source)
        self.assertIn('self._handle_task_control_request(text, "voice")', source)
        self.assertIn("self.broker.cancel_pending_actions()", source)
        self.assertIn("Any computer action will require fresh approval.", source)


    def test_explicit_memory_commands_use_shared_chat_voice_broker_without_model_call(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        ollama = FakeOllama()
        with patch("vice.memory.resolve_memory_request", return_value=(True, "Saved memory #1")) as memory:
            reply, note = broker.process_request(
                "remember VICE uses Ollama",
                ollama,
                [{"role": "user", "content": "remember VICE uses Ollama"}],
                conversation_id="42",
                mode="auto",
            )
        self.assertEqual((reply, note), ("Saved memory #1", "Memory"))
        memory.assert_called_once_with("remember VICE uses Ollama")
        self.assertEqual(ollama.calls, [])


    def test_task_plan_cancellation_rejects_all_unstarted_steps(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        broker._policy._pending = {}
        broker._task_step_kinds = {}
        broker.reject_task_plan = Mock()
        broker.execute_task_proposal = Mock(side_effect=AssertionError("cancelled plan must not execute"))
        cancel_event = threading.Event()
        cancel_event.set()
        result = broker.execute_task_plan(["one", "two"], cancel_event=cancel_event)
        self.assertIn("Task cancellation received", result)
        broker.reject_task_plan.assert_called_once_with(["one", "two"])
        broker.execute_task_proposal.assert_not_called()

    def test_active_task_cancellation_signal_is_connected_to_ui_followups(self):
        source = (ROOT / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("self._active_task_cancel_event = task_cancel_event", source)
        self.assertIn("cancel_event=task_cancel_event", source)
        self.assertIn("task_cancel.set()", source)
        self.assertIn("completed side effects are not automatically undone", source)


    def test_action_state_read_does_not_reinitialize_database_on_each_request(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        record = {"state": {"pending_question": None}, "updated_at": "2026-12-23T00:00:00+00:00"}
        with patch("vice.supplied_ui.vice_backend._ensure_db") as initialize, \
             patch("vice.supplied_ui.vice_backend.database.get_conversation_action_state", return_value=record) as read:
            state = broker._load_action_state_strict("42")
        initialize.assert_not_called()
        read.assert_called_once_with(42)
        self.assertEqual(state, {"pending_question": None})

    def test_action_state_read_still_fails_closed_when_storage_is_unavailable(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        with patch(
            "vice.supplied_ui.vice_backend.database.get_conversation_action_state",
            side_effect=RuntimeError("database unavailable"),
        ):
            with self.assertRaisesRegex(RuntimeError, "database unavailable"):
                broker._load_action_state_strict("42")


if __name__ == "__main__":
    unittest.main()


class _GoldenSentenceClock:
    @classmethod
    def now(cls):
        from datetime import datetime, timezone
        return datetime(2026, 12, 16, 21, 5, 0, tzinfo=timezone.utc)


class _GoldenSentencePlannerModel:
    def __init__(self, windows):
        self.windows = list(windows)
        self.calls = []

    def chat_json(self, messages, system):
        self.calls.append((messages, system))
        request = messages[-1]["content"].split("CURRENT REQUEST (the only instruction to interpret): ", 1)[-1]
        operation = "close" if request.casefold().startswith("close ") else "minimize"
        target_name = request.split(" ", 1)[-1].strip().casefold()
        matches = [title for title in self.windows if target_name in title.casefold()]
        if len(matches) != 1:
            return {"kind": "unsupported", "steps": [], "explanation": "No unique visible window."}
        return {"kind": "plan", "steps": [{
            "operation": "window_action", "target": matches[0],
            "destination": operation,
            "reason": "Golden-sentence test using fake visible-window inventory",
        }], "explanation": ""}


class GoldenSentenceRoutingTests(unittest.TestCase):
    """Exercise the shared request broker with deterministic local dependencies."""

    def _broker(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = FakePolicy()
        broker._policy._pending = {}
        broker._task_step_kinds = {}
        broker._cancel_event = threading.Event()
        return broker

    def _patches(self):
        return (
            patch("vice.capabilities.build_runtime_capability_context", return_value="FIXED TEST RUNTIME"),
            patch("vice.capabilities.resolve_capability_query", return_value=None),
            patch("vice.voice_manager.parse_voice_command", return_value=None),
            patch("vice.memory.resolve_memory_request", return_value=(False, "")),
        )

    def test_voice_golden_sentence_opens_only_a_discovered_app(self):
        broker, ollama = self._broker(), FakeOllama()
        p = self._patches()
        with patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[{"name": "Notepad", "cmd": ["notepad.exe"]}]), p[0], p[1], p[2], p[3]:
            reply, note = broker.execute_voice_intent("bro open Notepad", ollama, False, [], conversation_id=None, mode="auto")
        from vice.action_feedback import _app_launch_details
        self.assertEqual(_app_launch_details(note)[0], "Notepad")
        self.assertTrue(_app_launch_details(note)[1])
        self.assertIn("Opening Notepad", reply)
        self.assertNotIn("confirmation", reply.casefold())
        self.assertEqual(ollama.calls, [])

    def test_chat_golden_sentence_closes_exact_fake_visible_window(self):
        broker = self._broker()
        model, ollama = _GoldenSentencePlannerModel(["Notepad — Untitled"]), FakeOllama()
        ollama._client = model
        broker.prepare_task_plan = Mock(return_value=[{"operation": "window_action"}])
        p = self._patches()
        with patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[{"name": "Notepad", "cmd": ["notepad.exe"]}]), p[0], p[1], p[2], p[3]:
            reply, note = broker.process_request("close notepad", ollama, [], conversation_id=None, mode="auto", runtime_facts="FIXED TEST RUNTIME")
        self.assertTrue(note.startswith("TASK_PLAN:"))
        step = broker.prepare_task_plan.call_args.args[0][0]
        self.assertEqual((step.operation, step.target, step.destination), ("window_action", "Notepad — Untitled", "close"))
        self.assertEqual(len(model.calls), 1)

    def test_voice_golden_sentence_minimizes_exact_fake_visible_window(self):
        broker = self._broker()
        model, ollama = _GoldenSentencePlannerModel(["Notepad — Assignment.txt"]), FakeOllama()
        ollama._client = model
        broker.prepare_task_plan = Mock(return_value=[{"operation": "window_action"}])
        p = self._patches()
        with patch("vice.supplied_ui.vice_backend.discover_application_records", return_value=[{"name": "Notepad", "cmd": ["notepad.exe"]}]), p[0], p[1], p[2], p[3]:
            reply, note = broker.execute_voice_intent("minimize notepad", ollama, False, [], conversation_id=None, mode="auto")
        self.assertTrue(note.startswith("TASK_PLAN:"))
        step = broker.prepare_task_plan.call_args.args[0][0]
        self.assertEqual((step.operation, step.target, step.destination), ("window_action", "Notepad — Assignment.txt", "minimize"))
        self.assertEqual(len(model.calls), 1)

    def test_clock_golden_sentence_uses_injected_fake_clock_without_model(self):
        broker, ollama = self._broker(), FakeOllama()
        p = self._patches()
        with patch("vice.local_intents.datetime", _GoldenSentenceClock), p[0], p[1], p[2], p[3]:
            reply, note = broker.process_request("what time is it", ollama, [], conversation_id=None, mode="auto", runtime_facts="FIXED TEST RUNTIME")
        self.assertEqual(note, "Local report")
        self.assertEqual(reply, "It's 9:05 PM.")
        self.assertEqual(ollama.calls, [])
