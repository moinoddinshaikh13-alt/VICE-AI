import io
import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from vice import sqlcipher_backend as sb
from vice.encrypted_backup import _pack


class FakeCursor:
    def __init__(self, row=None, rows=None):
        self.row = row
        self.rows = rows or []
    def fetchone(self):
        return self.row
    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, path, good=True):
        self.path = Path(path)
        self.good = good
        self.closed = False
        self.statements = []
    def execute(self, sql):
        self.statements.append(sql)
        normalized = sql.lower()
        if "pragma quick_check" in normalized:
            return FakeCursor(("ok" if self.good else "bad",))
        if "pragma cipher_version" in normalized:
            return FakeCursor(("4.10.0",))
        if "pragma wal_checkpoint" in normalized:
            return FakeCursor((0, 0, 0))
        if "pragma journal_mode=delete" in normalized:
            return FakeCursor(("delete",))
        if "select name from sqlite_master" in normalized:
            return FakeCursor(rows=[("messages",), ("audit_events",)])
        if "select count(*) from" in normalized:
            return FakeCursor((3,))
        if "attach database" in normalized:
            stage = self.path.parent / (self.path.name + ".sqlcipher-stage.tmp")
            stage.write_bytes(b"fake-encrypted-db")
        if "sqlcipher_export" in normalized:
            stage = self.path.parent / (self.path.name + ".sqlcipher-stage.tmp")
            stage.write_bytes(b"fake-encrypted-db")
            return FakeCursor((1,))
        return FakeCursor(("ok",))
    def close(self):
        self.closed = True


class FakeDriver:
    def __init__(self, good=True):
        self.good = good
        self.connections = []
    def connect(self, path, timeout=10):
        connection = FakeConnection(path, self.good)
        self.connections.append(connection)
        return connection


def create_authenticated_migration_backup(path, passphrase):
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE messages(id INTEGER PRIMARY KEY, content TEXT NOT NULL)")
        db.execute("CREATE TABLE audit_events(id INTEGER PRIMARY KEY, event TEXT NOT NULL)")
        db.executemany("INSERT INTO messages(content) VALUES(?)", [("m1",), ("m2",), ("m3",)])
        db.executemany("INSERT INTO audit_events(event) VALUES(?)", [("e1",), ("e2",), ("e3",)])
        db_bytes = db.serialize()
    memory = io.BytesIO()
    metadata = {"format": "vice-backup-v2", "database": "vice.db"}
    config = {
        "ollama_base_url": "http://127.0.0.1:11434",
        "model": "local",
        "system_prompt": "test",
        "search_roots": [],
    }
    with zipfile.ZipFile(memory, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("vice.db", db_bytes)
        archive.writestr("config.json", json.dumps(config))
        archive.writestr("backup.json", json.dumps(metadata))
    Path(path).write_bytes(_pack(memory.getvalue(), passphrase))


class SQLCipherBackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "vice.db"
        self.db.write_bytes(b"plaintext-sqlite-placeholder")
        self.backup = self.root / "before.vicebackup"
        self.backup_passphrase = "a valid migration recovery passphrase"
        create_authenticated_migration_backup(self.backup, self.backup_passphrase)
        self.key = bytes(range(32))
        self.addCleanup(self.temp.cleanup)

    def migrate(self, backup=None, passphrase=None):
        return sb.migrate_plaintext_database(
            self.db, self.key, backup or self.backup,
            passphrase or self.backup_passphrase,
        )

    def test_key_must_be_32_bytes(self):
        with self.assertRaises(ValueError):
            sb._validate_key(b"short")

    def test_apply_key_uses_hex_blob_and_checks_cipher_version(self):
        driver = FakeDriver()
        conn = driver.connect(self.db)
        with patch.object(sb, "load_sqlcipher", return_value=driver):
            version = sb._apply_key(conn, self.key)
        self.assertEqual(version, "4.10.0")
        self.assertIn(f'''PRAGMA key = "x'{self.key.hex()}'"''', conn.statements[0])
        self.assertIn("PRAGMA cipher_compatibility = 4", conn.statements)

    def test_connect_encrypted_closes_on_wrong_key_or_driver_error(self):
        class BadConnection(FakeConnection):
            def execute(self, sql):
                if "cipher_version" in sql.lower():
                    return FakeCursor((None,))
                return super().execute(sql)
        class BadDriver:
            def __init__(self): self.conn=None
            def connect(self, path, timeout=10):
                self.conn=BadConnection(path)
                return self.conn
        driver=BadDriver()
        with patch.object(sb,"load_sqlcipher",return_value=driver):
            with self.assertRaises(sb.SQLCipherUnavailable):
                sb.connect_encrypted(self.db,self.key)
        self.assertTrue(driver.conn.closed)

    def test_migration_requires_existing_encrypted_backup(self):
        with self.assertRaises(FileNotFoundError):
            sb.migrate_plaintext_database(
                self.db, self.key, self.root / "missing.vicebackup", self.backup_passphrase
            )

    def test_migration_refuses_wrong_backup_extension(self):
        other=self.root / "plain.zip"
        other.write_bytes(b"plain")
        with self.assertRaises(ValueError):
            sb.migrate_plaintext_database(self.db,self.key,other,self.backup_passphrase)

    def test_migration_rejects_magic_prefix_without_authenticated_payload(self):
        forged = self.root / "forged.vicebackup"
        forged.write_bytes(b"VICEENC1" + b"not-an-authenticated-backup")
        original = self.db.read_bytes()
        with patch.object(sb, "load_sqlcipher") as load_driver:
            with self.assertRaises(ValueError):
                self.migrate(forged)
        load_driver.assert_not_called()
        self.assertEqual(self.db.read_bytes(), original)

    def test_migration_rejects_wrong_backup_passphrase(self):
        original = self.db.read_bytes()
        with patch.object(sb, "load_sqlcipher") as load_driver:
            with self.assertRaisesRegex(ValueError, "authentication failed"):
                self.migrate(passphrase="incorrect migration passphrase")
        load_driver.assert_not_called()
        self.assertEqual(self.db.read_bytes(), original)

    def test_migration_rejects_tampered_backup_before_touching_live_database(self):
        raw = bytearray(self.backup.read_bytes())
        raw[-1] ^= 1
        self.backup.write_bytes(raw)
        original = self.db.read_bytes()
        with patch.object(sb, "load_sqlcipher") as load_driver:
            with self.assertRaisesRegex(ValueError, "authentication failed"):
                self.migrate()
        load_driver.assert_not_called()
        self.assertEqual(self.db.read_bytes(), original)

    def test_migration_exports_validates_and_atomically_replaces_source(self):
        driver=FakeDriver()
        with patch.object(sb,"load_sqlcipher",return_value=driver):
            result=self.migrate()
        self.assertEqual(result["tables"],2)
        self.assertEqual(result["rows"],6)
        self.assertEqual(self.db.read_bytes(),b"fake-encrypted-db")
        self.assertTrue(self.backup.exists())
        self.assertFalse(Path(str(self.db)+".sqlcipher-stage.tmp").exists())

    def test_failed_source_integrity_preserves_original_database(self):
        driver=FakeDriver(good=False)
        original=self.db.read_bytes()
        with patch.object(sb,"load_sqlcipher",return_value=driver):
            with self.assertRaisesRegex(ValueError,"integrity"):
                self.migrate()
        self.assertEqual(self.db.read_bytes(),original)


if __name__ == "__main__":
    unittest.main()
