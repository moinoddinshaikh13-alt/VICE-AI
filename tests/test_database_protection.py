import sqlite3
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, patch

from vice import database_protection


class DatabaseProtectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.database = self.root / "vice.db"
        with sqlite3.connect(self.database) as connection:
            connection.execute("CREATE TABLE notes (body TEXT)")
            connection.execute("INSERT INTO notes(body) VALUES ('private record')")
        self.backup = self.root / "vice-encrypted-recovery.vicebackup"
        self.recovery = self.root.parent / (self.root.name + "-master-key.vicekey")
        self.key = bytes(range(32))
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(lambda: self.recovery.unlink(missing_ok=True))
        self.sqlcipher_patcher = patch("vice.sqlcipher_backend.load_sqlcipher")
        self.sqlcipher_mock = self.sqlcipher_patcher.start()
        self.addCleanup(self.sqlcipher_patcher.stop)
        self.key_path_patcher = patch(
            "vice.database_protection.default_key_path",
            return_value=self.root.parent / "ViceAI" / "security" / "master-key.dpapi",
        )
        self.key_path_patcher.start()
        self.addCleanup(self.key_path_patcher.stop)

    def _patch_workflow(self):
        connection = Mock()
        connection.execute.return_value.fetchone.return_value = ("ok",)
        stack = [
            patch.object(database_protection, "_ensure_windows_dpapi"),
            patch.object(database_protection, "database_path", return_value=self.database),
            patch.object(database_protection, "database_encryption_enabled", return_value=False),
            patch.object(database_protection.database, "database_exclusive", return_value=nullcontext()),
            patch("vice.encrypted_backup.create_encrypted_backup", return_value=self.backup),
            patch("vice.key_store.load_or_create_master_key", return_value=self.key),
            patch("vice.key_recovery.export_recovery_file", side_effect=lambda key, path, passphrase: Path(path)),
            patch("vice.key_recovery.import_recovery_file", return_value=self.key),
            patch("vice.sqlcipher_backend.migrate_plaintext_database", return_value={
                "cipher_version": "SQLCipher 4", "tables": 1, "rows": 1,
            }),
            patch("vice.security_settings.set_database_encryption_enabled", return_value=True),
            patch.object(database_protection.database, "connect_database", return_value=connection),
        ]
        return stack, connection

    def test_workflow_creates_full_recovery_snapshot_then_migrates_and_enables(self):
        stack, connection = self._patch_workflow()
        with stack[0], stack[1], stack[2], stack[3], stack[4] as backup, stack[5] as key, stack[6] as export, stack[7] as imported, stack[8] as migrate, stack[9] as enable, stack[10]:
            result = database_protection.enable_database_encryption(
                "different backup passphrase",
                self.recovery.resolve(),
                "separate recovery passphrase",
            )
        backup.assert_called_once_with(
            None, "different backup passphrase", _include_pairing_for_recovery=True
        )
        key.assert_called_once_with()
        export.assert_called_once_with(self.key, self.recovery.resolve(), "separate recovery passphrase")
        imported.assert_called_once_with(self.recovery.resolve(), "separate recovery passphrase")
        migrate.assert_called_once_with(
            self.database, self.key, self.backup, "different backup passphrase"
        )
        enable.assert_called_once_with(True)
        connection.close.assert_called_once_with()
        self.assertTrue(result["encryption_enabled"])
        self.assertEqual(result["cipher_version"], "SQLCipher 4")

    def test_rejects_same_backup_and_recovery_passphrase_before_writing(self):
        with patch.object(database_protection, "_ensure_windows_dpapi"):
            with self.assertRaisesRegex(ValueError, "different passphrases"):
                database_protection.enable_database_encryption(
                    "same passphrase 123", self.recovery.resolve(), "same passphrase 123"
                )

    def test_recovery_file_must_be_outside_vice_database_directory(self):
        stack, _ = self._patch_workflow()
        with stack[0], stack[1], stack[2], stack[3], stack[4] as backup:
            with self.assertRaisesRegex(ValueError, "outside VICE's local data directory"):
                database_protection.enable_database_encryption(
                    "different backup passphrase",
                    (self.database.parent / "recovery.vicekey").resolve(),
                    "separate recovery passphrase",
                )
        backup.assert_not_called()

    def test_recovery_file_must_be_outside_full_vice_app_data_root(self):
        stack, _ = self._patch_workflow()
        internal_path = self.root.parent / "ViceAI" / "security" / "recovery.vicekey"
        with stack[0], stack[1], stack[2], stack[3], stack[4] as backup:
            with self.assertRaisesRegex(ValueError, "outside VICE's local data directory"):
                database_protection.enable_database_encryption(
                    "different backup passphrase", internal_path.resolve(),
                    "separate recovery passphrase",
                )
        backup.assert_not_called()

    def test_sqlcipher_preflight_fails_before_backup_or_key_creation(self):
        from vice.sqlcipher_backend import SQLCipherUnavailable

        stack, _ = self._patch_workflow()
        with patch("vice.sqlcipher_backend.load_sqlcipher", side_effect=SQLCipherUnavailable("SQLCipher driver missing")):
            with stack[0], stack[1], stack[2], stack[3], stack[4] as backup, stack[5] as key:
                with self.assertRaisesRegex(RuntimeError, "SQLCipher"):
                    database_protection.enable_database_encryption(
                        "different backup passphrase", self.recovery.resolve(),
                        "separate recovery passphrase",
                    )
        backup.assert_not_called()
        key.assert_not_called()

    def test_existing_recovery_file_is_never_overwritten(self):
        self.recovery.write_bytes(b"user recovery file")
        stack, _ = self._patch_workflow()
        with stack[0], stack[1], stack[2], stack[3], stack[4] as backup:
            with self.assertRaises(FileExistsError):
                database_protection.enable_database_encryption(
                    "different backup passphrase", self.recovery.resolve(),
                    "separate recovery passphrase",
                )
        backup.assert_not_called()

    def test_recovery_key_mismatch_aborts_before_live_database_migration(self):
        stack, _ = self._patch_workflow()
        with stack[0], stack[1], stack[2], stack[3], stack[4], stack[5], stack[6], stack[7] as imported, stack[8] as migrate:
            imported.return_value = bytes(reversed(range(32)))
            with self.assertRaisesRegex(RuntimeError, "did not reproduce"):
                database_protection.enable_database_encryption(
                    "different backup passphrase", self.recovery.resolve(),
                    "separate recovery passphrase",
                )
        migrate.assert_not_called()

    def test_migration_failure_preserves_recovery_file_and_backup(self):
        stack, _ = self._patch_workflow()
        with stack[0], stack[1], stack[2], stack[3], stack[4], stack[5], stack[6] as export, stack[7], stack[8] as migrate:
            export.side_effect = lambda key, path, passphrase: (
                Path(path).write_bytes(b"verified recovery file") and Path(path)
            )
            migrate.side_effect = RuntimeError("test migration failure")
            with self.assertRaisesRegex(RuntimeError, "test migration failure"):
                database_protection.enable_database_encryption(
                    "different backup passphrase", self.recovery.resolve(),
                    "separate recovery passphrase",
                )
        self.assertTrue(self.recovery.is_file())

    def test_configuration_failure_after_migration_reports_preserved_recovery_paths(self):
        stack, _ = self._patch_workflow()
        with stack[0], stack[1], stack[2], stack[3], stack[4], stack[5], stack[6] as export, stack[7], stack[8] as migrate, stack[9] as enable:
            export.side_effect = lambda key, path, passphrase: (
                Path(path).write_bytes(b"verified recovery file") and Path(path)
            )
            enable.side_effect = OSError("config disk failure")
            with self.assertRaisesRegex(RuntimeError, "Do not restart or delete recovery files"):
                database_protection.enable_database_encryption(
                    "different backup passphrase", self.recovery.resolve(),
                    "separate recovery passphrase",
                )
        migrate.assert_called_once()
        self.assertTrue(self.recovery.is_file())

    def test_rejects_non_sqlite_database_before_creating_recovery_material(self):
        self.database.write_bytes(b"not a sqlite database")
        stack, _ = self._patch_workflow()
        with stack[0], stack[1], stack[2], stack[3], stack[4] as backup:
            with self.assertRaisesRegex(RuntimeError, "not plaintext SQLite"):
                database_protection.enable_database_encryption(
                    "different backup passphrase", self.recovery.resolve(),
                    "separate recovery passphrase",
                )
        backup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
