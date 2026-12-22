"""Local FreeLLMAPI gateway client and explicit per-turn service.

This adapter is intentionally separate from the public HTTPS BYOK transport.
It only talks to FreeLLMAPI on IPv4 loopback and never selects a caller-supplied
provider, model, host or URL. Upstream provider failover belongs to FreeLLMAPI.
"""
from __future__ import annotations

import json
import re
import threading
import requests

from .byok_consent import issue_consent, validate_consent
from .credential_vault import CredentialVault

DEFAULT_PORT = 31415
FREE_PROFILE_MODEL = "auto:vice-free"
MAX_REQUEST_BYTES = 256 * 1024
MAX_RESPONSE_BYTES = 1_000_000
MAX_OUTPUT_TOKENS = 1024


class FreeLLMAPIError(RuntimeError):
    """Sanitized local gateway connection, routing or response error."""


def validate_gateway_port(port):
    if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535:
        raise ValueError("FreeLLMAPI port must be an integer between 1024 and 65535.")
    return port


class FreeLLMAPIClient:
    """OpenAI-compatible client restricted to FreeLLMAPI on 127.0.0.1."""

    def __init__(self, api_key, *, port=DEFAULT_PORT, timeout=60, session=None):
        if not isinstance(api_key, str) or not api_key or len(api_key.encode("utf-8")) > 2048:
            raise ValueError("The FreeLLMAPI unified key is missing or invalid.")
        self._api_key = api_key
        self.port = validate_gateway_port(port)
        self.base_url = f"http://127.0.0.1:{self.port}/v1"
        self.timeout = max(2, min(int(timeout), 120))
        self.session = session or requests.Session()
        # The gateway is local. Never route private prompts through inherited
        # HTTP(S)_PROXY variables or follow redirects to a remote host.
        self.session.trust_env = False

    def _request(self, method, path, *, payload=None, cancel_event=None):
        if path not in {"/models", "/chat/completions"}:
            raise ValueError("Unsupported FreeLLMAPI endpoint.")
        body = None
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            if len(body) > MAX_REQUEST_BYTES:
                raise ValueError("The FreeLLMAPI request exceeds the local size limit.")
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("The FreeLLMAPI request was cancelled before transmission.")
        stop_watcher = threading.Event()
        watcher = None
        if cancel_event is not None:
            def close_on_cancel():
                while not stop_watcher.wait(0.05):
                    if cancel_event.is_set():
                        try:
                            self.session.close()
                        except Exception:
                            pass
                        return
            watcher = threading.Thread(target=close_on_cancel, name="vice-freellmapi-cancel", daemon=True)
            watcher.start()
        response = None
        try:
            response = self.session.request(
                method,
                self.base_url + path,
                headers={
                    "Authorization": "Bearer " + self._api_key,
                    "Accept": "application/json",
                    **({"Content-Type": "application/json"} if body is not None else {}),
                },
                data=body,
                timeout=self.timeout,
                allow_redirects=False,
                stream=True,
            )
        except requests.RequestException:
            stop_watcher.set()
            if watcher is not None:
                watcher.join(timeout=0.2)
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("The FreeLLMAPI request was cancelled; the provider may have processed it.") from None
            raise FreeLLMAPIError(
                "VICE could not reach FreeLLMAPI on this PC. Check that the FreeLLMAPI desktop app is running and its port is correct."
            ) from None
        try:
            status = int(response.status_code)
            if 300 <= status < 400:
                raise FreeLLMAPIError("FreeLLMAPI returned a redirect; VICE blocked it.")
            if status == 401:
                raise FreeLLMAPIError("FreeLLMAPI rejected the unified key. Check or replace it in VICE Settings.")
            if status == 429:
                raise FreeLLMAPIError("FreeLLMAPI has no eligible route available right now. Check its free-model chain and quota status.")
            if status < 200 or status >= 300:
                raise FreeLLMAPIError(f"FreeLLMAPI returned HTTP {status}. No automatic retry was attempted.")
            content_type = str(response.headers.get("Content-Type", "")).split(";", 1)[0].strip().casefold()
            if content_type != "application/json":
                raise FreeLLMAPIError("FreeLLMAPI returned a non-JSON response; VICE rejected it.")
            length = response.headers.get("Content-Length")
            if length is not None:
                try:
                    if int(length) > MAX_RESPONSE_BYTES:
                        raise FreeLLMAPIError("FreeLLMAPI response exceeded the local size limit.")
                except (TypeError, ValueError):
                    raise FreeLLMAPIError("FreeLLMAPI returned an invalid response length.") from None
            chunks = []
            total = 0
            try:
                for chunk in response.iter_content(chunk_size=64 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > MAX_RESPONSE_BYTES:
                        raise FreeLLMAPIError("FreeLLMAPI response exceeded the local size limit.")
                    chunks.append(chunk)
            except requests.RequestException:
                if cancel_event is not None and cancel_event.is_set():
                    raise InterruptedError("The FreeLLMAPI request was cancelled; the provider may have processed it.") from None
                raise FreeLLMAPIError("The FreeLLMAPI response was interrupted. No retry was attempted.") from None
            raw = b"".join(chunks)
            try:
                data = json.loads(raw.decode("utf-8", errors="strict"))
            except (UnicodeError, ValueError):
                raise FreeLLMAPIError("FreeLLMAPI returned invalid JSON. No response body was logged.") from None
            if not isinstance(data, dict):
                raise FreeLLMAPIError("FreeLLMAPI returned an invalid response object.")
            return data, response.headers
        finally:
            stop_watcher.set()
            if watcher is not None:
                watcher.join(timeout=0.2)
            try:
                response.close()
            except Exception:
                pass

    def close(self):
        self._api_key = ""
        try:
            self.session.close()
        except Exception:
            pass

    def verify_free_profile(self):
        """Verify the gateway and named route exist without sending inference."""
        data, _headers = self._request("GET", "/models")
        entries = data.get("data")
        if not isinstance(entries, list):
            raise FreeLLMAPIError("FreeLLMAPI returned an invalid model catalogue.")
        ids = {
            str(item.get("id", "")).casefold()
            for item in entries if isinstance(item, dict)
        }
        if FREE_PROFILE_MODEL.casefold() not in ids:
            raise FreeLLMAPIError(
                "The VICE free-model route was not found. In FreeLLMAPI, create a named fallback chain called 'vice-free' and add eligible free models to it."
            )
        return {"connected": True, "model": FREE_PROFILE_MODEL}

    def chat(self, message, *, max_output_tokens=512, cancel_event=None):
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("The cloud request was cancelled before transmission.")
        if not isinstance(message, str) or not message.strip() or len(message) > 8000:
            raise ValueError("The current message must contain 1–8,000 characters.")
        if isinstance(max_output_tokens, bool) or not isinstance(max_output_tokens, int) or not 1 <= max_output_tokens <= MAX_OUTPUT_TOKENS:
            raise ValueError("The output token limit is outside the reviewed gateway bounds.")
        data, headers = self._request(
            "POST",
            "/chat/completions",
            cancel_event=cancel_event,
            payload={
                "model": FREE_PROFILE_MODEL,
                "messages": [{"role": "user", "content": message.strip()}],
                "max_tokens": max_output_tokens,
                "stream": False,
            },
        )
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("The request completed after cancellation; the provider may have processed it.")
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise FreeLLMAPIError("FreeLLMAPI did not return a completed chat choice.")
        choice = choices[0]
        answer = choice.get("message")
        if (not isinstance(answer, dict) or answer.get("tool_calls") or answer.get("function_call")
                or choice.get("finish_reason") in {"tool_calls", "function_call"}):
            raise FreeLLMAPIError("VICE blocked a tool-bearing or non-text gateway response.")
        text = answer.get("content")
        if not isinstance(text, str) or not text.strip() or len(text) > 100_000:
            raise FreeLLMAPIError("FreeLLMAPI returned an empty or oversized text answer.")
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        input_tokens = usage.get("prompt_tokens")
        output_tokens = usage.get("completion_tokens")
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 0
               for value in (input_tokens, output_tokens)):
            input_tokens = output_tokens = None
        routed_via = str(headers.get("X-Routed-Via", "") or "")[:256]
        fallback_trail = re.sub(r"[\x00-\x1f\x7f]", " ", str(headers.get("X-Fallback-Trail", "") or ""))[:1024]
        if not routed_via:
            # A successful body without route attribution is not accepted: VICE
            # must tell the user which upstream model actually received data.
            raise FreeLLMAPIError("FreeLLMAPI did not identify the upstream model that received this message.")
        if not (routed_via in {"cache", "idempotency"} or re.fullmatch(r"[A-Za-z0-9_.-]{1,80}/[A-Za-z0-9_./:-]{1,160}", routed_via)):
            raise FreeLLMAPIError("FreeLLMAPI returned an invalid upstream route identifier.")
        return {
            "text": text,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "routed_via": routed_via,
            "fallback_trail": fallback_trail,
            "request_id": str(data.get("id", ""))[:160],
        }


