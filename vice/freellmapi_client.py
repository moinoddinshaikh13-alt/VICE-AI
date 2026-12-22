"""Loopback-only OpenAI-compatible client for a local FreeLLMAPI gateway."""
from __future__ import annotations

import json
import re

import requests

DEFAULT_PORT = 31415
FREE_PROFILE_MODEL = "auto:vice-free"
MAX_REQUEST_BYTES = 256 * 1024
MAX_RESPONSE_BYTES = 1_000_000
MAX_OUTPUT_TOKENS = 2048
_ALLOWED_PATHS = {"/v1/models?execution_status=ready", "/v1/chat/completions"}
_HEADER_VALUE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._:/@+>=;-]*$")


class FreeLLMAPIError(RuntimeError):
    """Sanitized local gateway or upstream routing failure."""


def validate_port(port: int) -> int:
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("FreeLLMAPI port must be an integer between 1 and 65535.")
    return port


def _validate_api_key(api_key: str) -> str:
    if not isinstance(api_key, str) or not api_key or len(api_key.encode("utf-8")) > 2048:
        raise ValueError("The FreeLLMAPI unified key is missing or invalid.")
    if any(ord(ch) < 33 or ord(ch) > 126 for ch in api_key):
        raise ValueError("The FreeLLMAPI unified key contains invalid characters.")
    return api_key


def _safe_header(value) -> str:
    value = str(value or "").strip()
    return value[:240] if _HEADER_VALUE.fullmatch(value) else ""


