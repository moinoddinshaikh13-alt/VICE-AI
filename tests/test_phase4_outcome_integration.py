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

    def test_plain_or_missing_executor_result_cannot_be_promoted_to_verified_success(self):
        self.assertEqual(
            ActionOutcomeStatus.UNVERIFIED,
            __import__("vice.action_outcome", fromlist=["ActionOutcome"]).ActionOutcome
                .from_execution_result("Windows accepted request without verification").status,
        )


if __name__ == "__main__":
    unittest.main()
