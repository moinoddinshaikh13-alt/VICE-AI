import os
import secrets
import unittest

from vice.credential_vault import (
    CredentialVault, CredentialVaultError, MAX_SECRET_BYTES,
    SUPPORTED_PROVIDER_IDS, _validate_provider_id,
)


class FakeCredentialManager:
    def __init__(self):
        self.entries = {}
        self.writes = []
        self.reads = []
        self.deletes = []

    def write(self, target, secret):
        self.entries[target] = bytes(secret)
        self.writes.append((target, bytes(secret)))

    def read(self, target):
        self.reads.append(target)
        if target not in self.entries:
            raise KeyError("missing")
        return self.entries[target]

    def delete(self, target):
        self.deletes.append(target)
        return self.entries.pop(target, None) is not None


class CredentialVaultTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeCredentialManager()
        self.vault = CredentialVault(backend=self.backend)

    def test_provider_ids_are_fixed_and_namespaced(self):
        self.assertEqual(SUPPORTED_PROVIDER_IDS, {"openai", "anthropic", "google", "freellmapi"})
        self.vault.store("OpenAI", "test-key")
        self.assertIn("VICE-AI/Provider/openai/default", self.backend.entries)
        with self.assertRaises(ValueError):
            self.vault.store("https://attacker.example", "test-key")
        with self.assertRaises(ValueError):
            self.vault.store("../openai", "test-key")

    def test_freellmapi_unified_key_has_its_own_credential_target(self):
        self.vault.store("freellmapi", "freellmapi-unified-test")
        self.assertEqual(self.vault.read("freellmapi"), "freellmapi-unified-test")
        self.assertIn("VICE-AI/Provider/freellmapi/default", self.backend.entries)
        self.assertNotIn("freellmapi-unified-test", next(iter(self.backend.entries)))

    def test_store_and_read_round_trip_without_metadata_or_file_storage(self):
        secret = "sk-test-秘密"
        self.vault.store("openai", secret)
        self.assertEqual(self.vault.read("openai"), secret)
        self.assertEqual(len(self.backend.entries), 1)
        self.assertEqual(self.backend.writes[0][1], secret.encode("utf-8"))

    def test_saved_key_is_visible_to_a_new_vault_instance_after_restart(self):
        self.vault.store("freellmapi", "freellmapi-persistent-test-key")
        restarted_vault = CredentialVault(backend=self.backend)
        self.assertTrue(restarted_vault.contains("freellmapi"))
        self.assertEqual(restarted_vault.read("freellmapi"), "freellmapi-persistent-test-key")

    def test_update_and_release_package_contract_does_not_delete_credentials(self):
        root = __import__("pathlib").Path(__file__).resolve().parents[1]
        installer = (root / "install_and_run.bat").read_text(encoding="utf-8").casefold()
        packager = (root / "package_release.py").read_text(encoding="utf-8").casefold()
        self.assertNotIn("creddeletew", installer)
        self.assertNotIn("credentialvault().delete", installer)
        self.assertIn('"vice/credential_vault.py"', packager)
        self.assertIn('"config.json"', packager)
        self.assertIn('"master-key.dpapi"', packager)
    def test_replace_overwrites_only_selected_provider_credential(self):
        self.vault.store("openai", "old-key")
        self.vault.store("anthropic", "other-key")
        self.vault.store("openai", "new-key")
        self.assertEqual(self.vault.read("openai"), "new-key")
        self.assertEqual(self.vault.read("anthropic"), "other-key")
        self.assertEqual(len(self.backend.entries), 2)

    def test_missing_credential_is_not_reported_as_present(self):
        self.assertFalse(self.vault.contains("openai"))
        with self.assertRaises(KeyError):
            self.vault.read("openai")

    def test_delete_is_scoped_and_idempotent(self):
        self.vault.store("openai", "key-a")
        self.vault.store("google", "key-b")
        self.assertTrue(self.vault.delete("openai"))
        self.assertFalse(self.vault.delete("openai"))
        self.assertEqual(self.vault.read("google"), "key-b")

    def test_empty_nul_and_oversized_keys_are_rejected_before_write(self):
        for value in ("", "bad\x00key", "x" * (MAX_SECRET_BYTES + 1)):
            with self.subTest(value_length=len(value)), self.assertRaises(ValueError):
                self.vault.store("openai", value)
        self.assertEqual(self.backend.writes, [])

    def test_non_text_and_malformed_backend_values_fail_closed(self):
        with self.assertRaises(ValueError):
            self.vault.store("openai", b"bytes-not-text")
        self.backend.entries["VICE-AI/Provider/openai/default"] = b"\xff"
        with self.assertRaises(CredentialVaultError):
            self.vault.read("openai")
        self.backend.entries["VICE-AI/Provider/openai/default"] = b"x" * (MAX_SECRET_BYTES + 1)
        with self.assertRaises(CredentialVaultError):
            self.vault.read("openai")

    def test_secret_is_never_in_target_name(self):
        secret = "sk-super-secret-value"
        self.vault.store("openai", secret)
        target = next(iter(self.backend.entries))
        self.assertNotIn(secret, target)
        self.assertEqual(target, "VICE-AI/Provider/openai/default")

    @unittest.skipUnless(os.name == "nt", "Real Credential Manager acceptance runs on Windows only.")
    def test_real_windows_credential_manager_write_read_delete(self):
        # CI uses a disposable Windows profile. On a developer profile, never
        # overwrite an existing credential at this deterministic provider target.
        real_vault = CredentialVault()
        if real_vault.contains("google"):
            self.skipTest("The Google provider credential already exists; refusing to overwrite it.")
        secret = "VICE-CI-" + secrets.token_urlsafe(24)
        try:
            real_vault.store("google", secret)
            restarted_vault = CredentialVault()
            self.assertTrue(restarted_vault.contains("google"))
            self.assertEqual(restarted_vault.read("google"), secret)
        finally:
            real_vault.delete("google")
        self.assertFalse(real_vault.contains("google"))

    def test_unknown_provider_is_rejected_before_backend_access(self):
        with self.assertRaises(ValueError):
            self.vault.contains("custom-provider")
        self.assertEqual(self.backend.reads, [])


if __name__ == "__main__":
    unittest.main()
