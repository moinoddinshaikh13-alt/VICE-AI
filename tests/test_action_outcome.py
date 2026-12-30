import unittest
from dataclasses import FrozenInstanceError

from vice.action_outcome import ActionOutcome, ActionOutcomeStatus


class CanonicalActionOutcomeTests(unittest.TestCase):
    def test_all_seven_contract_states_are_distinct_and_stable(self):
        self.assertEqual(
            {item.value for item in ActionOutcomeStatus},
            {
                "COMPLETED_VERIFIED", "ACCEPTED_UNVERIFIED", "FAILED",
                "CANCELLED", "PENDING_APPROVAL", "AMBIGUOUS", "UNSUPPORTED",
            },
        )

    def test_legacy_status_names_remain_compatible_aliases(self):
        self.assertIs(ActionOutcomeStatus.VERIFIED_SUCCESS, ActionOutcomeStatus.COMPLETED_VERIFIED)
        self.assertIs(ActionOutcomeStatus.UNVERIFIED, ActionOutcomeStatus.ACCEPTED_UNVERIFIED)
        self.assertIs(ActionOutcomeStatus.NOT_SUPPORTED, ActionOutcomeStatus.UNSUPPORTED)

    def test_execution_result_maps_all_seven_lifecycle_statuses(self):
        cases = [
            ("completed_verified", ActionOutcomeStatus.COMPLETED_VERIFIED),
            ("accepted_unverified", ActionOutcomeStatus.ACCEPTED_UNVERIFIED),
            ("failed", ActionOutcomeStatus.FAILED),
            ("cancelled", ActionOutcomeStatus.CANCELLED),
            ("pending_approval", ActionOutcomeStatus.PENDING_APPROVAL),
            ("ambiguous", ActionOutcomeStatus.AMBIGUOUS),
            ("unsupported", ActionOutcomeStatus.UNSUPPORTED),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                result = type("Result", (), {"status": raw, "verified": False})()
                self.assertIs(ActionOutcome.from_execution_result(result).status, expected)

    def test_verified_and_unverified_execution_results_are_never_conflated(self):
        class Result:
            verified = True
            def __str__(self):
                return "File copied and hash verified."

        verified = ActionOutcome.from_execution_result(Result(), action_id="a1", operation="copy_file")
        self.assertEqual(verified.status, ActionOutcomeStatus.VERIFIED_SUCCESS)
        self.assertTrue(verified.verified)
        self.assertEqual(verified.action_id, "a1")
        self.assertEqual(verified.operation, "copy_file")

        class Unverified:
            verified = False
            def __str__(self):
                return "Window launch was accepted but not verified."

        pending = ActionOutcome.from_execution_result(Unverified())
        self.assertEqual(pending.status, ActionOutcomeStatus.UNVERIFIED)
        self.assertFalse(pending.verified)

    def test_pending_approval_is_not_success_or_failure(self):
        outcome = ActionOutcome.pending_approval("Approval is required.", action_id="a2", operation="recycle_file")
        self.assertEqual(outcome.status, ActionOutcomeStatus.PENDING_APPROVAL)
        self.assertFalse(outcome.verified)

    def test_failed_and_not_supported_are_explicit(self):
        failed = ActionOutcome.failed("The service timed out.", reason_code="timeout")
        unsupported = ActionOutcome.not_supported("This operation is not supported.", operation="pair_bluetooth")
        self.assertEqual(failed.status, ActionOutcomeStatus.FAILED)
        self.assertEqual(failed.reason_code, "timeout")
        self.assertEqual(unsupported.status, ActionOutcomeStatus.NOT_SUPPORTED)

    def test_outcome_is_immutable_and_diagnostic_fields_are_bounded(self):
        outcome = ActionOutcome.failed("Failed", reason_code="x" * 200)
        self.assertEqual(len(outcome.reason_code), 80)
        with self.assertRaises(FrozenInstanceError):
            outcome.message = "mutated"


if __name__ == "__main__":
    unittest.main()
