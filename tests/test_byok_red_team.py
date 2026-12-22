import json
import socket
import threading
import unittest
from unittest.mock import patch

from vice.provider_registry import get_provider
from vice.byok_transport import (
    _resolve_provider, provider_https_post, ProviderTransportError,
)
from vice.openai_responses import create_text_response, ProviderRequestError


class _Response:
    status = 200
    def getheader(self, name):
        return {"Content-Length": "2", "Content-Type": "application/json", "x-request-id": "req_test-123"}.get(name)
    def read(self, _limit):
        return b"{}"


class _Connection:
    instances = []
    def __init__(self, host, ip, timeout):
        self.host, self.ip = host, ip
        self.closed = False
        self.requests = []
        self.__class__.instances.append(self)
    def request(self, *args, **kwargs):
        self.requests.append((args, kwargs))
    def getresponse(self):
        return _Response()
    def close(self):
        self.closed = True


class ByokRedTeamTests(unittest.TestCase):
    def setUp(self):
        _Connection.instances = []

    def test_mixed_public_and_private_dns_answers_are_rejected(self):
        records = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
        ]
        with patch("socket.getaddrinfo", return_value=records):
            with self.assertRaises(ProviderTransportError):
                _resolve_provider("api.openai.com", 443)

    def test_request_has_secret_only_in_authorization_header_not_body_or_url(self):
        provider = get_provider("openai")
        with patch("vice.byok_transport._resolve_provider", return_value=["93.184.216.34"]), patch(
            "vice.byok_transport._PinnedHTTPSConnection", _Connection
        ):
            provider_https_post(provider, b'{"model":"gpt-6-luna"}', "sk-test-secret")
        args, kwargs = _Connection.instances[0].requests[0]
        self.assertEqual(args[1], "/v1/responses")
        self.assertNotIn("sk-test-secret", str(args))
        self.assertNotIn(b"sk-test-secret", kwargs["body"])
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer sk-test-secret")

    def test_transport_never_retries_a_post_after_connection_failure(self):
        class FailingConnection(_Connection):
            def request(self, *args, **kwargs):
                self.requests.append((args, kwargs))
                raise OSError("network broke")
        with patch("vice.byok_transport._resolve_provider", return_value=["93.184.216.34"]), patch(
            "vice.byok_transport._PinnedHTTPSConnection", FailingConnection
        ):
            with self.assertRaises(ProviderTransportError):
                provider_https_post(get_provider("openai"), b"{}", "sk-test")
        self.assertEqual(len(FailingConnection.instances), 1)
        self.assertEqual(len(FailingConnection.instances[0].requests), 1)

    def test_cancel_closes_inflight_connection_and_does_not_retry(self):
        requested = threading.Event()
        closed = threading.Event()
        class BlockingConnection(_Connection):
            def request(self, *args, **kwargs):
                self.requests.append((args, kwargs))
                requested.set()
            def getresponse(self):
                closed.wait(2)
                raise OSError("closed")
            def close(self):
                super().close()
                closed.set()
        cancel = threading.Event()
        result = []
        def run():
            try:
                provider_https_post(
                    get_provider("openai"), b"{}", "sk-test",
                    cancel_event=cancel,
                )
            except Exception as exc:
                result.append(exc)
        with patch("vice.byok_transport._resolve_provider", return_value=["93.184.216.34"]), patch(
            "vice.byok_transport._PinnedHTTPSConnection", BlockingConnection
        ):
            thread = threading.Thread(target=run)
            thread.start()
            self.assertTrue(requested.wait(2))
            cancel.set()
            thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(BlockingConnection.instances), 1)
        self.assertTrue(BlockingConnection.instances[0].closed)
        self.assertIsInstance(result[0], ProviderTransportError)

    def test_api_key_is_not_serialized_into_provider_json(self):
        seen = {}
        def transport(_provider, body, key):
            seen["body"] = body.decode("utf-8")
            seen["key"] = key
            return 200, json.dumps({
                "status": "completed",
                "output": [{"type": "message", "role": "assistant",
                            "content": [{"type": "output_text", "text": "safe"}]}],
                "usage": {"input_tokens": 1, "output_tokens": 1},
            }).encode(), "req_test"
        create_text_response(
            provider_id="openai", model_id="gpt-6-luna", api_key="sk-private-material",
            messages=[{"role": "user", "content": "ordinary prompt"}], transport=transport,
        )
        self.assertNotIn("sk-private-material", seen["body"])
        self.assertNotIn("Authorization", seen["body"])
        self.assertEqual(seen["key"], "sk-private-material")

    def test_provider_tool_call_or_instruction_is_never_executed(self):
        def transport(*_args):
            return 200, json.dumps({
                "status": "completed",
                "output": [{"type": "function_call", "name": "run_shell",
                            "arguments": "{\"command\":\"whoami\"}"}],
            }).encode(), "req_test"
        with self.assertRaises(ProviderRequestError):
            create_text_response(
                provider_id="openai", model_id="gpt-6-luna", api_key="sk-test",
                messages=[{"role": "user", "content": "do something"}], transport=transport,
            )


if __name__ == "__main__":
    unittest.main()
