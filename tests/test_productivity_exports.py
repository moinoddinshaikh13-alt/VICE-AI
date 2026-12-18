import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

from vice.productivity_exports import export_calendar_event, export_email_draft
from vice.safe_file_write import write_new_file


class NoOverwriteExportTests(unittest.TestCase):
    def test_calendar_export_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "event.ics"
            target.write_text("keep", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                export_calendar_event(
                    "Study", "2027-01-01T09:00:00+05:30",
                    "2027-01-01T10:00:00+05:30", target,
                )
            self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    def test_email_export_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "draft.eml"
            target.write_text("keep", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                export_email_draft("student@example.com", "Subject", "Body", target)
            self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    def test_concurrent_writers_cannot_replace_each_others_export(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "shared-export.bin"
            barrier = Barrier(2)
            def write(payload):
                barrier.wait()
                try:
                    write_new_file(target, payload)
                    return "created"
                except FileExistsError:
                    return "exists"
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(write, (b"first", b"second")))
            self.assertEqual(sorted(results), ["created", "exists"])
            self.assertIn(target.read_bytes(), {b"first", b"second"})

    def test_symlink_destination_is_not_followed_or_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            protected = root / "protected.txt"
            protected.write_text("protected", encoding="utf-8")
            link = root / "link.txt"
            try:
                link.symlink_to(protected)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaises(FileExistsError):
                write_new_file(link, b"replace")
            self.assertEqual(protected.read_text(encoding="utf-8"), "protected")


if __name__ == "__main__":
    unittest.main()
