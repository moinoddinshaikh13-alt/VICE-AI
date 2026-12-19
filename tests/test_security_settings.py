import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from vice.security_settings import set_database_encryption_enabled


class SecuritySettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = self.root / "config.json"
        self.path.write_text(json.dumps({"model": "local", "search_roots": []}))
        self.db = self.root / "vice.db"
        self.patch = patch("vice.security_settings.CONFIG_PATH", self.path)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.db_patch = patch("vice.security_settings.database_path", return_value=self.db)
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.temp.cleanup)

    def test_enable_refuses_missing_database(self):
        with self.assertRaisesRegex(RuntimeError, "before an encrypted database exists"):
            set_database_encryption_enabled(True)
        self.assertNotIn("database_encryption_enabled", json.loads(self.path.read_text()))

    def test_enable_refuses_plaintext_database_without_migrating_it(self):
        original = b"SQLite format 3\\x00" + b"original database bytes"
        self.db.write_bytes(original)
        with self.assertRaisesRegex(RuntimeError, "still plaintext SQLite"):
            set_database_encryption_enabled(True)
        self.assertEqual(self.db.read_bytes(), original)
        self.assertNotIn("database_encryption_enabled", json.loads(self.path.read_text()))

    def test_enable_verifies_sqlcipher_key_and_integrity_before_persisting(self):
        self.db.write_bytes(b"SQLCipher database header")
        connection = Mock()
        connection.execute.return_value.fetchone.return_value = ("ok",)
        key = bytes(range(32))
        with patch("vice.key_store.load_existing_master_key", return_value=key) as load_key, \\
             patch("vice.sqlcipher_backend.connect_encrypted", return_value=connection) as connect:
            self.assertTrue(set_database_encryption_enabled(True))
        load_key.assert_called_once_with()
        connect.assert_called_once_with(self.db, key)
        connection.close.assert_called_once_with()
        saved = json.loads(self.path.read_text())
        self.assertTrue(saved["database_encryption_enabled"])
        self.assertEqual(saved["model"], "local")

    def test_enable_does_not_persist_when_sqlcipher_validation_fails(self):
        self.db.write_bytes(b"SQLCipher database header")
        connection = Mock()
        connection.execute.return_value.fetchone.return_value = ("not ok",)
        with patch("vice.key_store.load_existing_master_key", return_value=bytes(range(32))), \\
             patch("vice.sqlcipher_backend.connect_encrypted", return_value=connection):
            with self.assertRaisesRegex(RuntimeError, "integrity validation"):
                set_database_encryption_enabled(True)
        self.assertNotIn("database_encryption_enabled", json.loads(self.path.read_text()))
        connection.close.assert_called_once_with()

    def test_disable_refuses_encrypted_database_without_changing_config(self):
        self.db.write_bytes(b"SQLCipher database header")
        self.path.write_text(json.dumps({"database_encryption_enabled": True, "model": "local"}))
        with self.assertRaisesRegex(RuntimeError, "Disabling the flag would make it inaccessible"):
            set_database_encryption_enabled(False)
        self.assertTrue(json.loads(self.path.read_text())["database_encryption_enabled"])

    def test_disable_persists_for_plaintext_database(self):
        self.db.write_bytes(b"SQLite format 3\\x00" + b"plaintext database")
        self.path.write_text(json.dumps({"database_encryption_enabled": True, "model": "local"}))
        self.assertFalse(set_database_encryption_enabled(False))
        saved = json.loads(self.path.read_text())
        self.assertFalse(saved["database_encryption_enabled"])
        self.assertEqual(saved["model"], "local")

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
