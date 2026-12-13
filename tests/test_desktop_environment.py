import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.ensure_desktop_environment import (
    desktop_requirements_satisfied,
    ensure_desktop_environment,
    read_pinned_requirements,
)


class DesktopEnvironmentTests(unittest.TestCase):
    def _manifest(self, root: Path) -> Path:
        manifest = root / "desktop-requirements.txt"
        manifest.write_text(
            "# Desktop runtime\nPySide6==6.10.3\nshiboken6==6.10.3\n",
            encoding="utf-8",
        )
        return manifest

    def test_reads_exact_pins_and_ignores_comments(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = self._manifest(Path(directory))
            self.assertEqual(
                read_pinned_requirements(manifest),
                [("PySide6", "6.10.3"), ("shiboken6", "6.10.3")],
            )

    def test_non_exact_requirement_uses_pip_resolution(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "desktop-requirements.txt"
            manifest.write_text("PySide6>=6.10\n", encoding="utf-8")
            self.assertIsNone(read_pinned_requirements(manifest))
            self.assertFalse(desktop_requirements_satisfied(manifest))

    def test_skips_pip_when_all_pinned_versions_are_installed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._manifest(root)
            with patch(
                "scripts.ensure_desktop_environment.metadata.version",
                side_effect=lambda name: "6.10.3",
            ):
                with patch("scripts.ensure_desktop_environment.subprocess.run") as run:
                    self.assertFalse(ensure_desktop_environment(root, "python-test"))
            run.assert_not_called()

    def test_installs_only_when_local_versions_need_reconciliation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._manifest(root)
            with patch(
                "scripts.ensure_desktop_environment.desktop_requirements_satisfied",
                side_effect=[False, True],
            ):
                with patch("scripts.ensure_desktop_environment.subprocess.run") as run:
                    self.assertTrue(ensure_desktop_environment(root, "python-test"))
            command = run.call_args.args[0]
            self.assertNotIn("--only-binary=:all:", command)
            self.assertIn("--prefer-binary", command)
            self.assertIn("--retries", command)
            self.assertIn("--timeout", command)
            self.assertIn("-r", command)
            run.assert_called_once()

    def test_missing_desktop_manifest_fails_clearly(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                ensure_desktop_environment(Path(directory), "python-test")


if __name__ == "__main__":
    unittest.main()
