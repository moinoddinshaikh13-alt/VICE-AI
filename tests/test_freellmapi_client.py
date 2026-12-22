import json
import unittest

from vice.freellmapi_client import (
    DEFAULT_PORT, FREE_PROFILE_MODEL, FreeLLMAPIClient, FreeLLMAPIError,
    validate_port,
)


class FakeResponse:
    def __init__(self, status=200, payload=None, headers=None):
        self.status_code = status
        self._payload = payload if isinstance(payload, bytes) else json.dumps(payload or {}).encode()
        self.headers = {"Content-Type": "application/json", **(headers or {})}
        self.closed = False

    def iter_content(self, chunk_size=65536):
        yield self._payload

    def close(self):
        self.closed = True


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []
        self.trust_env = True

    def request(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return self.response


class FreeLLMAPIClientTests(unittest.TestCase):
    def test_defaults_to_desktop_loopback_and_disables_proxy_inheritance(self):
        session = FakeSession(FakeResponse(payload={"data": [{"id": FREE_PROFILE_MODEL, "available": True}]}))
        client = FreeLLMAPIClient(session=session)
        self.assertEqual(DEFAULT_PORT, 31415)
        self.assertEqual(client.base_url, "http://127.0.0.1:31415")
        self.assertFalse(session.trust_env)

    def test_only_valid_port_numbers_are_accepted(self):
        for value in (0, -1, 65536, True, "31415"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_port(value)
        self.assertEqual(validate_port(3001), 3001)

    def test_ready_catalogue_requires_the_named_free_profile(self):
        session = FakeSession(FakeResponse(payload={"data": [
            {"id": "auto"}, {"id": FREE_PROFILE_MODEL, "available": True}, {"id": "some-model"}
        ]}))
        client = FreeLLMAPIClient(session=session)
        self.assertIn(FREE_PROFILE_MODEL, client.list_ready_models("freellmapi-test-key"))
        args, kwargs = session.calls[0]
        self.assertEqual(args[0], "GET")
        self.assertEqual(args[1], "http://127.0.0.1:31415/v1/models?execution_status=ready")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer freellmapi-test-key")
        self.assertFalse(kwargs["allow_redirects"])
        self.assertTrue(session.response.closed)

    def test_profile_without_an_enabled_provider_route_is_rejected(self):
        for entry in ({"id": FREE_PROFILE_MODEL, "available": False}, {"id": FREE_PROFILE_MODEL}):
            with self.subTest(entry=entry):
                client = FreeLLMAPIClient(session=FakeSession(FakeResponse(payload={"data": [entry]})))
                with self.assertRaisesRegex(FreeLLMAPIError, "enabled model route"):
                    client.list_ready_models("freellmapi-test-key")
    def test_missing_ready_free_profile_is_rejected(self):
        client = FreeLLMAPIClient(session=FakeSession(FakeResponse(payload={"data": [{"id": "auto"}]})))
        with self.assertRaisesRegex(FreeLLMAPIError, "vice-free.*profile"):
            client.list_ready_models("freellmapi-test-key")

    def test_chat_uses_only_current_message_and_fixed_profile_without_tools(self):
        session = FakeSession(FakeResponse(
            payload={"model": "provider/model-x", "choices": [{"message": {"role": "assistant", "content": "Hello"}, "finish_reason": "stop"}],
                     "usage": {"prompt_tokens": 12, "completion_tokens": 8}},
            headers={"X-Routed-Via": "groq/model-x", "X-Fallback-Trail": "provider-a/model key1=rate_limit; provider-b/model key1=timeout"},
        ))
        result = FreeLLMAPIClient(session=session).chat_completion(
            "freellmapi-test-key", "Hello VICE", max_tokens=256
        )
        args, kwargs = session.calls[0]
        payload = json.loads(kwargs["data"])
        self.assertEqual(args[0], "POST")
        self.assertEqual(args[1], "http://127.0.0.1:31415/v1/chat/completions")
        self.assertEqual(payload["model"], FREE_PROFILE_MODEL)
        self.assertEqual(payload["messages"], [{"role": "user", "content": "Hello VICE"}])
        self.assertFalse(payload["stream"])
        self.assertNotIn("tools", payload)
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer freellmapi-test-key")
        self.assertEqual(result["text"], "Hello")
        self.assertEqual(result["routed_via"], "groq/model-x")
        self.assertEqual(result["fallback_trail"], "provider-a/model key1=rate_limit; provider-b/model key1=timeout")
        self.assertEqual((result["input_tokens"], result["output_tokens"]), (12, 8))

    def test_redirects_are_blocked_without_following(self):
        session = FakeSession(FakeResponse(status=302, headers={"Location": "http://evil.example"}))
        with self.assertRaisesRegex(FreeLLMAPIError, "redirect"):
            FreeLLMAPIClient(session=session).chat_completion("freellmapi-key", "hello")
        self.assertFalse(session.calls[0][1]["allow_redirects"])

    def test_tool_calls_and_non_text_output_are_rejected(self):
        payload = {"choices": [{"message": {"content": None, "tool_calls": [{"id": "x"}]}, "finish_reason": "tool_calls"}]}
        with self.assertRaisesRegex(FreeLLMAPIError, "tool-call"):
            FreeLLMAPIClient(session=FakeSession(FakeResponse(payload=payload))).chat_completion("freellmapi-key", "hello")

    def test_oversized_response_is_rejected(self):
        response = FakeResponse(payload=b"x" * (1_000_001))
        with self.assertRaisesRegex(FreeLLMAPIError, "size limit"):
            FreeLLMAPIClient(session=FakeSession(response)).list_ready_models("freellmapi-key")

    def test_invalid_key_is_rejected_before_network(self):
        session = FakeSession(FakeResponse(payload={}))
        with self.assertRaises(ValueError):
            FreeLLMAPIClient(session=session).list_ready_models("bad\nkey")
        self.assertEqual(session.calls, [])


if __name__ == "__main__":
    unittest.main()