class FreeLLMAPIService:
    """Consent-gated FreeLLMAPI requests; never a fallback from another mode."""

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
            "private_mode": config.get("private_mode_enabled", False) is True,
            "port": validate_gateway_port(config.get("freellmapi_port", DEFAULT_PORT)),
            "model": FREE_PROFILE_MODEL,
        }

    def _ensure_allowed(self):
        settings = self.settings()
        if settings["private_mode"]:
            raise PermissionError("Private Mode is enabled. Cloud AI requests are blocked.")
        if not settings["enabled"]:
            raise PermissionError("Automatic Cloud AI is disabled in VICE Settings.")
        if not self.vault.contains("freellmapi"):
            raise PermissionError("Add the FreeLLMAPI unified key in VICE Settings first.")
        return settings

    def preview(self, messages, *, max_output_tokens=512):
        settings = self._ensure_allowed()
        if isinstance(max_output_tokens, bool) or not isinstance(max_output_tokens, int) or not 1 <= max_output_tokens <= MAX_OUTPUT_TOKENS:
            raise ValueError("The output token limit is outside the reviewed gateway bounds.")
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
            "port": settings["port"],
        }

    def test_connection(self):
        settings = self.settings()
        if settings["private_mode"]:
            raise PermissionError("Private Mode is enabled. Gateway checks are blocked.")
        if not self.vault.contains("freellmapi"):
            raise PermissionError("Add the FreeLLMAPI unified key in VICE Settings first.")
        key = self.vault.read("freellmapi")
        client = None
        try:
            client = self.client_factory(key, port=settings["port"])
            return client.verify_free_profile()
        finally:
            close = getattr(client, "close", None)
            if callable(close):
                close()
            key = None

    def send(self, preview, *, explicit_consent=False, cancel_event=None):
        if explicit_consent is not True:
            raise PermissionError("The user must approve this individual cloud request.")
        settings = self._ensure_allowed()
        messages = preview.get("messages")
        output_limit = preview.get("max_output_tokens")
        validate_consent(
            preview.get("receipt"), "freellmapi", FREE_PROFILE_MODEL,
            messages, output_limit,
        )
        if preview.get("port") != settings["port"]:
            raise PermissionError("The gateway port changed after preview; review the request again.")
        if cancel_event is not None and cancel_event.is_set():
            raise InterruptedError("The cloud request was cancelled before transmission.")
        key = self.vault.read("freellmapi")
        client = None
        try:
            client = self.client_factory(key, port=settings["port"])
            return client.chat(
                messages[-1]["content"],
                max_output_tokens=output_limit,
                cancel_event=cancel_event,
            )
        finally:
            close = getattr(client, "close", None)
            if callable(close):
                close()
            key = None
