import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from vice.supplied_ui.vice_backend import WindowsActionBroker
from vice.agent import ActionExecutionResult, ActionVerificationError
from vice.task_planner import InterpretedRequest, TaskStep


_action_state_test_patch = patch(
    "vice.supplied_ui.vice_backend.database.get_conversation_action_state",
    return_value=None,
)


def setUpModule():
    _action_state_test_patch.start()


def tearDownModule():
    _action_state_test_patch.stop()

from vice.supplied_ui.vice_backend import WindowsActionBroker
from vice.agent import ActionExecutionResult, ActionVerificationError
from vice.task_planner import InterpretedRequest, TaskStep


class TaskPlanPolicyExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.config = {"search_roots": [str(self.root)]}
        self.config_patch = patch(
            "vice.supplied_ui.vice_backend.load_config",
            return_value=self.config,
        )
        self.log_patch = patch("vice.policy.database.log_event")
        self.agent_log_patch = patch("vice.agent.database.log_event")
        self.config_patch.start()
        self.log_patch.start()
        self.agent_log_patch.start()
        self.addCleanup(self.agent_log_patch.stop)
        self.addCleanup(self.log_patch.stop)
        self.addCleanup(self.config_patch.stop)
        self.broker = WindowsActionBroker()

    def tearDown(self):
        self.temp.cleanup()

    def test_folder_plan_creates_proposals_but_does_not_execute_before_approval(self):
        first = self.root / "Lecture Notes"
        second = self.root / "Revision"
        steps = (
            TaskStep("create_folder", str(first)),
            TaskStep("create_folder", str(second)),
        )

        prepared = self.broker.prepare_task_plan(steps)

        self.assertEqual(len(prepared), 2)
        self.assertFalse(first.exists())
        self.assertFalse(second.exists())
        self.assertTrue(all(item["action_id"] for item in prepared))
        self.assertTrue(all(item["expires_in_seconds"] > 0 for item in prepared))

        result = self.broker.execute_task_plan(
            [item["action_id"] for item in prepared]
        )

        self.assertTrue(first.is_dir())
        self.assertTrue(second.is_dir())
        self.assertIn("\x1eVICE_STEP_1\x1e", result)
        self.assertIn("\x1eVICE_STEP_2\x1e", result)

    def test_policy_boundary_rejects_more_than_five_steps(self):
        steps = tuple(
            TaskStep("create_folder", str(self.root / f"folder-{index}"))
            for index in range(6)
        )
        with self.assertRaisesRegex(ValueError, "one and five"):
            self.broker.prepare_task_plan(steps)
        self.assertEqual(self.broker._task_step_kinds, {})

    def test_multi_step_plan_cannot_target_a_window_that_will_change(self):
        with self.assertRaisesRegex(ValueError, "separate action"):
            self.broker.prepare_task_plan((
                TaskStep("open_app", "Notepad"),
                TaskStep("desktop_type_text", "Hello"),
            ))
        self.assertEqual(self.broker._task_step_kinds, {})



    def test_legacy_desktop_input_rechecks_authorization_against_proposal_target(self):
        source = Path("main.py").read_text(encoding="utf-8")
        self.assertIn(
            "self.pending_user_request, step.operation, proposal.target,",
            source,
        )
        self.assertIn("action=step.target,", source)

    def test_desktop_input_proposals_expose_exact_input_for_risk_classification(self):
        identity = {"title": "Untitled - Notepad", "hwnd": 123, "pid": 456}
        with patch("vice.windows_control.active_window_identity", return_value=identity):
            typed = self.broker.prepare_task_plan((TaskStep("desktop_type_text", "Hello"),))
            shortcut = self.broker.prepare_task_plan((TaskStep("desktop_hotkey", "Ctrl+S"),))
        self.assertEqual(typed[0]["target"], "Untitled - Notepad")
        self.assertEqual(typed[0]["input_text"], "Hello")
        self.assertEqual(shortcut[0]["target"], "Untitled - Notepad")
        self.assertEqual(shortcut[0]["shortcut"], "Ctrl+S")
        self.broker.reject_task_plan([
            typed[0]["action_id"], shortcut[0]["action_id"]
        ])

    def test_uia_and_visual_steps_create_exact_approval_bound_proposals(self):
        import json
        identity = {"title": "Notepad", "hwnd": 123, "pid": 456}
        selector = {
            "control_type": "ControlType.Button",
            "automation_id": "SaveButton",
            "name": "Save",
            "value": "",
            "expected_text": "Saved",
        }
        with patch("vice.system_controls.resolve_visible_window", return_value=identity):
            prepared = self.broker.prepare_task_plan((
                TaskStep("inspect_ui_controls", "Notepad"),
                TaskStep("ui_control_action", "Notepad", "invoke", json.dumps(selector)),
                TaskStep("ui_visual_click", "Notepad", "Save", "Saved"),
            ))
        self.assertEqual([item["operation"] for item in prepared], [
            "inspect_ui_controls", "ui_control_action", "ui_visual_click",
        ])
        self.assertIn("Read visible control names", prepared[0]["preview"])
        self.assertIn("Invoke Save", prepared[1]["preview"])
        self.assertIn("verify that the new visible text 'Saved' appears", prepared[1]["preview"])
        self.assertIn("local OCR", prepared[2]["preview"])
        self.assertIn("then verify that the new visible text 'Saved' appears", prepared[2]["preview"])
        proposals = [self.broker._policy._pending[item["action_id"]] for item in prepared]
        self.assertEqual(proposals[0].parameters, ("Notepad", "123", "456"))
        self.assertEqual(proposals[1].operation, "ui_control_action")
        self.assertEqual(proposals[1].parameters[:4], ("invoke", "Notepad", "123", "456"))
        self.assertEqual(proposals[1].parameters[6], "Saved")
        self.assertEqual(proposals[2].operation, "ui_visual_click")
        self.assertEqual(proposals[2].parameters, ("Save", "Notepad", "123", "456", "Saved"))
        self.broker.reject_task_plan([item["action_id"] for item in prepared])
        self.assertEqual(self.broker._policy.pending_actions(), [])

    def test_system_control_and_window_steps_create_exact_policy_proposals(self):
        from unittest.mock import patch
        with patch("vice.system_controls.resolve_visible_window", return_value={
            "title": "Untitled - Notepad", "hwnd": 123, "pid": 456,
        }):
            prepared = self.broker.prepare_task_plan((
                TaskStep("system_volume", "35"),
                TaskStep("system_brightness", "70"),
                TaskStep("window_action", "Untitled - Notepad", "minimize"),
            ))
        self.assertEqual(len(prepared), 3)
        self.assertEqual(prepared[2]["action"], "minimize")
        proposals = [
            self.broker._policy._pending[item["action_id"]]
            for item in prepared
        ]
        self.assertEqual(
            [(item.operation, item.target, item.parameters) for item in proposals],
            [
                ("system_volume", "Windows master volume 35%", ("35",)),
                ("system_brightness", "Primary display brightness 70%", ("70",)),
                ("window_action", "Untitled - Notepad", ("minimize", "Untitled - Notepad", "123", "456", "", "")),
            ],
        )
        self.broker.reject_task_plan([item["action_id"] for item in prepared])
        self.assertEqual(self.broker._policy.pending_actions(), [])

    def test_media_key_plan_requires_user_approval_before_windows_adapter_runs(self):
        prepared = self.broker.prepare_task_plan((TaskStep("media_key", "play_pause"),))
        proposal = self.broker._policy._pending[prepared[0]["action_id"]]
        self.assertEqual(proposal.operation, "media_key")
        self.assertEqual(proposal.parameters, ("play_pause",))
        with patch("vice.windows_control.send_media_key", return_value="media key sent") as send, \
             patch.object(self.broker, "_save_action_state") as save_state:
            result = self.broker.execute_task_plan([prepared[0]["action_id"]], conversation_id=42)
        send.assert_called_once_with("play_pause")
        self.assertIn("may have started", result)
        self.assertNotIn("\x1eVICE_STEP_1\x1e", result)
        saved_state = save_state.call_args.args[1]
        self.assertEqual(saved_state["last_plan"][0]["status"], "uncertain")

    def test_media_button_click_uses_the_policy_approved_adapter(self):
        with patch("vice.windows_control.send_media_key", return_value="media key sent") as send:
            ok, result = self.broker.media_or_volume("play_pause")
        self.assertFalse(ok)
        self.assertIn("playback state", result.lower())
        self.assertIn("media key sent", result)
        send.assert_called_once_with("play_pause")

    def test_rejected_plan_never_mutates_the_filesystem(self):
        target = self.root / "Do Not Create"
        prepared = self.broker.prepare_task_plan(
            (TaskStep("create_folder", str(target)),)
        )
        self.broker.reject_task_plan([prepared[0]["action_id"]])
        self.assertFalse(target.exists())
        self.assertEqual(self.broker._task_step_kinds, {})

    def test_shared_request_router_returns_plan_for_gui_approval(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False)
        broker._task_step_kinds = {}
        planner = Mock()
        planner.interpret.return_value = InterpretedRequest(
            "plan", (TaskStep("create_folder", str(self.root / "Planned")),), ""
        )
        prepared = [{
            "action_id": "one-use-id",
            "operation": "create_folder",
            "target": str(self.root / "Planned"),
            "preview": "Create folder",
            "expires_in_seconds": 60,
        }]
        with patch("vice.local_intents.resolve_local_query", return_value=None), \
             patch("vice.natural_reminders.is_reminder_request", return_value=False), \
             patch("vice.task_planner.looks_like_action_request", return_value=True), \
             patch("vice.task_planner.resolve_explicit_app_launch", return_value=None), \
             patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[]), \
             patch("vice.task_planner.NaturalLanguageTaskPlanner", return_value=planner), \
             patch.object(broker, "prepare_task_plan", return_value=prepared):
            reply, note = broker.process_request(
                "create a folder called Planned", Mock(_client=Mock()), [],
                conversation_id="12", mode="auto",
            )
        self.assertIn("1 requested action for review", reply)
        self.assertTrue(note.startswith("TASK_PLAN:"))

    def test_planner_uses_structured_clarification_for_missing_details(self):
        from vice.task_planner import NaturalLanguageTaskPlanner

        class ClarificationClient:
            def __init__(self):
                self.system = ""

            def chat_json(self, messages, system):
                self.system = system
                return {
                    "kind": "clarification",
                    "steps": [],
                    "explanation": "Which folder location should I use?",
                    "slot": "destination",
                }

        client = ClarificationClient()
        result = NaturalLanguageTaskPlanner(client).interpret("create folder Projects")
        self.assertEqual(result.kind, "clarification")
        self.assertEqual(result.clarification_slot, "destination")
        self.assertEqual(result.steps, ())
        self.assertIn(
            "detail is missing, choose clarification and ask one concise question",
            client.system,
        )
        self.assertIn(
            "missing parameters alone are not an unsupported capability",
            client.system,
        )
        self.assertNotIn(
            "choose unsupported and explain what is missing",
            client.system,
        )

    def test_unsupported_planner_result_falls_back_to_conversation_without_action(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False)
        broker._task_step_kinds = {}
        planner = Mock()
        planner.interpret.return_value = InterpretedRequest(
            "unsupported", (), "This request cannot be mapped to a safe supported action."
        )
        ollama = Mock(_client=Mock())
        ollama.respond.return_value = "I can't perform that operation directly, but I can explain the safe options."
        with patch("vice.local_intents.resolve_local_query", return_value=None), \
             patch("vice.natural_reminders.is_reminder_request", return_value=False), \
             patch("vice.task_planner.looks_like_action_request", return_value=True), \
             patch("vice.task_planner.resolve_explicit_app_launch", return_value=None), \
             patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[]), \
             patch("vice.task_planner.NaturalLanguageTaskPlanner", return_value=planner), \
             patch.object(broker, "prepare_task_plan") as prepare:
            reply, note = broker.process_request(
                "install Steam", ollama, [], conversation_id="12", mode="auto"
            )

        self.assertEqual(reply, ollama.respond.return_value)
        self.assertEqual(note, "")
        ollama.respond.assert_called_once()
        self.assertEqual(ollama.respond.call_args.kwargs["request"], "install Steam")
        prepare.assert_not_called()

    def test_direct_app_launch_uses_shared_request_provenance_before_skipping_confirmation(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "main_window.py"
        ).read_text(encoding="utf-8")
        self.assertIn("latest_user_request", source)
        self.assertIn('requires_confirmation_for_request(latest_user_request, "open_app", target)', source)

    def test_approved_ui_presents_each_step_before_execution(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "main_window.py"
        ).read_text(encoding="utf-8")
        self.assertIn("def _confirm_task_plan(", source)
        self.assertIn("Approve this exact one-use action as part of the plan?", source)
        self.assertIn("Nothing will execute until every sensitive step has been approved.", source)
        self.assertIn("self.broker.execute_task_plan(", source)
        self.assertIn("cancel_event=task_cancel_event", source)
        self.assertIn("requires_confirmation_for_request(", source)
        self.assertIn("action=action", source)
        self.assertIn("if not requires_confirmation_for_request(", source)
        legacy = Path(__file__).resolve().parents[1].joinpath("main.py").read_text(encoding="utf-8")
        self.assertIn("explicitly_requested=True", legacy)


    def test_all_desktop_window_approval_callers_forward_the_action_verb(self):
        root = Path(__file__).resolve().parents[1]
        legacy = (root / "main.py").read_text(encoding="utf-8")
        pyside = (root / "vice" / "pyside6_app.py").read_text(encoding="utf-8")
        supplied = (root / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")

        self.assertIn("action=authorization_action", legacy)
        self.assertIn("authorization_target = active_window_title() if desktop_input else step.target", legacy)
        self.assertIn("action=action.lower()", legacy)
        self.assertIn("explicitly_requested=explicitly_requested, action=action", legacy)
        self.assertIn("action=authorization_action", pyside)
        self.assertIn("authorization_target = proposal.target if desktop_input else step.target", pyside)
        self.assertIn("requires_confirmation_for_request(", supplied)
        self.assertIn('authorization_request = str(item.get("authorization_request") or latest_user_request)', supplied)
        self.assertIn("authorization_request, operation, target, action=action", supplied)

    def test_direct_app_launch_is_blocked_without_explicit_ui_approval(self):
        with patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[
            {"id": "legacy-test-notepad", "name": "Notepad", "aliases": ["windows notepad"], "cmd": ["notepad.exe"], "launch_targets": [{"cmd": ["notepad.exe"], "priority": 1}]},
        ]), patch("vice.supplied_ui.vice_backend.execute_approved") as execute:
            ok, message = self.broker.launch_app("notepad", approved=False)

        self.assertFalse(ok)
        self.assertIn("confirmation", message.lower())
        execute.assert_not_called()
        self.assertEqual(self.broker._policy.pending_actions(), [])

    def test_approved_direct_app_launch_consumes_policy_proposal_and_records_verified_result(self):
        with patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[
            {"id": "legacy-test-notepad", "name": "Notepad", "aliases": ["windows notepad"], "cmd": ["notepad.exe"], "launch_targets": [{"cmd": ["notepad.exe"], "priority": 1}]},
        ]), patch(
            "vice.supplied_ui.vice_backend.execute_approved",
            return_value=ActionExecutionResult(
                ActionExecutionResult.COMPLETED_VERIFIED, "Notepad launch verified"
            ),
        ) as execute, patch.object(
            self.broker, "_persist_verified_action_result"
        ) as persist:
            ok, message = self.broker.launch_app(
                "notepad", approved=True, conversation_id="test-chat"
            )

        self.assertTrue(ok)
        self.assertEqual(message, "Done — opened Notepad.")
        execute.assert_called_once()
        persist.assert_called_once()
        self.assertEqual(self.broker._policy.pending_actions(), [])

    def test_direct_app_launch_cannot_be_revived_by_emergency_stop_resume_race(self):
        original_approve = self.broker._policy.approve

        def approve_then_stop_and_resume(action_id, fingerprint):
            approved = original_approve(action_id, fingerprint)
            self.broker._policy.stop()
            self.broker._policy.resume()
            return approved

        with patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[
            {"id": "legacy-test-notepad", "name": "Notepad", "aliases": ["windows notepad"], "cmd": ["notepad.exe"], "launch_targets": [{"cmd": ["notepad.exe"], "priority": 1}]},
        ]), patch.object(
            self.broker._policy, "approve", side_effect=approve_then_stop_and_resume
        ), patch("vice.supplied_ui.vice_backend.execute_approved") as execute:
            ok, message = self.broker.launch_app("notepad", approved=True)

        self.assertFalse(ok)
        self.assertIn("not confirmed", message.casefold())
        execute.assert_not_called()
        self.assertFalse(self.broker.stopped)

    def test_unverified_direct_app_launch_is_not_reported_as_success(self):
        execution = ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            "Windows accepted the launch request for Notepad, but no matching window was detected.",
        )
        with patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[
            {"id": "legacy-test-notepad", "name": "Notepad", "aliases": ["windows notepad"], "cmd": ["notepad.exe"], "launch_targets": [{"cmd": ["notepad.exe"], "priority": 1}]},
        ]), patch(
            "vice.supplied_ui.vice_backend.execute_approved", return_value=execution
        ), patch.object(self.broker, "_persist_verified_action_result") as persist:
            ok, message = self.broker.launch_app(
                "notepad", approved=True, conversation_id="test-chat"
            )

        self.assertFalse(ok)
        self.assertIn("couldn't verify", message.casefold())
        persist.assert_not_called()
        self.assertEqual(self.broker._policy.pending_actions(), [])

    def test_unverified_planned_action_does_not_persist_verified_follow_up_state(self):
        prepared = self.broker.prepare_task_plan((
            TaskStep("create_folder", str(self.root / "unverified-folder")),
        ))
        execution = ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            "The operation was accepted but its postcondition could not be verified.",
        )
        with patch(
            "vice.supplied_ui.vice_backend.execute_approved",
            return_value=execution,
        ), patch.object(self.broker, "_persist_verified_action_result") as persist:
            with self.assertRaises(ActionVerificationError):
                self.broker.execute_task_proposal(prepared[0]["action_id"])
        persist.assert_not_called()
        self.assertFalse((self.root / "unverified-folder").exists())

    def test_unverified_app_launch_in_plan_is_uncertain_and_stops_remaining_steps(self):
        with patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[
            {"id": "legacy-test-notepad", "name": "Notepad", "aliases": ["windows notepad"], "cmd": ["notepad.exe"], "launch_targets": [{"cmd": ["notepad.exe"], "priority": 1}]},
        ]):
            prepared = self.broker.prepare_task_plan((
                TaskStep("open_app", "Notepad"),
                TaskStep("create_folder", str(self.root / "must-not-run")),
            ))
        self.broker._persist_verified_action_result = Mock()
        self.broker._save_action_state = Mock(return_value=True)
        execution = ActionExecutionResult(
            ActionExecutionResult.ACCEPTED_UNVERIFIED,
            "Windows accepted the launch request for Notepad, but no matching window was detected.",
        )
        with patch.object(self.broker, "_active_app_manager", return_value=None), patch(
            "vice.supplied_ui.vice_backend.execute_approved", return_value=execution
        ):
            result = self.broker.execute_task_plan(
                [item["action_id"] for item in prepared], conversation_id="test-chat"
            )

        self.assertIn("could not verify", result.casefold())
        self.assertFalse((self.root / "must-not-run").exists())
        saved_plan = self.broker._save_action_state.call_args.args[1]["last_plan"]
        self.assertEqual(saved_plan[0]["status"], "uncertain")

    def test_chat_and_voice_share_concise_action_outcomes_and_safe_errors(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "main_window.py"
        ).read_text(encoding="utf-8")
        self.assertIn("build_action_progress(action_note", source)
        self.assertIn("build_task_plan_outcome(plan, result, user_request=latest_user_request)", source)
        self.assertIn("safe_user_error(error)", source)
        self.assertIn("safe_user_error(err)", source)
        self.assertEqual(source.count("self.tts.speak_response("), 2)
        self.assertNotIn("self.tts.speak(value", source)
        self.assertNotIn("self.tts.speak(reply", source)

    def test_verified_action_context_is_passed_to_shared_response_policy(self):
        backend = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "vice_backend.py"
        ).read_text(encoding="utf-8")
        self.assertIn("def launch_app(\n        self, name_or_id: str, *, approved: bool = False", backend)
        self.assertIn('candidate_identity=""', backend)
        self.assertIn("user_request=user_request, detail=result", backend)
        self.assertIn("diagnostic_detail=f\"{type(exc).__name__}: {exc}\"", backend)
        self.assertIn("Plan step {index + 1} could not be completed.", backend)

    def test_approved_app_launch_preserves_detail_when_user_explicitly_requests_it(self):
        with patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[
            {"id": "legacy-test-notepad", "name": "Notepad", "aliases": ["windows notepad"], "cmd": ["notepad.exe"], "launch_targets": [{"cmd": ["notepad.exe"], "priority": 1}]},
        ]), patch(
            "vice.supplied_ui.vice_backend.execute_approved",
            return_value=ActionExecutionResult(
                ActionExecutionResult.COMPLETED_VERIFIED, "Notepad launch verified"
            ),
        ):
            ok, message = self.broker.launch_app(
                "notepad", approved=True, user_request="Explain what happened in detail."
            )
        self.assertTrue(ok)
        self.assertIn("Done — opened Notepad.", message)
        self.assertIn("Notepad launch verified", message)

    def test_direct_and_planned_approvals_share_one_fail_closed_dialog_helper(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "main_window.py"
        ).read_text(encoding="utf-8")
        helper = source.split("    def _ask_for_action_approval(", 1)[1].split(
            "    def _confirm_task_plan(", 1
        )[0]
        plan = source.split("    def _confirm_task_plan(", 1)[1].split(
            "    def _confirm_app_launch(", 1
        )[0]
        launch = source.split("    def _confirm_app_launch(", 1)[1].split(
            "    def _record_request_action_result(", 1
        )[0]
        self.assertIn("QMessageBox.StandardButton.No", helper)
        self.assertIn("QMessageBox.StandardButton.Yes", helper)
        self.assertIn("self._ask_for_action_approval(", plan)
        self.assertIn("self._ask_for_action_approval(", launch)
        self.assertNotIn("QMessageBox.question(", plan)
        self.assertNotIn("QMessageBox.question(", launch)


    def test_prepared_plan_carries_broker_resolved_authorization_request(self):
        identity = {"title": "Untitled - Notepad", "hwnd": 123, "pid": 456}
        with patch("vice.system_controls.resolve_visible_window", return_value=identity):
            prepared = self.broker.prepare_task_plan(
                (TaskStep("window_action", "Untitled - Notepad", "close"),),
                authorization_request="close Untitled - Notepad",
            )
        self.assertEqual(prepared[0]["authorization_request"], "close Untitled - Notepad")
        self.broker.reject_task_plan([prepared[0]["action_id"]])

    def test_clarified_window_target_is_forwarded_to_plan_approval_provenance(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._task_step_kinds = {}
        broker._load_action_state_strict = lambda _conversation_id: {}
        broker._save_action_state = lambda _conversation_id, _updates: None
        planner = Mock()
        planner.interpret.return_value = InterpretedRequest(
            "plan", (TaskStep("window_action", "Untitled - Notepad", "close"),), ""
        )
        prepared = [{
            "action_id": "action-1", "operation": "window_action",
            "target": "Untitled - Notepad", "action": "close",
        }]
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={}), \
             patch("vice.local_intents.resolve_local_query", return_value=None), \
             patch("vice.natural_reminders.is_reminder_request", return_value=False), \
             patch("vice.task_planner.looks_like_action_request", return_value=True), \
             patch("vice.task_planner.resolve_explicit_app_launch", return_value=None), \
             patch("vice.task_planner.resolve_explicit_app_launch_result", return_value=None), \
             patch("vice.task_planner.resolve_action_reference", return_value=("close Untitled - Notepad", True)), \
             patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[]), \
             patch("vice.task_planner.NaturalLanguageTaskPlanner", return_value=planner), \
             patch.object(broker, "prepare_task_plan", return_value=prepared) as prepare:
            reply, note = broker.process_request(
                "close it", Mock(_client=Mock()), [], conversation_id="12", mode="auto",
            )
        self.assertIn("requested action", reply)
        self.assertTrue(note.startswith("TASK_PLAN:"))
        self.assertEqual(
            prepare.call_args.kwargs["authorization_request"],
            "close Untitled - Notepad",
        )

    def test_clarification_outcome_returns_a_question_without_preparing_actions(self):
        broker = WindowsActionBroker.__new__(WindowsActionBroker)
        broker._policy = Mock(emergency_stopped=False, _pending={})
        broker._task_step_kinds = {}
        broker._load_action_state_strict = lambda _conversation_id: {}
        broker._save_action_state = lambda _conversation_id, _updates: True
        planner = Mock()
        planner.interpret.return_value = InterpretedRequest(
            "clarification", (), "Which folder location should I use?"
        )
        ollama = Mock(_client=Mock())
        with patch("vice.supplied_ui.vice_backend.load_config", return_value={}), \
             patch("vice.local_intents.resolve_local_query", return_value=None), \
             patch("vice.natural_reminders.is_reminder_request", return_value=False), \
             patch("vice.task_planner.looks_like_action_request", return_value=True), \
             patch("vice.task_planner.resolve_explicit_app_launch", return_value=None), \
             patch("vice.task_planner.resolve_explicit_app_launch_result", return_value=None), \
             patch("vice.task_planner.resolve_action_reference", side_effect=lambda request, *_args, **_kwargs: (request, False)), \
             patch("vice.supplied_ui.vice_backend.discover_canonical_apps", return_value=[]), \
             patch("vice.task_planner.NaturalLanguageTaskPlanner", return_value=planner), \
             patch.object(broker, "prepare_task_plan") as prepare:
            reply, note = broker.process_request(
                "create folder Projects", ollama, [], conversation_id="12", mode="auto",
            )
        self.assertEqual(reply, "Which folder location should I use?")
        self.assertEqual(note, "CLARIFICATION_REQUIRED")
        prepare.assert_not_called()
        ollama.respond.assert_not_called()

    def test_wireless_read_only_plan_uses_policy_proposal_without_mutating_state(self):
        prepared = self.broker.prepare_task_plan((
            TaskStep("wifi_status", "current Wi-Fi status"),
        ))
        self.assertEqual(len(prepared), 1)
        proposal = self.broker._policy._pending[prepared[0]["action_id"]]
        self.assertEqual(proposal.operation, "wifi_status")
        self.assertEqual(proposal.target, "current Wi-Fi status")

    def test_wireless_state_change_plan_revalidates_profile_and_remains_approval_gated(self):
        with patch("vice.wireless_controls.wifi_profiles", return_value=["Home WiFi"]):
            prepared = self.broker.prepare_task_plan((
                TaskStep("wifi_connect_saved_profile", "Home WiFi"),
            ))
        self.assertEqual(len(prepared), 1)
        proposal = self.broker._policy._pending[prepared[0]["action_id"]]
        self.assertEqual(proposal.operation, "wifi_connect_saved_profile")
        self.assertEqual(proposal.parameters, ("",))
        from vice.permission_policy import requires_confirmation_for_request
        self.assertTrue(requires_confirmation_for_request(
            "connect to Home WiFi", "wifi_connect_saved_profile", "Home WiFi"
        ))


if __name__ == "__main__":
    unittest.main()
