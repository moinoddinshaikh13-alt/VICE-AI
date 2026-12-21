import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from vice import database


class DatabaseEncryptionRoutingTests(unittest.TestCase):
    def test_plaintext_mode_uses_standard_sqlite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "vice.db"
            with patch.object(database, "database_encryption_enabled", return_value=False), \
                 patch.object(database.sqlite3, "connect", wraps=database.sqlite3.connect) as connect:
                conn = database.connect_database(path)
                conn.close()
            connect.assert_called_once_with(path)

    def test_windows_database_storage_is_acl_protected_before_sqlite_opens(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "private" / "vice.db"
            path.parent.mkdir()
            path.write_bytes(b"SQLite format 3\x00" + b" " * 32)
            sidecars = [
                Path(str(path) + suffix)
                for suffix in ("-wal", "-shm", "-journal")
            ]
            for sidecar in sidecars:
                sidecar.write_bytes(b"existing private SQLite sidecar")
            events = []

            def protect(target, is_directory=False):
                events.append((str(target), is_directory))
                return True

            with patch.object(database, "_DATABASE_ACL_PATHS", set()), \
                 patch.object(database, "database_path", return_value=path), \
                 patch.object(database.os, "name", "nt"), \
                 patch.object(database, "secure_current_user_acl", side_effect=protect), \
                 patch.object(database, "database_encryption_enabled", return_value=False), \
                 patch.object(database.sqlite3, "connect", return_value=Mock()) as connect:
                database.connect_database()

            self.assertEqual(
                events,
                [(str(path.parent), True), (str(path), False)]
                + [(str(sidecar), False) for sidecar in sidecars],
            )
            connect.assert_called_once_with(path)

    def test_windows_database_acl_is_applied_once_per_path(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "private" / "vice.db"
            path.parent.mkdir()
            path.write_bytes(b"SQLite format 3\x00" + b" " * 32)
            events = []

            def protect(target, is_directory=False):
                events.append((str(target), is_directory))
                return True

            with patch.object(database, "_DATABASE_ACL_PATHS", set()), \
                 patch.object(database, "database_path", return_value=path), \
                 patch.object(database.os, "name", "nt"), \
                 patch.object(database, "secure_current_user_acl", side_effect=protect), \
                 patch.object(database, "database_encryption_enabled", return_value=False), \
                 patch.object(database.sqlite3, "connect", return_value=Mock()) as connect:
                database.connect_database()
                database.connect_database()

            self.assertEqual(events, [(str(path.parent), True), (str(path), False)])
            self.assertEqual(connect.call_count, 2)

    def test_memory_database_skips_windows_acl_changes(self):
        with patch.object(database.os, "name", "nt"), \
             patch.object(database, "secure_current_user_acl") as protect, \
             patch.object(database, "database_encryption_enabled", return_value=False), \
             patch.object(database.sqlite3, "connect", return_value=Mock()) as connect:
            database.connect_database(":memory:")
        protect.assert_not_called()
        connect.assert_called_once_with(":memory:")

    def test_windows_database_acl_does_not_modify_unmanaged_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            managed_path = root / "vice-data" / "vice.db"
            custom_path = root / "user-documents" / "other.db"
            custom_path.parent.mkdir()
            with patch.object(database, "database_path", return_value=managed_path), \
                 patch.object(database.os, "name", "nt"), \
                 patch.object(database, "secure_current_user_acl") as protect, \
                 patch.object(database, "database_encryption_enabled", return_value=False), \
                 patch.object(database.sqlite3, "connect", return_value=Mock()) as connect:
                database.connect_database(custom_path)
            protect.assert_not_called()
            connect.assert_called_once_with(custom_path)

    def test_windows_database_acl_failure_stops_database_open(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "private" / "vice.db"
            path.parent.mkdir()
            with patch.object(database, "_DATABASE_ACL_PATHS", set()), \
                 patch.object(database, "database_path", return_value=path), \
                 patch.object(database.os, "name", "nt"), \
                 patch.object(database, "secure_current_user_acl", side_effect=RuntimeError("ACL denied")), \
                 patch.object(database, "database_encryption_enabled", return_value=False), \
                 patch.object(database.sqlite3, "connect") as connect:
                with self.assertRaisesRegex(RuntimeError, "ACL denied"):
                    database.connect_database()
            connect.assert_not_called()

    def test_encrypted_mode_uses_sqlcipher_and_dpapi_key(self):
        key = bytes(range(32))
        fake_connection = Mock()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "vice.db"
            with patch.object(database, "database_encryption_enabled", return_value=True), \
                 patch("vice.key_store.load_existing_master_key", return_value=key) as load_key, \
                 patch("vice.sqlcipher_backend.connect_encrypted", return_value=fake_connection) as connect:
                result = database.connect_database(path)
        self.assertIs(result, fake_connection)
        load_key.assert_called_once()
        connect.assert_called_once_with(path, key)


    def test_plaintext_mode_refuses_non_sqlite_header(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "vice.db"
            path.write_bytes(b"encrypted-cipher-header")
            with patch.object(database, "database_encryption_enabled", return_value=False):
                with self.assertRaisesRegex(RuntimeError, "does not look like plaintext SQLite"):
                    database.connect_database(path)

    def test_encrypted_mode_does_not_fallback_when_sqlcipher_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "vice.db"
            with patch.object(database, "database_encryption_enabled", return_value=True), \
                 patch("vice.key_store.load_existing_master_key", return_value=bytes(range(32))), \
                 patch("vice.sqlcipher_backend.connect_encrypted", side_effect=RuntimeError("missing SQLCipher")):
                with self.assertRaisesRegex(RuntimeError, "missing SQLCipher"):
                    database.connect_database(path)


    def test_windows_startup_only_attempts_rotation_recovery_when_journal_exists(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "vice.db"
            key_file = Path(folder) / "security" / "master-key.dpapi"
            journal = key_file.with_name(key_file.name + ".rotation.json")
            managed_path = Path(folder) / "managed" / "vice.db"
            with patch.object(database, "database_encryption_enabled", return_value=True), \
                 patch.object(database, "database_path", return_value=managed_path), \
                 patch.object(database.os, "name", "nt"), \
                 patch("vice.key_store.default_key_path", return_value=key_file), \
                 patch("vice.key_store.load_existing_master_key", return_value=bytes(range(32))), \
                 patch("vice.sqlcipher_backend.connect_encrypted", return_value=Mock()) as connect, \
                 patch("vice.key_rotation.recover_pending_key_rotation") as recover:
                database.connect_database(path)
                recover.assert_not_called()
                journal.parent.mkdir(parents=True)
                journal.write_text("pending", encoding="utf-8")
                database.connect_database(path)
            recover.assert_called_once_with(path, key_file)
            self.assertEqual(connect.call_count, 2)



if __name__ == "__main__":
    unittest.main()
