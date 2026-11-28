import importlib.util
import tempfile
import unittest
from pathlib import Path

from vice.documents import extract_document_text


@unittest.skipUnless(importlib.util.find_spec("openpyxl"), "openpyxl optional dependency is not installed")
class XlsxExtractionTests(unittest.TestCase):
    def test_extracts_bounded_sheet_content(self):
        from openpyxl import Workbook
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Summary"
            sheet.append(["Name", "Score"])
            sheet.append(["Alice", 95])
            workbook.save(path)
            workbook.close()
            text = extract_document_text(str(path))
            self.assertIn("[Sheet: Summary]", text)
            self.assertIn("Alice | 95", text)


if __name__ == "__main__":
    unittest.main()
