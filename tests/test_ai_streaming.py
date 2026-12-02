import json
import unittest
from unittest.mock import patch

from vice.ai import OllamaClient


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


class StreamingChatTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
