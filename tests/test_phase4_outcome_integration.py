import unittest

from vice.action_outcome import ActionOutcomeStatus
from vice.agent import ActionExecutionResult
from vice.request_outcome import RequestOutcome


class PhaseFourOutcomeIntegrationTests(unittest.TestCase):
    def test_request_classification_maps_to_action_lifecycle_without_changing_legacy_tuple(self):
        cases = (
            (RequestOutcome("action_plan", "Approval required.", "TASK_PLAN:[...]"), ActionOutcomeStatus.PENDING_APPROVAL),
            (RequestOutcome("unsupported_capability", "Not supported.", "Unknown command"), ActionOutcomeStatus.NOT_SUPPORTED),
            (RequestOutcome("policy_blocked", "Blocked.", "Action not executed"), ActionOutcomeStatus.FAILED),
            (RequestOutcome("unavailable_service", "Service offline.", "Unavailable"), ActionOutcomeStatus.FAILED),
            (RequestOutcome("error", "Failed.", "REQUEST_ERROR"), ActionOutcomeStatus.FAILED),
            (RequestOutcome("chat", "Hello."), None),
            (RequestOutcome("answer", "Volume is 40%."), None),
        )
        for outcome, expected in cases:
            with self.subTest(kind=outcome.kind):
                self.assertEqual(outcome.action_status, expected)
                self.assertEqual(len(outcome), 2)

    def test_execution_status_maps_only_verified_postconditions_to_success(self):
        verified = ActionExecutionResult(ActionExecutionResult.COMPLETED_VERIFIED, "Done and checked.")
        unverified = ActionExecutionResult(ActionExecutionResult.ACCEPTED_UNVERIFIED, "Accepted, not checked.")
        self.assertEqual(verified.outcome_status, ActionOutcomeStatus.VERIFIED_SUCCESS)
        self.assertEqual(unverified.outcome_status, ActionOutcomeStatus.UNVERIFIED)
        self.assertTrue(verified.verified)
        self.assertFalse(unverified.verified)

    def test_postcondition_verification_error_surfaces_as_unverified_not_success(self):
        class ActionVerificationError(RuntimeError):
            pass
        outcome = RequestOutcome.from_exception(ActionVerificationError("Action could not be verified."))
        self.assertEqual(outcome.action_status, ActionOutcomeStatus.UNVERIFIED)
        self.assertEqual(outcome.kind, "error")

    def test_ui_surfaces_canonical_lifecycle_states(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        for state in ("COMPLETED_VERIFIED", "ACCEPTED_UNVERIFIED", "FAILED", "CANCELLED", "PENDING_APPROVAL", "AMBIGUOUS", "UNSUPPORTED"):
            with self.subTest(state=state):
                self.assertIn(f'"{state}":', source)
        self.assertIn('action_status = getattr(outcome, "action_status", None)', source)

    def test_plain_or_missing_executor_result_cannot_be_promoted_to_verified_success(self):
        self.assertEqual(
            ActionOutcomeStatus.UNVERIFIED,
            __import__("vice.action_outcome", fromlist=["ActionOutcome"]).ActionOutcome
                .from_execution_result("Windows accepted request without verification").status,
        )


    def test_all_seven_action_lifecycle_states_reach_the_ui_with_canonical_values(self):
        cases = (
            (RequestOutcome("action_plan", "Approval required.", "TASK_PLAN:[...]"), ActionOutcomeStatus.PENDING_APPROVAL),
            (RequestOutcome("unsupported_capability", "Not supported.", "Unknown command"), ActionOutcomeStatus.UNSUPPORTED),
            (RequestOutcome("policy_blocked", "Blocked.", "Action not executed"), ActionOutcomeStatus.FAILED),
            (RequestOutcome("unavailable_service", "Offline.", "Unavailable"), ActionOutcomeStatus.FAILED),
            (RequestOutcome("cancelled", "Cancelled.", "TASK_CANCELLED"), ActionOutcomeStatus.CANCELLED),
            (RequestOutcome("clarification", "Choose one.", "Ambiguous target", reason_code="ambiguous_target"), ActionOutcomeStatus.AMBIGUOUS),
            (RequestOutcome("error", "Not verified.", "REQUEST_UNVERIFIED", reason_code="action_unverified"), ActionOutcomeStatus.ACCEPTED_UNVERIFIED),
        )
        for outcome, expected in cases:
            with self.subTest(kind=outcome.kind, expected=expected.value):
                self.assertIs(outcome.action_status, expected)

    def test_ui_lifecycle_labels_use_canonical_enum_values(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        for state in (
            "COMPLETED_VERIFIED", "ACCEPTED_UNVERIFIED", "FAILED", "CANCELLED",
            "PENDING_APPROVAL", "AMBIGUOUS", "UNSUPPORTED",
        ):
            with self.subTest(state=state):
                self.assertIn(f'"{state}":', source)


    def test_chat_voice_and_worker_failure_handlers_apply_shared_outcome_status(self):
        import ast
        from pathlib import Path
        source_path = Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py"
        tree = ast.parse(source_path.read_text(encoding="utf-8"))
        functions = {
            node.name: node for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        for name in ("_finish_chat_request", "_finish_voice_request", "_handle_request_worker_failure"):
            with self.subTest(handler=name):
                self.assertIn(name, functions)
                calls = [
                    node for node in ast.walk(functions[name])
                    if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "_apply_request_outcome_status"
                ]
                self.assertTrue(calls, f"{name} must apply the shared seven-state outcome status")


    def test_all_seven_lifecycle_statuses_render_the_exact_user_facing_message(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from vice.supplied_ui.main_window import ViceMainWindow

        expected = {
            ActionOutcomeStatus.COMPLETED_VERIFIED: "Action completed and its result was verified.",
            ActionOutcomeStatus.ACCEPTED_UNVERIFIED: "The action may have run, but its result is not verified.",
            ActionOutcomeStatus.FAILED: "The action did not complete successfully.",
            ActionOutcomeStatus.CANCELLED: "The action was cancelled; no further steps were run.",
            ActionOutcomeStatus.PENDING_APPROVAL: "Action prepared; awaiting approval.",
            ActionOutcomeStatus.AMBIGUOUS: "VICE found multiple possible targets; choose the exact one.",
            ActionOutcomeStatus.UNSUPPORTED: "This operation is not supported by VICE.",
        }
        for status, message in expected.items():
            with self.subTest(status=status.value):
                status_bar = Mock()
                instance = SimpleNamespace(statusBar=lambda: status_bar)
                outcome = SimpleNamespace(kind="action", action_status=status)
                ViceMainWindow._apply_request_outcome_status(instance, outcome)
                status_bar.showMessage.assert_called_once_with(message, 5000)


    def test_chat_and_voice_completion_handlers_apply_each_lifecycle_message(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from vice.supplied_ui.main_window import ViceMainWindow

        expected = {
            ActionOutcomeStatus.COMPLETED_VERIFIED: "Action completed and its result was verified.",
            ActionOutcomeStatus.ACCEPTED_UNVERIFIED: "The action may have run, but its result is not verified.",
            ActionOutcomeStatus.FAILED: "The action did not complete successfully.",
            ActionOutcomeStatus.CANCELLED: "The action was cancelled; no further steps were run.",
            ActionOutcomeStatus.PENDING_APPROVAL: "Action prepared; awaiting approval.",
            ActionOutcomeStatus.AMBIGUOUS: "VICE found multiple possible targets; choose the exact one.",
            ActionOutcomeStatus.UNSUPPORTED: "This operation is not supported by VICE.",
        }

        def make_window():
            status_bar = Mock()
            return SimpleNamespace(
                statusBar=lambda: status_bar,
                _apply_request_outcome_status=lambda value: ViceMainWindow._apply_request_outcome_status(
                    SimpleNamespace(statusBar=lambda: status_bar), value
                ),
                _set_generation_controls=Mock(),
                _on_chat_reply=Mock(),
                _on_voice_done=Mock(),
                _decode_self_interface_action_note=Mock(return_value=None),
            ), status_bar

        for status, message in expected.items():
            outcome = SimpleNamespace(kind="action", action_status=status)
            with self.subTest(surface="chat", status=status.value):
                window, status_bar = make_window()
                ViceMainWindow._finish_chat_request(window, {}, "reply", outcome=outcome)
                status_bar.showMessage.assert_called_once_with(message, 5000)
                window._on_chat_reply.assert_called_once()
            with self.subTest(surface="voice", status=status.value):
                window, status_bar = make_window()
                ViceMainWindow._finish_voice_request(window, "prompt", "reply", "", outcome=outcome)
                status_bar.showMessage.assert_called_once_with(message, 5000)
                window._on_voice_done.assert_called_once()


    def test_worker_failure_handler_preserves_lifecycle_status_for_chat_and_voice(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from vice.supplied_ui.main_window import ViceMainWindow

        expected = {
            ActionOutcomeStatus.COMPLETED_VERIFIED: "Action completed and its result was verified.",
            ActionOutcomeStatus.ACCEPTED_UNVERIFIED: "The action may have run, but its result is not verified.",
            ActionOutcomeStatus.FAILED: "The action did not complete successfully.",
            ActionOutcomeStatus.CANCELLED: "The action was cancelled; no further steps were run.",
            ActionOutcomeStatus.PENDING_APPROVAL: "Action prepared; awaiting approval.",
            ActionOutcomeStatus.AMBIGUOUS: "VICE found multiple possible targets; choose the exact one.",
            ActionOutcomeStatus.UNSUPPORTED: "This operation is not supported by VICE.",
        }

        for status, message in expected.items():
            for surface in ("chat", "voice"):
                with self.subTest(status=status.value, surface=surface):
                    status_bar = Mock()
                    window = SimpleNamespace(
                        statusBar=lambda: status_bar,
                        _apply_request_outcome_status=lambda value: ViceMainWindow._apply_request_outcome_status(
                            SimpleNamespace(statusBar=lambda: status_bar), value
                        ),
                        _request_generation=7,
                        _set_generation_controls=Mock(),
                        _on_voice_error=Mock(),
                        _active_stream_label=None,
                        chat_stream_lay=object(),
                        _add_bubble=Mock(),
                        _notify_event=Mock(),
                        _record_request_action_result=Mock(),
                    )
                    outcome = SimpleNamespace(kind="error", action_status=status)
                    ViceMainWindow._handle_request_worker_failure(
                        window, {}, surface, 7, "worker failed", outcome=outcome
                    )
                    status_bar.showMessage.assert_called_once_with(message, 5000)
                    if surface == "voice":
                        window._on_voice_error.assert_called_once()
                    else:
                        window._add_bubble.assert_called_once()


    def test_stale_worker_failure_does_not_overwrite_current_request_status(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        from vice.supplied_ui.main_window import ViceMainWindow

        apply_status = Mock()
        record_result = Mock()
        window = SimpleNamespace(
            _request_generation=8,
            _apply_request_outcome_status=apply_status,
            _record_request_action_result=record_result,
        )
        stale_outcome = SimpleNamespace(
            kind="error", action_status=ActionOutcomeStatus.FAILED
        )

        ViceMainWindow._handle_request_worker_failure(
            window, {"id": "chat-1"}, "chat", 7,
            "late worker failure", outcome=stale_outcome,
        )

        apply_status.assert_not_called()
        record_result.assert_called_once_with(
            {"id": "chat-1"}, "chat",
            "This request was cancelled by Emergency Stop. No action was taken.",
        )


if __name__ == "__main__":
    unittest.main()
