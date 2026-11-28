import tempfile
import unittest
from pathlib import Path

from vice.key_store import load_or_create_master_key, store_master_key, load_existing_master_key


class FakeProtector:
    def protect(self, key):
        return b"TEST-PROTECTED:" + key[::-1]

    def unprotect(self, blob):
        prefix = b"TEST-PROTECTED:"
        if not blob.startswith(prefix):
            raise ValueError("invalid protected blob")
        return blob[len(prefix):][::-1]


class KeyStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "security" / "master-key.dpapi"
        self.backend = FakeProtector()
        self.protector = (self.backend.protect, self.backend.unprotect)
        self.addCleanup(self.temp.cleanup)

    def test_creates_random_32_byte_key_and_protected_file(self):
        key = load_or_create_master_key(self.path, self.protector)
        self.assertEqual(len(key), 32)
        self.assertTrue(self.path.exists())
        self.assertNotEqual(self.path.read_bytes(), key)
        self.assertTrue(self.path.read_bytes().startswith(b"TEST-PROTECTED:"))

    def test_reloads_same_key_without_replacing_file(self):
        first = load_or_create_master_key(self.path, self.protector)
        original_blob = self.path.read_bytes()
        second = load_or_create_master_key(self.path, self.protector)
        self.assertEqual(first, second)
        self.assertEqual(self.path.read_bytes(), original_blob)

    def test_corrupt_or_invalid_key_file_fails_closed(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            load_or_create_master_key(self.path, self.protector)

    def test_invalid_unprotected_key_length_fails_closed(self):
        class BadBackend:
            def protect(self, key):
                return b"bad"
            def unprotect(self, blob):
                return b"too-short"
        bad = BadBackend()
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            load_or_create_master_key(self.path, (bad.protect, bad.unprotect))


    def test_store_recovered_key_without_overwriting(self):
        key = bytes(range(32))
        store_master_key(key, self.path, self.protector)
        self.assertEqual(load_or_create_master_key(self.path, self.protector), key)

    def test_store_recovered_key_refuses_existing_file(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            store_master_key(bytes(range(32)), self.path, self.protector)


    def test_load_existing_key_refuses_to_create_replacement(self):
        with self.assertRaises(FileNotFoundError):
            load_existing_master_key(self.path,)

    def test_non_windows_production_backend_has_no_plaintext_fallback(self):
        # The default backend is deliberately Windows DPAPI only. Tests inject
        # a protector rather than weakening production behavior on other OSes.
        import vice.key_store as key_store
        from unittest.mock import patch
        with patch.object(key_store.os, "name", "posix"):
            with self.assertRaises(RuntimeError):
                key_store._default_protector()


if __name__ == "__main__":
    unittest.main()
