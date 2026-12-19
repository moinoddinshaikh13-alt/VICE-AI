import os
import tempfile
import time
import unittest
from pathlib import Path

from vice.agent import _parse_file_search_query, search_files


class FileSearchTests(unittest.TestCase):
    def test_natural_last_week_search_filters_name_and_modification_time(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            recent = root / "resume-final.pdf"
            old = root / "resume-old.pdf"
            unrelated = root / "notes.pdf"
            for path in (recent, old, unrelated):
                path.write_text("local test", encoding="utf-8")
            now = time.time()
            os.utime(recent, (now - 2 * 86400, now - 2 * 86400))
            os.utime(old, (now - 10 * 86400, now - 10 * 86400))
            os.utime(unrelated, (now - 2 * 86400, now - 2 * 86400))
            results = search_files("Find the resume I edited last week", [str(root)])
            self.assertEqual(len(results), 1)
            # Windows may expose the same temp directory via its long username
            # path or an 8.3 alias. Compare filesystem identity, not spelling.
            self.assertTrue(os.path.samefile(results[0], recent))

    def test_extension_filter_is_supported_without_a_name_term(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            pdf = root / "report.pdf"
            txt = root / "report.txt"
            pdf.write_text("pdf", encoding="utf-8")
            txt.write_text("txt", encoding="utf-8")
            results = search_files("find type:pdf files", [str(root)])
            self.assertEqual(len(results), 1)
            self.assertTrue(os.path.samefile(results[0], pdf))

    def test_query_parser_returns_bounded_name_extension_and_date_filters(self):
        query, extension, modified_after = _parse_file_search_query(
            "locate my report PDF files modified last week", now=1_000_000
        )
        self.assertEqual(query, "report")
        self.assertEqual(extension, ".pdf")
        self.assertEqual(modified_after, 1_000_000 - 7 * 86400)

    def test_search_respects_scan_and_result_limits_and_skips_symlinks(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for index in range(5):
                (root / f"notes-{index}.txt").write_text("x", encoding="utf-8")
            link = root / "notes-link.txt"
            try:
                link.symlink_to(root / "notes-0.txt")
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            results = search_files("notes", [str(root)], max_results=2, max_scanned_files=3)
            self.assertLessEqual(len(results), 2)
            self.assertNotIn(str(link), results)


if __name__ == "__main__":
    unittest.main()
