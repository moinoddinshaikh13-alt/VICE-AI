import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.tls import ensure_certificate, rotate_certificate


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

    def test_rotation_replaces_pair_and_changes_fingerprint(self):
        with tempfile.TemporaryDirectory() as folder:
            cert_path = Path(folder) / "server-cert.pem"
            key_path = Path(folder) / "server-key.pem"
            first = ensure_certificate(cert_path, key_path, "127.0.0.1")
            rotated = rotate_certificate(cert_path, key_path, "127.0.0.1")
            self.assertNotEqual(first[2], rotated[2])
            self.assertTrue(cert_path.is_file())
            self.assertTrue(key_path.is_file())
            self.assertEqual(ensure_certificate(cert_path, key_path, "127.0.0.1")[2], rotated[2])
            self.assertEqual(
                sorted(p.name for p in Path(folder).iterdir()),
                ["server-cert.pem", "server-key.pem"],
            )

    def test_rotation_refuses_partial_pair_without_deleting_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            cert_path = Path(folder) / "server-cert.pem"
            key_path = Path(folder) / "server-key.pem"
            cert_path.write_text("keep this file")
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                rotate_certificate(cert_path, key_path, "127.0.0.1")
            self.assertEqual(cert_path.read_text(), "keep this file")
            self.assertFalse(key_path.exists())

    def test_rotation_rolls_back_previous_pair_if_new_pair_publication_fails(self):
        import os
        with tempfile.TemporaryDirectory() as folder:
            cert_path = Path(folder) / "server-cert.pem"
            key_path = Path(folder) / "server-key.pem"
            original = ensure_certificate(cert_path, key_path, "127.0.0.1")
            original_cert = cert_path.read_bytes()
            original_key = key_path.read_bytes()
            real_replace = os.replace
            failed = {"value": False}

            def fail_new_certificate(source, target):
                if Path(target) == cert_path and ".staged" in Path(source).name and not failed["value"]:
                    failed["value"] = True
                    raise OSError("simulated certificate publish failure")
                return real_replace(source, target)

            with patch("vice.tls.os.replace", side_effect=fail_new_certificate):
                with self.assertRaisesRegex(RuntimeError, "previous certificate pair was restored"):
                    rotate_certificate(cert_path, key_path, "127.0.0.1")

            self.assertEqual(cert_path.read_bytes(), original_cert)
            self.assertEqual(key_path.read_bytes(), original_key)
            self.assertEqual(ensure_certificate(cert_path, key_path, "127.0.0.1")[2], original[2])
            self.assertEqual(sorted(p.name for p in Path(folder).iterdir()), ["server-cert.pem", "server-key.pem"])


if __name__ == "__main__":
    unittest.main()
