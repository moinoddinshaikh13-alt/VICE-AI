import unittest
from unittest.mock import patch

from vice.ai import OllamaClient
from vice.pairing import PairingManager, MAX_NONCES_PER_DEVICE, MAX_PAIR_ATTEMPTS_PER_CLIENT


class OllamaLoopbackValidationTests(unittest.TestCase):
    def test_accepts_loopback_addresses(self):
        for url in ("http://127.0.0.1:11434", "http://localhost:11434", "http://[::1]:11434"):
            self.assertIsNotNone(OllamaClient(url, "local-model"))

    def test_ollama_client_ignores_environment_proxy_settings(self):
        client = OllamaClient("http://127.0.0.1:11434", "local-model")
        self.assertFalse(client.session.trust_env)

    def test_rejects_prefix_and_remote_host_bypass(self):
        for url in ("http://127.0.0.1.attacker.example:11434", "http://localhost.attacker.example",
                    "https://127.0.0.1:11434", "http://user:pass@127.0.0.1:11434",
                    "http://192.168.1.10:11434"):
            with self.assertRaises(ValueError):
                OllamaClient(url, "local-model")




class PairingRateLimitTests(unittest.TestCase):
    def test_one_client_cannot_exhaust_pairing_for_everyone(self):
        manager = PairingManager()
        manager.create_pairing_code()
        for _ in range(MAX_PAIR_ATTEMPTS_PER_CLIENT + 1):
            manager.consume_pairing_code("wrong-code", "192.0.2.10")
        self.assertTrue(manager.has_active_code)

class PairingNonceCapacityTests(unittest.TestCase):
    def test_replay_nonce_is_rejected(self):
        manager = PairingManager()
        self.assertTrue(manager.accept_nonce("device", "A" * 24, int(__import__("time").time())))
        self.assertFalse(manager.accept_nonce("device", "A" * 24, int(__import__("time").time())))

    def test_full_live_nonce_cache_rejects_new_nonce_without_evicting_old(self):
        manager = PairingManager()
        now = int(__import__("time").time())
        manager._nonces["device"] = __import__("collections").deque((f"{i:024d}", __import__("time").time()) for i in range(MAX_NONCES_PER_DEVICE))
        self.assertFalse(manager.accept_nonce("device", "new-nonce-value-123456", now))
        self.assertEqual(len(manager._nonces["device"]), MAX_NONCES_PER_DEVICE)


if __name__ == "__main__":
    unittest.main()
