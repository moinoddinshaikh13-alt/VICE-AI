import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from vice.supplied_ui.document_ui_service import DocumentWorkspaceService
from vice.documents import export_document_pdf


class DocumentWorkspaceServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "lecture.txt"
        self.source.write_text("First line\nSecond line\n", encoding="utf-8")
        self.db_init = patch("vice.supplied_ui.document_ui_service.database.initialize")
        self.db_log = patch("vice.policy.database.log_event")
        self.config = patch(
            "vice.supplied_ui.document_ui_service.load_config",
            return_value={"search_roots": [str(self.root)]},
        )
        self.db_init.start()
        self.db_log.start()
        self.config.start()
        self.addCleanup(self.config.stop)
        self.addCleanup(self.db_log.stop)
        self.addCleanup(self.db_init.stop)
        self.service = DocumentWorkspaceService()

    def tearDown(self):
        self.temp.cleanup()

    def test_selected_file_is_extracted_only_after_policy_approval(self):
        proposal = self.service.propose_read(str(self.source))
        self.assertEqual(proposal["operation"], "read_file")
        self.assertEqual(self.service.source_text, "")
        with patch("vice.agent.database.log_event"):
            result = self.service.approve_read(proposal["action_id"], proposal["fingerprint"])
        self.assertIn("[Line 1] First line", self.service.source_text)
        self.assertEqual(result["name"], "lecture.txt")
        self.assertGreater(result["characters"], 0)

    def test_emergency_stop_invalidates_pending_document_approvals(self):
        proposal = self.service.propose_read(str(self.source))
        result = self.service.emergency_stop()
        self.assertTrue(self.service.policy.emergency_stopped)
        self.assertEqual(self.service.policy.pending_actions(), [])
        self.assertIn("paused", result["message"].lower())
        with self.assertRaises(PermissionError):
            self.service.approve_read(proposal["action_id"], proposal["fingerprint"])
        self.service.resume()
        self.assertFalse(self.service.policy.emergency_stopped)

    def test_rejected_file_read_does_not_extract_content(self):
        proposal = self.service.propose_read(str(self.source))
        self.service.reject_read(proposal["action_id"])
        self.assertEqual(self.service.source_text, "")

    def test_files_outside_configured_roots_are_rejected(self):
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other) / "private.txt"
            outside.write_text("not allowed", encoding="utf-8")
            with self.assertRaises(PermissionError):
                self.service.propose_read(str(outside))

    @unittest.skipUnless(find_spec("reportlab"), "Optional ReportLab dependency is not installed.")
    def test_pdf_export_creates_real_non_overwriting_pdf(self):
        target = self.root / "analysis.pdf"
        created = export_document_pdf("# Summary\n\nA source-grounded result.", target)
        self.assertTrue(created.is_file())
        self.assertTrue(created.read_bytes().startswith(b"%PDF"))
        with self.assertRaises(FileExistsError):
            export_document_pdf("Another result.", target)


if __name__ == "__main__":
    unittest.main()
