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
                backup.create_backup()

    def test_legacy_plaintext_restore_is_blocked_when_encryption_enabled(self):
        with patch("vice.backup.database_encryption_enabled", return_value=True):
            with self.assertRaisesRegex(RuntimeError, "Plaintext ZIP restore is disabled"):
                backup.restore_backup("ignored.zip")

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
            serialized = memory.serialize()
            memory.close()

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
                    return Cursor()
                def serialize(self, name="main"):
                    self.serialized_name=name
                    return serialized
                def commit(self):
                    pass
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
            self.assertIn('DELETE FROM plaintext."paired_devices"', fake.deleted)
            self.assertIn('DELETE FROM plaintext."request_nonces"', fake.deleted)
            self.assertEqual(fake.serialized_name,"plaintext")
            import io,zipfile
            with zipfile.ZipFile(io.BytesIO(decrypted)) as archive:
                with closing(sqlite3.connect(":memory:")) as db_copy:
                    db_copy.deserialize(archive.read("vice.db"))
                    tables={r[0] for r in db_copy.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                    self.assertIn("messages",tables)
                    self.assertNotIn("paired_devices",tables)


if __name__ == "__main__":
    unittest.main()
