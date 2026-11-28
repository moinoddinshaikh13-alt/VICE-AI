import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.config import database_encryption_enabled


class DatabaseEncryptionFlagTests(unittest.TestCase):
    def test_missing_config_defaults_to_plaintext_flag_false(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "missing.json"
            with patch("vice.config.CONFIG_PATH", path):
                self.assertFalse(database_encryption_enabled())

    def test_explicit_true_is_read(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps({"database_encryption_enabled": True}))
            with patch("vice.config.CONFIG_PATH", path):
                self.assertTrue(database_encryption_enabled())

    def test_non_boolean_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps({"database_encryption_enabled": "yes"}))
            with patch("vice.config.CONFIG_PATH", path):
                with self.assertRaises(ValueError):
                    database_encryption_enabled()


if __name__ == "__main__":
    unittest.main()
