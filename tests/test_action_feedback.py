import unittest

from vice.action_feedback import build_action_failure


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

    def test_failure_message_includes_bounded_detail_and_custom_suggestion(self):
        message = build_action_failure(
            "preparation_failed",
            detail="ValueError: ambiguous application",
            suggestion="Name the exact application.",
        )
        self.assertIn("ValueError: ambiguous application", message)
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
            build_task_plan_outcome(plan, "Step 1: Process started and window verified."),
            "Done — opened Notepad.",
        )

    def test_failed_or_data_bearing_plan_result_is_preserved(self):
        from vice.action_feedback import build_task_plan_outcome
        plan = [{"operation": "open_app", "target": "Notepad"}]
        failure = "Step 1: The approved action could not complete. Remaining steps were rejected."
        self.assertIsNone(build_task_plan_outcome(plan, failure))
        read_plan = [{"operation": "read_file", "target": "notes.txt"}]
        self.assertIsNone(build_task_plan_outcome(read_plan, "Step 1: # Notes\nThe actual requested content."))


if __name__ == "__main__":
    unittest.main()
