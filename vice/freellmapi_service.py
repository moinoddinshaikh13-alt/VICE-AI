"""Explicit, consent-gated VICE integration with a local FreeLLMAPI gateway."""
from __future__ import annotations

from .credential_vault import CredentialVault
from .byok_consent import issue_consent, validate_consent
from .freellmapi_client import FreeLLMAPIClient, FREE_PROFILE_MODEL


class FreeLLMAPIService:
    def __init__(self, *, config_loader=None, vault=None, client_factory=FreeLLMAPIClient):
        if config_loader is None:
            from .config import load_config
            config_loader = load_config
        self._load_config = config_loader
        self.vault = vault or CredentialVault()
        self.client_factory = client_factory

    def settings(self):
        config = self._load_config()
        return {
            "enabled": config.get("freellmapi_enabled", False) is True,
            "private_mode": config.get("ai_private_mode", False) is True,
            "free_profile_confirmed": config.get("freellmapi_free_profile_confirmed", False) is True,
            "port": config.get("freellmapi_port", 31415),
        }

    def preview(self, messages, *, max_output_tokens=512):
        settings = self.settings()
        if settings["private_mode"]:
            raise PermissionError("Private Mode is on. Cloud AI requests are blocked.")
        if not settings["enabled"]:
            raise RuntimeError("Automatic Free AI is disabled in VICE Settings.")
        if not settings["free_profile_confirmed"]:
            raise PermissionError("Confirm that the vice-free profile contains only no-charge models and reviewed providers.")
        selected, receipt = issue_consent(
            "freellmapi", FREE_PROFILE_MODEL, messages, max_output_tokens,
            include_recent=False,
        )
        return {
            "provider_id": "freellmapi",
            "model_id": FREE_PROFILE_MODEL,
            "messages": selected,
            "receipt": receipt,
            "data_classes": receipt.data_classes,
            "input_characters": sum(len(item["content"]) for item in selected),
            "max_output_tokens": max_output_tokens,
        }

    def test_connection(self):
        settings = self.settings()
        if settings["private_mode"]:
            raise PermissionError("Private Mode is on. Cloud AI requests are blocked.")
        key = self.vault.read("freellmapi")
        client = self.client_factory(settings["port"])
        try:
            return client.list_ready_models(key)
        finally:
            key = ""
            client.close()

    def send(self, preview, *, explicit_consent=False, cancel_event=None):
        if explicit_consent is not True:
            raise PermissionError("You must approve this individual cloud request.")
        settings = self.settings()
        if settings["private_mode"]:
            raise PermissionError("Private Mode is on. Cloud AI requests are blocked.")
        if not settings["enabled"]:
            raise RuntimeError("Automatic Free AI is disabled in VICE Settings.")
        if not settings["free_profile_confirmed"]:
            raise PermissionError("Confirm that the vice-free profile contains only no-charge models and reviewed providers.")
        messages = preview.get("messages")
        output_limit = preview.get("max_output_tokens")
        validate_consent(
            preview.get("receipt"), "freellmapi", FREE_PROFILE_MODEL,
            messages, output_limit,
        )
        if not isinstance(messages, list) or len(messages) != 1 or messages[0].get("role") != "user":
            raise ValueError("FreeLLMAPI requests may contain only the current user message.")
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("The cloud request was cancelled before transmission.")
        key = self.vault.read("freellmapi")
        client = self.client_factory(settings["port"])
        try:
            result = client.chat_completion(key, messages[0]["content"], max_tokens=output_limit)
        finally:
            key = ""
            client.close()
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("The request completed after cancellation; no local action was taken.")
        return result
