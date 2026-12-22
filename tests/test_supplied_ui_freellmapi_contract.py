import unittest
from pathlib import Path


class SuppliedUIFreeLLMAPIContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")

    def test_composer_exposes_local_free_gateway_and_direct_openai(self):
        self.assertIn('self.chat_provider_box.addItem("Local AI", "local")', self.source)
        self.assertIn('self.chat_provider_box.addItem("Free Cloud", "freellmapi")', self.source)
        self.assertIn('self.chat_provider_box.addItem("OpenAI Direct", "openai")', self.source)
        self.assertIn('selected_provider == "freellmapi"', self.source)

    def test_gateway_key_is_stored_in_credential_manager_not_config(self):
        start = self.source.index("    def _store_freellmapi_credential(self):")
        end = self.source.index("    def _delete_freellmapi_credential(self):", start)
        handler = self.source[start:end]
        self.assertIn('vault.store("freellmapi", secret)', handler)
        self.assertNotIn('"freellmapi": secret', handler)
        self.assertNotIn('"api_key": secret', handler)
        self.assertIn("QLineEdit.EchoMode.Password", handler)

    def test_gateway_uses_local_profile_and_explicit_multi_provider_consent(self):
        start = self.source.index("    def _send_freellmapi_chat_message(self, text, chat):")
        end = self.source.index("    def _send_byok_chat_message(self, text, chat):", start)
        handler = self.source[start:end]
        self.assertIn("preview[\"messages\"][0][\"content\"]", handler)
        self.assertIn("one or more external providers", handler)
        self.assertIn("vice-free", handler)
        self.assertIn("Answered by", self.source)
        self.assertIn("I approve sending this exact message", handler)
        self.assertIn("explicit_consent=True", handler)
        self.assertNotIn("process_request(", handler)

    def test_private_mode_blocks_both_cloud_paths_and_disables_cloud_choices(self):
        self.assertIn('save_config_updates({"ai_private_mode": bool(enabled)})', self.source)
        self.assertIn('load_config().get("ai_private_mode", False) is True', self.source)
        self.assertIn("item.setEnabled(not locked)", self.source)
        self.assertIn("Private Mode is active", self.source)
        self.assertIn("freellmapi_free_profile_confirmed", self.source)
        self.assertIn("_set_freellmapi_free_profile_confirmed", self.source)

    def test_gateway_identity_changes_clear_free_profile_attestation(self):
        store_start = self.source.index("    def _store_freellmapi_credential(self):")
        store_end = self.source.index("    def _delete_freellmapi_credential(self):", store_start)
        store_handler = self.source[store_start:store_end]
        self.assertLess(store_handler.index('save_config_updates({"freellmapi_enabled": False'), store_handler.index('vault.store("freellmapi", secret)'))
        port_start = self.source.index("    def _set_freellmapi_port(self):")
        port_end = self.source.index("    def _refresh_freellmapi_status", port_start)
        self.assertIn('"freellmapi_free_profile_confirmed": False', self.source[port_start:port_end])
        self.assertIn('"freellmapi_enabled": False', self.source[port_start:port_end])

    def test_gateway_test_checks_profile_and_port_is_loopback_only(self):
        self.assertIn("FreeLLMAPIService().test_connection()", self.source)
        self.assertIn("127.0.0.1", self.source)
        self.assertIn("vice-free profile", self.source)


if __name__ == "__main__":
    unittest.main()
