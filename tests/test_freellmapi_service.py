import unittest

from vice.freellmapi_client import FREE_PROFILE_MODEL
from vice.freellmapi_service import FreeLLMAPIService


class FakeVault:
    def __init__(self, missing=False):
        self.reads = 0
        self.missing = missing
    def read(self, provider):
        self.reads += 1
        if provider != "freellmapi":
            raise AssertionError("unexpected credential namespace")
        if self.missing:
            raise KeyError("No credential is stored for this provider.")
        return "freellmapi-test-key"


class FakeClient:
    def __init__(self, port):
        self.port = port
        self.calls = []
    def close(self):
        pass
    def list_ready_models(self, key):
        self.calls.append(("models", key))
        return ["auto", FREE_PROFILE_MODEL]
    def chat_completion(self, key, message, *, max_tokens):
        self.calls.append(("chat", key, message, max_tokens))
        return {"text": "Cloud answer", "routed_via": "groq/model-x", "fallback_trail": ""}


class FreeLLMAPIServiceTests(unittest.TestCase):
    def setUp(self):
        self.config = {"freellmapi_enabled": True, "freellmapi_port": 31415, "ai_private_mode": False, "freellmapi_free_profile_confirmed": True}
        self.vault = FakeVault()
        self.clients = []
        def factory(port):
            client = FakeClient(port)
            self.clients.append(client)
            return client
        self.service = FreeLLMAPIService(config_loader=lambda: self.config, vault=self.vault, client_factory=factory)

    def test_disabled_gateway_never_reads_key_or_calls_client(self):
        self.config["freellmapi_enabled"] = False
        with self.assertRaisesRegex(RuntimeError, "disabled"):
            self.service.preview([{"role": "user", "content": "hello"}])
        self.assertEqual(self.vault.reads, 0)
        self.assertEqual(self.clients, [])

    def test_unconfirmed_free_profile_blocks_cloud_preview(self):
        self.config["freellmapi_free_profile_confirmed"] = False
        with self.assertRaisesRegex(PermissionError, "vice-free profile"):
            self.service.preview([{"role": "user", "content": "hello"}])
        self.assertEqual(self.vault.reads, 0)
        self.assertEqual(self.clients, [])

    def test_private_mode_blocks_preview_test_and_send(self):
        self.config["ai_private_mode"] = True
        with self.assertRaisesRegex(PermissionError, "Private Mode"):
            self.service.preview([{"role": "user", "content": "hello"}])
        with self.assertRaisesRegex(PermissionError, "Private Mode"):
            self.service.test_connection()
        self.assertEqual(self.vault.reads, 0)

    def test_missing_credential_fails_closed_without_gateway_request(self):
        service = FreeLLMAPIService(
            config_loader=lambda: self.config,
            vault=FakeVault(missing=True),
            client_factory=lambda port: self.fail("gateway must not be contacted without a credential"),
        )
        with self.assertRaises(KeyError):
            service.test_connection()
    def test_test_connection_checks_the_fixed_profile(self):
        models = self.service.test_connection()
        self.assertIn(FREE_PROFILE_MODEL, models)
        self.assertEqual(self.clients[0].port, 31415)
        self.assertEqual(self.vault.reads, 1)

    def test_explicit_consent_is_required_and_success_uses_only_current_message(self):
        preview = self.service.preview([
            {"role": "assistant", "content": "old answer"},
            {"role": "user", "content": "current question"},
        ])
        with self.assertRaises(PermissionError):
            self.service.send(preview, explicit_consent=False)
        result = self.service.send(preview, explicit_consent=True)
        self.assertEqual(result["text"], "Cloud answer")
        self.assertEqual(self.clients[-1].calls, [
            ("chat", "freellmapi-test-key", "current question", 512)
        ])

    def test_payload_cannot_be_changed_after_preview(self):
        preview = self.service.preview([{"role": "user", "content": "original"}])
        preview["messages"][0]["content"] = "changed"
        with self.assertRaisesRegex(PermissionError, "changed after preview"):
            self.service.send(preview, explicit_consent=True)
        self.assertEqual(self.clients, [])

    def test_no_paid_openai_budget_is_reserved_for_free_gateway(self):
        preview = self.service.preview([{"role": "user", "content": "hello"}])
        self.assertNotIn("estimated_max_cost_microusd", preview)
        self.assertNotIn("price", self.service.settings())


if __name__ == "__main__":
    unittest.main()
