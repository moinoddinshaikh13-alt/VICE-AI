import json
import sqlite3
import tempfile
from datetime import datetime, timezone
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import database
from vice.encrypted_backup import (
    create_encrypted_backup, inspect_encrypted_backup, restore_encrypted_backup
)


class EncryptedBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.db = self.base / "vice.db"
        self.config = self.base / "config.json"
        self.config.write_text(json.dumps({
            "ollama_base_url": "http://127.0.0.1:11434",
            "model": "local", "system_prompt": "test", "search_roots": []
        }), encoding="utf-8")
        self.patches = [
            patch("vice.database.database_path", return_value=self.db),
            patch("vice.encrypted_backup.database_path", return_value=self.db),
            patch("vice.encrypted_backup.CONFIG_PATH", self.config),
            patch("vice.encrypted_backup.ROOT", self.base),
            patch("vice.database.database_encryption_enabled", return_value=False),
            patch("vice.encrypted_backup.database_encryption_enabled", return_value=False),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.temp.cleanup)
        database.initialize()
        database.add_message("user", "current secret")
        self.passphrase = "a sufficiently long backup passphrase"

    def test_encrypted_backup_round_trip_and_inspection(self):
        target = self.base / "first.vicebackup"
        result = create_encrypted_backup(target, self.passphrase)
        self.assertEqual(result, target.resolve())
        raw = target.read_bytes()
        self.assertNotIn(b"current secret", raw)
        inspected = inspect_encrypted_backup(target)
        self.assertTrue(inspected["encrypted"])
        self.assertEqual(inspected["kdf"], "scrypt")

    def test_restore_restores_data_and_creates_encrypted_pre_restore_backup(self):
        database.create_notification(
            "encrypted-notification-1", "Important", "Encrypted history.", "error", "test"
        )
        target = create_encrypted_backup(self.base / "restore.vicebackup", self.passphrase)
        database.add_message("user", "later secret")
        database.create_notification(
            "encrypted-notification-later", "Later", "Must be replaced.", "info", "test"
        )
        result = restore_encrypted_backup(target, self.passphrase)
        self.assertTrue(Path(result["pre_restore_backup"]).exists())
        self.assertEqual(Path(result["pre_restore_backup"]).suffix, ".vicebackup")
        self.assertEqual(database.recent_messages(10)[-1]["content"], "current secret")
        self.assertEqual(database.list_paired_devices(), [])
        self.assertEqual(
            [item["id"] for item in database.list_notifications()],
            ["encrypted-notification-1"],
        )
        self.assertFalse(self.db.with_name(self.db.name + ".encrypted-restore-stage.tmp").exists())
        self.assertFalse(self.db.with_name(self.db.name + ".encrypted-restore-rollback.tmp").exists())

    def test_restore_rolls_back_from_encrypted_archive_without_plaintext_rollback_file(self):
        target = create_encrypted_backup(self.base / "rollback.vicebackup", self.passphrase)
        database.save_paired_device("rollback-phone", "Rollback phone", "rollback-token-hash")
        original_initialize = database.initialize
        initialize_calls = 0
        captured = {}
        original_create = create_encrypted_backup

        def fail_once_then_initialize():
            nonlocal initialize_calls
            initialize_calls += 1
            if initialize_calls == 1:
                raise RuntimeError("simulated reinitialize failure")
            return original_initialize()

        def capture_pre_restore(*args, **kwargs):
            result = original_create(*args, **kwargs)
            captured["path"] = result
            return result

        with patch("vice.encrypted_backup.create_encrypted_backup", side_effect=capture_pre_restore):
            with patch("vice.encrypted_backup.database.initialize", side_effect=fail_once_then_initialize):
                with self.assertRaisesRegex(RuntimeError, "simulated reinitialize failure"):
                    restore_encrypted_backup(target, self.passphrase)

        self.assertEqual(database.recent_messages(10)[-1]["content"], "current secret")
        self.assertIsNotNone(database.get_paired_device("rollback-phone"))
        self.assertTrue(captured["path"].is_file())
        self.assertTrue(inspect_encrypted_backup(captured["path"])["encrypted"])
        self.assertFalse(self.db.with_name(self.db.name + ".encrypted-restore-stage.tmp").exists())
        self.assertFalse(self.db.with_name(self.db.name + ".encrypted-restore-rollback.tmp").exists())

    def test_wrong_passphrase_does_not_change_live_database(self):
        target = create_encrypted_backup(self.base / "wrong.vicebackup", self.passphrase)
        with self.assertRaisesRegex(ValueError, "authentication failed"):
            restore_encrypted_backup(target, "incorrect passphrase completely")
        self.assertEqual(database.recent_messages(10)[-1]["content"], "current secret")

    def test_default_backup_names_are_unique_with_identical_timestamps(self):
        class FrozenDateTime:
            @staticmethod
            def now(tz=None):
                return datetime(2026, 12, 22, 11, 15, 0, tzinfo=timezone.utc)

        with patch("vice.encrypted_backup.datetime", FrozenDateTime):
            first = create_encrypted_backup(None, self.passphrase)
            second = create_encrypted_backup(None, self.passphrase)

        self.assertNotEqual(first, second)
        self.assertTrue(first.is_file())
        self.assertTrue(second.is_file())
        self.assertEqual(first.parent, self.base / "backups")
        self.assertEqual(second.parent, self.base / "backups")

    def test_existing_destination_is_not_overwritten(self):
        target = self.base / "exists.vicebackup"
        target.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            create_encrypted_backup(target, self.passphrase)
        self.assertEqual(target.read_bytes(), b"keep")

    def test_short_passphrase_is_rejected(self):
        with self.assertRaises(ValueError):
            create_encrypted_backup(self.base / "weak.vicebackup", "short")

    def test_tampered_archive_is_rejected(self):
        target = create_encrypted_backup(self.base / "tamper.vicebackup", self.passphrase)
        raw = bytearray(target.read_bytes())
        raw[-1] ^= 1
        target.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "authentication failed"):
            restore_encrypted_backup(target, self.passphrase)

    def test_plaintext_zip_is_not_accepted_as_encrypted_archive(self):
        target = self.base / "plain.vicebackup"
        target.write_bytes(b"PK\\x03\\x04")
        with self.assertRaises(ValueError):
            restore_encrypted_backup(target, self.passphrase)


if __name__ == "__main__":
    unittest.main()
