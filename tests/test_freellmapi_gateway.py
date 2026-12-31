import json
import unittest

from vice.freellmapi_gateway import (
    DEFAULT_PORT, FREE_PROFILE_MODEL, FreeLLMAPIClient, FreeLLMAPIError,
    FreeLLMAPIService, validate_gateway_port,
)


class FakeResponse:
    def __init__(self, payload, *, status=200, headers=None):
        self.status_code = status
        self.raw = json.dumps(payload).encode("utf-8") if not isinstance(payload, bytes) else payload
        self.headers = {"Content-Type": "application/json", "Content-Length": str(len(self.raw))}
        self.headers.update(headers or {})
        self.closed = False

    def iter_content(self, chunk_size=65536):
        for index in range(0, len(self.raw), chunk_size):
            yield self.raw[index:index + chunk_size]

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.trust_env = True

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.responses.pop(0)


class FakeVault:
    def __init__(self, key="freellmapi-test-key"):
        self.key = key
        self.reads = 0

    def contains(self, provider):
        return provider == "freellmapi" and bool(self.key)

    def read(self, provider):
        self.reads += 1
        if provider != "freellmapi" or not self.key:
            raise KeyError("missing")
        return self.key


class FakeGatewayClient:
    def __init__(self, key, *, port):
        self.key, self.port = key, port

    def verify_free_profile(self):
        return {"connected": True, "model": FREE_PROFILE_MODEL}

    def chat(self, message, *, max_output_tokens, cancel_event=None):
        return {
            "text": "A safe answer.",
            "input_tokens": 3,
            "output_tokens": 4,
            "routed_via": "groq/llama-test",
            "fallback_trail": "",
            "request_id": "chatcmpl-test",
        }


