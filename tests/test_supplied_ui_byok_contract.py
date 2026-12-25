import unittest
from pathlib import Path


class SuppliedUIByokContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (Path(__file__).resolve().parents[1] / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")

    def test_settings_ui_uses_windows_credential_vault_and_password_input(self):
        self.assertIn("from vice.credential_vault import CredentialVault", self.source)
        self.assertIn("QLineEdit.EchoMode.Password", self.source)
        self.assertIn("vault.store(provider, secret)", self.source)
        self.assertIn("CredentialVault().delete(provider)", self.source)

    def test_key_is_not_written_to_config_and_cloud_stays_disabled(self):
        start = self.source.index("    def _store_byok_credential(self):")
        end = self.source.index("    def _delete_byok_credential(self):", start)
        handler = self.source[start:end]
        self.assertNotIn("save_config_updates", handler)
        self.assertNotIn("json.dump", handler)
        self.assertIn("Cloud requests remain disabled until", handler)
        self.assertIn("local Ollama", self.source)

    def test_chat_cloud_path_shows_exact_payload_and_bypasses_action_broker(self):
        start = self.source.index("    def _send_byok_chat_message(self, text, chat):")
        end = self.source.index("    def _send_chat_message(self):", start)
        handler = self.source[start:end]
        self.assertIn("preview[\"messages\"][0][\"content\"]", handler)
        self.assertIn("I authorize sending this exact message", handler)
        self.assertIn("explicit_consent=True", handler)
        self.assertNotIn("process_request(", handler)
        self.assertIn("include_recent=False", handler)
        self.assertIn("No local action was taken", handler)

    def test_composer_defaults_to_local_ollama(self):
        self.assertIn('self.chat_provider_box.addItem("Local AI", "local")', self.source)
        self.assertIn('self.chat_provider_box.addItem("Automatic Cloud", "freellmapi")', self.source)
        self.assertIn('self.chat_provider_box.addItem("Direct API", "openai")', self.source)
        self.assertIn('selected_ai_mode == "openai"', self.source)
        self.assertIn('selected_ai_mode == "freellmapi"', self.source)

    def test_settings_has_default_off_switch_and_hard_spending_limit_controls(self):
        self.assertIn('QCheckBox("Enable Direct OpenAI API requests (default off)")', self.source)
        self.assertIn('QPushButton("Adjust hard limits")', self.source)
        self.assertIn("_refresh_byok_budget_status", self.source)
        self.assertIn("Ambiguous timeouts retain their full reservation", self.source)

    def test_private_mode_is_a_persistent_cloud_block(self):
        self.assertIn('QCheckBox("Private Mode — block all cloud AI requests")', self.source)
        self.assertIn('"private_mode_enabled": bool(enabled)', self.source)
        self.assertIn('if ai_config.get("private_mode_enabled") is True:', self.source)
        self.assertIn('selected_ai_mode = "local"', self.source)

    def test_freellmapi_gateway_uses_separate_unified_key_and_free_profile(self):
        self.assertIn('vault.store("freellmapi", secret)', self.source)
        self.assertIn('FreeLLMAPIService().test_connection()', self.source)
        self.assertIn('auto:vice-free', self.source)
        self.assertIn('The gateway may send the same message to multiple upstream providers', self.source)
        self.assertIn('No local action was taken', self.source)

    def test_deleting_key_disables_cloud_feature(self):
        start = self.source.index("    def _delete_byok_credential(self):")
        end = self.source.index("    def _build_tools_page(self):", start)
        handler = self.source[start:end]
        self.assertIn('updates = {"byok_enabled": False}', handler)
        self.assertIn('updates["ai_mode"] = "local"', handler)

    def test_ui_explains_deletion_does_not_revoke_provider_key(self):
        self.assertIn("This does not revoke the key at the provider.", self.source)
        self.assertIn("revoke it separately in the provider's account", self.source)


if __name__ == "__main__":
    unittest.main()
