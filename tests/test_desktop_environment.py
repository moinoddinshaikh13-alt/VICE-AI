import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.ensure_desktop_environment import (
    desktop_requirements_satisfied,
    ensure_desktop_environment,
    read_requirements,
)


class DesktopEnvironmentTests(unittest.TestCase):
    def _manifest(self, root: Path) -> Path:
        manifest = root / "desktop-requirements.txt"
        manifest.write_text(
            "# Desktop runtime\n"
            "PySide6==6.10.3\n"
            "shiboken6==6.10.3\n"
            "PyOpenGL>=3.1.7\n"
            "numpy>=1.26.0\n",
            encoding="utf-8",
        )
        return manifest

    def _installed_versions(self, name: str) -> str:
        versions = {
            "PySide6": "6.10.3",
            "shiboken6": "6.10.3",
            "PyOpenGL": "4.0.0",
            "numpy": "2.3.2",
        }
        return versions[name]

    def test_reads_exact_and_ranged_requirements_and_ignores_comments(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = self._manifest(Path(directory))
            self.assertEqual(
                [str(item) for item in read_requirements(manifest)],
                [
                    "PySide6==6.10.3",
                    "shiboken6==6.10.3",
                    "PyOpenGL>=3.1.7",
                    "numpy>=1.26.0",
                ],
            )

    def test_accepts_installed_versions_that_satisfy_minimums(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = self._manifest(Path(directory))
            with patch(
                "scripts.ensure_desktop_environment.metadata.version",
                side_effect=self._installed_versions,
            ):
                self.assertTrue(desktop_requirements_satisfied(manifest))

    def test_rejects_installed_version_below_minimum(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = self._manifest(Path(directory))
            def installed(name: str) -> str:
                if name == "numpy":
                    return "1.25.9"
                return self._installed_versions(name)
            with patch(
                "scripts.ensure_desktop_environment.metadata.version",
                side_effect=installed,
            ):
                self.assertFalse(desktop_requirements_satisfied(manifest))

    def test_pip_specific_directives_fall_back_to_pip_resolution(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "desktop-requirements.txt"
            manifest.write_text("--index-url https://example.invalid/simple\nPySide6>=6.10\n", encoding="utf-8")
            self.assertIsNone(read_requirements(manifest))
            self.assertFalse(desktop_requirements_satisfied(manifest))

    def test_skips_pip_when_all_manifest_versions_are_satisfied(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._manifest(root)
            with patch(
                "scripts.ensure_desktop_environment.metadata.version",
                side_effect=self._installed_versions,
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
