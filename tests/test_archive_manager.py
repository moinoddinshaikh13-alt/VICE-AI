import tempfile
import unittest
import zipfile
from pathlib import Path

from vice.archive_manager import (
    plan_zip_archive, create_zip_archive, inspect_zip_archive, extract_zip_archive
)


class ArchiveManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.dest = self.root / "dest"
        self.dest.mkdir()
        (self.source / "one.txt").write_text("hello archive")
        (self.source / "two.txt").write_text("second file")
        (self.source / "nested").mkdir()
        (self.source / "nested" / "three.txt").write_text("nested content")
        self.allowed = [str(self.root)]
        self.addCleanup(self.temp.cleanup)

    def test_plan_lists_files_and_total(self):
        plan = plan_zip_archive(str(self.source), "*.txt", self.allowed)
        self.assertEqual(len(plan["files"]), 3)
        self.assertGreater(plan["total_bytes"], 0)

    def test_create_and_inspect_archive(self):
        target = self.dest / "archive.zip"
        result = create_zip_archive(str(self.source), str(target), "*.txt", self.allowed)
        self.assertEqual(result["files"], 3)
        inspected = inspect_zip_archive(str(target), self.allowed)
        self.assertEqual(len(inspected["entries"]), 3)
        self.assertEqual(inspected["total_bytes"], result["uncompressed_bytes"])

    def test_extract_to_new_folder(self):
        target = self.dest / "archive.zip"
        create_zip_archive(str(self.source), str(target), "*.txt", self.allowed)
        result = extract_zip_archive(str(target), str(self.dest / "extracted"), self.allowed)
        self.assertTrue((Path(result["path"]) / "one.txt").exists())
        self.assertTrue((Path(result["path"]) / "nested" / "three.txt").exists())

    def test_existing_archive_is_never_overwritten(self):
        target = self.dest / "archive.zip"
        target.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            create_zip_archive(str(self.source), str(target), "*.txt", self.allowed)
        self.assertEqual(target.read_bytes(), b"keep")

    def test_existing_extraction_folder_is_never_merged(self):
        target = self.dest / "archive.zip"
        create_zip_archive(str(self.source), str(target), "*.txt", self.allowed)
        existing = self.dest / "extracted"
        existing.mkdir()
        (existing / "keep.txt").write_text("keep")
        with self.assertRaises(FileExistsError):
            extract_zip_archive(str(target), str(existing), self.allowed)
        self.assertEqual((existing / "keep.txt").read_text(), "keep")

    def test_zip_slip_entry_rejected(self):
        target = self.dest / "slip.zip"
        with zipfile.ZipFile(target, "w") as z:
            z.writestr("../escape.txt", "bad")
        with self.assertRaisesRegex(ValueError, "path traversal"):
            inspect_zip_archive(str(target), self.allowed)

    def test_absolute_and_drive_paths_rejected(self):
        target = self.dest / "absolute.zip"
        with zipfile.ZipFile(target, "w") as z:
            z.writestr("C:/Windows/test.txt", "bad")
        with self.assertRaises(ValueError):
            inspect_zip_archive(str(target), self.allowed)

    def test_duplicate_case_colliding_entries_rejected(self):
        target = self.dest / "duplicate.zip"
        with zipfile.ZipFile(target, "w") as z:
            z.writestr("File.txt", "one")
            z.writestr("file.txt", "two")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            inspect_zip_archive(str(target), self.allowed)

    def test_symlink_entry_rejected(self):
        target = self.dest / "symlink.zip"
        info = zipfile.ZipInfo("link.txt")
        info.external_attr = (0o120777 << 16)
        with zipfile.ZipFile(target, "w") as z:
            z.writestr(info, "target.txt")
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            inspect_zip_archive(str(target), self.allowed)

    def test_archive_outside_allowed_root_rejected(self):
        outside = self.root.parent / (self.root.name + "-outside.zip")
        try:
            outside.write_bytes(b"not zip")
            with self.assertRaises(PermissionError):
                inspect_zip_archive(str(outside), self.allowed)
        finally:
            outside.unlink(missing_ok=True)

    def test_archive_pattern_path_rejected(self):
        with self.assertRaises(ValueError):
            plan_zip_archive(str(self.source), "../*.txt", self.allowed)

    def test_source_folder_symlink_rejected(self):
        link = self.root / "source-link"
        try:
            link.symlink_to(self.source, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "Symbolic-link"):
            plan_zip_archive(str(link), "*.txt", self.allowed)


if __name__ == "__main__":
    unittest.main()
