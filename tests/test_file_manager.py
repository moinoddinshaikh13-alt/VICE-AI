import tempfile
import unittest
from pathlib import Path

from vice.file_manager import inventory


class FileManagerInventoryTests(unittest.TestCase):
    def test_symlink_root_is_rejected_before_resolution(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            target = base / "target"
            target.mkdir()
            link = base / "link"
            try:
                link.symlink_to(target, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "symbolic link"):
                inventory(str(link))

    def test_file_limit_must_be_within_bounds(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            (base / "one.txt").write_text("one", encoding="utf-8")
            for value in (0, -1, 100001, "not-a-number"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    inventory(str(base), value)

    def test_file_limit_is_respected(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            for name in ("one.txt", "two.txt", "three.txt"):
                (base / name).write_text(name, encoding="utf-8")
            self.assertEqual(len(inventory(str(base), 2)), 2)


if __name__ == "__main__":
    unittest.main()
