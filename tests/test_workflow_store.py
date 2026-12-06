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


if __name__ == "__main__":
    unittest.main()