class FreeLLMAPIClient:
    """Talk only to the IPv4 loopback FreeLLMAPI listener; never use proxies."""

    def __init__(self, port: int = DEFAULT_PORT, *, session=None, timeout=(3, 60)):
        self.port = validate_port(port)
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.session = session if session is not None else requests.Session()
        # Prevent HTTP_PROXY/ALL_PROXY from sending the unified key or prompts elsewhere.
        self.session.trust_env = False
        self.timeout = timeout

    def close(self):
        close = getattr(self.session, "close", None)
        if callable(close):
            close()

    def _request(self, path: str, api_key: str, *, body: bytes | None = None, timeout=None):
        if path not in _ALLOWED_PATHS:
            raise ValueError("The FreeLLMAPI endpoint is not in the local allowlist.")
        key = _validate_api_key(api_key)
        if body is not None and (not isinstance(body, bytes) or not body or len(body) > MAX_REQUEST_BYTES):
            raise FreeLLMAPIError("The request exceeded the local gateway size limit.")
        headers = {
            "Authorization": "Bearer " + key,
            "Accept": "application/json",
            "User-Agent": "VICE-AI-FreeLLMAPI/1",
        }
        if body is not None:
            headers["Content-Type"] = "application/json"
        response = None
        try:
            response = self.session.request(
                "POST" if body is not None else "GET",
                self.base_url + path,
                data=body,
                headers=headers,
                timeout=timeout or self.timeout,
                allow_redirects=False,
                stream=True,
            )
            status = int(response.status_code)
            if 300 <= status < 400:
                raise FreeLLMAPIError("The local gateway attempted a redirect; VICE blocked it.")
            chunks = []
            total = 0
            for chunk in response.iter_content(chunk_size=64 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > MAX_RESPONSE_BYTES:
                    raise FreeLLMAPIError("The local gateway response exceeded the size limit.")
                chunks.append(chunk)
            raw = b"".join(chunks)
            content_type = str(response.headers.get("Content-Type", "")).split(";", 1)[0].strip().casefold()
            if status < 200 or status >= 300:
                if status == 401:
                    raise FreeLLMAPIError("FreeLLMAPI rejected its unified key. Check the key in VICE Settings.")
                if status == 429:
                    raise FreeLLMAPIError("FreeLLMAPI could not serve the request. Its available routes may be rate-limited.")
                if status == 400:
                    raise FreeLLMAPIError("FreeLLMAPI rejected the request or the vice-free profile is not configured.")
                raise FreeLLMAPIError(f"FreeLLMAPI returned HTTP {status}. No response body was logged.")
            if content_type != "application/json":
                raise FreeLLMAPIError("FreeLLMAPI returned an unsupported response format.")
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeError, ValueError):
                raise FreeLLMAPIError("FreeLLMAPI returned invalid JSON. No response body was logged.") from None
            if not isinstance(payload, dict):
                raise FreeLLMAPIError("FreeLLMAPI returned an invalid response object.")
            return payload, response.headers
        except FreeLLMAPIError:
            raise
        except requests.RequestException:
            raise FreeLLMAPIError(
                "VICE could not reach FreeLLMAPI on this PC. Check that the local gateway is running and its port is correct."
            ) from None
        finally:
            if response is not None:
                try:
                    response.close()
                except Exception:
                    pass

    def list_ready_models(self, api_key: str) -> list[str]:
        payload, _headers = self._request("/v1/models?execution_status=ready", api_key, timeout=(3, 10))
        data = payload.get("data")
        if not isinstance(data, list):
            raise FreeLLMAPIError("FreeLLMAPI returned an invalid model catalogue.")
        model_ids = []
        profile_entry = None
        for item in data:
            if isinstance(item, dict):
                model_id = item.get("id")
                if isinstance(model_id, str) and 0 < len(model_id) <= 200:
                    model_ids.append(model_id)
                    if model_id.casefold() == FREE_PROFILE_MODEL.casefold():
                        profile_entry = item
        if profile_entry is None:
            raise FreeLLMAPIError(
                "FreeLLMAPI is reachable, but the named 'vice-free' profile was not found. "
                "Create that profile and add at least one enabled model route."
            )
        # The named-chain entry's `available` field indicates that at least one
        # enabled model in the profile has an enabled provider key. This blocks
        # empty, disabled and keyless profiles from passing the connection test.
        # It does not guarantee remaining quota; the gateway may still exhaust
        # or fail over when an actual request is made.
        if profile_entry.get("available") is not True:
            raise FreeLLMAPIError(
                "The 'vice-free' profile exists but has no enabled model route with an enabled provider key. "
                "Enable a model and configure its provider key in FreeLLMAPI."
            )
        return model_ids

    def chat_completion(self, api_key: str, message: str, *, max_tokens: int = 512):
        if not isinstance(message, str) or not message.strip() or len(message) > 8000:
            raise ValueError("The current message is empty or exceeds the cloud message limit.")
        if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or not 1 <= max_tokens <= MAX_OUTPUT_TOKENS:
            raise ValueError("The requested output limit is invalid.")
        body = json.dumps({
            "model": FREE_PROFILE_MODEL,
            "messages": [{"role": "user", "content": message}],
            "max_tokens": max_tokens,
            "stream": False,
        }, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        payload, headers = self._request("/v1/chat/completions", api_key, body=body)
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise FreeLLMAPIError("FreeLLMAPI did not return a chat completion.")
        choice = choices[0]
        message_data = choice.get("message")
        if not isinstance(message_data, dict) or message_data.get("tool_calls") or message_data.get("function_call"):
            raise FreeLLMAPIError("VICE blocked a non-text or tool-call response from FreeLLMAPI.")
        content = message_data.get("content")
        if not isinstance(content, str) or not content.strip() or len(content) > 100_000:
            raise FreeLLMAPIError("FreeLLMAPI returned empty, non-text or oversized content.")
        if choice.get("finish_reason") == "tool_calls":
            raise FreeLLMAPIError("VICE blocked a tool-call response from FreeLLMAPI.")
        usage = payload.get("usage")
        if not isinstance(usage, dict):
            usage = {}
        def token_count(name):
            value = usage.get(name)
            return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None
        return {
            "text": content,
            "model": str(payload.get("model") or ""),
            "routed_via": _safe_header(headers.get("X-Routed-Via", "")),
            "fallback_trail": _safe_header(headers.get("X-Fallback-Trail", "")),
            "input_tokens": token_count("prompt_tokens"),
            "output_tokens": token_count("completion_tokens"),
        }
