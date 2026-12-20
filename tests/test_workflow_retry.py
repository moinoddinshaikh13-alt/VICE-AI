import unittest

from vice.workflow_retry import recovery_guidance


class WorkflowRetryGuidanceTests(unittest.TestCase):
    def test_read_only_operations_are_repeatable_only_on_fresh_request(self):
        for operation in ("search_files", "read_file", "read_public_webpage"):
            with self.subTest(operation=operation):
                result = recovery_guidance(operation)
                self.assertEqual(result["category"], "read_only_repeatable")
                self.assertFalse(result["automatic_retry_allowed"])
                self.assertFalse(result["requires_state_inspection"])
                self.assertTrue(result["requires_fresh_request"])

    def test_file_mutations_require_state_inspection(self):
        for operation in ("copy_file", "move_file", "rename_file", "create_folder", "recycle_file"):
            with self.subTest(operation=operation):
                result = recovery_guidance(operation)
                self.assertEqual(result["category"], "inspect_before_repeat")
                self.assertTrue(result["requires_state_inspection"])
                self.assertFalse(result["automatic_retry_allowed"])

    def test_system_state_changes_require_readback_before_repeat(self):
        for operation in ("system_volume", "system_brightness", "window_action"):
            with self.subTest(operation=operation):
                result = recovery_guidance(operation)
                self.assertTrue(result["requires_state_inspection"])
                self.assertFalse(result["automatic_retry_allowed"])

    def test_non_idempotent_actions_are_never_blindly_repeated(self):
        for operation in ("open_app", "open_url", "browser_click", "browser_type",
                          "browser_search", "desktop_type_text", "desktop_hotkey",
                          "ui_control_action", "ui_visual_click"):
            with self.subTest(operation=operation):
                result = recovery_guidance(operation)
                self.assertEqual(result["category"], "non_idempotent_manual_review")
                self.assertTrue(result["requires_state_inspection"])
                self.assertFalse(result["automatic_retry_allowed"])

    def test_unknown_or_malformed_operation_fails_closed(self):
        for operation in ("", None, "new_future_operation", "x" * 100):
            with self.subTest(operation=operation):
                result = recovery_guidance(operation)
                self.assertEqual(result["category"], "unknown_manual_review")
                self.assertTrue(result["requires_state_inspection"])
                self.assertFalse(result["automatic_retry_allowed"])


if __name__ == "__main__":
    unittest.main()
