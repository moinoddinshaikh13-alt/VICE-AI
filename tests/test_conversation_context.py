import unittest

from vice.conversation_context import trim_conversation_history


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


if __name__ == "__main__":
    unittest.main()
