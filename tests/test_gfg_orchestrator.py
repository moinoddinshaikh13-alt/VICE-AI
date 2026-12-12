import unittest
from unittest.mock import Mock

from vice.gfg_orchestrator import prepare_scheduled_class


class FakeWorkflow:
    next_id = 100
    def __init__(self, course, title, start):
        FakeWorkflow.next_id += 1
        self.run_id = FakeWorkflow.next_id
        self.course_name = course
        self.class_title = title
        self.scheduled_start = start
        self.state = "SCHEDULED"
        self.transitions = []
    def transition(self, state, detail=""):
        self.state = state
        self.transitions.append((state, detail))
    def require_user_action(self, message):
        self.transition("NEEDS_USER_ACTION", message)


class GFGPreparationTests(unittest.TestCase):
    def setUp(self):
        self.schedule = {
            "id": 9, "instance_id": "instance", "course_name": "Python DSA",
            "class_title": "Queues - Live Class",
            "scheduled_start_utc": "2026-12-15T12:30:00+00:00",
            "display_offset": "+0530", "status": "due", "enabled": True,
            "workflow_run_id": None,
        }
        self.browser = Mock()
        self.browser.open_dashboard.return_value = {"state": "PAGE_INSPECTED"}
        self.browser.open_my_courses.return_value = {"state": "PAGE_INSPECTED"}
        self.browser.open_course.return_value = {"state": "PAGE_INSPECTED"}
        self.browser.inspect_scheduled_class.return_value = {"state": "CLASS_DETAILS_MATCHED"}
        self.states = []
        self.linked = []
        self.workflow = None

    def factory(self, course, title, start):
        self.workflow = FakeWorkflow(course, title, start)
        return self.workflow

    def test_happy_path_stops_at_class_found_and_never_joins(self):
        from unittest.mock import patch
        with patch("vice.gfg_orchestrator.get_gfg_schedule", return_value=self.schedule), \
             patch("vice.gfg_orchestrator.set_gfg_schedule_state",
                   side_effect=lambda sid, state, **kw: self.states.append((sid, state, kw))):
            result = prepare_scheduled_class(
                9, self.browser, workflow_factory=self.factory
            )
        self.assertEqual(result["state"], "CLASS_FOUND")
        self.assertFalse(result["automatic_join"])
        self.assertEqual(self.workflow.state, "CLASS_FOUND")
        self.browser.open_dashboard.assert_called_once()
        self.browser.open_my_courses.assert_called_once()
        self.browser.open_course.assert_called_once_with("Python DSA")
        self.browser.inspect_scheduled_class.assert_called_once()
        scheduled_arg = self.browser.inspect_scheduled_class.call_args.args[1]
        self.assertEqual(str(scheduled_arg.utcoffset()), "5:30:00")
        self.assertEqual(self.workflow.transitions[-1][0], "CLASS_FOUND")
        self.assertNotIn("JOINING", [state for state, _ in self.workflow.transitions])

    def test_login_required_pauses_for_user_without_advancing(self):
        from unittest.mock import patch
        self.browser.open_dashboard.return_value = {
            "state": "AUTHENTICATION_REQUIRED", "message": "Sign in manually."
        }
        with patch("vice.gfg_orchestrator.get_gfg_schedule", return_value=self.schedule), \
             patch("vice.gfg_orchestrator.set_gfg_schedule_state",
                   side_effect=lambda sid, state, **kw: self.states.append((sid, state, kw))):
            result = prepare_scheduled_class(
                9, self.browser, workflow_factory=self.factory
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        self.assertEqual(self.workflow.state, "NEEDS_USER_ACTION")
        self.browser.open_my_courses.assert_not_called()

    def test_unverified_class_details_do_not_advance_to_class_found(self):
        from unittest.mock import patch
        self.browser.inspect_scheduled_class.return_value = {"state": "NEEDS_USER_ACTION"}
        with patch("vice.gfg_orchestrator.get_gfg_schedule", return_value=self.schedule), \
             patch("vice.gfg_orchestrator.set_gfg_schedule_state",
                   side_effect=lambda sid, state, **kw: self.states.append((sid, state, kw))):
            result = prepare_scheduled_class(
                9, self.browser, workflow_factory=self.factory
            )
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")
        self.assertNotIn("CLASS_FOUND", [state for state, _ in self.workflow.transitions])

    def test_missing_or_disabled_schedule_is_rejected(self):
        from unittest.mock import patch
        with patch("vice.gfg_orchestrator.get_gfg_schedule", return_value=None):
            with self.assertRaisesRegex(ValueError, "not found"):
                prepare_scheduled_class(999, self.browser, workflow_factory=self.factory)
        disabled = dict(self.schedule, enabled=False)
        with patch("vice.gfg_orchestrator.get_gfg_schedule", return_value=disabled):
            with self.assertRaisesRegex(ValueError, "disabled"):
                prepare_scheduled_class(9, self.browser, workflow_factory=self.factory)


if __name__ == "__main__":
    unittest.main()
