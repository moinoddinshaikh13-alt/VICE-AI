import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.tls import ensure_certificate


class TLSCertificateTests(unittest.TestCase):
    def test_creates_tls_certificate_and_private_key(self):
        with tempfile.TemporaryDirectory() as folder:
            cert, key, fingerprint = ensure_certificate(
                Path(folder) / "server-cert.pem",
                Path(folder) / "server-key.pem",
                "127.0.0.1",
            )
            self.assertTrue(cert.is_file())
            self.assertTrue(key.is_file())
            self.assertEqual(len(fingerprint), 64)
            self.assertIn(b"PRIVATE KEY", key.read_bytes())

    def test_reuses_existing_complete_pair_and_hardens_key(self):
        with tempfile.TemporaryDirectory() as folder:
            cert_path = Path(folder) / "server-cert.pem"
            key_path = Path(folder) / "server-key.pem"
            first = ensure_certificate(cert_path, key_path, "127.0.0.1")
            with patch("vice.tls.secure_current_user_acl") as acl:
                second = ensure_certificate(cert_path, key_path, "127.0.0.1")
            self.assertEqual(first[2], second[2])
            acl.assert_any_call(cert_path.parent, is_directory=True)
            acl.assert_any_call(key_path, is_directory=False)

    def test_partial_certificate_pair_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            cert_path = Path(folder) / "server-cert.pem"
            key_path = Path(folder) / "server-key.pem"
            cert_path.write_text("old certificate")
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                ensure_certificate(cert_path, key_path, "127.0.0.1")
            self.assertEqual(cert_path.read_text(), "old certificate")


if __name__ == "__main__":
    unittest.main()
