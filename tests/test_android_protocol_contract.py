import unittest
from pathlib import Path

from vice.pairing import request_signature


ROOT = Path(__file__).resolve().parents[1]


class AndroidProtocolContractTests(unittest.TestCase):
    def test_python_reference_hmac_matches_android_jvm_test_vector(self):
        signature = request_signature(
            "test-token",
            "POST",
            "/v1/chat",
            1_800_000_001,
            "test-nonce",
            b'{"message":"hello"}',
        )
        self.assertEqual(
            "906a8761f145ca1e93159190ad5c91cf14c08b0d082327ac86302dd9f051262a",
            signature,
        )

    def test_android_uses_one_shared_request_signer_for_all_signed_paths(self):
        source = (
            ROOT / "android/app/src/main/java/com/viceai/app/VicePairingClient.kt"
        ).read_text(encoding="utf-8")
        self.assertEqual(3, source.count("ViceRequestSigning.signature("))
        self.assertNotIn('val canonical = "GET\\\\n', source)

    def test_android_signer_uses_real_newline_delimiters(self):
        source = (
            ROOT / "android/app/src/main/java/com/viceai/app/ViceRequestSigning.kt"
        ).read_text(encoding="utf-8")
        self.assertIn('.joinToString("\\n")', source)
        self.assertNotIn('.joinToString("\\\\n")', source)


if __name__ == "__main__":
    unittest.main()
