import unittest

from vice.conversation_context import (
    build_conversation_context, trim_conversation_history,
)


class FakeSummaryClient:
    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.calls = []

    def chat_json(self, messages, system):
        self.calls.append((messages, system))
        if self.responses:
            return self.responses.pop(0)
        return {"summary": "Chronological summary of earlier discussion."}


class ConversationContextTests(unittest.TestCase):
    def test_preserves_order_and_roles(self):
        messages = [
            {"role": "user", "content": "first"},
            {"role": "assistant", "content": "answer"},
            {"role": "user", "content": "latest"},
        ]
        result = trim_conversation_history(messages, max_chars=2000)
        self.assertEqual([item["content"] for item in result], ["first", "answer", "latest"])
        self.assertEqual([item["role"] for item in result], ["user", "assistant", "user"])

    def test_drops_oldest_messages_first(self):
        messages = [
            {"role": "user", "content": "a" * 1200},
            {"role": "assistant", "content": "b" * 1200},
            {"role": "user", "content": "c" * 1200},
        ]
        result = trim_conversation_history(messages, max_chars=2400)
        self.assertEqual([item["content"][0] for item in result], ["b", "c"])
        self.assertLessEqual(sum(len(item["content"]) for item in result), 2400)

    def test_truncates_only_an_oversized_newest_message(self):
        result = trim_conversation_history(
            [{"role": "user", "content": "x" * 3000}],
            max_chars=2000,
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(len(result[0]["content"]), 2000)

    def test_caps_message_count(self):
        messages = [{"role": "user", "content": str(index)} for index in range(8)]
        result = trim_conversation_history(messages, max_chars=10000, max_messages=3)
        self.assertEqual([item["content"] for item in result], ["5", "6", "7"])

    def test_invalid_budgets_use_safe_defaults(self):
        result = trim_conversation_history([{"role": "user", "content": "hello"}], max_chars="bad")
        self.assertEqual(result[0]["content"], "hello")

    def test_long_conversation_uses_local_summary_and_keeps_recent_messages_verbatim(self):
        history = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"message-{i}"} for i in range(40)]
        client = FakeSummaryClient()
        cache = {}
        result = build_conversation_context(
            history, client=client, cache=cache, conversation_id=7,
            max_messages=8, summary_threshold=5,
        )
        self.assertEqual(len(client.calls), 1)
        self.assertIn("Earlier conversation summary", result[0]["content"])
        self.assertEqual([m["content"] for m in result[-8:]], [f"message-{i}" for i in range(32, 40)])
        self.assertEqual(cache["7"]["covered_count"], 32)

    def test_cache_reuses_summary_and_preserves_new_older_messages_verbatim(self):
        history = [{"role": "user", "content": f"message-{i}"} for i in range(30)]
        client = FakeSummaryClient()
        cache = {}
        build_conversation_context(
            history, client=client, cache=cache, conversation_id=1,
            max_messages=8, summary_threshold=5,
        )
        extended = history + [{"role": "assistant", "content": f"message-{i}"} for i in range(30, 34)]
        result = build_conversation_context(
            extended, client=client, cache=cache, conversation_id=1,
            max_messages=8, summary_threshold=5, summary_refresh_messages=8,
        )
        self.assertEqual(len(client.calls), 1)
        self.assertEqual([m["content"] for m in result[-8:]], [f"message-{i}" for i in range(26, 34)])
        self.assertIn("message-26", [m["content"] for m in result])

    def test_incremental_summary_refreshes_after_threshold(self):
        history = [{"role": "user", "content": f"message-{i}"} for i in range(30)]
        client = FakeSummaryClient([
            {"summary": "First summary."},
            {"summary": "Updated chronological summary."},
        ])
        cache = {}
        build_conversation_context(
            history, client=client, cache=cache, conversation_id=2,
            max_messages=8, summary_threshold=5,
        )
        extended = history + [{"role": "assistant", "content": f"new-{i}"} for i in range(8)]
        result = build_conversation_context(
            extended, client=client, cache=cache, conversation_id=2,
            max_messages=8, summary_threshold=5, summary_refresh_messages=8,
        )
        self.assertEqual(len(client.calls), 2)
        self.assertIn("Updated chronological summary", result[0]["content"])
        self.assertEqual(cache["2"]["covered_count"], 30)

    def test_changed_prefix_invalidates_cached_summary(self):
        history = [{"role": "user", "content": f"message-{i}"} for i in range(30)]
        client = FakeSummaryClient()
        cache = {}
        build_conversation_context(
            history, client=client, cache=cache, conversation_id=3,
            max_messages=8, summary_threshold=5,
        )
        edited = list(history)
        edited[0] = {"role": "user", "content": "corrected first message"}
        build_conversation_context(
            edited, client=client, cache=cache, conversation_id=3,
            max_messages=8, summary_threshold=5,
        )
        self.assertEqual(len(client.calls), 2)

    def test_invalid_model_summary_falls_back_without_inventing_context(self):
        history = [{"role": "user", "content": f"message-{i}"} for i in range(30)]
        client = FakeSummaryClient([{"summary": 123}])
        result = build_conversation_context(
            history, client=client, cache={}, conversation_id=4,
            max_messages=8, summary_threshold=5,
        )
        self.assertNotIn("Earlier conversation summary", result[0]["content"])
        self.assertEqual([m["content"] for m in result[-8:]], [f"message-{i}" for i in range(22, 30)])


if __name__ == "__main__":
    unittest.main()
