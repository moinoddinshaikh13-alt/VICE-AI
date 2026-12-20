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

    def test_visual_ocr_click_is_supported_and_always_requires_approval(self):
        from vice.permission_policy import requires_confirmation, task_plan_requires_per_step_approval
        self.assertIn("ui_visual_click", SUPPORTED)
        self.assertTrue(requires_confirmation("ui_visual_click", explicitly_requested=True))
        self.assertTrue(task_plan_requires_per_step_approval(["ui_visual_click"]))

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
        self.assertEqual(proposal.parameters[6], "")

    def test_policy_binds_expected_postcondition_for_invoke(self):
        identity = {"title": "Calculator", "hwnd": 100, "pid": 200}
        selector = {"automation_id": "", "control_type": "ControlType.Button", "name": "Save"}
        with patch("vice.system_controls.resolve_visible_window", return_value=identity), patch("vice.database.log_event"):
            proposal = PolicyBroker().propose_ui_control_action(
                "Calculator", "invoke", selector, expected_text="Saved",
            )
        self.assertEqual(proposal.parameters[6], "Saved")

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

    def test_executor_routes_semantic_control_action_and_preserves_verified_status(self):
        proposal = SimpleNamespace(
            operation="ui_control_action",
            target="Calculator",
            parameters=(
                "toggle", "Calculator", "100", "200",
                '{"automation_id":"SyncToggle","control_type":"ControlType.CheckBox","name":"Sync"}', "", "",
            ),
            action_id="ui-action-verified",
        )
        with patch(
            "vice.ui_automation.act_on_foreground_control",
            return_value={"status": "completed_verified", "message": "Toggle verified."},
        ) as act, patch("vice.database.log_event") as log_event:
            result = execute_approved(proposal)
        act.assert_called_once_with(
            100, 200,
            {"automation_id": "SyncToggle", "control_type": "ControlType.CheckBox", "name": "Sync"},
            "toggle", "", "", approved=True, cancel_event=None,
        )
        self.assertTrue(result.verified)
        self.assertEqual(result.status, "completed_verified")
        log_event.assert_called_once()

    def test_executor_keeps_invoke_action_unverified(self):
        proposal = SimpleNamespace(
            operation="ui_control_action", target="Calculator",
            parameters=("invoke", "Calculator", "100", "200",
                        '{"control_type":"ControlType.Button","name":"Submit"}', "", ""),
            action_id="ui-action-unverified",
        )
        with patch(
            "vice.ui_automation.act_on_foreground_control",
            return_value={"status": "accepted_unverified", "message": "Invocation accepted."},
        ), patch("vice.database.log_event"):
            result = execute_approved(proposal)
        self.assertFalse(result.verified)
        self.assertEqual(result.status, "accepted_unverified")

    def test_executor_passes_expected_text_postcondition_to_uia(self):
        proposal = SimpleNamespace(
            operation="ui_control_action", target="Calculator",
            parameters=(
                "invoke", "Calculator", "100", "200",
                '{"control_type":"ControlType.Button","name":"Save"}', "", "Saved",
            ),
            action_id="ui-action-postcondition",
        )
        with patch(
            "vice.ui_automation.act_on_foreground_control",
            return_value={"status": "completed_verified", "message": "Expected text appeared."},
        ) as act, patch("vice.database.log_event"):
            result = execute_approved(proposal)
        act.assert_called_once_with(
            100, 200, {"control_type": "ControlType.Button", "name": "Save"},
            "invoke", "", "Saved", approved=True, cancel_event=None,
        )
        self.assertTrue(result.verified)

    def test_policy_binds_visual_click_to_resolved_window(self):
        identity = {"title": "Notepad", "hwnd": 100, "pid": 200}
        with patch("vice.system_controls.resolve_visible_window", return_value=identity), patch("vice.database.log_event"):
            proposal = PolicyBroker().propose_ui_visual_click("Notepad", "Save")
        self.assertEqual(proposal.operation, "ui_visual_click")
        self.assertEqual(proposal.target, "Notepad")
        self.assertEqual(proposal.parameters, ("Save", "Notepad", "100", "200", ""))

    def test_policy_binds_visual_expected_text_postcondition(self):
        identity = {"title": "Notepad", "hwnd": 100, "pid": 200}
        with patch("vice.system_controls.resolve_visible_window", return_value=identity), patch("vice.database.log_event"):
            proposal = PolicyBroker().propose_ui_visual_click("Notepad", "Save", "Saved")
        self.assertEqual(proposal.parameters, ("Save", "Notepad", "100", "200", "Saved"))

    def test_executor_routes_visual_click_and_keeps_outcome_unverified(self):
        proposal = SimpleNamespace(
            operation="ui_visual_click", target="Notepad",
            parameters=("Save", "Notepad", "100", "200", ""),
            action_id="visual-click-test",
        )
        with patch(
            "vice.visual_automation.click_exact_text_in_foreground_window",
            return_value={"status": "accepted_unverified", "message": "Clicked Save; outcome unverified."},
        ) as click, patch("vice.database.log_event") as log_event:
            result = execute_approved(proposal)
        click.assert_called_once_with(
            "Notepad", 100, 200, "Save", expected_text="", approved=True, cancel_event=None,
        )
        self.assertFalse(result.verified)
        self.assertEqual(result.status, "accepted_unverified")
        log_event.assert_called_once()

    def test_policy_binds_visual_click_to_resolved_window(self):
        identity = {"title": "Notepad", "hwnd": 100, "pid": 200}
        with patch("vice.system_controls.resolve_visible_window", return_value=identity), patch("vice.database.log_event"):
            proposal = PolicyBroker().propose_ui_visual_click("Notepad", "Save")
        self.assertEqual(proposal.operation, "ui_visual_click")
        self.assertEqual(proposal.target, "Notepad")
        self.assertEqual(proposal.parameters, ("Save", "Notepad", "100", "200"))

    def test_executor_routes_visual_click_and_keeps_outcome_unverified(self):
        proposal = SimpleNamespace(
            operation="ui_visual_click", target="Notepad",
            parameters=("Save", "Notepad", "100", "200"),
            action_id="visual-click-test",
        )
        with patch(
            "vice.visual_automation.click_exact_text_in_foreground_window",
            return_value={"status": "accepted_unverified", "message": "Clicked Save; outcome unverified."},
        ) as click, patch("vice.database.log_event") as log_event:
            result = execute_approved(proposal)
        click.assert_called_once_with("Notepad", 100, 200, "Save", approved=True, cancel_event=None)
        self.assertFalse(result.verified)
        self.assertEqual(result.status, "accepted_unverified")
        log_event.assert_called_once()

    def test_executor_preserves_verified_visual_postcondition(self):
        proposal = SimpleNamespace(
            operation="ui_visual_click", target="Notepad",
            parameters=("Save", "Notepad", "100", "200", "Saved"),
            action_id="visual-click-verified",
        )
        with patch(
            "vice.visual_automation.click_exact_text_in_foreground_window",
            return_value={"status": "completed_verified", "message": "Saved appeared."},
        ) as click, patch("vice.database.log_event"):
            result = execute_approved(proposal)
        click.assert_called_once_with(
            "Notepad", 100, 200, "Save", expected_text="Saved",
            approved=True, cancel_event=None,
        )
        self.assertTrue(result.verified)
        self.assertEqual(result.status, "completed_verified")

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
