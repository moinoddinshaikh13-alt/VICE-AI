import tempfile
import unittest
from pathlib import Path

from vice.file_manager_preview import preview_metadata


class FileManagerPreviewTests(unittest.TestCase):
    def test_returns_bounded_file_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notes.txt"
            path.write_text("private content")
            result = preview_metadata(str(path))
            self.assertEqual(result["name"], "notes.txt")
            self.assertEqual(result["extension"], ".txt")
            self.assertEqual(result["size_bytes"], len("private content"))

    def test_rejects_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                preview_metadata(folder)

    def test_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "target.txt"
            target.write_text("x")
            link = Path(folder) / "link.txt"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "Symbolic links"):
                preview_metadata(str(link))


if __name__ == "__main__":
    unittest.main()
