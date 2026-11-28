import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.security_settings import set_database_encryption_enabled


class SecuritySettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "config.json"
        self.path.write_text(json.dumps({"model": "local", "search_roots": []}))
        self.patch = patch("vice.security_settings.CONFIG_PATH", self.path)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.addCleanup(self.temp.cleanup)

    def test_encryption_setting_preserves_other_config(self):
        set_database_encryption_enabled(True)
        data = json.loads(self.path.read_text())
        self.assertTrue(data["database_encryption_enabled"])
        self.assertEqual(data["model"], "local")

    def test_disable_persists(self):
        set_database_encryption_enabled(True)
        set_database_encryption_enabled(False)
        self.assertFalse(json.loads(self.path.read_text())["database_encryption_enabled"])

    def test_non_boolean_rejected(self):
        with self.assertRaises(ValueError):
            set_database_encryption_enabled(1)

    def test_malformed_config_not_overwritten(self):
        self.path.write_text("invalid")
        with self.assertRaises(json.JSONDecodeError):
            set_database_encryption_enabled(True)
        self.assertEqual(self.path.read_text(), "invalid")


if __name__ == "__main__":
    unittest.main()
