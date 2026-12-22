import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, call, patch

from vice import security_workflow as workflow


class SecurityWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.backup_passphrase = "backup passphrase 2026"
        self.recovery_passphrase = "different recovery phrase 2026"
        self.key = bytes(range(32))

    def test_enable_database_encryption_orders_backup_recovery_migration_and_flag(self):
        backup = Path("encrypted-pre-migration.vicebackup")
        recovery = Path("off-device.vicekey")
        migration = {
            "database": "vice.db",
            "tables": 12,
            "rows": 88,
        }
        with patch.object(workflow, "database_encryption_enabled", return_value=False), \
             patch.object(workflow, "load_sqlcipher") as load_sqlcipher, \
             patch.object(workflow.database, "database_exclusive", return_value=nullcontext()), \
             patch.object(workflow, "create_encrypted_backup", return_value=backup) as create_backup, \
             patch.object(workflow, "load_or_create_master_key", return_value=self.key) as load_key, \
             patch.object(workflow, "export_recovery_file", return_value=recovery) as export_recovery, \
             patch.object(workflow, "migrate_plaintext_database", return_value=migration) as migrate, \
             patch.object(workflow, "set_database_encryption_enabled") as set_flag, \
             patch.object(workflow.database, "initialize") as initialize:
            result = workflow.enable_database_encryption(
                self.backup_passphrase, recovery, self.recovery_passphrase
            )

        load_sqlcipher.assert_called_once_with()
        create_backup.assert_called_once_with(None, self.backup_passphrase)
        load_key.assert_called_once_with()
        export_recovery.assert_called_once_with(self.key, recovery, self.recovery_passphrase)
        migrate.assert_called_once_with(
            workflow.database_path(), self.key, backup, self.backup_passphrase
        )
        set_flag.assert_called_once_with(True)
        initialize.assert_called_once_with()
        self.assertEqual(result["status"], "encrypted")
        self.assertEqual(result["backup"], str(backup))
        self.assertEqual(result["recovery_file"], str(recovery))
        self.assertNotIn("passphrase", str(result).lower())

    def test_enable_rejects_reused_passphrase_before_creating_artifacts(self):
        with patch.object(workflow, "create_encrypted_backup") as create_backup:
            with self.assertRaisesRegex(ValueError, "separate passphrases"):
                workflow.enable_database_encryption(
                    self.backup_passphrase, "recovery.vicekey", self.backup_passphrase
                )
        create_backup.assert_not_called()

    def test_failed_migration_retains_and_reports_encrypted_recovery_artifacts(self):
        backup = Path("retained.vicebackup")
        recovery = Path("retained.vicekey")
        with patch.object(workflow, "database_encryption_enabled", return_value=False), \
             patch.object(workflow, "load_sqlcipher"), \
             patch.object(workflow.database, "database_exclusive", return_value=nullcontext()), \
             patch.object(workflow, "create_encrypted_backup", return_value=backup), \
             patch.object(workflow, "load_or_create_master_key", return_value=self.key), \
             patch.object(workflow, "export_recovery_file", return_value=recovery), \
             patch.object(workflow, "migrate_plaintext_database", side_effect=ValueError("integrity mismatch")), \
             patch.object(workflow, "set_database_encryption_enabled") as set_flag, \
             patch.object(workflow.database, "initialize") as initialize:
            with self.assertRaisesRegex(RuntimeError, "retained.vicebackup.*retained.vicekey"):
                workflow.enable_database_encryption(
                    self.backup_passphrase, recovery, self.recovery_passphrase
                )
        set_flag.assert_not_called()
        initialize.assert_not_called()

    def test_rotation_creates_backup_and_uses_distinct_recovery_material(self):
        backup = Path("pre-rotation.vicebackup")
        recovery = Path("new-key.vicekey")
        rotated = {"rotation": "completed", "tables": 8, "rows": 20}
        with patch.object(workflow, "database_encryption_enabled", return_value=True), \
             patch.object(workflow, "load_sqlcipher"), \
             patch.object(workflow.database, "database_exclusive", return_value=nullcontext()), \
             patch.object(workflow, "create_encrypted_backup", return_value=backup), \
             patch.object(workflow, "rotate_encrypted_database_key", return_value=rotated) as rotate, \
             patch.object(workflow.database, "initialize") as initialize:
            result = workflow.rotate_database_encryption_key(
                self.backup_passphrase, recovery, self.recovery_passphrase
            )
        rotate.assert_called_once_with(
            workflow.database_path(), backup, self.backup_passphrase,
            recovery, self.recovery_passphrase,
        )
        initialize.assert_called_once_with()
        self.assertEqual(result, rotated)

    def test_recovery_verifies_database_before_installing_missing_key(self):
        with tempfile.TemporaryDirectory() as temp:
            key_path = Path(temp) / "master-key.dpapi"
            recovered_file = Path(temp) / "recovery.vicekey"
            connection = Mock()
            connection.execute.return_value.fetchone.return_value = ("ok",)
            with patch.object(workflow, "database_encryption_enabled", return_value=True), \
                 patch.object(workflow, "load_sqlcipher"), \
                 patch.object(workflow.database, "database_exclusive", return_value=nullcontext()), \
                 patch.object(workflow, "default_key_path", return_value=key_path), \
                 patch.object(workflow, "import_recovery_file", return_value=self.key) as import_key, \
                 patch.object(workflow, "connect_encrypted", return_value=connection) as connect, \
                 patch.object(workflow, "store_master_key", return_value=key_path) as store_key, \
                 patch.object(workflow.database, "initialize") as initialize:
                result = workflow.recover_database_master_key(
                    recovered_file, self.recovery_passphrase
                )
            import_key.assert_called_once_with(recovered_file, self.recovery_passphrase)
            connect.assert_called_once_with(workflow.database_path(), self.key)
            connection.close.assert_called_once_with()
            store_key.assert_called_once_with(self.key)
            initialize.assert_called_once_with()
            self.assertEqual(result["status"], "recovered")

    def test_recovery_does_not_overwrite_existing_protected_key(self):
        with tempfile.TemporaryDirectory() as temp:
            key_path = Path(temp) / "master-key.dpapi"
            key_path.write_bytes(b"preserve-existing-key")
            with patch.object(workflow, "database_encryption_enabled", return_value=True), \
                 patch.object(workflow, "load_sqlcipher"), \
                 patch.object(workflow, "default_key_path", return_value=key_path), \
                 patch.object(workflow, "import_recovery_file") as import_key:
                with self.assertRaisesRegex(FileExistsError, "will not overwrite"):
                    workflow.recover_database_master_key("recovery.vicekey", self.recovery_passphrase)
            self.assertEqual(key_path.read_bytes(), b"preserve-existing-key")
            import_key.assert_not_called()

    def test_status_warns_when_config_says_off_and_database_is_plaintext(self):
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "vice.db"
            db.write_bytes(b"SQLite format 3\x00" + b"database")
            with patch.object(workflow, "database_encryption_enabled", return_value=False), \
                 patch.object(workflow, "database_path", return_value=db), \
                 patch.object(workflow, "load_sqlcipher"), \
                 patch.object(workflow, "default_key_path", return_value=Path(temp) / "missing.dpapi"):
                status = workflow.database_protection_status()
        self.assertEqual(status["state"], "unencrypted")
        self.assertFalse(status["encrypted"])
        self.assertIn("not equivalent to encryption", status["message"])

    def test_status_detects_encrypted_flag_with_plaintext_database(self):
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "vice.db"
            db.write_bytes(b"SQLite format 3\x00" + b"database")
            with patch.object(workflow, "database_encryption_enabled", return_value=True), \
                 patch.object(workflow, "database_path", return_value=db), \
                 patch.object(workflow, "load_sqlcipher"), \
                 patch.object(workflow, "default_key_path", return_value=Path(temp) / "missing.dpapi"):
                status = workflow.database_protection_status()
        self.assertEqual(status["state"], "config_database_mismatch")
        self.assertIn("Do not change the flag", status["message"])


if __name__ == "__main__":
    unittest.main()
