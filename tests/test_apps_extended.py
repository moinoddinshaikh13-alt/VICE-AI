import json
import unittest
from unittest.mock import patch

from vice.apps import _parse_start_apps, launch_application


class PackagedApplicationDiscoveryTests(unittest.TestCase):
    def test_parses_registered_packaged_apps(self):
        result = _parse_start_apps(json.dumps([
            {"Name": "WhatsApp", "AppID": "5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App"},
            {"Name": "Invalid", "AppID": "C:\\Windows\\something.exe"},
            {"Name": "", "AppID": "Package!App"},
        ]))
        self.assertIn("whatsapp", result)
        self.assertEqual(
            result["whatsapp"][1],
            "shell:AppsFolder\\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App",
        )
        self.assertNotIn("invalid", result)

    def test_malformed_start_app_json_returns_empty_inventory(self):
        self.assertEqual(_parse_start_apps("not-json"), {})

    def test_windows_shell_targets_use_shell_execute_not_popen(self):
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.os.startfile", create=True
        ) as startfile, patch("vice.apps.subprocess.Popen") as popen:
            result = launch_application(["shell:RecycleBinFolder"])
        self.assertIsNone(result)
        startfile.assert_called_once_with("shell:RecycleBinFolder")
        popen.assert_not_called()

    def test_windows_settings_uri_uses_shell_execute(self):
        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.os.startfile", create=True
        ) as startfile, patch("vice.apps.subprocess.Popen") as popen:
            result = launch_application(["ms-settings:"])
        self.assertIsNone(result)
        startfile.assert_called_once_with("ms-settings:")
        popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
