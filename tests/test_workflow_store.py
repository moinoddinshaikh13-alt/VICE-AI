import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import database
from vice.workflow_store import (
    begin_workflow, record_step, finish_workflow, get_workflow,
    list_workflows, recoverable_workflows
)


class WorkflowStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        patcher = patch("vice.database.database_path", return_value=Path(self.temp.name) / "tasks.db")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.temp.cleanup)
        database.initialize()

    def test_create_record_and_complete_workflow(self):
        run_id = begin_workflow("Open a site and search", "browser_natural_language", 8)
        step_id = record_step(run_id, "browser_navigate", "https://example.com", "proposed")
        self.assertGreater(step_id, 0)
        record_step(run_id, "browser_navigate", "https://example.com", "completed", "Page opened")
        finish_workflow(run_id, "completed", "Finished")
        result = get_workflow(run_id)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(result["steps"]), 2)

    def test_recoverable_workflows_excludes_completed(self):
        failed = begin_workflow("Incomplete action")
        finish_workflow(failed, "needs_attention", "Review")
        done = begin_workflow("Completed action")
        finish_workflow(done, "completed", "Done")
        ids = [item["id"] for item in recoverable_workflows()]
        self.assertIn(failed, ids)
        self.assertNotIn(done, ids)

    def test_recoverable_workflows_filters_before_applying_limit(self):
        failed = begin_workflow("Older recoverable action")
        finish_workflow(failed, "failed", "Needs retry")
        for index in range(25):
            completed = begin_workflow(f"Recent completed action {index}")
            finish_workflow(completed, "completed", "Done")
        ids = [item["id"] for item in recoverable_workflows(limit=5)]
        self.assertIn(failed, ids)
        self.assertEqual(len(ids), 1)

    def test_finish_workflow_rejects_a_nonexistent_run_id(self):
        with self.assertRaises(KeyError):
            finish_workflow(999999, "completed", "No such run")

    def test_shell_handoff_can_be_recorded_without_claiming_window_verification(self):
        run_id = begin_workflow("Open Recycle Bin")
        step_id = record_step(
            run_id, "open_app", "recycle bin", "verification_failed",
            "Windows accepted the launch request; target window not verified.",
            "Please check the target window.",
        )
        result = get_workflow(run_id)
        self.assertGreater(step_id, 0)
        self.assertEqual(result["steps"][0]["status"], "verification_failed")
        self.assertIn("not verified", result["steps"][0]["result"])

    def test_step_status_is_validated(self):
        run_id = begin_workflow("Status test")
        with self.assertRaises(ValueError):
            record_step(run_id, "open_app", "notepad", "unknown")


    def test_workflow_summaries_keep_result_evidence_without_document_contents(self):
        from vice.workflow_store import summarize_step_result
        document = "confidential report content"
        summary = summarize_step_result("read_file", document)
        self.assertIn(str(len(document)), summary)
        self.assertNotIn(document, summary)
        self.assertIn("not copied", summary)

    def test_workflow_summaries_capture_app_and_search_postconditions(self):
        from vice.workflow_store import summarize_step_result
        launch = summarize_step_result(
            "open_app",
            "Application launch verified at process level: Notepad",
        )
        self.assertIn("verified at process level", launch)
        search = summarize_step_result("search_files", ["a.txt", "b.txt"])
        self.assertIn("2 matching", search)

    def test_unverified_launch_is_preserved_as_evidence_not_success(self):
        from vice.workflow_store import summarize_step_result
        result = summarize_step_result(
            "open_app",
            "Windows accepted the launch request for WhatsApp; "
            "VICE cannot independently confirm that its window appeared.",
        )
        self.assertIn("cannot independently confirm", result)


class WorkflowDefinitionStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        patcher = patch(
            "vice.database.database_path",
            return_value=Path(self.temp.name) / "workflow-definitions.db",
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.temp.cleanup)
        database.initialize()

    def test_create_list_and_get_manual_workflow(self):
        from vice.workflow_store import create_workflow_definition, get_workflow_definition, list_workflow_definitions
        workflow_id = create_workflow_definition(
            "Daily report", "Read a report and summarize it",
            [{"operation": "summarize_file", "target": "C:/Reports/daily.pdf"}],
        )
        item = get_workflow_definition(workflow_id)
        self.assertEqual(item["name"], "Daily report")
        self.assertEqual(item["schedule_type"], "manual")
        self.assertFalse(item["enabled"])
        self.assertEqual(item["steps"][0]["operation"], "summarize_file")
        self.assertEqual(list_workflow_definitions()[0]["id"], workflow_id)

    def test_rejects_unsupported_or_sensitive_steps(self):
        from vice.workflow_store import create_workflow_definition
        with self.assertRaises(ValueError):
            create_workflow_definition("Unsafe", "Types secrets", [
                {"operation": "desktop_type_text", "target": "password"}
            ])
        with self.assertRaises(ValueError):
            create_workflow_definition("Invalid", "Shell command", [
                {"operation": "run_shell", "target": "whoami"}
            ])
        with self.assertRaises(ValueError):
            create_workflow_definition("Invalid", "Unknown field", [
                {"operation": "open_app", "target": "Notepad", "command": "cmd.exe"}
            ])

    def test_schedule_requires_future_offset_aware_time_and_explicit_enable(self):
        from datetime import datetime, timezone, timedelta
        from vice.workflow_store import (
            create_workflow_definition, set_workflow_schedule,
            set_workflow_enabled, get_workflow_definition,
        )
        workflow_id = create_workflow_definition(
            "Open editor", "Open Notepad",
            [{"operation": "open_app", "target": "Notepad"}],
        )
        due = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        self.assertTrue(set_workflow_schedule(workflow_id, "once", due))
        self.assertFalse(get_workflow_definition(workflow_id)["enabled"])
        self.assertTrue(set_workflow_enabled(workflow_id, True))
        self.assertTrue(get_workflow_definition(workflow_id)["enabled"])
        with self.assertRaises(ValueError):
            set_workflow_schedule(workflow_id, "once", "2030-01-01T00:00:00")

    def test_due_workflows_are_queued_for_approval_and_not_executed(self):
        from datetime import datetime, timezone, timedelta
        from vice.workflow_store import (
            create_workflow_definition, set_workflow_schedule, set_workflow_enabled,
            claim_due_workflows, list_pending_workflows, decline_due_workflow,
        )
        now = datetime.now(timezone.utc)
        due = (now + timedelta(minutes=1)).isoformat()
        workflow_id = create_workflow_definition(
            "Search reports", "Find report files",
            [{"operation": "search_files", "target": "report"}],
        )
        set_workflow_schedule(workflow_id, "once", due)
        set_workflow_enabled(workflow_id, True)
        queued = claim_due_workflows(now + timedelta(minutes=2))
        self.assertEqual([item["id"] for item in queued], [workflow_id])
        self.assertEqual(len(list_pending_workflows()), 1)
        self.assertEqual(claim_due_workflows(now + timedelta(minutes=3)), [])
        self.assertTrue(decline_due_workflow(workflow_id))
        self.assertEqual(list_pending_workflows(), [])

    def test_scheduler_does_not_queue_a_workflow_when_another_process_claimed_it(self):
        from datetime import datetime, timezone, timedelta
        from vice.workflow_store import (
            create_workflow_definition, set_workflow_schedule, set_workflow_enabled,
            claim_due_workflows, list_pending_workflows, get_workflow_definition,
        )
        workflow_id = create_workflow_definition(
            "Race-safe claim", "Queue once only",
            [{"operation": "search_files", "target": "report"}],
        )
        due = datetime.now(timezone.utc) + timedelta(minutes=1)
        set_workflow_schedule(workflow_id, "once", due.isoformat())
        set_workflow_enabled(workflow_id, True)
        # Simulate another process winning the conditional UPDATE after this
        # process selected the due row. SQLite RAISE(IGNORE) yields rowcount 0.
        with database._db() as db:
            db.execute(
                f"""CREATE TRIGGER suppress_workflow_claim
                    BEFORE UPDATE OF pending_approval ON workflow_definitions
                    WHEN OLD.id = {int(workflow_id)}
                    BEGIN SELECT RAISE(IGNORE); END"""
            )
        queued = claim_due_workflows(due + timedelta(minutes=1))
        self.assertEqual(queued, [])
        self.assertEqual(list_pending_workflows(), [])
        self.assertTrue(get_workflow_definition(workflow_id)["enabled"])

    def test_interval_schedule_skips_missed_occurrences_without_burst(self):
        from datetime import datetime, timezone, timedelta
        from vice.workflow_store import (
            create_workflow_definition, set_workflow_schedule, set_workflow_enabled,
            claim_due_workflows, get_workflow_definition,
        )
        now = datetime.now(timezone.utc)
        due = now + timedelta(minutes=30)
        workflow_id = create_workflow_definition(
            "Check files", "Search for reports",
            [{"operation": "search_files", "target": "report"}],
        )
        set_workflow_schedule(workflow_id, "interval", due.isoformat(), 30)
        set_workflow_enabled(workflow_id, True)
        queued = claim_due_workflows(now + timedelta(hours=3))
        self.assertEqual(len(queued), 1)
        updated = get_workflow_definition(workflow_id)
        self.assertGreater(datetime.fromisoformat(updated["next_run_at"]), now + timedelta(hours=3))
        self.assertTrue(updated["pending_approval"])

    def test_pending_approval_is_recovered_after_application_restart(self):
        from datetime import datetime, timezone, timedelta
        from vice.workflow_store import (
            create_workflow_definition, set_workflow_schedule, set_workflow_enabled,
            claim_due_workflows, collect_workflows_for_approval, list_pending_workflows,
        )
        workflow_id = create_workflow_definition(
            "Restart recovery", "Queue approval before simulated crash",
            [{"operation": "search_files", "target": "invoice"}],
        )
        due = datetime.now(timezone.utc) + timedelta(minutes=1)
        set_workflow_schedule(workflow_id, "once", due.isoformat())
        set_workflow_enabled(workflow_id, True)
        # Simulate the scheduler claiming the item immediately before a crash.
        self.assertEqual(
            [item["id"] for item in claim_due_workflows(due + timedelta(minutes=1))],
            [workflow_id],
        )
        # The restarted UI must surface this persisted pending item instead of
        # only looking for newly due rows (which would omit pending_approval=1).
        recovered = collect_workflows_for_approval(due + timedelta(minutes=2))
        self.assertEqual([item["id"] for item in recovered], [workflow_id])
        self.assertEqual([item["id"] for item in list_pending_workflows()], [workflow_id])

    def test_mark_run_and_delete_definition(self):
        from vice.workflow_store import (
            create_workflow_definition, mark_workflow_definition_run,
            get_workflow_definition, delete_workflow_definition,
        )
        workflow_id = create_workflow_definition(
            "Open editor", "Open Notepad",
            [{"operation": "open_app", "target": "Notepad"}],
        )
        run_id = begin_workflow("Saved workflow: Open editor")
        self.assertTrue(mark_workflow_definition_run(workflow_id, run_id))
        self.assertEqual(get_workflow_definition(workflow_id)["last_run_id"], run_id)
        self.assertTrue(delete_workflow_definition(workflow_id))
        self.assertIsNone(get_workflow_definition(workflow_id))


    def test_saved_scheduled_run_and_approval_consumption_are_atomic(self):
        from datetime import datetime, timezone, timedelta
        from vice.workflow_store import (
            create_workflow_definition, set_workflow_schedule, set_workflow_enabled,
            claim_due_workflows, begin_saved_workflow, get_workflow_definition,
        )
        definition_id = create_workflow_definition(
            "Atomic scheduled run", "Run only after approval",
            [{"operation": "search_files", "target": "report"}],
        )
        due = datetime.now(timezone.utc) + timedelta(minutes=1)
        set_workflow_schedule(definition_id, "once", due.isoformat())
        set_workflow_enabled(definition_id, True)
        self.assertEqual(
            [item["id"] for item in claim_due_workflows(due + timedelta(minutes=1))],
            [definition_id],
        )
        run_id = begin_saved_workflow(
            definition_id, "Scheduled workflow: Atomic scheduled run",
            max_steps=1, require_pending_approval=True,
        )
        saved = get_workflow_definition(definition_id)
        self.assertFalse(saved["pending_approval"])
        self.assertEqual(saved["last_run_id"], run_id)
        self.assertEqual(saved["last_run_at"] is not None, True)

    def test_saved_scheduled_run_rejects_stale_approval_without_creating_run(self):
        from vice.workflow_store import (
            create_workflow_definition, begin_saved_workflow, list_workflows,
        )
        definition_id = create_workflow_definition(
            "Stale approval", "Must still be pending",
            [{"operation": "search_files", "target": "report"}],
        )
        before = len(list_workflows())
        with self.assertRaisesRegex(ValueError, "approval is no longer pending"):
            begin_saved_workflow(
                definition_id, "Scheduled workflow: Stale approval",
                require_pending_approval=True,
            )
        self.assertEqual(len(list_workflows()), before)

    def test_saved_run_rolls_back_if_definition_cannot_be_updated(self):
        from vice.workflow_store import (
            create_workflow_definition, begin_saved_workflow, list_workflows,
        )
        definition_id = create_workflow_definition(
            "Update failure", "Rollback run insert",
            [{"operation": "search_files", "target": "report"}],
        )
        before = len(list_workflows())
        with database._db() as db:
            db.execute(
                f"""CREATE TRIGGER reject_saved_run_update
                    BEFORE UPDATE OF last_run_id ON workflow_definitions
                    WHEN OLD.id = {int(definition_id)}
                    BEGIN SELECT RAISE(IGNORE); END"""
            )
        with self.assertRaisesRegex(ValueError, "approval is no longer pending"):
            begin_saved_workflow(definition_id, "Saved workflow: Update failure")
        self.assertEqual(len(list_workflows()), before)

    def test_manual_saved_run_is_recorded_atomically_without_scheduled_approval(self):
        from vice.workflow_store import (
            create_workflow_definition, begin_saved_workflow, get_workflow_definition,
        )
        definition_id = create_workflow_definition(
            "Manual run", "Explicit manual execution",
            [{"operation": "open_app", "target": "Notepad"}],
        )
        run_id = begin_saved_workflow(
            definition_id, "Saved workflow: Manual run",
            require_pending_approval=False,
        )
        saved = get_workflow_definition(definition_id)
        self.assertEqual(saved["last_run_id"], run_id)
        self.assertFalse(saved["pending_approval"])


if __name__ == "__main__":
    unittest.main()
