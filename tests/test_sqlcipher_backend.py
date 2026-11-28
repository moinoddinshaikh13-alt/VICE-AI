import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import sqlcipher_backend as sb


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


class SQLCipherBackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "vice.db"
        self.db.write_bytes(b"plaintext-sqlite-placeholder")
        self.backup = self.root / "before.vicebackup"
        self.backup.write_bytes(b"VICEENC1" + b"encrypted-backup-placeholder")
        self.key = bytes(range(32))
        self.addCleanup(self.temp.cleanup)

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
            sb.migrate_plaintext_database(self.db,self.key,self.root/"missing.vicebackup")

    def test_migration_refuses_wrong_backup_extension(self):
        other=self.root/"plain.zip"
        other.write_bytes(b"plain")
        with self.assertRaises(ValueError):
            sb.migrate_plaintext_database(self.db,self.key,other)

    def test_migration_exports_validates_and_atomically_replaces_source(self):
        driver=FakeDriver()
        with patch.object(sb,"load_sqlcipher",return_value=driver):
            result=sb.migrate_plaintext_database(self.db,self.key,self.backup)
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
                sb.migrate_plaintext_database(self.db,self.key,self.backup)
        self.assertEqual(self.db.read_bytes(),original)


if __name__ == "__main__":
    unittest.main()