class FreeLLMAPIClientTests(unittest.TestCase):
    def test_port_is_bounded(self):
        self.assertEqual(validate_gateway_port(DEFAULT_PORT), 31415)
        for value in (80, 65536, True, "31415", 0):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_gateway_port(value)

    def test_client_is_loopback_only_and_disables_proxy_environment(self):
        session = FakeSession([FakeResponse({"data": [{"id": FREE_PROFILE_MODEL}]})])
        client = FreeLLMAPIClient("unified-test-key", session=session)
        result = client.verify_free_profile()
        self.assertEqual(result, {"connected": True, "model": FREE_PROFILE_MODEL})
        self.assertEqual(client.base_url, "http://127.0.0.1:31415/v1")
        self.assertFalse(session.trust_env)
        method, url, kwargs = session.calls[0]
        self.assertEqual((method, url), ("GET", "http://127.0.0.1:31415/v1/models"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer unified-test-key")
        self.assertFalse(kwargs["allow_redirects"])

    def test_connection_check_requires_named_vice_free_chain_and_sends_no_prompt(self):
        session = FakeSession([FakeResponse({"data": [{"id": "auto"}, {"id": "qwen"}]})])
        client = FreeLLMAPIClient("key", session=session)
        with self.assertRaisesRegex(FreeLLMAPIError, "vice-free"):
            client.verify_free_profile()
        self.assertEqual(len(session.calls), 1)
        self.assertEqual(session.calls[0][0], "GET")

    def test_chat_uses_only_current_message_and_reports_actual_route(self):
        session = FakeSession([FakeResponse(
            {
                "id": "chatcmpl-123",
                "choices": [{"message": {"role": "assistant", "content": "Hello."}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 2},
            },
            headers={"X-Routed-Via": "groq/llama-test", "X-Fallback-Trail": "google/gemini-test=rate_limited"},
        )])
        client = FreeLLMAPIClient("key", session=session)
        result = client.chat("current message only")
        self.assertEqual(result["text"], "Hello.")
        self.assertEqual(result["routed_via"], "groq/llama-test")
        self.assertEqual(result["fallback_trail"], "google/gemini-test=rate_limited")
        method, url, kwargs = session.calls[0]
        self.assertEqual(method, "POST")
        self.assertEqual(url, "http://127.0.0.1:31415/v1/chat/completions")
        payload = json.loads(kwargs["data"])
        self.assertEqual(payload["model"], FREE_PROFILE_MODEL)
        self.assertEqual(payload["messages"], [{"role": "user", "content": "current message only"}])
        self.assertFalse(payload["stream"])
        self.assertNotIn("tools", payload)

    def test_tool_calls_are_rejected(self):
        session = FakeSession([FakeResponse({
            "choices": [{"message": {"content": None, "tool_calls": [{"id": "1"}]}}],
        }, headers={"X-Routed-Via": "groq/model"})])
        client = FreeLLMAPIClient("key", session=session)
        with self.assertRaisesRegex(FreeLLMAPIError, "tool-bearing"):
            client.chat("hello")

    def test_gateway_429_is_returned_without_vice_side_retry(self):
        session = FakeSession([FakeResponse({}, status=429)])
        client = FreeLLMAPIClient("key", session=session)
        with self.assertRaisesRegex(FreeLLMAPIError, "no eligible route"):
            client.verify_free_profile()
        self.assertEqual(len(session.calls), 1)

    def test_redirect_and_non_json_are_rejected(self):
        for response, message in (
            (FakeResponse({}, status=302, headers={"Location": "https://attacker.example"}), "redirect"),
            (FakeResponse({}, headers={"Content-Type": "text/html"}), "non-JSON"),
        ):
            session = FakeSession([response])
            client = FreeLLMAPIClient("key", session=session)
            with self.subTest(message=message), self.assertRaisesRegex(FreeLLMAPIError, message):
                client.verify_free_profile()
            self.assertFalse(session.calls[0][2]["allow_redirects"])

    def test_tool_finish_reason_is_rejected_without_tool_payload(self):
        session = FakeSession([FakeResponse({
            "choices": [{"message": {"content": "unexpected"}, "finish_reason": "tool_calls"}],
        }, headers={"X-Routed-Via": "groq/model"})])
        client = FreeLLMAPIClient("key", session=session)
        with self.assertRaisesRegex(FreeLLMAPIError, "tool-bearing"):
            client.chat("hello")

    def test_missing_upstream_route_metadata_is_rejected(self):
        session = FakeSession([FakeResponse({
            "choices": [{"message": {"content": "answer"}}],
        })])
        client = FreeLLMAPIClient("key", session=session)
        with self.assertRaisesRegex(FreeLLMAPIError, "did not identify"):
            client.chat("hello")

    def test_cache_route_marker_is_accepted(self):
        session = FakeSession([FakeResponse(
            {"choices": [{"message": {"content": "cached answer"}}]},
            headers={"X-Routed-Via": "cache"},
        )])
        result = FreeLLMAPIClient("key", session=session).chat("hello")
        self.assertEqual(result["routed_via"], "cache")

    def test_cancelled_before_transmission_never_calls_gateway(self):
        import threading
        event = threading.Event()
        event.set()
        session = FakeSession([])
        client = FreeLLMAPIClient("key", session=session)
        with self.assertRaises(InterruptedError):
            client.chat("hello", cancel_event=event)
        self.assertEqual(session.calls, [])

    def test_oversized_response_is_rejected_before_json_parse(self):
        response = FakeResponse(b"{}", headers={"Content-Length": str(1_000_001)})
        client = FreeLLMAPIClient("key", session=FakeSession([response]))
        with self.assertRaisesRegex(FreeLLMAPIError, "size limit"):
            client.verify_free_profile()
        self.assertTrue(response.closed)


class FreeLLMAPIServiceTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "freellmapi_enabled": True,
            "freellmapi_port": 31415,
            "private_mode_enabled": False,
        }
        self.vault = FakeVault()
        self.service = FreeLLMAPIService(
            config_loader=lambda: self.config,
            vault=self.vault,
            client_factory=FakeGatewayClient,
        )

    def test_preview_contains_only_current_message_and_uses_named_chain(self):
        preview = self.service.preview([
            {"role": "system", "content": "private system prompt"},
            {"role": "user", "content": "old question"},
            {"role": "assistant", "content": "old answer"},
            {"role": "user", "content": "current question"},
        ])
        self.assertEqual(preview["model_id"], FREE_PROFILE_MODEL)
        self.assertEqual(preview["messages"], [{"role": "user", "content": "current question"}])
        self.assertEqual(preview["data_classes"], ("current message",))
        self.assertEqual(self.vault.reads, 0)

    def test_send_requires_explicit_single_request_consent(self):
        preview = self.service.preview([{"role": "user", "content": "hello"}])
        with self.assertRaises(PermissionError):
            self.service.send(preview, explicit_consent=False)
        self.assertEqual(self.vault.reads, 0)

    def test_send_rechecks_private_mode_and_does_not_read_key(self):
        preview = self.service.preview([{"role": "user", "content": "hello"}])
        self.config["private_mode_enabled"] = True
        with self.assertRaisesRegex(PermissionError, "Private Mode"):
            self.service.send(preview, explicit_consent=True)
        self.assertEqual(self.vault.reads, 0)

    def test_send_uses_gateway_and_returns_routed_model(self):
        preview = self.service.preview([{"role": "user", "content": "hello"}])
        result = self.service.send(preview, explicit_consent=True)
        self.assertEqual(result["routed_via"], "groq/llama-test")
        self.assertEqual(self.vault.reads, 1)

    def test_connection_check_is_allowed_before_cloud_mode_is_enabled(self):
        self.config["freellmapi_enabled"] = False
        result = self.service.test_connection()
        self.assertTrue(result["connected"])
        self.assertEqual(self.vault.reads, 1)

    def test_private_mode_blocks_gateway_connection_check(self):
        self.config["private_mode_enabled"] = True
        with self.assertRaisesRegex(PermissionError, "Private Mode"):
            self.service.test_connection()
        self.assertEqual(self.vault.reads, 0)

    def test_private_mode_changed_after_preview_blocks_gateway_send(self):
        preview = self.service.preview([{"role": "user", "content": "private message"}])
        self.config["private_mode_enabled"] = True
        with self.assertRaisesRegex(PermissionError, "Private Mode"):
            self.service.send(preview, explicit_consent=True)
        self.assertEqual(self.vault.reads, 0)

    def test_disabled_gateway_fails_closed(self):
        self.config["freellmapi_enabled"] = False
        with self.assertRaisesRegex(PermissionError, "disabled"):
            self.service.preview([{"role": "user", "content": "hello"}])


if __name__ == "__main__":
    unittest.main()
