import unittest
from types import SimpleNamespace
from unittest.mock import patch

import main as desktop_main


class DesktopUiRuntimeTests(unittest.TestCase):
    def test_device_drawer_python_version_dependency_is_available(self):
        # ViceApp._build() reads this when constructing the device information drawer.
        self.assertTrue(desktop_main.platform.python_version())

    def test_application_discovery_error_is_reported_without_escaping_ui_callback(self):
        app = desktop_main.ViceApp.__new__(desktop_main.ViceApp)
        app.broker = SimpleNamespace(emergency_stopped=False)
        app.discovered_apps = None
        messages = []
        app._append = lambda speaker, message: messages.append((speaker, message))
        with patch("main.discover_applications", side_effect=PermissionError("access denied")):
            self.assertFalse(app._propose_open("Notepad"))
        self.assertIn("Cannot inspect installed applications: access denied", messages[-1][1])
        self.assertEqual(app._last_action_error, "Application discovery failed: access denied")


if __name__ == "__main__":
    unittest.main()
