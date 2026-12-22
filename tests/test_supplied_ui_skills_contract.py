from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SuppliedUISkillsIntegrationContractTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_skills_page_exposes_real_browser_and_document_workspaces(self):
        source = self.read("vice/supplied_ui/main_window.py")
        self.assertIn("self._build_browser_workspace()", source)
        self.assertIn("self._build_document_workspace()", source)
        self.assertIn("self.browser_worker = BrowserTaskWorker(self, coordinator=self._emergency_stop_coordinator)", source)
        self.assertIn("self.document_worker = DocumentTaskWorker(self, coordinator=self._emergency_stop_coordinator)", source)
        self.assertNotIn("Structured report export pipeline · For future use", source)
        self.assertNotIn("Headless page inspection & task runner · For future use", source)

    def test_browser_workspace_reuses_isolated_browser_and_policy_approval(self):
        source = self.read("vice/supplied_ui/browser_ui_service.py")
        self.assertIn("from vice.browser_automation import BrowserAutomation", source)
        self.assertIn("from vice.policy import PolicyBroker", source)
        for operation in (
            "propose_browser_navigate", "propose_browser_click",
            "propose_browser_type", "propose_browser_search",
            "propose_browser_history", "propose_browser_allow_domain",
            "propose_browser_close",
        ):
            self.assertIn(operation, source)
        self.assertIn("self.policy.approve", source)
        self.assertIn("self.policy.reject", source)
        self.assertIn("self.browser.cancel()", source)
        self.assertIn("class BrowserTaskWorker(QThread)", source)

    def test_document_workspace_uses_existing_policy_reader_and_citation_validator(self):
        source = self.read("vice/supplied_ui/document_ui_service.py")
        self.assertIn("self.policy.propose_read_file", source)
        self.assertIn("execute_approved(approved)", source)
        self.assertIn("validate_document_citations", source)
        self.assertIn("OllamaManager()", source)
        self.assertIn("class DocumentTaskWorker(QThread)", source)

    def test_pdf_export_is_a_real_optional_document_service(self):
        source = self.read("vice/documents.py")
        self.assertIn("def export_document_pdf(", source)
        self.assertIn("QPdfWriter", source)
        self.assertIn("QTextDocument", source)
        self.assertIn("os.O_EXCL", source)
        self.assertNotIn("reportlab", source.lower())
        self.assertIn("QBuffer", source)
        requirements = self.read("document-requirements.txt")
        self.assertIn("PySide6==6.10.3", requirements)
        self.assertNotIn("reportlab", requirements.lower())
        self.assertNotIn("pillow", requirements.lower())
        installer = self.read("install_document_extras.bat")
        self.assertIn("PDF export support", installer)


if __name__ == "__main__":
    unittest.main()
