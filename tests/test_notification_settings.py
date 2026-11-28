import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.notification_settings import set_notifications_enabled


class NotificationSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.config = Path(self.temp.name) / "config.json"
        self.original = {"model": "local", "search_roots": ["C:/Docs"]}
        self.config.write_text(json.dumps(self.original))
        self.patch = patch("vice.notification_settings.CONFIG_PATH", self.config)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.addCleanup(self.temp.cleanup)

    def test_enable_preserves_existing_config(self):
        self.assertTrue(set_notifications_enabled(True))
        result = json.loads(self.config.read_text())
        self.assertTrue(result["windows_notifications_enabled"])
        self.assertEqual(result["model"], "local")
        self.assertEqual(result["search_roots"], ["C:/Docs"])

    def test_disable_persists(self):
        set_notifications_enabled(True)
        self.assertFalse(set_notifications_enabled(False))
        self.assertFalse(json.loads(self.config.read_text())["windows_notifications_enabled"])

    def test_invalid_value_rejected(self):
        with self.assertRaises(ValueError):
            set_notifications_enabled(1)

    def test_malformed_config_not_overwritten(self):
        self.config.write_text("not json")
        with self.assertRaises(json.JSONDecodeError):
            set_notifications_enabled(True)
        self.assertEqual(self.config.read_text(), "not json")


if __name__ == "__main__":
    unittest.main()
