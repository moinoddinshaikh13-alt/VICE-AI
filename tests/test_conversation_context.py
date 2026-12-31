import json
import unittest

from vice.conversation_context import (
    build_conversation_context, trim_conversation_history,
    sanitize_conversation_summary,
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
    def test_user_summary_edit_is_bounded_and_redacted(self):
        result = sanitize_conversation_summary(
            "Project note; api_key=sk-proj-12345678901234567890"
        )
        self.assertNotIn("sk-proj-12345678901234567890", result)
        self.assertIn("[redacted]", result)
        self.assertLessEqual(len(sanitize_conversation_summary("x" * 5000)), 3500)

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

    def test_oversized_newest_message_preserves_both_ends_and_marks_omission(self):
        original = "BEGIN" + ("m" * 2992) + "END"
        result = trim_conversation_history(
            [{"role": "user", "content": original}],
            max_chars=2000,
        )
        content = result[0]["content"]
        self.assertEqual(len(result), 1)
        self.assertEqual(len(content), 2000)
        self.assertTrue(content.startswith("BEGIN"))
        self.assertTrue(content.endswith("END"))
        self.assertIn("[... middle omitted due to context limit ...]", content)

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

    def test_cached_summaries_are_isolated_between_conversations(self):
        alpha_history = [
            {"role": "user", "content": f"alpha-topic-{index}"}
            for index in range(30)
        ]
        beta_history = [
            {"role": "user", "content": f"beta-topic-{index}"}
            for index in range(30)
        ]
        client = FakeSummaryClient([
            {"summary": "Alpha conversation only."},
            {"summary": "Beta conversation only."},
        ])
        cache = {}

        alpha = build_conversation_context(
            alpha_history, client=client, cache=cache, conversation_id=101,
            max_messages=8, summary_threshold=5,
        )
        beta = build_conversation_context(
            beta_history, client=client, cache=cache, conversation_id=202,
            max_messages=8, summary_threshold=5,
        )
        alpha_again = build_conversation_context(
            alpha_history, client=client, cache=cache, conversation_id=101,
            max_messages=8, summary_threshold=5,
        )

        self.assertIn("Alpha conversation only.", alpha[0]["content"])
        self.assertIn("Beta conversation only.", beta[0]["content"])
        self.assertIn("Alpha conversation only.", alpha_again[0]["content"])
        self.assertNotIn("Beta conversation only.", alpha_again[0]["content"])
        self.assertEqual(set(cache), {"101", "202"})
        self.assertEqual(len(client.calls), 2)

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

    def test_oversized_first_older_message_is_not_partially_marked_as_summarized(self):
        history = [{"role": "user", "content": "x" * 25000}] + [
            {"role": "assistant", "content": f"message-{index}"}
            for index in range(1, 15)
        ]
        client = FakeSummaryClient()
        result = build_conversation_context(
            history, client=client, cache={}, conversation_id=5,
            max_messages=8, summary_threshold=5,
        )
        self.assertEqual(client.calls, [])
        self.assertFalse(any("Earlier conversation summary" in item["content"] for item in result))
        self.assertEqual(
            [item["content"] for item in result[-8:]],
            [f"message-{index}" for index in range(7, 15)],
        )
        self.assertFalse(any(item["content"] == "x" * 18000 for item in result))

    def test_invalid_summary_limits_fall_back_to_safe_defaults(self):
        history = [
            {"role": "user" if index % 2 == 0 else "assistant", "content": f"message-{index}"}
            for index in range(40)
        ]
        client = FakeSummaryClient()
        result = build_conversation_context(
            history, client=client, cache={}, conversation_id=6,
            max_messages="invalid", summary_threshold="invalid",
            summary_refresh_messages="invalid",
        )
        self.assertEqual(len(client.calls), 1)
        self.assertIn("Earlier conversation summary", result[0]["content"])
        self.assertEqual([item["content"] for item in result[-24:]], [f"message-{index}" for index in range(16, 40)])

    def test_summary_redacts_secret_like_values_before_and_after_model(self):
        history = [{"role": "user", "content": f"message-{index}"} for index in range(30)]
        history[0]["content"] = (
            "api_key=sk-proj-12345678901234567890 "
            "Authorization: Bearer abcdefghijklmnop"
        )
        client = FakeSummaryClient([
            {"summary": "password=hunter2 and sk-12345678901234567890"}
        ])
        result = build_conversation_context(
            history, client=client, cache={}, conversation_id=7,
            max_messages=8, summary_threshold=5,
        )
        payload = json.loads(client.calls[0][0][0]["content"])
        payload_text = json.dumps(payload)
        result_text = json.dumps(result)
        self.assertNotIn("sk-proj-12345678901234567890", payload_text)
        self.assertNotIn("abcdefghijklmnop", payload_text)
        self.assertNotIn("hunter2", result_text)
        self.assertNotIn("sk-12345678901234567890", result_text)
        self.assertIn("[redacted]", result_text)

    def test_persisted_summary_is_reused_after_process_cache_reset(self):
        history = [{"role": "user", "content": f"message-{index}"} for index in range(40)]
        client = FakeSummaryClient()
        stored = {}
        def load(_conversation_id):
            return dict(stored) if stored else None
        def save(_conversation_id, entry):
            stored.clear()
            stored.update(entry)

        first = build_conversation_context(
            history, client=client, cache={}, conversation_id=8,
            max_messages=8, summary_threshold=5,
            load_summary=load, save_summary=save,
        )
        self.assertIn("Earlier conversation summary", first[0]["content"])
        self.assertEqual(stored["covered_count"], 32)
        extended = history + [
            {"role": "assistant", "content": f"new-{index}"}
            for index in range(40, 44)
        ]
        second = build_conversation_context(
            extended, client=client, cache={}, conversation_id=8,
            max_messages=8, summary_threshold=5,
            load_summary=load, save_summary=save,
        )
        self.assertEqual(len(client.calls), 1)
        self.assertIn("Earlier conversation summary", second[0]["content"])
        self.assertIn("new-40", [item["content"] for item in second])
        self.assertEqual(stored["covered_count"], 32)

    def test_changed_prefix_deletes_stale_persisted_summary_before_rebuild(self):
        history = [{"role": "user", "content": f"message-{index}"} for index in range(30)]
        client = FakeSummaryClient()
        stored = {}
        deleted = []
        def load(_conversation_id):
            return dict(stored) if stored else None
        def save(_conversation_id, entry):
            stored.clear()
            stored.update(entry)
        def delete(conversation_id):
            deleted.append(conversation_id)
            stored.clear()

        build_conversation_context(
            history, client=client, cache={}, conversation_id=9,
            max_messages=8, summary_threshold=5,
            load_summary=load, save_summary=save,
        )
        edited = list(history)
        edited[0] = {"role": "user", "content": "corrected first message"}
        build_conversation_context(
            edited, client=client, cache={}, conversation_id=9,
            max_messages=8, summary_threshold=5,
            load_summary=load, save_summary=save, delete_summary=delete,
        )
        self.assertEqual(deleted, [9])
        self.assertEqual(len(client.calls), 2)
        self.assertTrue(stored)

    def test_disabled_summaries_do_not_load_or_generate_context_summaries(self):
        history = [{"role": "user", "content": f"message-{index}"} for index in range(30)]
        calls = {"load": 0, "save": 0}
        def load(_conversation_id):
            calls["load"] += 1
            raise AssertionError("disabled summaries must not load")
        def save(_conversation_id, _entry):
            calls["save"] += 1
            raise AssertionError("disabled summaries must not save")
        client = FakeSummaryClient()
        cache = {}
        result = build_conversation_context(
            history, client=client, cache=cache, conversation_id="disabled",
            max_messages=5, enabled=False, load_summary=load, save_summary=save,
        )
        self.assertEqual(cache, {})
        self.assertEqual(client.calls, [])
        self.assertEqual(calls, {"load": 0, "save": 0})
        self.assertEqual(result, trim_conversation_history(history, max_messages=5))

    def test_user_edited_summary_is_preserved_during_incremental_growth(self):
        history = [{"role": "user", "content": f"message-{index}"} for index in range(30)]
        client = FakeSummaryClient()
        stored = {
            "summary": "User-corrected summary.",
            "covered_count": 22,
            "prefix_digest": None,
            "user_edited": True,
        }
        from vice.conversation_context import _message_digest
        stored["prefix_digest"] = _message_digest(history[:22])
        def load(_conversation_id):
            return dict(stored)
        def save(_conversation_id, entry):
            stored.update(entry)

        extended = history + [
            {"role": "assistant", "content": f"new-{index}"}
            for index in range(30, 42)
        ]
        result = build_conversation_context(
            extended, client=client, cache={}, conversation_id=10,
            max_messages=8, summary_threshold=5, summary_refresh_messages=4,
            load_summary=load, save_summary=save,
        )
        self.assertEqual(client.calls, [])
        self.assertIn("User-corrected summary.", result[0]["content"])
        self.assertTrue(stored["user_edited"])
        self.assertEqual(stored["covered_count"], 22)
        self.assertIn("new-30", [item["content"] for item in result])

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
