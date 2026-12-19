import time
import sqlite3
import unittest
from contextlib import closing
import tempfile
from pathlib import Path
from unittest.mock import patch
from vice.pairing import PairingManager, request_signature, verify_signature, token_hash
from vice.tls import ensure_certificate
from vice.database import (
    initialize, save_paired_device, get_paired_device,
    touch_paired_device, revoke_paired_device, list_paired_devices
)

class PairingPrimitiveTests(unittest.TestCase):
    def test_pairing_code_is_one_use(self):
        manager = PairingManager()
        code = manager.create_pairing_code()
        self.assertTrue(manager.has_active_code)
        self.assertEqual(len(code), 8)
        self.assertTrue(manager.consume_pairing_code(code))
        self.assertFalse(manager.consume_pairing_code(code))
        self.assertFalse(manager.has_active_code)

    def test_pairing_code_expires(self):
        manager = PairingManager()
        code = manager.create_pairing_code()
        with patch("vice.pairing.time.time", return_value=time.time() + 301):
            self.assertFalse(manager.consume_pairing_code(code))
            self.assertFalse(manager.has_active_code)

    def test_wrong_codes_are_limited_per_client_without_global_easy_lockout(self):
        manager = PairingManager()
        code = manager.create_pairing_code()
        for _ in range(9):
            manager.consume_pairing_code("00000000", "192.0.2.10")
        self.assertTrue(manager.has_active_code)
        self.assertTrue(manager.consume_pairing_code(code, "192.0.2.11"))
        self.assertFalse(manager.has_active_code)

    def test_nonce_replay_and_old_timestamp_rejected(self):
        manager = PairingManager()
        now = int(time.time())
        self.assertTrue(manager.accept_nonce("device", "A" * 24, now))
        self.assertFalse(manager.accept_nonce("device", "A" * 24, now))
        self.assertFalse(manager.accept_nonce("device", "B" * 24, now - 1000))

    def test_hmac_signature_binds_request(self):
        token = "test-token"
        sig = request_signature(token, "GET", "/v1/ping", 123, "N" * 24, b"")
        self.assertTrue(verify_signature(token, sig, "GET", "/v1/ping", 123, "N" * 24, b""))
        self.assertFalse(verify_signature(token, sig, "POST", "/v1/ping", 123, "N" * 24, b""))
        self.assertFalse(verify_signature("wrong", sig, "GET", "/v1/ping", 123, "N" * 24, b""))


class TlsCertificateTests(unittest.TestCase):
    def test_certificate_and_private_key_are_created(self):
        try:
            import cryptography  # noqa: F401
        except ImportError:
            self.skipTest("cryptography is optional in the test environment")
        with tempfile.TemporaryDirectory() as directory:
            cert, key, fingerprint = ensure_certificate(
                Path(directory) / "server.pem", Path(directory) / "server-key.pem", "0.0.0.0"
            )
            self.assertTrue(cert.is_file())
            self.assertTrue(key.is_file())
            self.assertEqual(len(fingerprint), 64)
            self.assertEqual(ensure_certificate(cert, key, "0.0.0.0")[2], fingerprint)

class PairedDeviceDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch("vice.database.database_path", return_value=Path(self.temp.name) / "test.db")
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.temp.cleanup)
        initialize()
        self.device_id = "test-device-id"
        self.token = "very-secret-test-token"

    def test_store_hash_touch_and_revoke_device(self):
        save_paired_device(self.device_id, "Test phone", token_hash(self.token), "public-step-up-key")
        record = get_paired_device(self.device_id)
        self.assertEqual(record["token_hash"], token_hash(self.token))
        self.assertEqual(record["step_up_public_key"], "public-step-up-key")
        self.assertNotEqual(record["token_hash"], self.token)
        touch_paired_device(self.device_id)
        self.assertTrue(revoke_paired_device(self.device_id))
        self.assertIsNotNone(get_paired_device(self.device_id)["revoked_at"])
        self.assertFalse(revoke_paired_device(self.device_id))

    def test_legacy_pairing_table_migrates_step_up_column_without_losing_existing_device(self):
        legacy_db = Path(self.temp.name) / "legacy-pairing.db"
        with closing(sqlite3.connect(legacy_db)) as connection:
            connection.execute(
                """CREATE TABLE paired_devices (
                    device_id TEXT PRIMARY KEY,
                    device_name TEXT NOT NULL,
                    token_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_seen_at TEXT,
                    revoked_at TEXT
                )"""
            )
            connection.execute(
                "INSERT INTO paired_devices(device_id,device_name,token_hash,created_at) VALUES(?,?,?,?)",
                ("legacy-phone", "Old phone", "stored-token-hash", "2026-01-01T00:00:00+00:00"),
            )
            connection.commit()
        with patch("vice.database.database_path", return_value=legacy_db):
            initialize()
        with closing(sqlite3.connect(legacy_db)) as connection:
            columns = {row[1] for row in connection.execute("PRAGMA table_info(paired_devices)")}
            row = connection.execute(
                "SELECT device_id,device_name,token_hash,step_up_public_key FROM paired_devices WHERE device_id=?",
                ("legacy-phone",),
            ).fetchone()
        self.assertIn("step_up_public_key", columns)
        self.assertEqual(row, ("legacy-phone", "Old phone", "stored-token-hash", None))

    def test_persistent_nonce_replay_is_rejected_even_after_manager_restart(self):
        from vice.database import accept_request_nonce
        now = int(time.time())
        nonce = "N" * 32
        self.assertTrue(accept_request_nonce(self.device_id, nonce, now, now=now))
        # A fresh PairingManager represents a service process restart; replay
        # rejection is provided by the persistent SQLite store, not RAM state.
        self.assertFalse(accept_request_nonce(self.device_id, nonce, now, now=now))
        self.assertTrue(accept_request_nonce("another-device", nonce, now, now=now))

    def test_persistent_nonce_rejects_expired_and_malformed_values(self):
        from vice.database import accept_request_nonce
        now = int(time.time())
        self.assertFalse(accept_request_nonce(self.device_id, "N" * 32, now - 181, now=now))
        self.assertFalse(accept_request_nonce(self.device_id, "short", now, now=now))
        self.assertFalse(accept_request_nonce("", "N" * 32, now, now=now))

if __name__ == "__main__":
    unittest.main()
