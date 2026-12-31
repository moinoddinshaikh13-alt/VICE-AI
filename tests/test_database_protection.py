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
        connection = sqlite3.connect(self.database)
        try:
            connection.execute("CREATE TABLE notes (body TEXT)")
            connection.execute("INSERT INTO notes(body) VALUES ('private record')")
            connection.commit()
        finally:
            connection.close()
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


    def test_status_reports_unencrypted_database_and_sqlcipher_availability(self):
        with patch.object(database_protection, "database_encryption_enabled", return_value=False), \
             patch.object(database_protection, "database_path", return_value=self.database):
            status = database_protection.database_protection_status()
        self.assertEqual(status["state"], "unencrypted")
        self.assertFalse(status["encrypted"])
        self.assertTrue(status["sqlcipher_available"])
        self.assertIn("not equivalent to encryption", status["message"])

    def test_status_reports_missing_key_for_encrypted_database(self):
        self.database.write_bytes(b"SQLCipher encrypted database header")
        with patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch.object(database_protection, "database_path", return_value=self.database):
            status = database_protection.database_protection_status()
        self.assertEqual(status["state"], "key_missing")
        self.assertEqual(status["key_state"], "missing")

    def test_status_validates_encrypted_database_with_protected_key(self):
        self.database.write_bytes(b"SQLCipher encrypted database header")
        key_path = database_protection.default_key_path()
        key_path.parent.mkdir(parents=True, exist_ok=True)
        key_path.write_bytes(b"protected-key-placeholder")
        self.addCleanup(lambda: key_path.unlink(missing_ok=True))
        connection = Mock()
        connection.execute.return_value.fetchone.return_value = ("ok",)
        with patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch.object(database_protection, "database_path", return_value=self.database), \
             patch("vice.key_store._default_protector", return_value=(Mock(), lambda _blob: self.key)), \
             patch("vice.sqlcipher_backend.connect_encrypted", return_value=connection) as connect:
            status = database_protection.database_protection_status()
        connect.assert_called_once_with(self.database, self.key)
        self.assertEqual(status["state"], "encrypted")
        self.assertEqual(status["key_state"], "valid")
        connection.close.assert_called_once_with()

    def test_status_does_not_trigger_pending_key_rotation_recovery(self):
        self.database.write_bytes(b"SQLCipher encrypted database header")
        key_path = database_protection.default_key_path()
        key_path.parent.mkdir(parents=True, exist_ok=True)
        journal = key_path.with_name(key_path.name + ".rotation.json")
        journal.write_text("pending", encoding="utf-8")
        self.addCleanup(lambda: journal.unlink(missing_ok=True))
        with patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch.object(database_protection, "database_path", return_value=self.database):
            status = database_protection.database_protection_status()
        self.assertEqual(status["state"], "rotation_recovery_pending")
        self.assertEqual(status["key_state"], "rotation_pending")

    def test_status_detects_configuration_database_header_mismatch(self):
        with patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch.object(database_protection, "database_path", return_value=self.database):
            status = database_protection.database_protection_status()
        self.assertEqual(status["state"], "config_database_mismatch")

    def test_rotation_creates_full_backup_and_validates_new_key(self):
        recovery = self.root.parent / (self.root.name + "-rotated.vicekey")
        backup = self.root / "pre-rotation.vicebackup"
        connection = Mock()
        connection.execute.return_value.fetchone.return_value = ("ok",)
        rotated = {"status": "rotated", "recovery_file": str(recovery)}
        with patch.object(database_protection, "_ensure_windows_dpapi"), \
             patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch.object(database_protection, "database_path", return_value=self.database), \
             patch.object(database_protection.database, "database_exclusive", return_value=nullcontext()), \
             patch("vice.encrypted_backup.create_encrypted_backup", return_value=backup) as create_backup, \
             patch("vice.key_rotation.rotate_encrypted_database_key", return_value=rotated) as rotate, \
             patch.object(database_protection.database, "connect_database", return_value=connection):
            result = database_protection.rotate_database_encryption_key(
                "different backup passphrase", recovery, "separate recovery passphrase"
            )
        create_backup.assert_called_once_with(
            None, "different backup passphrase", _include_pairing_for_recovery=True
        )
        rotate.assert_called_once_with(
            self.database, backup, "different backup passphrase",
            recovery.resolve(), "separate recovery passphrase",
        )
        connection.close.assert_called_once_with()
        self.assertEqual(result["backup"], str(backup))

    def test_recovery_verifies_key_before_installing_and_reopens_database(self):
        key_path = database_protection.default_key_path()
        recovery = self.root.parent / (self.root.name + "-recover.vicekey")
        recovery.write_bytes(b"encrypted recovery envelope")
        self.addCleanup(lambda: recovery.unlink(missing_ok=True))
        verified_connection = Mock()
        verified_connection.execute.return_value.fetchone.return_value = ("ok",)
        reopened_connection = Mock()
        reopened_connection.execute.return_value.fetchone.return_value = ("ok",)
        with patch.object(database_protection, "_ensure_windows_dpapi"), \
             patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch.object(database_protection, "database_path", return_value=self.database), \
             patch.object(database_protection.database, "database_exclusive", return_value=nullcontext()), \
             patch("vice.key_recovery.import_recovery_file", return_value=self.key) as import_key, \
             patch("vice.sqlcipher_backend.connect_encrypted", return_value=verified_connection) as connect, \
             patch("vice.key_store.store_master_key", return_value=key_path) as store_key, \
             patch.object(database_protection.database, "connect_database", return_value=reopened_connection):
            result = database_protection.recover_database_master_key(
                recovery, "separate recovery passphrase"
            )
        import_key.assert_called_once_with(recovery, "separate recovery passphrase")
        connect.assert_called_once_with(self.database, self.key)
        store_key.assert_called_once_with(self.key, key_path)
        verified_connection.close.assert_called_once_with()
        reopened_connection.close.assert_called_once_with()
        self.assertEqual(result["status"], "recovered")

    def test_recovery_never_overwrites_existing_key_file(self):
        key_path = database_protection.default_key_path()
        key_path.parent.mkdir(parents=True, exist_ok=True)
        key_path.write_bytes(b"preserve this protected key")
        self.addCleanup(lambda: key_path.unlink(missing_ok=True))
        with patch.object(database_protection, "_ensure_windows_dpapi"), \
             patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch("vice.key_recovery.import_recovery_file") as import_key:
            with self.assertRaisesRegex(FileExistsError, "will not overwrite"):
                database_protection.recover_database_master_key(
                    "recovery.vicekey", "separate recovery passphrase"
                )
        self.assertEqual(key_path.read_bytes(), b"preserve this protected key")
        import_key.assert_not_called()

    def test_invalid_existing_key_is_quarantined_only_after_recovery_key_verifies(self):
        key_path = database_protection.default_key_path()
        key_path.parent.mkdir(parents=True, exist_ok=True)
        original = b"corrupt protected key bytes"
        key_path.write_bytes(original)
        self.recovery.write_bytes(b"authenticated recovery envelope")
        self.addCleanup(lambda: key_path.unlink(missing_ok=True))
        connection = Mock()
        connection.execute.return_value.fetchone.return_value = ("ok",)
        reopened = Mock()
        reopened.execute.return_value.fetchone.return_value = ("ok",)

        def reject_existing_key(_blob):
            raise ValueError("DPAPI cannot unprotect corrupt test key")

        protect = lambda key: b"TEST-PROTECTED:" + key[::-1]
        with patch.object(database_protection, "_ensure_windows_dpapi"), \
             patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch.object(database_protection, "database_path", return_value=self.database), \
             patch.object(database_protection.database, "database_exclusive", return_value=nullcontext()), \
             patch("vice.key_recovery.import_recovery_file", return_value=self.key), \
             patch("vice.sqlcipher_backend.connect_encrypted", return_value=connection), \
             patch("vice.key_store._default_protector", return_value=(protect, reject_existing_key)), \
             patch.object(database_protection.database, "connect_database", return_value=reopened), \
             patch("vice.key_store.secure_current_user_acl"):
            result = database_protection.recover_database_master_key(
                self.recovery, "separate recovery passphrase", replace_invalid_key=True
            )

        quarantined = Path(result["quarantined_invalid_key_file"])
        self.assertTrue(quarantined.is_file())
        self.assertEqual(quarantined.read_bytes(), original)
        self.assertTrue(key_path.is_file())
        self.assertEqual(key_path.read_bytes(), protect(self.key))
        self.assertEqual(result["status"], "recovered")
        self.assertEqual(result["key_file"], str(key_path))
        self.assertEqual(connection.execute.call_count, 1)
        self.assertEqual(reopened.execute.return_value.fetchone.return_value, ("ok",))
        self.addCleanup(lambda: quarantined.unlink(missing_ok=True))

    def test_explicit_invalid_key_recovery_never_replaces_a_valid_existing_key(self):
        key_path = database_protection.default_key_path()
        key_path.parent.mkdir(parents=True, exist_ok=True)
        original = b"valid protected key bytes"
        key_path.write_bytes(original)
        self.recovery.write_bytes(b"authenticated recovery envelope")
        self.addCleanup(lambda: key_path.unlink(missing_ok=True))
        connection = Mock()
        connection.execute.return_value.fetchone.return_value = ("ok",)
        unprotect = lambda _blob: self.key
        protect = lambda key: b"TEST-PROTECTED:" + key
        with patch.object(database_protection, "_ensure_windows_dpapi"), \
             patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch.object(database_protection, "database_path", return_value=self.database), \
             patch.object(database_protection.database, "database_exclusive", return_value=nullcontext()), \
             patch("vice.key_recovery.import_recovery_file", return_value=self.key), \
             patch("vice.sqlcipher_backend.connect_encrypted", return_value=connection), \
             patch("vice.key_store._default_protector", return_value=(protect, unprotect)), \
             patch("vice.key_store.store_master_key") as store:
            with self.assertRaisesRegex(FileExistsError, "will not replace a valid key"):
                database_protection.recover_database_master_key(
                    self.recovery, "separate recovery passphrase", replace_invalid_key=True
                )
        self.assertEqual(key_path.read_bytes(), original)
        store.assert_not_called()

    def test_invalid_key_is_not_quarantined_when_recovery_key_fails_database_integrity(self):
        key_path = database_protection.default_key_path()
        key_path.parent.mkdir(parents=True, exist_ok=True)
        original = b"corrupt protected key bytes"
        key_path.write_bytes(original)
        self.recovery.write_bytes(b"authenticated recovery envelope")
        self.addCleanup(lambda: key_path.unlink(missing_ok=True))
        connection = Mock()
        connection.execute.return_value.fetchone.return_value = ("database malformed",)

        with patch.object(database_protection, "_ensure_windows_dpapi"), \
             patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch.object(database_protection, "database_path", return_value=self.database), \
             patch.object(database_protection.database, "database_exclusive", return_value=nullcontext()), \
             patch("vice.key_recovery.import_recovery_file", return_value=self.key), \
             patch("vice.sqlcipher_backend.connect_encrypted", return_value=connection), \
             patch("vice.key_store.store_master_key") as store:
            with self.assertRaisesRegex(RuntimeError, "recovery key did not pass"):
                database_protection.recover_database_master_key(
                    self.recovery, "separate recovery passphrase", replace_invalid_key=True
                )
        self.assertEqual(key_path.read_bytes(), original)
        store.assert_not_called()

    def test_failed_key_installation_restores_quarantined_invalid_key(self):
        key_path = database_protection.default_key_path()
        key_path.parent.mkdir(parents=True, exist_ok=True)
        original = b"corrupt protected key bytes"
        key_path.write_bytes(original)
        self.recovery.write_bytes(b"authenticated recovery envelope")
        self.addCleanup(lambda: key_path.unlink(missing_ok=True))
        connection = Mock()
        connection.execute.return_value.fetchone.return_value = ("ok",)

        def reject_existing_key(_blob):
            raise ValueError("DPAPI cannot unprotect corrupt test key")

        protect = lambda key: b"TEST-PROTECTED:" + key[::-1]
        with patch.object(database_protection, "_ensure_windows_dpapi"), \
             patch.object(database_protection, "database_encryption_enabled", return_value=True), \
             patch.object(database_protection, "database_path", return_value=self.database), \
             patch.object(database_protection.database, "database_exclusive", return_value=nullcontext()), \
             patch("vice.key_recovery.import_recovery_file", return_value=self.key), \
             patch("vice.sqlcipher_backend.connect_encrypted", return_value=connection), \
             patch("vice.key_store._default_protector", return_value=(protect, reject_existing_key)), \
             patch("vice.key_store.store_master_key", side_effect=OSError("simulated key-store write failure")), \
             patch("vice.key_store.secure_current_user_acl"):
            with self.assertRaisesRegex(OSError, "simulated key-store write failure"):
                database_protection.recover_database_master_key(
                    self.recovery, "separate recovery passphrase", replace_invalid_key=True
                )
        self.assertTrue(key_path.is_file())
        self.assertEqual(key_path.read_bytes(), original)
        self.assertEqual(
            list(key_path.parent.glob(key_path.name + ".invalid-*")),
            [],
            "The invalid original should be restored when installation fails.",
        )

if __name__ == "__main__":
    unittest.main()
