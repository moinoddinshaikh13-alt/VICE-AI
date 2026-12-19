import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.windows_paths import _KNOWN_FOLDER_IDS, get_known_folder_path, resolve_desktop_folder_target


class DesktopPathResolutionTests(unittest.TestCase):
    def test_simple_folder_name_uses_the_actual_desktop(self):
        with tempfile.TemporaryDirectory() as root:
            desktop = Path(root)
            with patch("vice.windows_paths.get_desktop_path", return_value=desktop):
                target = resolve_desktop_folder_target(
                    "Reports", "Create a Reports folder on my Desktop"
                )
        self.assertEqual(Path(target).resolve(), (desktop / "Reports").resolve())

    def test_model_generated_desktop_path_is_remapped_after_redirection(self):
        with tempfile.TemporaryDirectory() as root:
            desktop = Path(root)
            with patch("vice.windows_paths.get_desktop_path", return_value=desktop):
                target = resolve_desktop_folder_target(
                    r"C:\Users\Example\Desktop\Reports",
                    "Create Reports on the Desktop",
                )
        self.assertEqual(Path(target).resolve(), (desktop / "Reports").resolve())

    def test_unrelated_absolute_path_is_not_remapped(self):
        requested = r"C:\Users\Example\Documents\Reports"
        with tempfile.TemporaryDirectory() as root:
            with patch("vice.windows_paths.get_desktop_path", return_value=Path(root)):
                target = resolve_desktop_folder_target(
                    requested, "Create Reports on my Desktop"
                )
        self.assertEqual(target, requested)

    def test_parent_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            with patch("vice.windows_paths.get_desktop_path", return_value=Path(root)):
                with self.assertRaises(ValueError):
                    resolve_desktop_folder_target(
                        "../Outside", "Create a folder on Desktop"
                    )

    def test_request_without_desktop_does_not_rewrite_target(self):
        requested = "Reports"
        with patch("vice.windows_paths.get_desktop_path") as desktop:
            self.assertEqual(
                resolve_desktop_folder_target(requested, "Create Reports folder"),
                requested,
            )
            desktop.assert_not_called()


    def test_videos_is_a_supported_windows_known_folder(self):
        self.assertIn("videos", _KNOWN_FOLDER_IDS)
        with patch("vice.windows_paths.sys.platform", "linux"):
            self.assertEqual(get_known_folder_path("videos"), Path.home() / "Videos")


if __name__ == "__main__":
    unittest.main()
