import json
import tempfile
import unittest
from pathlib import Path

from vice.key_recovery import export_recovery_file, import_recovery_file


class KeyRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "recovery" / "vice-key-recovery.json"
        self.key = bytes(range(32))
        self.passphrase = "correct horse battery staple"
        self.addCleanup(self.temp.cleanup)

    def test_encrypted_recovery_round_trip(self):
        export_recovery_file(self.key, self.path, self.passphrase)
        self.assertNotIn(self.key, self.path.read_bytes())
        self.assertEqual(import_recovery_file(self.path, self.passphrase), self.key)

    def test_wrong_passphrase_fails_authentication(self):
        export_recovery_file(self.key, self.path, self.passphrase)
        with self.assertRaisesRegex(ValueError, "authentication failed"):
            import_recovery_file(self.path, "wrong passphrase entirely")

    def test_tampered_ciphertext_is_rejected(self):
        export_recovery_file(self.key, self.path, self.passphrase)
        payload = json.loads(self.path.read_text())
        payload["ciphertext"] = payload["ciphertext"][:-4] + "AAAA"
        self.path.write_text(json.dumps(payload))
        with self.assertRaises(ValueError):
            import_recovery_file(self.path, self.passphrase)

    def test_existing_recovery_file_is_never_overwritten(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("keep this")
        with self.assertRaises(FileExistsError):
            export_recovery_file(self.key, self.path, self.passphrase)
        self.assertEqual(self.path.read_text(), "keep this")

    def test_weak_passphrase_is_rejected(self):
        with self.assertRaises(ValueError):
            export_recovery_file(self.key, self.path, "short")
        self.assertFalse(self.path.exists())

    def test_wrong_master_key_length_is_rejected(self):
        with self.assertRaises(ValueError):
            export_recovery_file(b"short", self.path, self.passphrase)

    def test_malformed_file_is_rejected(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text('{"bad": true}')
        with self.assertRaises(ValueError):
            import_recovery_file(self.path, self.passphrase)


if __name__ == "__main__":
    unittest.main()
