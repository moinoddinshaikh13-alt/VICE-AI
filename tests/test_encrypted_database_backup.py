import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, patch

from vice import backup, encrypted_backup


class EncryptedDatabaseBackupTests(unittest.TestCase):
    def test_legacy_plaintext_backup_is_blocked_when_encryption_enabled(self):
        with patch("vice.backup.database_encryption_enabled", return_value=True):
            with self.assertRaisesRegex(RuntimeError, "Plaintext ZIP backups are disabled"):
                backup.create_backup(allow_plaintext=True)

    def test_legacy_plaintext_restore_is_blocked_when_encryption_enabled(self):
        with patch("vice.backup.database_encryption_enabled", return_value=True):
            with self.assertRaisesRegex(RuntimeError, "Plaintext ZIP restore is disabled"):
                backup.restore_backup("ignored.zip")

    def test_sqlcipher_memory_copy_preserves_schema_data_and_sequence(self):
        with closing(sqlite3.connect(":memory:")) as source:
            source.execute("ATTACH DATABASE ':memory:' AS plaintext")
            source.execute("PRAGMA foreign_keys=ON")
            source.execute(
                "CREATE TABLE plaintext.parent("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL)"
            )
            source.execute(
                "CREATE TABLE plaintext.child("
                "child_key TEXT PRIMARY KEY, parent_id INTEGER NOT NULL "
                "REFERENCES parent(id), payload BLOB)"
            )
            source.execute(
                "CREATE TABLE plaintext.audit(event TEXT NOT NULL)"
            )
            source.execute(
                "CREATE INDEX plaintext.idx_child_parent ON child(parent_id)"
            )
            source.execute(
                "CREATE VIEW plaintext.parent_view AS "
                "SELECT id, name FROM parent"
            )
            source.execute(
                "CREATE TRIGGER plaintext.child_audit AFTER INSERT ON child "
                "BEGIN INSERT INTO audit(event) VALUES('child-added'); END"
            )
            source.execute(
                "INSERT INTO plaintext.parent(id,name) VALUES(10,'discarded')"
            )
            source.execute("DELETE FROM plaintext.parent WHERE id=10")
            source.execute(
                "INSERT INTO plaintext.parent(id,name) VALUES(5,'preserved')"
            )
            source.execute(
                "INSERT INTO plaintext.child(child_key,parent_id,payload) "
                "VALUES('child-1',5,?)",
                (b"binary-payload",),
            )
            source.execute("PRAGMA plaintext.user_version=17")
            source.execute("PRAGMA plaintext.application_id=12345")
            source.commit()

            serialized = encrypted_backup._serialize_attached_sqlcipher_database(
                source, "plaintext"
            )

        with closing(sqlite3.connect(":memory:")) as restored:
            restored.deserialize(serialized)
            self.assertEqual(
                restored.execute("SELECT id,name FROM parent").fetchall(),
                [(5, "preserved")],
            )
            self.assertEqual(
                restored.execute(
                    "SELECT child_key,parent_id,payload FROM child"
                ).fetchall(),
                [("child-1", 5, b"binary-payload")],
            )
            self.assertEqual(
                restored.execute("SELECT event FROM audit").fetchall(),
                [("child-added",)],
            )
            self.assertEqual(
                restored.execute("SELECT * FROM parent_view").fetchall(),
                [(5, "preserved")],
            )
            self.assertTrue(
                restored.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='index' "
                    "AND name='idx_child_parent'"
                ).fetchone()
            )
            self.assertEqual(restored.execute("PRAGMA user_version").fetchone()[0], 17)
            self.assertEqual(restored.execute("PRAGMA application_id").fetchone()[0], 12345)
            restored.execute("INSERT INTO parent(name) VALUES('after-restore')")
            self.assertEqual(
                restored.execute(
                    "SELECT id FROM parent WHERE name='after-restore'"
                ).fetchone()[0],
                11,
            )


    def test_encrypted_live_database_backup_uses_sqlcipher_and_excludes_pairing_tables(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = root / "vice.db"
            db.write_bytes(b"sqlcipher-encrypted")
            config = root / "config.json"
            config.write_text(json.dumps({
                "ollama_base_url": "http://127.0.0.1:11434",
                "model": "local", "system_prompt": "test", "search_roots": []
            }))
            # Valid plaintext SQLite image for the mocked SQLCipher in-memory export.
            memory = sqlite3.connect(":memory:")
            memory.execute("CREATE TABLE messages(role TEXT, content TEXT, created_at TEXT)")
            memory.execute("INSERT INTO messages VALUES('user','safe snapshot','now')")
            memory.execute(
                "CREATE TABLE paired_devices(device_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL)"
            )
            memory.execute("INSERT INTO paired_devices VALUES('device-1','must-not-be-exported')")
            memory.execute(
                "CREATE TABLE request_nonces(device_id TEXT NOT NULL, nonce TEXT NOT NULL, seen_at INTEGER NOT NULL)"
            )
            memory.execute("INSERT INTO request_nonces VALUES('device-1','nonce-1',1)")

            class Cursor:
                def fetchall(self):
                    return [("messages",), ("paired_devices",), ("request_nonces",)]
                def fetchone(self):
                    return (1,)
            class FakeSQLCipherConnection:
                def __init__(self):
                    self.statements=[]
                    self.deleted=[]
                def execute(self, sql):
                    self.statements.append(sql)
                    if sql.startswith("DELETE FROM"):
                        self.deleted.append(sql)
                        if "paired_devices" in sql:
                            memory.execute("DELETE FROM paired_devices")
                        if "request_nonces" in sql:
                            memory.execute("DELETE FROM request_nonces")
                    return Cursor()
                def serialize(self, name="main"):
                    self.serialized_name=name
                    return memory.serialize()
                def commit(self):
                    memory.commit()
                def close(self):
                    pass
            fake=FakeSQLCipherConnection()
            key=bytes(range(32))
            with patch("vice.encrypted_backup.database_path", return_value=db), \
                 patch("vice.encrypted_backup.CONFIG_PATH", config), \
                 patch("vice.encrypted_backup.ROOT", root), \
                 patch("vice.encrypted_backup.database_encryption_enabled", return_value=True), \
                 patch("vice.key_store.load_existing_master_key", return_value=key), \
                 patch("vice.sqlcipher_backend.connect_encrypted", return_value=fake):
                target=encrypted_backup.create_encrypted_backup(root/"encrypted.vicebackup","a long backup passphrase")
                decrypted=encrypted_backup._unpack(target,"a long backup passphrase")
                memory.close()
            self.assertIn('DELETE FROM plaintext."paired_devices"', fake.deleted)
            self.assertIn('DELETE FROM plaintext."request_nonces"', fake.deleted)
            self.assertEqual(fake.serialized_name,"plaintext")
            import io,zipfile
            with zipfile.ZipFile(io.BytesIO(decrypted)) as archive:
                with closing(sqlite3.connect(":memory:")) as db_copy:
                    db_copy.deserialize(archive.read("vice.db"))
                    tables={r[0] for r in db_copy.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    self.assertIn("messages",tables)
                    self.assertIn("paired_devices",tables)
                    self.assertIn("request_nonces",tables)
                    self.assertEqual(
                        db_copy.execute("SELECT COUNT(*) FROM paired_devices").fetchone()[0],
                        0,
                    )
                    self.assertEqual(
                        db_copy.execute("SELECT COUNT(*) FROM request_nonces").fetchone()[0],
                        0,
                    )


if __name__ == "__main__":
    unittest.main()
