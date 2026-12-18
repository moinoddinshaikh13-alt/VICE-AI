import io
import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from vice.encrypted_backup import _pack
from vice import key_rotation


class FakeProtector:
    def protect(self, key):
        return b"TEST-DPAPI:" + key[::-1]

    def unprotect(self, blob):
        prefix = b"TEST-DPAPI:"
        if not blob.startswith(prefix):
            raise ValueError("invalid protected key")
        return blob[len(prefix):][::-1]


class Cursor:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class FakeConnection:
    def __init__(self, path, rekey_bytes=None):
        self.path = Path(path)
        self.rekey_bytes = rekey_bytes
        self.closed = False

    def execute(self, sql):
        normalized = sql.lower()
        if "quick_check" in normalized:
            return Cursor(("ok",))
        if "wal_checkpoint" in normalized:
            return Cursor((0, 0, 0))
        if "journal_mode=delete" in normalized:
            return Cursor(("delete",))
        if "pragma rekey" in normalized:
            self.path.write_bytes(self.rekey_bytes)
            return Cursor(("ok",))
        return Cursor(("ok",))

    def commit(self):
        pass

    def close(self):
        self.closed = True


def make_authenticated_vice_backup(passphrase):
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE messages (id INTEGER PRIMARY KEY, content TEXT)")
    db.execute("INSERT INTO messages(content) VALUES ('test backup')")
    db.commit()
    db_bytes = db.serialize()
    db.close()
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("vice.db", db_bytes)
        archive.writestr("config.json", json.dumps({"model": "test"}))
        archive.writestr("backup.json", json.dumps({
            "format": "vice-backup-v2", "database": "vice.db"
        }))
    return _pack(payload.getvalue(), passphrase)


class KeyRotationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "vice.db"
        self.db.write_bytes(b"old-encrypted-database")
        self.key_path = self.root / "security" / "master-key.dpapi"
        self.backend = FakeProtector()
        self.protector = (self.backend.protect, self.backend.unprotect)
        self.old_key = bytes(range(32))
        self.new_key = bytes(reversed(range(32)))
        self.key_path.parent.mkdir(parents=True)
        self.key_path.write_bytes(self.backend.protect(self.old_key))
        self.journal = self.key_path.with_name(self.key_path.name + ".rotation.json")
        self.stage = self.db.with_name(self.db.name + ".key-rotation-stage.tmp")
        self.addCleanup(self.temp.cleanup)

    def test_recovery_finishes_new_key_after_database_swap(self):
        key_rotation._write_journal(
            self.journal, self.old_key, self.new_key, self.backend.protect
        )
        with patch.object(key_rotation, "connect_encrypted", side_effect=lambda path, key: (
            FakeConnection(path) if key == self.new_key else (_ for _ in ()).throw(ValueError("wrong key"))
        )), patch.object(key_rotation, "_table_counts", return_value={"messages": 2}):
            result = key_rotation.recover_pending_key_rotation(
                self.db, self.key_path, self.protector
            )
        self.assertEqual(result, "completed-new-key")
        self.assertEqual(self.backend.unprotect(self.key_path.read_bytes()), self.new_key)
        self.assertFalse(self.journal.exists())

    def test_recovery_keeps_old_key_if_database_swap_never_happened(self):
        key_rotation._write_journal(
            self.journal, self.old_key, self.new_key, self.backend.protect
        )
        with patch.object(key_rotation, "connect_encrypted", side_effect=lambda path, key: (
            FakeConnection(path) if key == self.old_key else (_ for _ in ()).throw(ValueError("wrong key"))
        )), patch.object(key_rotation, "_table_counts", return_value={"messages": 2}):
            result = key_rotation.recover_pending_key_rotation(
                self.db, self.key_path, self.protector
            )
        self.assertEqual(result, "restored-old-key")
        self.assertEqual(self.backend.unprotect(self.key_path.read_bytes()), self.old_key)
        self.assertFalse(self.journal.exists())

    def test_old_key_recovery_removes_only_the_unchanged_orphan_recovery_file(self):
        recovery = self.root / "orphan.vicekey"
        recovery.write_bytes(b"VICE recovery envelope")
        record = key_rotation._recovery_file_record(recovery)
        key_rotation._write_journal(
            self.journal, self.old_key, self.new_key, self.backend.protect,
            recovery_file_record=record,
        )
        with patch.object(key_rotation, "connect_encrypted", side_effect=lambda path, key: (
            FakeConnection(path) if key == self.old_key else (_ for _ in ()).throw(ValueError("wrong key"))
        )), patch.object(key_rotation, "_table_counts", return_value={"messages": 2}):
            result = key_rotation.recover_pending_key_rotation(
                self.db, self.key_path, self.protector
            )
        self.assertEqual(result, "restored-old-key")
        self.assertFalse(recovery.exists())

    def test_old_key_recovery_preserves_recovery_file_changed_after_journaling(self):
        recovery = self.root / "modified.vicekey"
        recovery.write_bytes(b"VICE recovery envelope")
        record = key_rotation._recovery_file_record(recovery)
        key_rotation._write_journal(
            self.journal, self.old_key, self.new_key, self.backend.protect,
            recovery_file_record=record,
        )
        recovery.write_bytes(b"user replaced this file")
        with patch.object(key_rotation, "connect_encrypted", side_effect=lambda path, key: (
            FakeConnection(path) if key == self.old_key else (_ for _ in ()).throw(ValueError("wrong key"))
        )), patch.object(key_rotation, "_table_counts", return_value={"messages": 2}):
            result = key_rotation.recover_pending_key_rotation(
                self.db, self.key_path, self.protector
            )
        self.assertEqual(result, "restored-old-key")
        self.assertEqual(recovery.read_bytes(), b"user replaced this file")

    def test_new_key_recovery_keeps_its_matching_recovery_envelope(self):
        recovery = self.root / "active-new-key.vicekey"
        recovery.write_bytes(b"VICE recovery envelope for new key")
        record = key_rotation._recovery_file_record(recovery)
        key_rotation._write_journal(
            self.journal, self.old_key, self.new_key, self.backend.protect,
            recovery_file_record=record,
        )
        with patch.object(key_rotation, "connect_encrypted", side_effect=lambda path, key: (
            FakeConnection(path) if key == self.new_key else (_ for _ in ()).throw(ValueError("wrong key"))
        )), patch.object(key_rotation, "_table_counts", return_value={"messages": 2}):
            result = key_rotation.recover_pending_key_rotation(
                self.db, self.key_path, self.protector
            )
        self.assertEqual(result, "completed-new-key")
        self.assertTrue(recovery.is_file())
        self.assertEqual(self.backend.unprotect(self.key_path.read_bytes()), self.new_key)

    def test_recovery_reads_legacy_v1_journal(self):
        import base64
        payload = {
            "format": key_rotation._LEGACY_FORMAT,
            "old_key": base64.b64encode(self.backend.protect(self.old_key)).decode("ascii"),
            "new_key": base64.b64encode(self.backend.protect(self.new_key)).decode("ascii"),
        }
        self.journal.write_text(json.dumps(payload), encoding="utf-8")
        with patch.object(key_rotation, "connect_encrypted", side_effect=lambda path, key: (
            FakeConnection(path) if key == self.old_key else (_ for _ in ()).throw(ValueError("wrong key"))
        )), patch.object(key_rotation, "_table_counts", return_value={"messages": 2}):
            result = key_rotation.recover_pending_key_rotation(
                self.db, self.key_path, self.protector
            )
        self.assertEqual(result, "restored-old-key")
        self.assertFalse(self.journal.exists())

    def test_recovery_fails_closed_if_neither_key_opens_database(self):
        key_rotation._write_journal(
            self.journal, self.old_key, self.new_key, self.backend.protect
        )
        original = self.key_path.read_bytes()
        with patch.object(key_rotation, "connect_encrypted", side_effect=ValueError("wrong key")):
            with self.assertRaisesRegex(RuntimeError, "uniquely identify"):
                key_rotation.recover_pending_key_rotation(
                    self.db, self.key_path, self.protector
                )
        self.assertTrue(self.journal.exists())
        self.assertEqual(self.key_path.read_bytes(), original)

    def test_malformed_partial_journal_is_discarded_only_if_active_key_opens_db(self):
        self.journal.write_text('{"partial":', encoding="utf-8")
        with patch.object(key_rotation, "connect_encrypted", return_value=FakeConnection(self.db)), \
             patch.object(key_rotation, "_table_counts", return_value={"messages": 2}):
            result = key_rotation.recover_pending_key_rotation(
                self.db, self.key_path, self.protector
            )
        self.assertEqual(result, "recovered-before-database-swap")
        self.assertFalse(self.journal.exists())

    def test_rotation_rejects_authenticated_non_vice_backup_payload(self):
        backup_pass = "a separate backup passphrase"
        backup = self.root / "not-a-vice-backup.vicebackup"
        backup.write_bytes(_pack(b"authenticated but not a VICE ZIP", backup_pass))
        with self.assertRaisesRegex(ValueError, "valid authenticated VICE backup"):
            key_rotation._verify_authenticated_backup(backup, backup_pass)

    def test_stage_acl_failure_aborts_before_recovery_export_and_cleans_stage(self):
        backup_pass = "a separate backup passphrase"
        recovery_pass = "a different recovery passphrase"
        backup = self.root / "before-acl-failure.vicebackup"
        backup.write_bytes(make_authenticated_vice_backup(backup_pass))
        recovery = self.root / "must-not-be-created.vicekey"
        original_database = self.db.read_bytes()

        def fake_connect(path, key):
            path = Path(path).resolve()
            if path == self.db.resolve() and key == self.old_key:
                return FakeConnection(path)
            raise AssertionError("SQLCipher must not open the stage before its ACL is applied")

        def fail_stage_acl(path, is_directory=False):
            if Path(path).resolve() == self.stage.resolve():
                raise RuntimeError("staging ACL hardening failed")
            return True

        with patch.object(key_rotation.secrets, "token_bytes", return_value=self.new_key), \
             patch.object(key_rotation, "connect_encrypted", side_effect=fake_connect), \
             patch.object(key_rotation, "_table_counts", return_value={"messages": 1}), \
             patch.object(key_rotation, "secure_current_user_acl", side_effect=fail_stage_acl):
            with self.assertRaisesRegex(RuntimeError, "staging ACL hardening failed"):
                key_rotation.rotate_encrypted_database_key(
                    self.db, backup, backup_pass, recovery, recovery_pass,
                    self.key_path, self.protector
                )

        self.assertEqual(self.db.read_bytes(), original_database)
        self.assertFalse(self.stage.exists())
        self.assertFalse(recovery.exists())
        self.assertFalse(self.journal.exists())
        self.assertEqual(self.backend.unprotect(self.key_path.read_bytes()), self.old_key)

    def test_pre_journal_failure_removes_only_the_recovery_file_created_by_this_rotation(self):
        backup_pass = "a separate backup passphrase"
        recovery_pass = "a different recovery passphrase"
        backup = self.root / "before-journal-failure.vicebackup"
        backup.write_bytes(make_authenticated_vice_backup(backup_pass))
        recovery = self.root / "pre-journal-failure.vicekey"
        stage_old_calls = 0

        def fake_connect(path, key):
            nonlocal stage_old_calls
            path = Path(path).resolve()
            if path == self.db.resolve() and key == self.old_key:
                return FakeConnection(path)
            if path == self.stage.resolve() and key == self.new_key:
                return FakeConnection(path)
            if path == self.stage.resolve() and key == self.old_key:
                stage_old_calls += 1
                if stage_old_calls == 1:
                    return FakeConnection(path, b"encrypted-with-new-key")
                raise ValueError("old key rejected")
            raise ValueError("wrong key")

        def create_recovery_file(_key, destination, _passphrase):
            target = Path(destination)
            target.write_bytes(b"new recovery envelope created by this rotation")
            return target

        with patch.object(key_rotation.secrets, "token_bytes", return_value=self.new_key), \
             patch.object(key_rotation, "connect_encrypted", side_effect=fake_connect), \
             patch.object(key_rotation, "_table_counts", return_value={"messages": 2}), \
             patch.object(key_rotation, "secure_current_user_acl", return_value=True), \
             patch.object(key_rotation, "export_recovery_file", side_effect=create_recovery_file), \
             patch.object(key_rotation, "_write_journal", side_effect=OSError("journal write failed")):
            with self.assertRaisesRegex(OSError, "journal write failed"):
                key_rotation.rotate_encrypted_database_key(
                    self.db, backup, backup_pass, recovery, recovery_pass,
                    self.key_path, self.protector
                )

        self.assertFalse(recovery.exists())
        self.assertFalse(self.stage.exists())
        self.assertFalse(self.journal.exists())
        self.assertEqual(self.backend.unprotect(self.key_path.read_bytes()), self.old_key)

    def test_rotation_uses_staged_copy_and_updates_key_after_validation(self):
        backup_pass = "a separate backup passphrase"
        recovery_pass = "a different recovery passphrase"
        backup = self.root / "before.vicebackup"
        backup.write_bytes(make_authenticated_vice_backup(backup_pass))
        recovery = self.root / "new-master-key.vicekey"
        calls = []
        stage_old_calls = 0
        database_path = self.db.resolve()
        stage_path = self.stage.resolve()

        def fake_connect(path, key):
            nonlocal stage_old_calls
            # Production resolves paths before opening them. Normalize the mock
            # inputs identically so Windows short/long path aliases compare equal.
            path = Path(path).resolve()
            calls.append((path.name, key))
            if path == database_path and key == self.old_key:
                return FakeConnection(path)
            if path == stage_path and key == self.old_key:
                stage_old_calls += 1
                if stage_old_calls == 1:
                    return FakeConnection(path, b"encrypted-with-new-key")
                raise ValueError("old key rejected")
            if path == stage_path and key == self.new_key:
                return FakeConnection(path)
            if path == database_path and key == self.new_key:
                return FakeConnection(path)
            raise ValueError("wrong key")

        acl_calls = []
        def record_acl(path, is_directory=False):
            acl_calls.append((Path(path).resolve(), bool(is_directory)))
            return True

        with patch.object(key_rotation.secrets, "token_bytes", return_value=self.new_key), \
             patch.object(key_rotation, "connect_encrypted", side_effect=fake_connect), \
             patch.object(key_rotation, "_table_counts", return_value={"messages": 2}), \
             patch.object(key_rotation, "secure_current_user_acl", side_effect=record_acl):
            result = key_rotation.rotate_encrypted_database_key(
                self.db, backup, backup_pass, recovery, recovery_pass,
                self.key_path, self.protector
            )

        self.assertEqual(result["rotation"], "completed")
        self.assertEqual(self.backend.unprotect(self.key_path.read_bytes()), self.new_key)
        self.assertEqual(self.db.read_bytes(), b"encrypted-with-new-key")
        self.assertTrue(recovery.is_file())
        self.assertFalse(self.journal.exists())
        self.assertFalse(self.stage.exists())
        self.assertIn((stage_path, False), acl_calls)
        self.assertGreaterEqual(len(calls), 4)


if __name__ == "__main__":
    unittest.main()
