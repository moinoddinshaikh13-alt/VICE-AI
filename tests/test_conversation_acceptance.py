import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "conversation_acceptance.py"
SPEC = importlib.util.spec_from_file_location("vice_conversation_acceptance", SCRIPT)
conversation_acceptance = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(conversation_acceptance)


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


class _FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def post(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return self.responses.pop(0)


class _FakeClient:
    model = "qwen3:4b"
    base_url = "http://127.0.0.1:11434"
    timeout = 30
    num_ctx = 8192

    def __init__(self, responses):
        self.session = _FakeSession(responses)


def _line(content="", *, done=False, done_reason=None, **metrics):
    payload = {"message": {"content": content}, "done": done}
    if done_reason is not None:
        payload["done_reason"] = done_reason
    payload.update(metrics)
    return json.dumps(payload)


class ConversationAcceptanceTests(unittest.TestCase):
    def test_config_snapshot_is_read_only_and_does_not_apply_migrations(self):
        import tempfile

        original = json.dumps({
            "config_schema_version": 1,
            "model": "qwen3:4b",
            "fast_model": "custom-fast-model",
            "reasoning_model": "custom-reasoning-model",
            "unknown_user_setting": {"keep": True},
        }, indent=2)
        with tempfile.TemporaryDirectory() as root:
            config_path = Path(root) / "config.json"
            config_path.write_text(original, encoding="utf-8")
            with patch.object(conversation_acceptance, "CONFIG_PATH", config_path):
                snapshot = conversation_acceptance._load_config_read_only()
            self.assertEqual(snapshot["model"], "qwen3:4b")
            self.assertEqual(snapshot["fast_model"], "custom-fast-model")
            self.assertEqual(snapshot["reasoning_model"], "custom-reasoning-model")
            self.assertEqual(config_path.read_text(encoding="utf-8"), original)

    def test_config_snapshot_rejects_non_object_without_rewriting_it(self):
        import tempfile

        with tempfile.TemporaryDirectory() as root:
            config_path = Path(root) / "config.json"
            config_path.write_text("[]", encoding="utf-8")
            with patch.object(conversation_acceptance, "CONFIG_PATH", config_path):
                with self.assertRaisesRegex(RuntimeError, "JSON object"):
                    conversation_acceptance._load_config_read_only()
            self.assertEqual(config_path.read_text(encoding="utf-8"), "[]")

    def test_quality_diagnostics_flag_prompt_echo_without_rewriting_text(self):
        response = "WantYes — continue the previous answer from the exact point where the output stopped."
        self.assertEqual(conversation_acceptance._response_quality_flags(response), ["possible_continuation_prompt_echo"])

    def test_quality_diagnostics_flag_repeated_sentence(self):
        sentence = "A Python function is a reusable block of code."
        self.assertIn("repeated_sentence", conversation_acceptance._response_quality_flags(sentence + " " + sentence))

    def test_quality_diagnostics_flag_possible_recap(self):
        self.assertIn("possible_unrequested_recap", conversation_acceptance._response_quality_flags("To recap, a parameter is a named input."))

    def test_quality_diagnostics_leave_normal_response_unflagged(self):
        response = "A parameter is the name in a function definition. An argument is the value you pass."
        self.assertEqual(conversation_acceptance._response_quality_flags(response), [])

    def test_aggregate_quality_diagnostics_counts_issues_and_records_locations(self):
        results = [
            {"surface": "chat", "scenario_id": "contextual_follow_up", "turns": [
                {"turn": 1, "quality_flags": ["repeated_sentence"]},
                {"turn": 2, "quality_flags": ["possible_continuation_prompt_echo", "repeated_sentence"]},
            ]},
            {"surface": "voice", "scenario_id": "hinglish_style_match", "turns": [
                {"turn": 1, "quality_flags": []},
                {"turn": 2, "quality_flags": ["possible_continuation_prompt_echo"]},
            ]},
        ]
        summary = conversation_acceptance._aggregate_quality_diagnostics(results)
        self.assertEqual(summary["total_turns"], 4)
        self.assertEqual(summary["flagged_turns"], 3)
        self.assertEqual(summary["issue_counts"], {
            "possible_continuation_prompt_echo": 2,
            "repeated_sentence": 2,
        })
        self.assertEqual(summary["occurrences"]["repeated_sentence"], [
            {"surface": "chat", "scenario_id": "contextual_follow_up", "turn": 1},
            {"surface": "chat", "scenario_id": "contextual_follow_up", "turn": 2},
        ])
        self.assertEqual(summary["occurrences"]["possible_continuation_prompt_echo"][-1], {
            "surface": "voice", "scenario_id": "hinglish_style_match", "turn": 2,
        })

    def test_aggregate_quality_diagnostics_handles_empty_and_duplicate_flags(self):
        summary = conversation_acceptance._aggregate_quality_diagnostics([
            {"surface": "chat", "scenario_id": "empty", "turns": [
                {"turn": 1, "quality_flags": ["repeated_sentence", "repeated_sentence"]},
                {"turn": 2, "quality_flags": []},
            ]}
        ])
        self.assertEqual(summary["total_turns"], 2)
        self.assertEqual(summary["flagged_turns"], 1)
        self.assertEqual(summary["issue_counts"], {"repeated_sentence": 1})

    def test_scenario_ids_are_unique_and_each_scenario_has_turns(self):
        ids = [item["id"] for item in conversation_acceptance.SCENARIOS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(item["turns"] for item in conversation_acceptance.SCENARIOS))

    def test_streaming_captures_response_and_ollama_metrics(self):
        client = _FakeClient([
            _FakeResponse([
                _line("Hello ", done=False),
                _line(
                    "there.",
                    done=True,
                    done_reason="stop",
                    total_duration=2_000_000_000,
                    load_duration=100_000_000,
                    prompt_eval_count=80,
                    prompt_eval_duration=200_000_000,
                    eval_count=5,
                    eval_duration=500_000_000,
                ),
            ])
        ])
        result = conversation_acceptance._stream_chat(
            client,
            [{"role": "user", "content": "Hi"}],
            "You are VICE.",
        )
        self.assertEqual(result["text"], "Hello there.")
        self.assertTrue(result["complete"])
        self.assertEqual(result["metrics"]["prompt_eval_count"], 80)
        self.assertEqual(result["metrics"]["eval_count"], 5)
        self.assertEqual(result["metrics"]["generation_tokens_per_second"], 10.0)
        payload = client.session.calls[0][1]["json"]
        self.assertTrue(client.session.calls[0][1]["stream"])
        self.assertEqual(payload["think"], False)
        self.assertEqual(payload["options"]["num_ctx"], 8192)
        self.assertEqual(payload["options"]["num_predict"], 512)

    def test_thinking_on_is_sent_as_top_level_parameter_and_reasoning_is_not_exposed(self):
        client = _FakeClient([
            _FakeResponse([
                json.dumps({"message": {"thinking": "private reasoning", "content": "Final answer."},
                            "done": True, "done_reason": "stop"}),
            ])
        ])
        result = conversation_acceptance._stream_chat(
            client,
            [{"role": "user", "content": "Solve this carefully."}],
            "You are VICE.",
            think=True,
        )
        payload = client.session.calls[0][1]["json"]
        self.assertIs(payload["think"], True)
        self.assertEqual(payload["options"]["num_predict"], 4096)
        self.assertEqual(result["text"], "Final answer.")
        self.assertNotIn("private reasoning", result["text"])

    def test_benchmark_filters_inline_reasoning_and_ignores_separate_thinking_field(self):
        client = _FakeClient([
            _FakeResponse([
                json.dumps({"message": {"content": "Visible <thi"}, "done": False}),
                json.dumps({"message": {
                    "thinking": "private reasoning",
                    "content": "nk>hidden plan</think> answer.",
                }, "done": True, "done_reason": "stop"}),
            ])
        ])
        result = conversation_acceptance._stream_chat(
            client,
            [{"role": "user", "content": "Hi"}],
            "You are VICE.",
        )
        self.assertEqual(result["text"], "Visible answer.")
        self.assertNotIn("private", result["text"])
        self.assertNotIn("hidden", result["text"])

    def test_benchmark_filters_echoed_tool_protocol_lines(self):
        text = 'Reading the page now. [called read_window {"target":"browser"}]\nIt says hi.'
        client = _FakeClient([
            _FakeResponse([
                _line(text, done=True, done_reason="stop"),
            ])
        ])
        result = conversation_acceptance._stream_chat(
            client,
            [{"role": "user", "content": "What is on screen?"}],
            "You are VICE.",
        )
        self.assertEqual(result["text"], "Reading the page now.\nIt says hi.")
        self.assertNotIn("[called", result["text"])

    def test_output_limit_continuation_is_bounded_and_aggregates_metrics(self):
        client = _FakeClient([
            _FakeResponse([
                _line(
                    "First part.",
                    done=True,
                    done_reason="length",
                    total_duration=1_000_000_000,
                    prompt_eval_count=20,
                    prompt_eval_duration=100_000_000,
                    eval_count=10,
                    eval_duration=500_000_000,
                )
            ]),
            _FakeResponse([
                _line(
                    " Final part.",
                    done=True,
                    done_reason="stop",
                    total_duration=800_000_000,
                    prompt_eval_count=30,
                    prompt_eval_duration=100_000_000,
                    eval_count=8,
                    eval_duration=400_000_000,
                )
            ]),
        ])
        result = conversation_acceptance._stream_chat(
            client,
            [{"role": "user", "content": "Explain fully"}],
            "You are VICE.",
        )
        self.assertEqual(result["text"], "First part. Final part.")
        self.assertTrue(result["complete"])
        self.assertEqual(result["continuations"], 1)
        self.assertEqual(result["metrics"]["prompt_eval_count"], 50)
        self.assertEqual(result["metrics"]["eval_count"], 18)
        second_messages = client.session.calls[1][1]["json"]["messages"]
        self.assertIn({"role": "assistant", "content": "First part."}, second_messages)
        self.assertIn("exact point where the output stopped", second_messages[-1]["content"])
        self.assertIn("Do not summarize, recap", second_messages[-1]["content"])

    def test_unterminated_stream_is_rejected_as_incomplete(self):
        client = _FakeClient([
            _FakeResponse([_line("Partial answer", done=False)])
        ])
        with self.assertRaisesRegex(RuntimeError, "without a completion signal"):
            conversation_acceptance._stream_chat(
                client,
                [{"role": "user", "content": "Explain"}],
                "You are VICE.",
            )

    def test_thinking_snapshot_records_advertised_boolean_controls(self):
        class ShowSession:
            def post(self, url, json, timeout):
                response = Mock()
                response.raise_for_status.return_value = None
                response.json.return_value = {
                    "thinking": {"values": [True, False], "default": True},
                    "capabilities": ["completion", "tools"],
                }
                return response

        client = _FakeClient([])
        client.session = ShowSession()
        snapshot = conversation_acceptance._thinking_snapshot(client)
        self.assertTrue(snapshot["available"])
        self.assertTrue(snapshot["metadata_present"])
        self.assertEqual(snapshot["controls"], {"values": [True, False], "default": True})
        self.assertEqual(snapshot["capabilities"], ["completion", "tools"])

    def test_thinking_snapshot_reports_missing_endpoint_without_failing(self):
        class UnavailableSession:
            def post(self, *args, **kwargs):
                raise RuntimeError("unsupported endpoint")

        client = _FakeClient([])
        client.session = UnavailableSession()
        snapshot = conversation_acceptance._thinking_snapshot(client)
        self.assertFalse(snapshot["available"])
        self.assertIsNone(snapshot["controls"])

    def test_model_snapshot_rejects_missing_model_without_any_pull_request(self):
        class TagsOnlySession:
            def get(self, url, timeout):
                response = Mock()
                response.raise_for_status.return_value = None
                response.json.return_value = {"models": [{"name": "other:latest"}]}
                return response

        client = _FakeClient([])
        client.session = TagsOnlySession()
        with self.assertRaisesRegex(RuntimeError, "No download was attempted"):
            conversation_acceptance._model_snapshot(client)

    def test_model_snapshot_records_local_digest_and_version(self):
        class InventorySession:
            def get(self, url, timeout):
                response = Mock()
                response.raise_for_status.return_value = None
                if url.endswith("/api/tags"):
                    response.json.return_value = {
                        "models": [{
                            "name": "qwen3:4b",
                            "digest": "abc123",
                            "size": 1234,
                            "details": {"family": "qwen3"},
                        }]
                    }
                else:
                    response.json.return_value = {"version": "0.40.17"}
                return response

        client = _FakeClient([])
        client.session = InventorySession()
        info, version = conversation_acceptance._model_snapshot(client)
        self.assertEqual(info["digest"], "abc123")
        self.assertEqual(info["size_bytes"], 1234)
        self.assertEqual(version, "0.40.17")

    def test_stream_error_is_not_returned_as_a_successful_answer(self):
        client = _FakeClient([
            _FakeResponse([json.dumps({"error": "model is not installed"})])
        ])
        with self.assertRaisesRegex(RuntimeError, "model is not installed"):
            conversation_acceptance._stream_chat(
                client,
                [{"role": "user", "content": "Hi"}],
                "You are VICE.",
            )

    def test_scenario_keeps_assistant_turns_for_follow_up_context(self):
        client = Mock()
        outputs = iter([
            {"text": "A function is a reusable block.", "complete": True,
             "done_reason": "stop", "wall_seconds": 1.0,
             "time_to_first_token_seconds": 0.2, "continuations": 0,
             "metrics": {"prompt_eval_count": 10, "eval_count": 8}},
            {"text": "Here is an example.", "complete": True,
             "done_reason": "stop", "wall_seconds": 1.0,
             "time_to_first_token_seconds": 0.2, "continuations": 0,
             "metrics": {"prompt_eval_count": 20, "eval_count": 8}},
        ])
        seen_messages = []

        def fake_stream(_client, messages, _prompt, *, num_predict, think=False):
            seen_messages.append([dict(item) for item in messages])
            self.assertFalse(think)
            return next(outputs)

        original = conversation_acceptance._stream_chat
        conversation_acceptance._stream_chat = fake_stream
        try:
            scenario = {
                "id": "two_turns",
                "expected": "Use context.",
                "turns": ["Explain a function.", "Give me an example."],
            }
            result = conversation_acceptance._run_scenario(
                client, scenario, "You are VICE.", num_predict=512
            )
        finally:
            conversation_acceptance._stream_chat = original

        self.assertEqual(len(result["turns"]), 2)
        self.assertEqual(seen_messages[1][0]["content"], "Explain a function.")
        self.assertEqual(
            seen_messages[1][1],
            {"role": "assistant", "content": "A function is a reusable block."},
        )
        self.assertEqual(seen_messages[1][2]["content"], "Give me an example.")


if __name__ == "__main__":
    unittest.main()
