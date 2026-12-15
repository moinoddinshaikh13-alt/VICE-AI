import tempfile
import unittest
from pathlib import Path

from vice.documents import extract_document_text, find_devanagari_font, validate_document_citations


class DocumentCitationTests(unittest.TestCase):
    def test_text_extraction_adds_stable_line_anchors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "notes.txt"
            path.write_text("first fact\nsecond fact", encoding="utf-8")
            extracted = extract_document_text(str(path), include_anchors=True)
        self.assertIn("[Line 1] first fact", extracted)
        self.assertIn("[Line 2] second fact", extracted)

    def test_devanagari_font_discovery_uses_general_document_font_roots(self):
        with tempfile.TemporaryDirectory() as directory:
            font = Path(directory) / "NotoSansDevanagari-Regular.ttf"
            font.write_bytes(b"font fixture")
            self.assertEqual(find_devanagari_font([Path(directory)]), font)

    def test_devanagari_font_discovery_returns_none_when_no_font_exists(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(find_devanagari_font([Path(directory)]))

    def test_valid_source_citations_are_preserved(self):
        source = "[PDF page 1]\nFact A\n[PDF page 2]\nFact B"
        answer = "Fact A is stated on [PDF page 1], and Fact B on [PDF page 2]."
        cleaned, removed = validate_document_citations(answer, source)
        self.assertEqual(cleaned, answer)
        self.assertEqual(removed, 0)

    def test_fabricated_source_citations_are_removed(self):
        source = "[PDF page 1]\nFact A\n[PDF page 2]\nFact B"
        answer = "Fact A [PDF page 1]. Unsupported label [PDF page 99]."
        cleaned, removed = validate_document_citations(answer, source)
        self.assertIn("[PDF page 1]", cleaned)
        self.assertNotIn("[PDF page 99]", cleaned)
        self.assertEqual(removed, 1)

    def test_sheet_and_paragraph_anchors_are_validated(self):
        source = "[Paragraph 3] decision\n[Sheet: Revenue, row 8] 2026 | 100"
        answer = "Decision [Paragraph 3]; revenue [Sheet: Revenue, row 8]."
        cleaned, removed = validate_document_citations(answer, source)
        self.assertEqual(cleaned, answer)
        self.assertEqual(removed, 0)

    def test_unknown_citation_types_are_not_treated_as_valid(self):
        source = "[Line 4] actual source"
        answer = "Claim [Page 4] and [Line 4]."
        cleaned, removed = validate_document_citations(answer, source)
        self.assertNotIn("[Page 4]", cleaned)
        self.assertIn("[Line 4]", cleaned)
        self.assertEqual(removed, 1)


if __name__ == "__main__":
    unittest.main()
