"""Text-only OpenAI Responses adapter. No tools, images, audio, or provider state."""
from __future__ import annotations
import json
from .byok_transport import provider_https_post, ProviderTransportError
from .provider_registry import get_provider, get_model_price

class ProviderRequestError(RuntimeError):
    pass

def create_text_response(*, provider_id, model_id, api_key, messages, max_output_tokens=512, transport=provider_https_post, cancel_event=None):
    provider = get_provider(provider_id)
    price = get_model_price(provider_id, model_id)
    if isinstance(max_output_tokens, bool) or not isinstance(max_output_tokens, int) or not 1 <= max_output_tokens <= price.max_output_tokens:
        raise ValueError("The requested output token limit is outside the reviewed model bounds.")
    if not isinstance(messages, list) or not messages or len(messages) > 8:
        raise ValueError("The text-only request has an invalid message list.")
    safe_messages = []
    for message in messages:
        if not isinstance(message, dict) or message.get("role") not in {"user", "assistant"} or not isinstance(message.get("content"), str):
            raise ValueError("Only plain user/assistant text messages are supported.")
        safe_messages.append({"role": message["role"], "content": message["content"]})
    body = json.dumps({
        "model": model_id, "input": safe_messages, "max_output_tokens": max_output_tokens,
        "store": False,
    }, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    try:
        if cancel_event is None:
            status, raw, request_id = transport(provider, body, api_key)
        else:
            status, raw, request_id = transport(provider, body, api_key, cancel_event=cancel_event)
    except ProviderTransportError:
        raise
    if status < 200 or status >= 300:
        if status in {401, 403}:
            raise ProviderRequestError("The provider rejected the credential. Check or replace the stored key.")
        if status == 429:
            raise ProviderRequestError("The provider rate limit was reached. VICE did not retry.")
        raise ProviderRequestError(f"The provider returned HTTP status {int(status)}. VICE did not retry.")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        raise ProviderRequestError("The provider returned an invalid response. No response body was logged.") from None
    if not isinstance(data, dict):
        raise ProviderRequestError("The provider returned an invalid response object.")
    if data.get("status") != "completed":
        raise ProviderRequestError("The provider response did not complete. No automatic retry was attempted.")
    output = data.get("output")
    texts = []
    if isinstance(output, list):
        for item in output:
            if not isinstance(item, dict):
                raise ProviderRequestError("The provider returned a malformed output item.")
            # Reject tool/function outputs and every non-message item.
            if item.get("type") == "reasoning":
                continue
            if item.get("type") != "message" or item.get("role") != "assistant":
                raise ProviderRequestError("The provider returned a non-text response item; it was blocked.")
            content_parts = item.get("content")
            if not isinstance(content_parts, list):
                raise ProviderRequestError("The provider returned malformed message content.")
            for part in content_parts:
                if not isinstance(part, dict) or part.get("type") != "output_text" or not isinstance(part.get("text"), str):
                    raise ProviderRequestError("The provider returned non-text content; it was blocked.")
                texts.append(part["text"])
    else:
        raise ProviderRequestError("The provider response did not contain a text output array.")
    text = "".join(texts)
    if not text or len(text) > 100_000:
        raise ProviderRequestError("The provider returned an empty or oversized text response.")
    usage = data.get("usage")
    if not isinstance(usage, dict):
        input_tokens = output_tokens = None
    else:
        input_tokens, output_tokens = usage.get("input_tokens"), usage.get("output_tokens")
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 0 for value in (input_tokens, output_tokens)):
            input_tokens = output_tokens = None
    return {"text": text, "input_tokens": input_tokens, "output_tokens": output_tokens,
            "request_id": request_id, "price": price}
