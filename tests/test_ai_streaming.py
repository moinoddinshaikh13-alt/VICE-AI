import json
import unittest
from unittest.mock import patch

from vice.ai import OllamaClient, OllamaError


class _FakeResponse:
    def __init__(self, lines):
        self.lines = lines
    def __enter__(self):
        return self
    def __exit__(self, *_args):
        return False
    def raise_for_status(self):
        return None
    def iter_lines(self, decode_unicode=False):
        return self.lines


class _FakeJsonResponse:
    def __init__(self, payload):
        self.payload = payload
    def raise_for_status(self):
        return None
    def json(self):
        return self.payload


class StreamingChatTests(unittest.TestCase):
    def test_surfaces_server_error_in_http_200_stream(self):
        lines = [json.dumps({"error": "model is not installed"})]
        client = OllamaClient("http://127.0.0.1:11434", "missing-model")
        with patch.object(client.session, "post", return_value=_FakeResponse(lines)):
            with self.assertRaisesRegex(OllamaError, "model is not installed"):
                client.chat_stream([{"role": "user", "content": "Hi"}], "You are VICE.", lambda _chunk: None)

    def test_rejects_empty_completed_stream(self):
        lines = [json.dumps({"message": {"content": ""}, "done": True})]
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        with patch.object(client.session, "post", return_value=_FakeResponse(lines)):
            with self.assertRaisesRegex(OllamaError, "without returning an answer"):
                client.chat_stream([{"role": "user", "content": "Hi"}], "You are VICE.", lambda _chunk: None)

    def test_streams_chunks_and_returns_complete_answer(self):
        lines = [
            json.dumps({"message": {"content": "Hello "}, "done": False}),
            json.dumps({"message": {"content": "there."}, "done": False}),
            json.dumps({"message": {"content": ""}, "done": True}),
        ]
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        chunks = []
        with patch.object(client.session, "post", return_value=_FakeResponse(lines)) as post:
            answer = client.chat_stream([{"role": "user", "content": "Hi"}], "You are VICE.", chunks.append)
        self.assertEqual(answer, "Hello there.")
        self.assertEqual(chunks, ["Hello ", "there."])
        self.assertTrue(post.call_args.kwargs["stream"])
        payload = post.call_args.kwargs["json"]
        self.assertFalse(payload["think"])
        self.assertEqual(payload["options"]["num_predict"], 512)

    def test_chat_json_rejects_malformed_and_non_object_model_output(self):
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        for payload in (
            {"message": {"content": "{not valid json"}},
            {"message": {"content": "[1, 2, 3]"}},
            {"message": {"content": "null"}},
        ):
            with self.subTest(payload=payload):
                with patch.object(client.session, "post", return_value=_FakeJsonResponse(payload)):
                    with self.assertRaisesRegex(OllamaError, "invalid structured JSON"):
                        client.chat_json([{"role": "user", "content": "Plan"}], "Return JSON.")

    def test_stream_ignores_malformed_intermediate_line_but_keeps_valid_chunks(self):
        lines = [
            "{malformed",
            json.dumps({"message": {"content": "Valid answer"}, "done": True}),
        ]
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        chunks = []
        with patch.object(client.session, "post", return_value=_FakeResponse(lines)):
            answer = client.chat_stream(
                [{"role": "user", "content": "Hi"}], "You are VICE.", chunks.append
            )
        self.assertEqual(answer, "Valid answer")
        self.assertEqual(chunks, ["Valid answer"])

    def test_stream_rejects_malformed_output_without_any_valid_answer(self):
        lines = ["{malformed", "not-json"]
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        with patch.object(client.session, "post", return_value=_FakeResponse(lines)):
            with self.assertRaisesRegex(OllamaError, "without returning an answer"):
                client.chat_stream(
                    [{"role": "user", "content": "Hi"}], "You are VICE.", lambda _chunk: None
                )

    def test_think_mode_is_forwarded_to_ollama(self):
        lines = [json.dumps({"message": {"content": "Reasoned answer."}, "done": True})]
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        with patch.object(client.session, "post", return_value=_FakeResponse(lines)) as post:
            client.chat_stream(
                [{"role": "user", "content": "Analyze this"}],
                "You are VICE.",
                lambda _chunk: None,
                think=True,
            )
        payload = post.call_args.kwargs["json"]
        self.assertTrue(payload["think"])
        self.assertEqual(payload["options"]["num_predict"], 1024)


if __name__ == "__main__":
    unittest.main()
