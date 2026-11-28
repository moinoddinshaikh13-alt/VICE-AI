import unittest
from vice.task_planner import NaturalLanguageTaskPlanner


class FakeClient:
    def __init__(self, payload):
        self.payload = payload
    def chat_json(self, messages, system):
        return self.payload


class ExtendedTaskPlannerTests(unittest.TestCase):
    def test_folder_creation_plan_is_supported(self):
        payload = {
            "kind": "plan",
            "steps": [{"operation": "create_folder", "target": "C:/Users/Test/Documents/Reports",
                       "destination": "", "reason": "Create requested folder"}],
            "explanation": "Create a folder"
        }
        result = NaturalLanguageTaskPlanner(FakeClient(payload)).interpret("Create Reports folder")
        self.assertEqual(result.steps[0].operation, "create_folder")

    def test_unsafe_keyboard_shortcut_is_rejected(self):
        payload = {
            "kind": "plan",
            "steps": [{"operation": "desktop_hotkey", "target": "ctrl+alt+delete",
                       "destination": "", "reason": "Open security screen"}],
            "explanation": "Shortcut"
        }
        with self.assertRaises(ValueError):
            NaturalLanguageTaskPlanner(FakeClient(payload)).interpret("Open security screen")

    def test_recycle_file_is_not_permanent_delete_operation(self):
        payload = {
            "kind": "plan",
            "steps": [{"operation": "recycle_file", "target": "C:/Users/Test/Documents/old.txt",
                       "destination": "", "reason": "Move to Recycle Bin"}],
            "explanation": "Recycle file"
        }
        result = NaturalLanguageTaskPlanner(FakeClient(payload)).interpret("Move old file to Recycle Bin")
        self.assertEqual(result.steps[0].operation, "recycle_file")


if __name__ == "__main__":
    unittest.main()
