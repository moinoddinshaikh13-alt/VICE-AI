"""Compiled BYOK provider and model allowlist. No user-controlled URLs."""
from dataclasses import dataclass
from datetime import date

PRICING_VERSION = "2026-12-22"
PRICING_SOURCE = "https://developers.openai.com/api/docs/models/gpt-6-luna"
PRICING_VALID_UNTIL = "2027-03-22"

@dataclass(frozen=True)
class Provider:
    provider_id: str
    display_name: str
    host: str
    path: str
    auth_header: str = "Authorization"

@dataclass(frozen=True)
class ModelPrice:
    provider_id: str
    model_id: str
    input_microusd_per_million: int
    output_microusd_per_million: int
    max_output_tokens: int

PROVIDERS = {
    "openai": Provider("openai", "OpenAI", "api.openai.com", "/v1/responses"),
}
MODEL_PRICES = {
    ("openai", "gpt-6-luna"): ModelPrice("openai", "gpt-6-luna", 100_000, 500_000, 1024),
}
DEFAULT_PROVIDER = "openai"
DEFAULT_MODEL = "gpt-6-luna"

def get_provider(provider_id):
    try:
        return PROVIDERS[str(provider_id).casefold()]
    except (KeyError, AttributeError):
        raise ValueError("Unsupported or disabled BYOK provider.") from None

def get_model_price(provider_id, model_id):
    if date.today().isoformat() > PRICING_VALID_UNTIL:
        raise ValueError("The reviewed pricing entry is stale; cloud requests are blocked until pricing is revalidated.")
    try:
        return MODEL_PRICES[(str(provider_id).casefold(), str(model_id))]
    except KeyError:
        raise ValueError("This provider/model has no reviewed pricing entry; cloud use is blocked.") from None
