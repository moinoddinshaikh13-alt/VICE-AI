import unittest
from unittest.mock import patch

from vice.apps import _parse_display_icon


class RegistryApplicationDiscoveryTests(unittest.TestCase):
    def test_extracts_existing_executable_from_display_icon(self):
        with patch("vice.apps.Path.is_file", return_value=True), patch(
            "vice.apps.Path.resolve", return_value="C:/Games/FC26.exe"
        ):
            self.assertEqual(
                _parse_display_icon('"C:\\Games\\FC26.exe",0'),
                "C:/Games/FC26.exe",
            )

    def test_rejects_non_executable_and_missing_icons(self):
        with patch("vice.apps.Path.is_file", return_value=False):
            self.assertIsNone(_parse_display_icon('"C:\\Games\\FC26.exe",0'))
        self.assertIsNone(_parse_display_icon("uninstall.exe /remove"))


if __name__ == "__main__":
    unittest.main()
