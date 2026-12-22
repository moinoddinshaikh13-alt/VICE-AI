"""Explicit BYOK request orchestration; local Ollama is never a fallback."""
from __future__ import annotations
from .credential_vault import CredentialVault
from .provider_registry import DEFAULT_PROVIDER, DEFAULT_MODEL, get_model_price
from .byok_consent import issue_consent, validate_consent
from .byok_budget import UsageLedger
from .openai_responses import create_text_response

class BYOKDisabled(RuntimeError):
    pass

class BYOKService:
    def __init__(self, *, config_loader=None, vault=None, ledger=None, adapter=create_text_response):
        if config_loader is None:
            from .config import load_config
            config_loader = load_config
        self._load_config = config_loader
        self.vault = vault or CredentialVault()
        initial = config_loader()
        self.ledger = ledger or UsageLedger(
            daily_limit_microusd=initial.get("byok_daily_limit_microusd", 1_000_000),
            monthly_limit_microusd=initial.get("byok_monthly_limit_microusd", 5_000_000),
            per_request_limit_microusd=initial.get("byok_per_request_limit_microusd", 100_000),
        )
        self.adapter = adapter

    def settings(self):
        config = self._load_config()
        return {
            "enabled": config.get("byok_enabled", False) is True,
            "private_mode": config.get("private_mode_enabled", False) is True,
            "provider_id": config.get("byok_provider_id", DEFAULT_PROVIDER),
            "model_id": config.get("byok_model_id", DEFAULT_MODEL),
            "daily_limit_microusd": config.get("byok_daily_limit_microusd", 1_000_000),
            "monthly_limit_microusd": config.get("byok_monthly_limit_microusd", 5_000_000),
            "per_request_limit_microusd": config.get("byok_per_request_limit_microusd", 100_000),
        }

    def preview(self, messages, *, include_recent=False, max_output_tokens=512):
        settings = self.settings()
        if settings["private_mode"]:
            raise BYOKDisabled("Private Mode is enabled. Cloud AI requests are blocked.")
        if not settings["enabled"]:
            raise BYOKDisabled("Direct OpenAI API requests are disabled in VICE Settings.")
        price = get_model_price(settings["provider_id"], settings["model_id"])
        if max_output_tokens > price.max_output_tokens:
            raise ValueError("Output token limit exceeds the reviewed model limit.")
        selected, receipt = issue_consent(
            settings["provider_id"], settings["model_id"], messages, max_output_tokens,
            include_recent=include_recent,
        )
        return {
            "provider_id": settings["provider_id"], "model_id": settings["model_id"],
            "messages": selected, "receipt": receipt,
            "data_classes": receipt.data_classes,
            "input_characters": sum(len(item["content"]) for item in selected),
            "max_output_tokens": max_output_tokens,
            "estimated_max_cost_microusd": self.ledger.estimate_microusd(
                max(1, sum(len(x["content"]) for x in selected) * 4),
                max_output_tokens, price,
            ),
        }

    def send(self, preview, *, explicit_consent=False, cancel_event=None):
        if explicit_consent is not True:
            raise PermissionError("The user must explicitly approve this individual cloud request.")
        settings = self.settings()
        if settings["private_mode"]:
            raise BYOKDisabled("Private Mode is enabled. Cloud AI requests are blocked.")
        if not settings["enabled"]:
            raise BYOKDisabled("Direct OpenAI API requests are disabled in VICE Settings.")
        provider_id, model_id = settings["provider_id"], settings["model_id"]
        messages = preview.get("messages")
        output_limit = int(preview.get("max_output_tokens", 0))
        validate_consent(preview.get("receipt"), provider_id, model_id, messages, output_limit)
        price = get_model_price(provider_id, model_id)
        input_estimate = max(1, sum(len(x["content"]) for x in messages) * 4)
        self.ledger.daily_limit = settings["daily_limit_microusd"]
        self.ledger.monthly_limit = settings["monthly_limit_microusd"]
        self.ledger.per_request_limit = settings["per_request_limit_microusd"]
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("Cloud request cancelled before transmission.")
        api_key = self.vault.read(provider_id)
        reservation_id = None
        try:
            reservation_id, reserved = self.ledger.reserve(
                provider_id, model_id, input_estimate, output_limit, price
            )
            result = self.adapter(
                provider_id=provider_id, model_id=model_id, api_key=api_key,
                messages=messages, max_output_tokens=output_limit, cancel_event=cancel_event,
            )
            self.ledger.settle(
                reservation_id, input_tokens=result["input_tokens"], output_tokens=result["output_tokens"],
                price=price, provider_request_id=result.get("request_id", ""),
                ambiguous=result["input_tokens"] is None or result["output_tokens"] is None,
            )
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Cloud response cancelled after provider completion; usage was recorded.")
            return result
        except Exception:
            # Once the network call may have started, retain the reservation as
            # ambiguous spend. Never refund an uncertain provider charge.
            if reservation_id is not None:
                try:
                    self.ledger.settle(reservation_id, ambiguous=True)
                except Exception:
                    pass
            raise
        finally:
            api_key = None
