import base64
import unittest

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from vice.step_up_auth import normalize_step_up_public_key, step_up_message, verify_step_up_signature


class StepUpAuthTests(unittest.TestCase):
    def setUp(self):
        self.private_key = ec.generate_private_key(ec.SECP256R1())
        der = self.private_key.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        self.public_text = base64.b64encode(der).decode("ascii")
        self.message = step_up_message("device-1", "action-1", "a" * 64, "challenge-1")

    def test_normalizes_p256_public_key(self):
        self.assertEqual(normalize_step_up_public_key(self.public_text), self.public_text)

    def test_rejects_malformed_and_non_p256_public_keys(self):
        with self.assertRaises(ValueError):
            normalize_step_up_public_key("not-base64!")
        rsa_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        raw = rsa_key.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        with self.assertRaises(ValueError):
            normalize_step_up_public_key(base64.b64encode(raw).decode("ascii"))

    def test_verifies_valid_signature_and_rejects_changed_message(self):
        signature = self.private_key.sign(self.message, ec.ECDSA(hashes.SHA256()))
        encoded = base64.b64encode(signature).decode("ascii")
        self.assertTrue(verify_step_up_signature(self.public_text, encoded, self.message))
        self.assertFalse(verify_step_up_signature(self.public_text, encoded, self.message + b"tampered"))

    def test_message_binds_device_action_fingerprint_and_challenge(self):
        base = self.message
        self.assertNotEqual(base, step_up_message("device-2", "action-1", "a" * 64, "challenge-1"))
        self.assertNotEqual(base, step_up_message("device-1", "action-2", "a" * 64, "challenge-1"))
        self.assertNotEqual(base, step_up_message("device-1", "action-1", "b" * 64, "challenge-1"))
        self.assertNotEqual(base, step_up_message("device-1", "action-1", "a" * 64, "challenge-2"))


if __name__ == "__main__":
    unittest.main()
