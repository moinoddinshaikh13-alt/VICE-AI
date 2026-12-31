import unittest

from vice.action_feedback import (
    build_action_failure, build_action_outcome, build_task_plan_outcome,
    safe_user_error, wants_detailed_response, build_voice_response,
)


class ActionFeedbackTests(unittest.TestCase):
    def test_reason_codes_produce_consistent_actionable_messages(self):
        cases = {
            "emergency_stop": "Press Resume",
            "target_not_found": "exact displayed name",
            "policy_blocked": "safety policy",
            "execution_failed": "Completion has not been confirmed",
            "unsupported": "not currently supported",
        }
        for code, expected in cases.items():
            with self.subTest(code=code):
                message = build_action_failure(code)
                self.assertIn(expected, message)

    def test_confirmation_required_has_explicit_approval_guidance(self):
        message = build_action_failure("confirmation_required")
        self.assertIn("explicit confirmation", message)
        self.assertIn("approve the action", message)

    def test_workflow_failure_has_workflow_specific_guidance(self):
        message = build_action_failure("workflow_failed")
        self.assertIn("workflow operation", message)
        self.assertIn("scheduler status", message)
        self.assertNotIn("approved action", message)

    def test_summary_failure_has_summary_specific_guidance(self):
        message = build_action_failure("summary_failed")
        self.assertIn("conversation summary", message)
        self.assertIn("existing conversation history is unchanged", message)
        self.assertNotIn("approved action", message)

    def test_failure_message_keeps_safe_detail_and_hides_diagnostic_detail(self):
        message = build_action_failure(
            "preparation_failed",
            detail="The requested application name is ambiguous.",
            diagnostic_detail="ValueError: ambiguous application",
            suggestion="Name the exact application.",
        )
        self.assertIn("The requested application name is ambiguous.", message)
        self.assertNotIn("ValueError", message)
        self.assertTrue(message.endswith("Name the exact application."))

    def test_unknown_reason_code_falls_back_to_non_success_message(self):
        message = build_action_failure("unknown-code")
        self.assertIn("could not complete", message.casefold())
        self.assertNotIn("completed successfully", message.casefold())

    def test_app_launch_progress_is_concise_and_uses_the_requested_target(self):
        from vice.action_feedback import build_action_progress
        message = build_action_progress("APP_LAUNCH:Notepad", user_request="Open Notepad")
        self.assertEqual(message, "Opening Notepad.")
        self.assertNotIn("inventory", message.casefold())
        self.assertNotIn("approval", message.casefold())

    def test_identity_bound_app_launch_note_keeps_user_facing_name_only(self):
        from vice.action_feedback import _app_launch_details, build_action_progress
        identity = "a" * 64
        note = f"APP_LAUNCH:{identity}:Notepad"
        self.assertEqual(_app_launch_details(note), ("Notepad", identity))
        self.assertEqual(build_action_progress(note), "Opening Notepad.")
        self.assertEqual(
            build_voice_response(
                "Internal app inventory detail.",
                action_note=note,
                user_request="open Notepad",
            ),
            "Opening Notepad.",
        )

    def test_task_plan_progress_describes_one_and_multiple_steps_in_order(self):
        import json
        from vice.action_feedback import build_action_progress
        one = [{"operation": "open_app", "target": "Notepad", "action_id": "secret"}]
        self.assertEqual(build_action_progress("TASK_PLAN:" + json.dumps(one)), "I'll open Notepad.")
        two = [
            {"operation": "open_app", "target": "Notepad"},
            {"operation": "minimize_window", "target": "VICE"},
        ]
        self.assertEqual(
            build_action_progress("TASK_PLAN:" + json.dumps(two)),
            "I'll open Notepad and then minimize VICE.",
        )
        self.assertNotIn("secret", build_action_progress("TASK_PLAN:" + json.dumps(one)))

    def test_task_plan_progress_hides_internal_ids_and_falls_back_safely(self):
        import json
        from vice.action_feedback import build_action_progress
        plan = [{"operation": "unknown_internal_operation", "target": "private"}]
        message = build_action_progress("TASK_PLAN:" + json.dumps(plan))
        self.assertEqual(message, "I have the requested steps ready for review.")
        self.assertNotIn("unknown_internal_operation", message)
        self.assertNotIn("private", message)

    def test_verified_routine_plan_result_is_summarized(self):
        from vice.action_feedback import build_task_plan_outcome
        plan = [{"operation": "open_app", "target": "Notepad"}]
        self.assertEqual(
            build_task_plan_outcome(plan, "\x1eVICE_STEP_1\x1eProcess started and window verified."),
            "Done — opened Notepad.",
        )

    def test_failed_plan_result_is_summarized_without_executor_details(self):
        plan = [{"operation": "open_app", "target": "Notepad"}]
        failure = build_action_failure(
            "execution_failed",
            detail="Plan step 1 could not be completed.",
            diagnostic_detail="RuntimeError: private executor failure",
        )
        message = build_task_plan_outcome(plan, failure)
        self.assertIn("couldn't open Notepad", message)
        self.assertNotIn("RuntimeError", message)
        self.assertNotIn("private executor", message)

    def test_data_bearing_plan_result_is_preserved_without_step_log_prefix(self):
        read_plan = [{"operation": "read_file", "target": "notes.txt"}]
        message = build_task_plan_outcome(read_plan, "\x1eVICE_STEP_1\x1e# Notes\nThe actual requested content.")
        self.assertIn("# Notes", message)
        self.assertIn("The actual requested content.", message)
        self.assertNotIn("Step 1:", message)

    def test_content_containing_step_like_text_is_not_misparsed(self):
        plan = [{"operation": "read_file", "target": "notes.txt"}]
        raw = "\x1eVICE_STEP_1\x1eThe note contains this literal line:\nStep 2: this is file content, not another action."
        message = build_task_plan_outcome(plan, raw)
        self.assertIn("Step 2: this is file content", message)
        self.assertEqual(message.count("1. Read notes.txt."), 1)

    def test_partial_plan_failure_reports_completed_and_stopped_steps(self):
        plan = [
            {"operation": "open_app", "target": "Notepad"},
            {"operation": "minimize_window", "target": "VICE"},
            {"operation": "open_app", "target": "Calculator"},
        ]
        raw = "\x1eVICE_STEP_1\x1eProcess started and window verified.\n\n" + build_action_failure(
            "execution_failed",
            detail="Plan step 2 could not be completed.",
            diagnostic_detail="RuntimeError: private failure",
        )
        message = build_task_plan_outcome(plan, raw)
        self.assertIn("Completed 1 of 3 steps", message)
        self.assertIn("couldn't minimize VICE", message)
        self.assertIn("remaining steps were not run", message)
        self.assertNotIn("RuntimeError", message)

    def test_emergency_stop_summary_does_not_expose_raw_steps(self):
        plan = [
            {"operation": "open_app", "target": "Notepad"},
            {"operation": "open_app", "target": "Calculator"},
        ]
        raw = "\x1eVICE_STEP_1\x1eProcess started and window verified.\n\nEmergency Stop activated. Remaining steps were not executed."
        message = build_task_plan_outcome(plan, raw)
        self.assertIn("Stopped after 1 of 2 steps", message)
        self.assertNotIn("Process started", message)

    def test_explicit_detail_request_preserves_safe_step_details(self):
        plan = [{"operation": "minimize_window", "target": "VICE"}]
        raw = "\x1eVICE_STEP_1\x1eThe VICE window is now minimized."
        message = build_task_plan_outcome(plan, raw, user_request="Explain what happened step by step.")
        self.assertIn("minimized", message)
        self.assertIn("The VICE window is now minimized.", message)

    def test_detailed_partial_failure_names_the_failed_action(self):
        plan = [
            {"operation": "open_app", "target": "Notepad"},
            {"operation": "minimize_window", "target": "VICE"},
        ]
        raw = "\x1eVICE_STEP_1\x1eNotepad is open.\n\n" + build_action_failure(
            "execution_failed",
            detail="Plan step 2 could not be completed.",
            diagnostic_detail="RuntimeError: private detail",
        )
        message = build_task_plan_outcome(plan, raw, user_request="Explain what happened in detail.")
        self.assertIn("couldn't minimize VICE", message)
        self.assertNotIn("RuntimeError", message)

    def test_single_action_outcome_requires_verification(self):
        success = build_action_outcome("open_app", "Notepad", success=True, verified=True)
        self.assertEqual(success, "Done — opened Notepad.")
        unverified = build_action_outcome("open_app", "Notepad", success=True, verified=False)
        self.assertIn("couldn't verify", unverified)
        self.assertNotIn("Done", unverified)

    def test_detailed_intent_and_safe_error_filtering(self):
        self.assertTrue(wants_detailed_response("Explain what happened step by step."))
        self.assertFalse(wants_detailed_response("Open Notepad."))
        self.assertNotIn("ValueError", safe_user_error("ValueError: private traceback detail"))
        self.assertEqual(
            safe_user_error("Execution failed for proposal_id=private-action-123"),
            "I couldn't complete that request. Please try again.",
        )
        self.assertEqual(
            safe_user_error("Ollama is unavailable. Technical detail: ConnectionError: refused"),
            "VICE couldn't reach the local AI service. Check that Ollama is running and try again.",
        )

    def test_suppressed_exception_details_never_enter_voice_logs(self):
        import logging
        from unittest.mock import patch

        secret = "provider-token-DO-NOT-LOG"
        with self.assertLogs("vice.action_feedback", level="DEBUG") as captured:
            result = safe_user_error(
                f"RuntimeError: private detail; Authorization: Bearer {secret}"
            )
            safe_user_error(
                f"Request failed. Technical detail: ConnectionError: {secret}"
            )
            build_action_failure(
                "execution_failed",
                detail=f"Database failed at C:\\Users\\Private\\vice.db; token={secret}",
                diagnostic_detail=secret,
            )
        self.assertEqual(result, "I couldn't complete that request. Please try again.")
        rendered = "\\n".join(captured.output)
        self.assertNotIn(secret, rendered)
        self.assertNotIn("Authorization", rendered)
        self.assertNotIn("C:\\Users\\Private", rendered)
        self.assertNotIn("vice.db", rendered)

        with patch(
            "vice.permission_policy.requires_confirmation_for_request",
            side_effect=RuntimeError(secret),
        ), self.assertLogs("vice.action_feedback", level="WARNING") as policy_logs:
            response = build_voice_response(
                "Opening Notepad.",
                action_note="APP_LAUNCH:Notepad",
                user_request="How do I open Notepad?",
            )
        self.assertIn("confirmation", response)
        self.assertNotIn(secret, "\\n".join(policy_logs.output))

    def test_voice_response_uses_shared_concise_app_launch_progress(self):
        result = build_voice_response(
            "Internal inventory scan and executor details.",
            action_note="APP_LAUNCH:Notepad",
            user_request="Open Notepad",
        )
        self.assertEqual(result, "Opening Notepad.")
        self.assertNotIn("inventory", result.casefold())

    def test_voice_response_describes_explicit_low_risk_close_without_approval(self):
        import json
        plan = [
            {"operation": "window_action", "action": "close", "target": "Chrome", "action_id": "private-1"},
            {"operation": "window_action", "action": "minimize", "target": "VICE", "action_id": "private-2"},
        ]
        result = build_voice_response(
            "Raw executor trace.",
            action_note="TASK_PLAN:" + json.dumps(plan),
            user_request="close Chrome then minimize VICE",
        )
        self.assertEqual(
            result,
            "I'll close Chrome and then minimize VICE.",
        )
        self.assertNotIn("private-", result)
        self.assertNotIn("executor", result.casefold())

    def test_voice_response_summarizes_explicit_low_risk_window_plan(self):
        import json
        plan = [
            {"operation": "window_action", "action": "minimize", "target": "Chrome", "action_id": "private-1"},
            {"operation": "window_action", "action": "restore", "target": "VICE", "action_id": "private-2"},
        ]
        result = build_voice_response(
            "Raw executor trace.",
            action_note="TASK_PLAN:" + json.dumps(plan),
            user_request="minimize Chrome then restore VICE",
        )
        self.assertEqual(result, "I'll minimize Chrome and then restore VICE.")
        self.assertNotIn("private-", result)


    def test_voice_response_still_requires_approval_for_sensitive_plan_steps(self):
        import json
        plan = [{
            "operation": "send_email",
            "target": "recipient@example.com",
            "preview": "Send email to recipient@example.com",
            "action_id": "private-sensitive",
        }]
        result = build_voice_response(
            "Raw executor trace.",
            action_note="TASK_PLAN:" + json.dumps(plan),
            user_request="send an email to recipient@example.com",
        )
        self.assertIn("needs your approval", result)
        self.assertNotIn("private-sensitive", result)


    def test_voice_response_does_not_claim_approval_for_safe_local_desktop_input(self):
        import json
        plan = [{
            "operation": "desktop_type_text",
            "target": "Untitled - Notepad",
            "input_text": "hello",
            "preview": "Type text into Notepad",
        }]
        result = build_voice_response(
            "Raw executor trace.",
            action_note="TASK_PLAN:" + json.dumps(plan),
            user_request="type hello into Notepad",
        )
        self.assertNotIn("needs your approval", result)
        self.assertIn("Notepad", result)

    def test_voice_response_still_flags_sensitive_desktop_input(self):
        import json
        plan = [{
            "operation": "desktop_type_text",
            "target": "Google Chrome",
            "input_text": "hello",
            "preview": "Type text into Chrome",
        }]
        result = build_voice_response(
            "Raw executor trace.",
            action_note="TASK_PLAN:" + json.dumps(plan),
            user_request="type hello into Chrome",
        )
        self.assertIn("needs your approval", result)

    def test_voice_response_preserves_verified_outcomes_and_requested_detail(self):
        detail = "Done — opened Notepad.\n\nThe window was verified."
        self.assertEqual(build_voice_response(detail), detail)

    def test_voice_response_preserves_approval_and_ambiguous_target_explanations(self):
        approval = build_action_failure("confirmation_required")
        ambiguous = build_action_failure(
            "target_not_found",
            detail="The requested application name is ambiguous.",
            suggestion="Name the exact application.",
        )
        self.assertIn("explicit confirmation", build_voice_response(approval))
        self.assertIn("ambiguous", build_voice_response(ambiguous).casefold())
        self.assertIn("Name the exact application.", build_voice_response(ambiguous))

    def test_voice_response_preserves_partial_and_failed_task_outcomes(self):
        partial = "Completed 1 of 3 steps. I couldn't minimize VICE; the remaining steps were not run."
        failed = build_action_failure(
            "execution_failed",
            detail="The application could not be opened.",
            diagnostic_detail="RuntimeError: private executor failure",
        )
        self.assertEqual(build_voice_response(partial), partial)
        spoken_failure = build_voice_response(failed)
        self.assertIn("could not complete", spoken_failure.casefold())
        self.assertNotIn("RuntimeError", spoken_failure)

    def test_voice_response_suppresses_raw_executor_records_and_diagnostics(self):
        self.assertEqual(
            build_voice_response("\x1eVICE_STEP_1\x1eprivate executor log"),
            "",
        )
        # The marker is a control character that str.strip() treats as
        # whitespace; leading whitespace must not expose the record either.
        self.assertEqual(
            build_voice_response(" \t\x1eVICE_STEP_1\x1eprivate executor log"),
            "",
        )
        diagnostic = build_voice_response("RuntimeError: private traceback detail")
        self.assertNotIn("RuntimeError", diagnostic)
        self.assertNotIn("private traceback", diagnostic)

    def test_voice_response_preserves_task_plan_approval_prompts(self):
        import json
        plan = [
            {
                "operation": "recycle_file",
                "target": "old.zip",
                "preview": "Move old.zip to the Recycle Bin",
                "action_id": "private-approval-id",
            }
        ]
        result = build_voice_response(
            "I'll handle that now.",
            action_note="TASK_PLAN:" + json.dumps(plan),
            user_request="Move old.zip to the Recycle Bin",
        )
        self.assertIn("needs your approval", result)
        self.assertIn("Move old.zip to the Recycle Bin", result)
        self.assertNotIn("private-approval-id", result)

    def test_voice_response_summarizes_explicit_low_risk_plan_without_review_prompt(self):
        import json
        plan = [{"operation": "open_app", "target": "Notepad", "action_id": "private-id"}]
        result = build_voice_response(
            "Opening Notepad.",
            action_note="TASK_PLAN:" + json.dumps(plan),
            user_request="open Notepad",
        )
        self.assertEqual(result, "I'll open Notepad.")

    def test_voice_response_speaks_launch_confirmation_when_policy_requires_it(self):
        result = build_voice_response(
            "Opening Notepad.",
            action_note="APP_LAUNCH:Notepad",
            user_request="How do I open Notepad?",
        )
        self.assertIn("needs your approval", result)
        self.assertIn("Notepad", result)

    def test_voice_response_does_not_speak_empty_content_or_internal_action_notes(self):
        self.assertEqual(build_voice_response(""), "")
        self.assertEqual(
            build_voice_response(
                "The requested result is ready.",
                action_note="INTERNAL_ROUTE:secret-action-id",
            ),
            "The requested result is ready.",
        )

    def test_supplied_ui_automatic_speech_uses_the_policy_controlled_adapter(self):
        from pathlib import Path
        source = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "main_window.py"
        ).read_text(encoding="utf-8")
        self.assertIn("self.tts.speak_response(", source)
        self.assertIn("self.tts.speech_error.connect(self._on_tts_error)", source)
        self.assertIn("def _on_tts_error(", source)
        self.assertNotIn("self.tts.speak(reply", source)
        self.assertNotIn("self.tts.speak(value", source)


    def test_voice_plan_uses_verified_resolved_request_for_policy_check(self):
        import json
        routine_plan = [{
            "operation": "window_action", "target": "Untitled - Notepad",
            "action": "close", "authorization_request": "close Untitled - Notepad",
        }]
        response = build_voice_response(
            "Prepared.", action_note="TASK_PLAN:" + json.dumps(routine_plan),
            user_request="close it",
        )
        self.assertEqual(response, "I'll close Untitled - Notepad.")

    def test_resolved_request_does_not_authorize_a_different_model_suggested_target(self):
        import json
        unrelated_plan = [{
            "operation": "window_action", "target": "Calculator",
            "action": "close", "authorization_request": "close Untitled - Notepad",
        }]
        response = build_voice_response(
            "Prepared.", action_note="TASK_PLAN:" + json.dumps(unrelated_plan),
            user_request="close it",
        )
        self.assertIn("needs your approval", response)
        self.assertIn("Calculator", response)


    def test_unverified_plan_step_never_becomes_a_success_claim(self):
        from vice.action_feedback import build_task_plan_outcome
        plan = [{"operation": "open_app", "target": "Notepad"}]
        raw = "\x1eVICE_STEP_1\x1eApplication process started, but the matching window was not verified."
        message = build_task_plan_outcome(plan, raw)
        self.assertIn("could not verify", message.casefold())
        self.assertNotIn("Done", message)
        self.assertNotIn("opened Notepad", message)

    def test_detailed_unverified_plan_step_is_labelled_as_an_attempt(self):
        from vice.action_feedback import build_task_plan_outcome
        plan = [{"operation": "open_app", "target": "Notepad"}]
        raw = "\x1eVICE_STEP_1\x1eThe application may have launched, but its window is unverified."
        message = build_task_plan_outcome(
            plan, raw, user_request="Explain what happened in detail."
        )
        self.assertIn("Attempted to open Notepad", message)
        self.assertNotIn("Opened Notepad", message)


    def test_text_entry_without_readback_is_not_reported_as_completed(self):
        from vice.action_feedback import build_task_plan_outcome
        plan = [{"operation": "desktop_type_text", "target": "hello"}]
        raw = "\x1eVICE_STEP_1\x1eThe target application text was not independently read back."
        message = build_task_plan_outcome(plan, raw)
        self.assertIn("could not verify", message.casefold())
        self.assertNotIn("Done", message)

if __name__ == "__main__":
    unittest.main()
