"""Real SQLCipher integration checks; skipped when the optional driver is absent."""
import io
import json
import sqlite3
import zipfile
import tempfile
from contextlib import closing
import unittest
from pathlib import Path

from vice import sqlcipher_backend as backend
from vice.encrypted_backup import _pack


try:
    from sqlcipher3 import dbapi2 as sqlcipher
    _SQLCIPHER_AVAILABLE = True
except ImportError:
    sqlcipher = None
    _SQLCIPHER_AVAILABLE = False




def create_authenticated_migration_backup(database_path, destination, passphrase, config=None):
    with closing(sqlite3.connect(database_path)) as source, closing(sqlite3.connect(":memory:")) as snapshot:
        source.backup(snapshot)
        db_bytes = snapshot.serialize()
    metadata = {"format": "vice-backup-v2", "database": "vice.db"}
    config = config or {
        "ollama_base_url": "http://127.0.0.1:11434",
        "model": "test-model",
        "system_prompt": "test",
        "search_roots": [],
    }
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("vice.db", db_bytes)
        archive.writestr("config.json", json.dumps(config))
        archive.writestr("backup.json", json.dumps(metadata))
    Path(destination).write_bytes(_pack(payload.getvalue(), passphrase))

@unittest.skipUnless(_SQLCIPHER_AVAILABLE, "sqlcipher3 is not installed")
class SQLCipherRealDriverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.database = self.root / "vice-test.db"
        self.backup = self.root / "pre-migration.vicebackup"
        self.backup_passphrase = "separate migration recovery passphrase"
        self.key = bytes(range(32))
        self.wrong_key = bytes(reversed(range(32)))
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT NOT NULL)")
            connection.executemany(
                "INSERT INTO notes(body) VALUES (?)",
                [("alpha",), ("beta",), ("gamma",)],
            )
            connection.commit()
        create_authenticated_migration_backup(
            self.database, self.backup, self.backup_passphrase
        )
        self.addCleanup(self.temp.cleanup)

    def test_driver_exposes_sqlcipher_four(self):
        connection = sqlcipher.connect(":memory:")
        try:
            version = connection.execute("PRAGMA cipher_version").fetchone()
            self.assertTrue(version and version[0], "SQLCipher cipher_version must be available")
        finally:
            connection.close()

    def test_plaintext_migration_and_encrypted_readback(self):
        result = backend.migrate_plaintext_database(self.database, self.key, self.backup, self.backup_passphrase)
        self.assertEqual(result["rows"], 3)
        encrypted = backend.connect_encrypted(self.database, self.key)
        try:
            self.assertEqual(
                encrypted.execute("SELECT body FROM notes ORDER BY id").fetchall(),
                [("alpha",), ("beta",), ("gamma",)],
            )
            self.assertEqual(encrypted.execute("PRAGMA quick_check").fetchone()[0], "ok")
        finally:
            encrypted.close()

    def test_wrong_key_is_rejected(self):
        backend.migrate_plaintext_database(self.database, self.key, self.backup, self.backup_passphrase)
        with self.assertRaises(Exception):
            backend.connect_encrypted(self.database, self.wrong_key)

    def test_plain_sqlite_cannot_read_encrypted_database(self):
        backend.migrate_plaintext_database(self.database, self.key, self.backup, self.backup_passphrase)
        with self.assertRaises(sqlite3.DatabaseError):
            with closing(sqlite3.connect(self.database)) as connection:
                connection.execute("SELECT * FROM notes").fetchall()


    def test_key_rotation_preserves_data_and_requires_the_new_key(self):
        from vice.encrypted_backup import _pack
        from vice.key_rotation import rotate_encrypted_database_key
        from vice.key_recovery import import_recovery_file

        backup_passphrase = "separate backup passphrase"
        recovery_passphrase = "separate recovery passphrase"
        authenticated_backup = self.root / "rotation-backup.vicebackup"
        backup_memory = sqlite3.connect(":memory:")
        backup_memory.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, content TEXT)")
        backup_memory.execute("INSERT INTO messages(content) VALUES ('pre-rotation')")
        backup_memory.commit()
        backup_db_bytes = backup_memory.serialize()
        backup_memory.close()
        backup_payload = io.BytesIO()
        with zipfile.ZipFile(backup_payload, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("vice.db", backup_db_bytes)
            archive.writestr("config.json", json.dumps({"model": "test"}))
            archive.writestr("backup.json", json.dumps({
                "format": "vice-backup-v2", "database": "vice.db"
            }))
        authenticated_backup.write_bytes(_pack(backup_payload.getvalue(), backup_passphrase))

        key_path = self.root / "security" / "master-key.dpapi"
        key_path.parent.mkdir(parents=True)
        protect = lambda key: b"TEST-PROTECTED:" + key[::-1]
        unprotect = lambda blob: blob[len(b"TEST-PROTECTED:"):][::-1]
        key_path.write_bytes(protect(self.key))
        recovery_path = self.root / "new-key.vicekey"

        backend.migrate_plaintext_database(self.database, self.key, self.backup, self.backup_passphrase)
        result = rotate_encrypted_database_key(
            self.database,
            authenticated_backup,
            backup_passphrase,
            recovery_path,
            recovery_passphrase,
            key_path,
            (protect, unprotect),
        )
        new_key = import_recovery_file(recovery_path, recovery_passphrase)
        self.assertEqual(result["rotation"], "completed")

        connection = backend.connect_encrypted(self.database, new_key)
        try:
            self.assertEqual(
                connection.execute("SELECT body FROM notes ORDER BY id").fetchall(),
                [("alpha",), ("beta",), ("gamma",)],
            )
            self.assertEqual(connection.execute("PRAGMA quick_check").fetchone()[0], "ok")
        finally:
            connection.close()
        with self.assertRaises(Exception):
            backend.connect_encrypted(self.database, self.key)



    def test_encrypted_backup_and_restore_with_real_sqlcipher_driver(self):
        import io
        import json
        import sqlite3
        import zipfile
        from unittest.mock import patch
        from vice import database as vice_database
        from vice.encrypted_backup import (
            _unpack, create_encrypted_backup, restore_encrypted_backup
        )

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            live_db = root / "vice.db"
            config = root / "config.json"
            config.write_text(json.dumps({
                "ollama_base_url": "http://127.0.0.1:11434",
                "model": "test-model",
                "system_prompt": "test",
                "search_roots": [],
            }), encoding="utf-8")
            migration_guard = root / "migration-guard.vicebackup"
            migration_guard_passphrase = "separate live migration guard passphrase"

            with patch("vice.database.database_path", return_value=live_db), \
                 patch("vice.database.database_encryption_enabled", return_value=False):
                vice_database.initialize()
                vice_database.add_message("user", "before encrypted backup")
                vice_database.save_paired_device("test-device", "Test phone", "not-a-real-token-hash")
                with vice_database._db() as connection:
                    connection.execute(
                        "INSERT INTO request_nonces(device_id,nonce,seen_at) VALUES(?,?,?)",
                        ("test-device", "nonce-to-remove", 1),
                    )

            create_authenticated_migration_backup(
                live_db, migration_guard, migration_guard_passphrase,
                {
                    "ollama_base_url": "http://127.0.0.1:11434",
                    "model": "test-model",
                    "system_prompt": "test",
                    "search_roots": [],
                },
            )
            backend.migrate_plaintext_database(
                live_db, self.key, migration_guard, migration_guard_passphrase
            )
            passphrase = "separate SQLCipher backup passphrase"

            with patch("vice.database.database_path", return_value=live_db), \
                 patch("vice.database.database_encryption_enabled", return_value=True), \
                 patch("vice.encrypted_backup.database_path", return_value=live_db), \
                 patch("vice.encrypted_backup.database_encryption_enabled", return_value=True), \
                 patch("vice.encrypted_backup.CONFIG_PATH", config), \
                 patch("vice.encrypted_backup.ROOT", root), \
                 patch("vice.key_store.load_existing_master_key", return_value=self.key):
                backup_path = create_encrypted_backup(root / "real-driver.vicebackup", passphrase)
                decrypted = _unpack(backup_path, passphrase)
                with zipfile.ZipFile(io.BytesIO(decrypted), "r") as archive:
                    with closing(sqlite3.connect(":memory:")) as snapshot:
                        snapshot.deserialize(archive.read("vice.db"))
                        names = {
                            row[0] for row in snapshot.execute(
                                "SELECT name FROM sqlite_master WHERE type='table'"
                            )
                        }
                        self.assertIn("messages", names)
                        self.assertIn("paired_devices", names)
                        self.assertIn("request_nonces", names)
                        self.assertEqual(
                            snapshot.execute("SELECT COUNT(*) FROM paired_devices").fetchone()[0],
                            0,
                        )
                        self.assertEqual(
                            snapshot.execute("SELECT COUNT(*) FROM request_nonces").fetchone()[0],
                            0,
                        )
                        self.assertEqual(
                            snapshot.execute("SELECT content FROM messages").fetchall(),
                            [("before encrypted backup",)],
                        )

                vice_database.add_message("user", "later data that must be rolled back")
                real_replace = __import__("os").replace
                observed_encrypted_stage = []

                def verify_stage_before_publish(source_path, destination_path):
                    source_file = Path(source_path)
                    if source_file.name.endswith(".encrypted-restore-stage.tmp"):
                        self.assertNotEqual(
                            source_file.read_bytes()[:16],
                            b"SQLite format 3\x00",
                            "Encrypted restore must not publish a plaintext SQLite staging file.",
                        )
                        observed_encrypted_stage.append(source_file)
                    return real_replace(source_path, destination_path)

                with patch(
                    "vice.encrypted_backup.os.replace",
                    side_effect=verify_stage_before_publish,
                ):
                    restored = restore_encrypted_backup(backup_path, passphrase)
                self.assertEqual(len(observed_encrypted_stage), 1)
                self.assertTrue(Path(restored["pre_restore_backup"]).is_file())
                self.assertEqual(
                    vice_database.recent_messages(10),
                    [{"role": "user", "content": "before encrypted backup"}],
                )
                self.assertEqual(vice_database.list_paired_devices(), [])

                # Force initialization to fail once after publication. Recovery must
                # restore from the encrypted pre-restore archive without a plaintext
                # rollback file or a plaintext SQLCipher staging file.
                vice_database.add_message("user", "later data before rollback")
                vice_database.save_paired_device(
                    "rollback-device", "Rollback phone", "rollback-token-hash"
                )
                original_initialize = vice_database.initialize
                initialize_calls = 0

                def fail_once_then_initialize():
                    nonlocal initialize_calls
                    initialize_calls += 1
                    if initialize_calls == 1:
                        raise RuntimeError("simulated SQLCipher restore initialization failure")
                    return original_initialize()

                with patch(
                    "vice.database.initialize",
                    side_effect=fail_once_then_initialize,
                ):
                    with self.assertRaisesRegex(RuntimeError, "simulated SQLCipher restore initialization failure"):
                        restore_encrypted_backup(backup_path, passphrase)

                self.assertEqual(
                    vice_database.recent_messages(10),
                    [
                        {"role": "user", "content": "before encrypted backup"},
                        {"role": "user", "content": "later data before rollback"},
                    ],
                )
                self.assertFalse(live_db.with_name(live_db.name + ".encrypted-restore-stage.tmp").exists())
                self.assertFalse(live_db.with_name(live_db.name + ".encrypted-restore-rollback.tmp").exists())
                self.assertFalse(list(root.glob("vice.db.encrypted-rollback-*.tmp")))
                self.assertEqual(
                    [item["device_id"] for item in vice_database.list_paired_devices()],
                    ["rollback-device"],
                )


    def test_interrupted_rotation_after_database_swap_recovers_new_key(self):
        import os
        from shutil import copy2
        from vice.key_rotation import _write_journal, recover_pending_key_rotation

        key_path = self.root / "security" / "master-key.dpapi"
        key_path.parent.mkdir(parents=True, exist_ok=True)
        protect = lambda key: b"TEST-PROTECTED:" + key[::-1]
        unprotect = lambda blob: blob[len(b"TEST-PROTECTED:"):][::-1]
        key_path.write_bytes(protect(self.key))
        new_key = bytes(reversed(range(32)))

        backend.migrate_plaintext_database(self.database, self.key, self.backup, self.backup_passphrase)
        stage = self.database.with_name(self.database.name + ".key-rotation-stage.tmp")
        copy2(self.database, stage)
        staged = backend.connect_encrypted(stage, self.key)
        try:
            staged.execute("PRAGMA rekey = \"x'" + new_key.hex() + "'\"")
            staged.commit()
        finally:
            staged.close()

        journal = key_path.with_name(key_path.name + ".rotation.json")
        _write_journal(journal, self.key, new_key, protect)
        os.replace(stage, self.database)  # Simulate process death immediately after the DB swap.

        result = recover_pending_key_rotation(
            self.database, key_path, (protect, unprotect)
        )
        self.assertEqual(result, "completed-new-key")
        self.assertEqual(unprotect(key_path.read_bytes()), new_key)
        self.assertFalse(journal.exists())
        connection = backend.connect_encrypted(self.database, new_key)
        try:
            self.assertEqual(connection.execute("PRAGMA quick_check").fetchone()[0], "ok")
        finally:
            connection.close()

    def test_interrupted_rotation_before_database_swap_restores_old_key(self):
        from shutil import copy2
        from vice.key_rotation import _write_journal, recover_pending_key_rotation

        key_path = self.root / "security" / "master-key.dpapi"
        key_path.parent.mkdir(parents=True, exist_ok=True)
        protect = lambda key: b"TEST-PROTECTED:" + key[::-1]
        unprotect = lambda blob: blob[len(b"TEST-PROTECTED:"):][::-1]
        key_path.write_bytes(protect(self.key))
        new_key = bytes(reversed(range(32)))

        backend.migrate_plaintext_database(self.database, self.key, self.backup, self.backup_passphrase)
        stage = self.database.with_name(self.database.name + ".key-rotation-stage.tmp")
        copy2(self.database, stage)
        staged = backend.connect_encrypted(stage, self.key)
        try:
            staged.execute("PRAGMA rekey = \"x'" + new_key.hex() + "'\"")
            staged.commit()
        finally:
            staged.close()

        journal = key_path.with_name(key_path.name + ".rotation.json")
        _write_journal(journal, self.key, new_key, protect)
        # Simulate process death before the staged DB replaces the live DB.

        result = recover_pending_key_rotation(
            self.database, key_path, (protect, unprotect)
        )
        self.assertEqual(result, "restored-old-key")
        self.assertEqual(unprotect(key_path.read_bytes()), self.key)
        self.assertFalse(journal.exists())
        self.assertFalse(stage.exists())
        connection = backend.connect_encrypted(self.database, self.key)
        try:
            self.assertEqual(connection.execute("PRAGMA quick_check").fetchone()[0], "ok")
        finally:
            connection.close()


if __name__ == "__main__":
    unittest.main()
