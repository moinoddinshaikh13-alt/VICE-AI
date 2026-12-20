import unittest
from types import SimpleNamespace
from unittest.mock import patch

from vice.agent import execute_approved
from vice.policy import PolicyBroker
from vice.task_planner import SUPPORTED


class UIAutomationApprovalIntegrationTests(unittest.TestCase):
    def test_inspection_is_a_supported_explicit_task_operation(self):
        self.assertIn("inspect_ui_controls", SUPPORTED)

    def test_semantic_control_actions_are_supported(self):
        self.assertIn("ui_control_action", SUPPORTED)

    def test_policy_binds_inspection_to_resolved_window_identity(self):
        identity = {"title": "Calculator", "hwnd": 100, "pid": 200}
        with patch("vice.system_controls.resolve_visible_window", return_value=identity), patch("vice.database.log_event"):
            proposal = PolicyBroker().propose_ui_inspection("Calculator")
        self.assertEqual(proposal.operation, "inspect_ui_controls")
        self.assertEqual(proposal.target, "Calculator")
        self.assertEqual(proposal.parameters, ("Calculator", "100", "200"))

    def test_executor_requests_read_only_inspection_for_bound_identity(self):
        proposal = SimpleNamespace(
            operation="inspect_ui_controls",
            target="Calculator",
            parameters=("Calculator", "100", "200"),
            action_id="ui-inspection-test",
        )
        result = {
            "window": {"title": "Calculator", "hwnd": 100, "pid": 200},
            "elements": [{"name": "Display", "control_type": "ControlType.Text", "depth": 1}],
            "count": 1,
            "truncated": False,
            "read_only": True,
        }
        with patch(
            "vice.ui_automation.inspect_foreground_controls", return_value=result
        ) as inspect, patch("vice.database.log_event") as log_event:
            actual = execute_approved(proposal)
        inspect.assert_called_once_with(100, 200, approved=True)
        log_event.assert_called_once()
        self.assertEqual(actual, result)
        self.assertTrue(actual["read_only"])

    def test_policy_binds_control_action_to_exact_window_and_selector(self):
        identity = {"title": "Calculator", "hwnd": 100, "pid": 200}
        selector = {"automation_id": "SaveButton", "control_type": "ControlType.Button", "name": "Save"}
        with patch("vice.system_controls.resolve_visible_window", return_value=identity), patch("vice.database.log_event"):
            proposal = PolicyBroker().propose_ui_control_action("Calculator", "invoke", selector)
        self.assertEqual(proposal.operation, "ui_control_action")
        self.assertEqual(proposal.target, "Calculator")
        self.assertEqual(proposal.parameters[:4], ("invoke", "Calculator", "100", "200"))
        import json
        self.assertEqual(json.loads(proposal.parameters[4]), selector)
        self.assertEqual(proposal.parameters[5], "")

    def test_policy_blocks_sensitive_text_entry(self):
        broker = PolicyBroker()
        with self.assertRaisesRegex(PermissionError, "sensitive field"):
            broker.propose_ui_control_action(
                "Calculator", "set_value",
                {"control_type": "ControlType.Edit", "automation_id": "PasswordBox", "name": "Password"},
                "not-a-real-secret",
            )
        with self.assertRaisesRegex(ValueError, "1–500"):
            broker.propose_ui_control_action(
                "Calculator", "set_value",
                {"control_type": "ControlType.Edit", "automation_id": "QueryBox", "name": "Query"},
                "",
            )

    def test_executor_rejects_mismatched_or_unbound_proposals(self):
        invalid = (
            SimpleNamespace(operation="inspect_ui_controls", target="Other",
                            parameters=("Calculator", "100", "200"), action_id="bad-1"),
            SimpleNamespace(operation="inspect_ui_controls", target="Calculator",
                            parameters=("Calculator", "100"), action_id="bad-2"),
        )
        for proposal in invalid:
            with self.subTest(proposal=proposal):
                with self.assertRaises(PermissionError):
                    execute_approved(proposal)


if __name__ == "__main__":
    unittest.main()
