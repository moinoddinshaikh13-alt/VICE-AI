import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.database import initialize, add_message, add_memory, add_reminder
from vice.database import create_conversation, save_conversation_summary
from vice.database import data_inventory, delete_data, add_recurring_reminder
from vice.database import save_paired_device, log_event, save_conversation_action_state


class DataPrivacyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "privacy-test.db"
        self.patch = patch("vice.database.database_path", return_value=self.path)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.addCleanup(self.temp.cleanup)
        initialize()

    def test_inventory_reports_counts_without_content(self):
        add_message("user", "private test content")
        add_memory("private memory", "note")
        report = data_inventory()
        self.assertEqual(report["tables"]["messages"], 1)
        self.assertEqual(report["tables"]["user_memories"], 1)
        self.assertNotIn("private test content", repr(report))
        self.assertGreater(report["database_bytes"], 0)

    def test_delete_data_is_category_scoped(self):
        add_message("user", "keep or delete")
        add_memory("memory", "note")
        add_reminder("reminder", "2030-01-01T00:00:00+00:00")
        result = delete_data("memories")
        self.assertEqual(result["user_memories"], 1)
        report = data_inventory()
        self.assertEqual(report["tables"]["messages"], 1)
        self.assertEqual(report["tables"]["user_memories"], 0)
        self.assertEqual(report["tables"]["reminders"], 1)

    def test_chat_privacy_deletion_includes_saved_conversation_summaries(self):
        conversation_id = create_conversation()
        add_message("user", "private conversation", conversation_id)
        save_conversation_summary(
            conversation_id,
            summary="redacted context",
            covered_count=1,
            prefix_digest="e" * 64,
        )
        save_conversation_action_state(conversation_id, {
            "last_app": {"name": "Notepad", "path": "C:/Windows/notepad.exe"}
        })
        before = data_inventory()
        self.assertEqual(before["tables"]["conversation_summaries"], 1)
        self.assertEqual(before["tables"]["conversation_action_state"], 1)
        result = delete_data("chat")
        self.assertEqual(result["messages"], 1)
        self.assertEqual(result["conversation_summaries"], 1)
        self.assertEqual(result["conversation_action_state"], 1)
        # initialize() creates one empty default conversation before the test chat.
        self.assertEqual(result["conversations"], 2)
        report = data_inventory()
        self.assertEqual(report["tables"]["conversation_summaries"], 0)
        self.assertEqual(report["tables"]["conversation_action_state"], 0)
        self.assertEqual(report["tables"]["messages"], 0)
        self.assertEqual(report["tables"]["conversations"], 0)

    def test_delete_tasks_and_reminders(self):
        add_reminder("one time", "2030-01-01T00:00:00+00:00")
        add_recurring_reminder("repeat", "2030-01-01T00:00:00+00:00", 60)
        result = delete_data("reminders")
        self.assertEqual(result["reminders"], 1)
        self.assertEqual(result["recurring_reminders"], 1)
        self.assertEqual(data_inventory()["tables"]["reminders"], 0)
        self.assertEqual(data_inventory()["tables"]["recurring_reminders"], 0)


    def test_delete_tasks_also_deletes_saved_workflow_definitions(self):
        from vice.workflow_store import create_workflow_definition, list_workflow_definitions
        create_workflow_definition(
            "Test workflow", "Test description",
            [{"operation": "open_app", "target": "Notepad"}],
        )
        self.assertEqual(len(list_workflow_definitions()), 1)
        result = delete_data("tasks")
        self.assertEqual(result["workflow_definitions"], 1)
        self.assertEqual(list_workflow_definitions(), [])

    def test_invalid_category_never_deletes_data(self):
        add_message("user", "keep")
        with self.assertRaises(ValueError):
            delete_data("all")
        self.assertEqual(data_inventory()["tables"]["messages"], 1)

    def test_paired_device_deletion_also_removes_replay_nonces(self):
        from vice.database import accept_request_nonce
        save_paired_device("device-1", "Test phone", "a" * 64)
        self.assertTrue(accept_request_nonce("device-1", "X" * 32, 1000, now=1000))
        result = delete_data("paired-devices")
        self.assertEqual(result["paired_devices"], 1)
        self.assertEqual(result["request_nonces"], 1)
        report = data_inventory()
        self.assertEqual(report["tables"]["paired_devices"], 0)
        self.assertEqual(report["tables"]["request_nonces"], 0)


if __name__ == "__main__":
    unittest.main()
