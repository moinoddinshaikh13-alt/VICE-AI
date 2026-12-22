import json
import sqlite3
import tempfile
import unittest
import zipfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from vice import database, encrypted_backup
from vice.backup import create_backup, restore_backup, _validate_backup_database, _validate_backup_database_bytes
from vice.encrypted_backup import inspect_encrypted_backup


class BackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.db = self.base / "vice.db"
        self.config = self.base / "config.json"
        self.config.write_text(json.dumps({"ollama_base_url": "http://127.0.0.1:11434", "model": "local", "system_prompt": "test", "search_roots": []}), encoding="utf-8")
        for item in [
            patch("vice.database.database_path", return_value=self.db),
            patch("vice.backup.database_path", return_value=self.db),
            patch("vice.backup.CONFIG_PATH", self.config),
            patch("vice.backup.ROOT", self.base),
            patch("vice.backup.database_encryption_enabled", return_value=False),
            patch("vice.database.database_encryption_enabled", return_value=False),
            patch("vice.encrypted_backup.database_path", return_value=self.db),
            patch("vice.encrypted_backup.CONFIG_PATH", self.config),
            patch("vice.encrypted_backup.ROOT", self.base),
            patch("vice.encrypted_backup.database_encryption_enabled", return_value=False),
        ]:
            item.start(); self.addCleanup(item.stop)
        database.initialize()
        database.add_message("user", "current data")

    def _make_backup(self, destination, message):
        staged = self.base / "staged.db"
        with closing(sqlite3.connect(staged)) as db:
            db.executescript("""
                CREATE TABLE messages(id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE audit_events(id INTEGER PRIMARY KEY, action_id TEXT NOT NULL, event TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE paired_devices(device_id TEXT PRIMARY KEY, device_name TEXT NOT NULL, token_hash TEXT NOT NULL, created_at TEXT NOT NULL, last_seen_at TEXT, revoked_at TEXT);
                CREATE TABLE user_memories(id INTEGER PRIMARY KEY, category TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                CREATE TABLE reminders(id INTEGER PRIMARY KEY, content TEXT NOT NULL, due_at TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, delivered_at TEXT);
                CREATE TABLE task_runs(id INTEGER PRIMARY KEY, description TEXT NOT NULL, source TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, summary TEXT NOT NULL, max_steps INTEGER NOT NULL);
                CREATE TABLE task_steps(id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL, operation TEXT NOT NULL, target_summary TEXT NOT NULL, status TEXT NOT NULL, result_summary TEXT NOT NULL, error TEXT NOT NULL, created_at TEXT NOT NULL);
            """)
            db.execute("INSERT INTO messages(role,content,created_at) VALUES('user',?, 'now')", (message,))
            db.execute("INSERT INTO paired_devices(device_id,device_name,token_hash,created_at) VALUES('test-device','Test phone','fake-hash','now')")
            # closing() releases the Windows file handle but does not commit.
            # Commit explicitly so the fixture archive contains the inserted rows.
            db.commit()
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(staged, "vice.db")
            archive.write(self.config, "config.json")
            archive.writestr("backup.json", json.dumps({"format": "vice-backup-v1", "created_at": "now"}))
        staged.unlink()


    def test_current_conversation_and_device_history_schema_is_accepted(self):
        # database.initialize() creates current additive tables; the backup validator
        # accepts them while retaining compatibility with older backups.
        with closing(sqlite3.connect(self.db)) as db:
            tables = {row[0] for row in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
        self.assertIn("conversations", tables)
        self.assertIn("conversation_summaries", tables)
        self.assertIn("battery_samples", tables)
        self.assertIn("notifications", tables)
        self.assertIn("vice_byok_usage", tables)
        _validate_backup_database(self.db)

    def test_backup_database_bytes_are_validated_without_a_plaintext_stage(self):
        with closing(sqlite3.connect(self.db)) as live, closing(sqlite3.connect(":memory:")) as snapshot:
            live.backup(snapshot)
            image = snapshot.serialize()
        _validate_backup_database_bytes(image)
        with self.assertRaises(ValueError):
            _validate_backup_database_bytes(b"not a SQLite database")

    def test_unknown_application_table_is_still_rejected(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE TABLE unexpected_extension(value TEXT)")
            db.commit()
        with self.assertRaisesRegex(ValueError, "unknown tables"):
            _validate_backup_database(self.db)

    def test_create_backup_publishes_only_a_valid_archive(self):
        target = self.base / "created-backup.zip"
        result = create_backup(target, allow_plaintext=True)
        self.assertEqual(result.name, target.name)
        self.assertTrue(result.samefile(target))
        self.assertTrue(target.is_file())
        with zipfile.ZipFile(target, "r") as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(set(archive.namelist()), {"vice.db", "config.json", "backup.json"})
            metadata = json.loads(archive.read("backup.json").decode("utf-8"))
            self.assertEqual(metadata["format"], "vice-backup-v1")
            database_copy = self.base / "verified-copy.db"
            database_copy.write_bytes(archive.read("vice.db"))
        _validate_backup_database(database_copy)

    def test_create_backup_requires_explicit_plaintext_opt_in(self):
        with self.assertRaisesRegex(RuntimeError, "disabled by default"):
            create_backup(self.base / "implicit-plaintext.zip")
        self.assertFalse((self.base / "implicit-plaintext.zip").exists())

    def test_restore_legacy_zip_requires_encrypted_pre_restore_passphrase(self):
        target = self.base / "restore-without-passphrase.zip"
        self._make_backup(target, "restored data")
        with self.assertRaisesRegex(ValueError, "encrypted pre-restore backup"):
            restore_backup(target)
        self.assertEqual(database.recent_messages(5)[-1]["content"], "current data")

    def test_restore_rolls_back_from_encrypted_archive_without_plaintext_rollback_file(self):
        target = self.base / "rollback-failure.zip"
        self._make_backup(target, "restored data")
        database.save_paired_device("rollback-phone", "Rollback phone", "rollback-token-hash")
        original_initialize = database.initialize
        initialize_calls = 0
        captured = {}
        original_create = encrypted_backup.create_encrypted_backup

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
            with patch("vice.backup.database.initialize", side_effect=fail_once_then_initialize):
                with self.assertRaisesRegex(RuntimeError, "simulated reinitialize failure"):
                    restore_backup(target, pre_restore_passphrase="pre-restore passphrase 123")

        self.assertEqual(database.recent_messages(5)[-1]["content"], "current data")
        self.assertIsNotNone(database.get_paired_device("rollback-phone"))
        self.assertTrue(captured["path"].is_file())
        self.assertTrue(inspect_encrypted_backup(captured["path"])["encrypted"])
        self.assertFalse(self.db.with_name(self.db.name + ".restore-stage.tmp").exists())
        self.assertFalse(self.db.with_name(self.db.name + ".restore-rollback.tmp").exists())

    def test_create_backup_never_overwrites_existing_destination(self):
        target = self.base / "existing-backup.zip"
        target.write_bytes(b"keep existing bytes")
        with self.assertRaises(FileExistsError):
            create_backup(target, allow_plaintext=True)
        self.assertEqual(target.read_bytes(), b"keep existing bytes")

    def test_legacy_export_excludes_pairing_and_replay_state_without_temp_files(self):
        database.save_paired_device("legacy-device", "Test phone", "token-hash")
        with database._db() as connection:
            connection.execute(
                "INSERT INTO request_nonces(device_id,nonce,seen_at) VALUES(?,?,?)",
                ("legacy-device", "legacy-nonce", 1),
            )
        target = self.base / "legacy-sensitive-state.zip"
        create_backup(target, allow_plaintext=True)
        with zipfile.ZipFile(target, "r") as archive, closing(sqlite3.connect(":memory:")) as snapshot:
            snapshot.deserialize(archive.read("vice.db"))
            self.assertEqual(snapshot.execute("SELECT COUNT(*) FROM paired_devices").fetchone()[0], 0)
            self.assertEqual(snapshot.execute("SELECT COUNT(*) FROM request_nonces").fetchone()[0], 0)
        self.assertEqual(list(self.base.glob(".*.tmp")), [])

    def test_backup_preserves_notification_history(self):
        database.create_notification(
            "notification-backup-1", "Important", "Keep this history.", "warning", "test"
        )
        target = self.base / "notification-backup.zip"
        create_backup(target, allow_plaintext=True)
        snapshot = self.base / "notification-snapshot.db"
        with zipfile.ZipFile(target, "r") as archive:
            snapshot.write_bytes(archive.read("vice.db"))
        with closing(sqlite3.connect(snapshot)) as db:
            row = db.execute(
                "SELECT title,message,severity FROM notifications WHERE id=?",
                ("notification-backup-1",),
            ).fetchone()
        self.assertEqual(row, ("Important", "Keep this history.", "warning"))

    def test_restore_creates_pre_restore_backup_and_replaces_messages(self):
        target = self.base / "restore.zip"
        self._make_backup(target, "restored data")
        result = restore_backup(target, pre_restore_passphrase="pre-restore passphrase 123")
        pre_restore = Path(result["pre_restore_backup"])
        self.assertTrue(pre_restore.exists())
        self.assertEqual(pre_restore.suffix, ".vicebackup")
        self.assertTrue(inspect_encrypted_backup(pre_restore)["encrypted"])
        self.assertFalse(result["config_restored"])
        self.assertFalse(result["paired_devices_restored"])
        self.assertEqual(database.recent_messages(5)[-1]["content"], "restored data")
        self.assertEqual(database.list_paired_devices(), [])
        self.assertFalse(self.db.with_name(self.db.name + ".restore-stage.tmp").exists())
        self.assertFalse(self.db.with_name(self.db.name + ".restore-rollback.tmp").exists())

    def test_invalid_database_is_rejected_before_live_replacement(self):
        target = self.base / "bad.zip"
        bad_db = self.base / "bad.db"
        with closing(sqlite3.connect(bad_db)) as db:
            db.execute("CREATE TABLE not_vice(value TEXT)")
            db.commit()
        with zipfile.ZipFile(target, "w") as archive:
            archive.write(bad_db, "vice.db")
            archive.write(self.config, "config.json")
            archive.writestr("backup.json", json.dumps({"format": "vice-backup-v1"}))
        with self.assertRaises(ValueError):
            restore_backup(target, pre_restore_passphrase="pre-restore passphrase 123")
        self.assertEqual(database.recent_messages(5)[-1]["content"], "current data")


if __name__ == "__main__":
    unittest.main()
