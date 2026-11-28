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

    def test_step_status_is_validated(self):
        run_id = begin_workflow("Status test")
        with self.assertRaises(ValueError):
            record_step(run_id, "open_app", "notepad", "unknown")


if __name__ == "__main__":
    unittest.main()
