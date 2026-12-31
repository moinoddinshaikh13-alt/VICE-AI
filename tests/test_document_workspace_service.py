import re
import tempfile
import threading
import unittest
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

    def _extract_pdf_text(self, path):
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        text = re.sub(
            r"\s+", " ",
            " ".join(page.extract_text() or "" for page in reader.pages),
        )
        if not text:
            page = reader.pages[0]
            contents = page.get_contents()
            raw = contents.get_data()[:2048] if contents is not None else b""
            self.fail(
                "PDF has no extractable text; first page content stream="
                + repr(raw)
                + "; resources="
                + repr(page.get("/Resources"))
            )
        return text

    def test_explicit_read_request_extracts_selected_file_without_second_approval(self):
        with patch("vice.agent.database.log_event"):
            result = self.service.propose_read(str(self.source))
        self.assertTrue(result["auto_executed"])
        self.assertIn("[Line 1] First line", self.service.source_text)
        self.assertEqual(result["name"], "lecture.txt")
        self.assertGreater(result["characters"], 0)
        self.assertEqual(self.service.policy.pending_actions(), [])

    def test_emergency_stop_clears_loaded_document_data_and_blocks_new_reads(self):
        with patch("vice.agent.database.log_event"):
            self.service.propose_read(str(self.source))
        self.service.answer = "Existing analysis"
        result = self.service.emergency_stop()
        self.assertTrue(self.service.policy.emergency_stopped)
        self.assertEqual(self.service.policy.pending_actions(), [])
        self.assertIn("paused", result["message"].lower())
        self.assertIsNone(self.service.source_path)
        self.assertEqual(self.service.source_text, "")
        self.assertEqual(self.service.answer, "")
        with self.assertRaises(PermissionError):
            self.service.propose_read(str(self.source))
        self.service.resume()
        self.assertFalse(self.service.policy.emergency_stopped)

    def test_explicit_read_request_consumes_its_one_use_policy_proposal(self):
        with patch("vice.agent.database.log_event"):
            result = self.service.propose_read(str(self.source))
        self.assertTrue(result["auto_executed"])
        self.assertEqual(self.service.policy.pending_actions(), [])
        self.assertEqual(self.service._pending, {})

    def test_files_outside_configured_roots_are_rejected(self):
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other) / "private.txt"
            outside.write_text("not allowed", encoding="utf-8")
            with self.assertRaises(PermissionError):
                self.service.propose_read(str(outside))

    def test_analysis_uses_the_active_vice_model_and_removes_unsupported_citations(self):
        class FakeOllama:
            def __init__(self):
                self.calls = []

            def respond(self, messages, **kwargs):
                self.calls.append((messages, kwargs))
                return "Summary supported by [Line 1]. Unsupported [Line 99]."

        fake = FakeOllama()
        self.service.source_path = self.source
        self.service.source_text = "[Line 1] First line\n[Line 2] Second line"
        with patch("vice.supplied_ui.document_ui_service.OllamaManager", return_value=fake):
            result = self.service.analyze("Summarize the source", think=True)
        self.assertEqual(len(fake.calls), 1)
        self.assertEqual(fake.calls[0][1]["mode"], "think")
        self.assertTrue(callable(fake.calls[0][1]["on_chunk"]))
        self.assertEqual(result["analysis_segments"], 1)
        self.assertIn("[Line 1]", result["answer"])
        self.assertNotIn("[Line 99]", result["answer"])
        self.assertEqual(result["unsupported_citations_removed"], 1)

    def test_large_document_is_analyzed_in_bounded_segments(self):
        class FakeOllama:
            def __init__(self):
                self.prompts = []

            def respond(self, messages, **kwargs):
                prompt = messages[0]["content"]
                self.prompts.append(prompt)
                if "Answer the user's request using only" in prompt:
                    return "Combined result [Line 1]."
                return "Segment findings [Line 1]."

        fake = FakeOllama()
        self.service.source_path = self.source
        self.service.source_text = "\n".join(
            f"[Line {index}] " + ("source detail " * 100)
            for index in range(1, 26)
        )
        with patch("vice.supplied_ui.document_ui_service.OllamaManager", return_value=fake):
            result = self.service.analyze("Summarize every important section")
        self.assertGreater(result["analysis_segments"], 1)
        self.assertEqual(len(fake.prompts), result["analysis_segments"] + 1)
        self.assertIn("Segment 1 of", fake.prompts[0])
        self.assertIn("Segment 2 of", fake.prompts[1])
        self.assertIn("Combined result", result["answer"])
        self.assertEqual(result["source_characters"], len(self.service.source_text))

    def test_truncated_source_warning_is_kept_in_analysis_and_exports(self):
        class FakeOllama:
            def respond(self, messages, **kwargs):
                return "Summary supported by [Line 1]."

        self.service.source_path = self.source
        self.service.source_text = (
            "[Line 1] Extracted section\n"
            "[VICE: SOURCE EXTRACTION TRUNCATED — text limit reached. Remaining content was not included.]"
        )
        self.service.source_truncated = True
        self.service._ollama = FakeOllama()
        result = self.service.analyze("Summarize")
        self.assertTrue(result["source_truncated"])
        self.assertIn("SOURCE COVERAGE WARNING", result["answer"])
        self.assertIn("remaining source content was not included", result["answer"].lower())

    def test_analysis_cancellation_stops_before_result_is_saved(self):
        cancel_event = threading.Event()

        class FakeOllama:
            def respond(self, messages, **kwargs):
                kwargs["cancel_event"].set()
                return "Partial result"

        self.service.source_path = self.source
        self.service.source_text = "[Line 1] First line"
        self.service._ollama = FakeOllama()
        with self.assertRaises(InterruptedError):
            self.service.analyze("Summarize", cancel_event=cancel_event)
        self.assertEqual(self.service.answer, "")

    def test_worker_rejects_operations_outside_document_allowlist(self):
        from vice.supplied_ui.document_ui_service import DocumentTaskWorker
        worker = DocumentTaskWorker()
        with self.assertRaises(ValueError):
            worker.submit("bad", "shutdown")
        with self.assertRaises(ValueError):
            worker.submit("bad", "__class__")

    def test_document_worker_stop_signals_active_model_cancellation(self):
        from vice.supplied_ui.document_ui_service import DocumentTaskWorker
        worker = DocumentTaskWorker()
        worker.stop()
        self.assertTrue(worker._emergency_stop_requested.is_set())
        with self.assertRaises(RuntimeError):
            worker.submit("late", "analyze", prompt="Summarize")

    def test_markdown_export_is_real_and_never_overwrites(self):
        self.service.source_path = self.source
        self.service.answer = "Summary [Line 1]."
        target = self.root / "analysis.md"
        result = self.service.export_markdown(target)
        self.assertEqual(Path(result["path"]).read_text(encoding="utf-8").count("Summary"), 1)
        with self.assertRaises(FileExistsError):
            self.service.export_markdown(target)

    def test_fpdf2_text_export_runtime_does_not_require_pillow(self):
        from importlib.util import find_spec
        from fpdf import FPDF
        self.assertIsNone(find_spec("PIL"))
        pdf = FPDF(unit="mm", format="A4")
        pdf.add_page()
        pdf.set_font("Helvetica", size=12)
        pdf.cell(0, 10, "VICE searchable text")
        from io import BytesIO
        from pypdf import PdfReader
        payload = bytes(pdf.output())
        extracted = PdfReader(BytesIO(payload)).pages[0].extract_text() or ""
        self.assertIn("VICE searchable text", extracted)

    def test_service_pdf_export_creates_real_non_overwriting_pdf(self):
        self.service.source_path = self.source
        self.service.answer = "Summary [Line 1]."
        target = self.root / "service-analysis.pdf"
        result = self.service.export_pdf(target)
        self.assertTrue(Path(result["path"]).read_bytes().startswith(b"%PDF"))
        extracted = self._extract_pdf_text(result["path"])
        self.assertIn("Summary", extracted)
        self.assertIn("Line 1", extracted)
        with self.assertRaises(FileExistsError):
            self.service.export_pdf(target)

    def test_pdf_export_embeds_searchable_unicode_text(self):
        target = self.root / "unicode-analysis.pdf"
        created = export_document_pdf(
            "Searchable Unicode — café, naïve, and smart quotes “VICE”.",
            target,
        )
        extracted = self._extract_pdf_text(created)
        self.assertIn("Unicode", extracted)
        self.assertIn("café", extracted)
        self.assertIn("—", extracted)
        self.assertIn("“VICE”", extracted)

    def test_pdf_export_creates_real_non_overwriting_pdf(self):
        target = self.root / "analysis.pdf"
        created = export_document_pdf("\n".join(("# Summary", "", "A source-grounded result.")), target)
        self.assertTrue(created.is_file())
        self.assertTrue(created.read_bytes().startswith(b"%PDF"))
        extracted = self._extract_pdf_text(created)
        self.assertIn("Summary", extracted)
        self.assertIn("source-grounded result", extracted)
        with self.assertRaises(FileExistsError):
            export_document_pdf("Another result.", target)


if __name__ == "__main__":
    unittest.main()
