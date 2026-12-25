import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from vice.database import initialize, add_message, add_memory, add_reminder
from vice.database import create_conversation, save_conversation_summary
from vice.database import data_inventory, delete_data, add_recurring_reminder
from vice.database import save_paired_device, log_event, save_conversation_action_state
from vice.database import record_battery_sample, create_notification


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

    def test_task_deletion_removes_task_steps_and_legacy_orphans(self):
        import sqlite3
        now = "2030-01-01T00:00:00+00:00"
        db = sqlite3.connect(self.path)
        try:
            with db:
                db.execute(
                    "INSERT INTO task_runs(description,source,status,created_at,updated_at) "
                    "VALUES(?,?,?,?,?)", ("private task", "test", "completed", now, now)
                )
                run_id = db.execute("SELECT id FROM task_runs ORDER BY id DESC LIMIT 1").fetchone()[0]
                db.execute(
                    "INSERT INTO task_steps(run_id,operation,target_summary,status,created_at) "
                    "VALUES(?,?,?,?,?)", (run_id, "open_app", "private target", "completed", now)
                )
                db.execute(
                    "INSERT INTO task_steps(run_id,operation,target_summary,status,created_at) "
                    "VALUES(?,?,?,?,?)", (999999, "open_app", "legacy orphan", "failed", now)
                )
        finally:
            db.close()
        before = data_inventory()
        self.assertEqual(before["tables"]["task_steps"], 2)
        result = delete_data("tasks")
        self.assertEqual(result["task_runs"], 1)
        self.assertEqual(result["task_steps"], 2)
        self.assertEqual(data_inventory()["tables"]["task_steps"], 0)

    def test_audit_device_history_and_notifications_are_individually_deletable(self):
        log_event("privacy-test", "completed", "private audit detail")
        record_battery_sample(50, False)
        create_notification("privacy-test-notice", "Private title", "Private body", "info", "test")
        before = data_inventory()["tables"]
        self.assertEqual(before["audit_events"], 1)
        self.assertEqual(before["battery_samples"], 1)
        self.assertEqual(before["notifications"], 1)
        self.assertEqual(delete_data("audit")["audit_events"], 1)
        self.assertEqual(delete_data("device-history")["battery_samples"], 1)
        self.assertEqual(delete_data("notifications")["notifications"], 1)
        after = data_inventory()["tables"]
        self.assertEqual(after["audit_events"], 0)
        self.assertEqual(after["battery_samples"], 0)
        self.assertEqual(after["notifications"], 0)

    def test_battery_history_automatically_expires_after_seven_days(self):
        old = datetime.now(timezone.utc) - timedelta(days=8)
        now = datetime.now(timezone.utc)
        self.assertTrue(record_battery_sample(45, False, sampled_at=old))
        self.assertTrue(record_battery_sample(46, False, sampled_at=now))
        self.assertEqual(data_inventory()["tables"]["battery_samples"], 1)

    def test_expired_pairing_replay_nonces_are_pruned_after_window(self):
        from vice.database import accept_request_nonce
        self.assertTrue(accept_request_nonce("device-1", "A" * 32, 1000, now=1000))
        self.assertTrue(accept_request_nonce("device-1", "B" * 32, 1181, now=1181))
        self.assertEqual(data_inventory()["tables"]["request_nonces"], 1)

    def test_byok_usage_ledger_is_visible_and_deletable_without_secret_fields(self):
        from vice.byok_budget import UsageLedger
        from vice.provider_registry import get_model_price
        ledger = UsageLedger()
        request_id, _ = ledger.reserve("openai", "gpt-6-luna", 100, 100, get_model_price("openai", "gpt-6-luna"))
        inventory = data_inventory()["tables"]
        self.assertIn("vice_byok_usage", inventory)
        self.assertEqual(inventory["vice_byok_usage"], 1)
        result = delete_data("byok-usage")
        self.assertEqual(result["vice_byok_usage"], 1)
        self.assertEqual(data_inventory()["tables"]["vice_byok_usage"], 0)
    def test_invalid_category_never_deletes_data(self):
        add_message("user", "keep")
        with self.assertRaises(ValueError):
            delete_data("all")
        self.assertEqual(data_inventory()["tables"]["messages"], 1)

    def test_paired_devices_require_authenticated_revoke_not_generic_delete(self):
        from vice.database import accept_request_nonce, get_paired_device, revoke_paired_device
        save_paired_device("device-1", "Test phone", "a" * 64)
        self.assertTrue(accept_request_nonce("device-1", "X" * 32, 1000, now=1000))
        with self.assertRaises(ValueError):
            delete_data("paired-devices")
        report = data_inventory()
        self.assertEqual(report["tables"]["paired_devices"], 1)
        self.assertEqual(report["tables"]["request_nonces"], 1)
        self.assertTrue(revoke_paired_device("device-1"))
        self.assertTrue(get_paired_device("device-1")["revoked_at"])


if __name__ == "__main__":
    unittest.main()
