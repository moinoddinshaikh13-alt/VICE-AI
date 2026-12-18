import unittest

from vice.workflow_recovery import assess_workflow_recovery


class WorkflowRecoveryTests(unittest.TestCase):
    def task(self, status="needs_attention", steps=None):
        return {"id": 7, "status": status, "steps": steps or []}

    def test_completed_steps_are_never_marked_for_replay(self):
        result = assess_workflow_recovery(self.task(steps=[
            {"id": 1, "operation": "open_app", "target": "notepad", "status": "completed"},
        ]))
        self.assertEqual(result["completed"][0]["id"], 1)
        self.assertFalse(result["automatic_retry_allowed"])

    def test_approved_or_proposed_step_is_treated_as_uncertain(self):
        result = assess_workflow_recovery(self.task(steps=[
            {"id": 1, "operation": "copy_file", "target": "report.docx", "status": "approved"},
        ]))
        self.assertEqual(result["disposition"], "inspect_before_retry")
        self.assertEqual(result["uncertain"][0]["status"], "approved")

    def test_failed_step_requires_a_fresh_request_not_automatic_retry(self):
        result = assess_workflow_recovery(self.task(steps=[
            {"id": 1, "operation": "move_file", "target": "a.txt", "status": "failed"},
        ]))
        self.assertEqual(result["disposition"], "fresh_request_required")
        self.assertEqual(len(result["failed"]), 1)
        self.assertFalse(result["automatic_retry_allowed"])

    def test_unknown_step_status_fails_safe(self):
    def test_verification_uncertain_step_requires_inspection_before_retry(self):
        result = assess_workflow_recovery(self.task(steps=[
            {"id": 1, "operation": "open_app", "target": "notepad", "status": "uncertain"},
        ]))
        self.assertEqual(result["disposition"], "inspect_before_retry")
        self.assertEqual(result["uncertain"][0]["status"], "uncertain")
        self.assertFalse(result["automatic_retry_allowed"])

        result = assess_workflow_recovery(self.task(steps=[
            {"id": 1, "operation": "open_app", "target": "calculator", "status": "new_status"},
        ]))
        self.assertEqual(result["disposition"], "inspect_before_retry")
        self.assertEqual(len(result["unknown"]), 1)

    def test_completed_workflow_is_reported_as_completed(self):
        result = assess_workflow_recovery(self.task(status="completed"))
        self.assertEqual(result["disposition"], "already_completed")

    def test_malformed_workflow_is_rejected(self):
        with self.assertRaises(ValueError):
            assess_workflow_recovery({"steps": []})
        with self.assertRaises(ValueError):
            assess_workflow_recovery(self.task(steps=["bad-step"]))


if __name__ == "__main__":
    unittest.main()
