"""Real Windows-only smoke tests for DPAPI and private-key ACL application."""
import os
import tempfile
import unittest
from pathlib import Path

from vice.key_store import _windows_dpapi_protect, _windows_dpapi_unprotect
from vice.windows_acl import secure_current_user_acl


@unittest.skipUnless(os.name == "nt", "Windows-only acceptance smoke tests")
class WindowsAcceptanceSmokeTests(unittest.TestCase):
    def test_dpapi_protect_unprotect_round_trip(self):
        secret = bytes(range(32))
        protected = _windows_dpapi_protect(secret)
        self.assertNotEqual(protected, secret)
        self.assertEqual(_windows_dpapi_unprotect(protected), secret)

    def test_acl_can_be_applied_to_disposable_key_file(self):
        with tempfile.TemporaryDirectory() as directory:
            key_file = Path(directory) / "test-key.dpapi"
            key_file.write_bytes(b"disposable-test-data")
            self.assertTrue(secure_current_user_acl(key_file))
            self.assertTrue(key_file.is_file())


if __name__ == "__main__":
    unittest.main()
