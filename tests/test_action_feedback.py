import re
import unittest
from pathlib import Path

from vice.action_feedback import _FAILURES, build_action_failure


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

    def test_all_literal_backend_failure_codes_have_shared_messages(self):
        source = (
            Path(__file__).resolve().parents[1]
            / "vice" / "supplied_ui" / "vice_backend.py"
        ).read_text(encoding="utf-8")
        used = set(re.findall(
            r"build_action_failure\(\s*['\"]([^'\"]+)['\"]",
            source,
        ))
        self.assertTrue(used)
        self.assertLessEqual(used, set(_FAILURES))

    def test_unknown_reason_code_falls_back_to_non_success_message(self):
        message = build_action_failure("unknown-code")
        self.assertIn("could not complete", message.casefold())
        self.assertNotIn("completed successfully", message.casefold())


if __name__ == "__main__":
    unittest.main()
