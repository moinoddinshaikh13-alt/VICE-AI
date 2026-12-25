import json
import threading
import unittest
from unittest.mock import patch

from vice.ai import (
    OllamaClient, OllamaError, _continuation_delta,
    QUICK_NUM_PREDICT, THINK_NUM_PREDICT, conversation_system_prompt,
)
from vice.supplied_ui.vice_backend import OllamaManager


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
    def test_conversation_guidance_is_english_first_and_respects_casual_boundaries(self):
        prompt = conversation_system_prompt("Configured VICE system prompt")
        self.assertIn("Match the language and code-switching style of the user's latest message", prompt)
        self.assertIn("answer English in English, Hindi in Hindi, and Hinglish in natural Hinglish", prompt)
        self.assertIn("must not override a clearly Hinglish or Hindi message", prompt)
        self.assertIn("Do not force Hindi words into English replies or flatten Hinglish input into English-only replies", prompt)
        self.assertIn("do not bring up VICE, coding, plans, tasks, device diagnostics or project history", prompt)
        self.assertIn("Never volunteer runtime telemetry such as the operating system, model name, worker state", prompt)

    def test_thinking_budget_is_larger_than_quick_budget(self):
        self.assertEqual(QUICK_NUM_PREDICT, 512)
        self.assertEqual(THINK_NUM_PREDICT, 4096)
        self.assertGreater(THINK_NUM_PREDICT, QUICK_NUM_PREDICT)

    def test_desktop_ollama_manager_uses_streaming_api_when_callback_is_supplied(self):
        manager = OllamaManager.__new__(OllamaManager)
        manager.config = {
            "model": "qwen3:4b",
            "ollama_base_url": "http://127.0.0.1:11434",
            "request_timeout_seconds": 30,
        }
        manager._client = unittest.mock.Mock()
        manager._client.model = "qwen3:4b"
        manager._summary_cache = {}
        manager._active_response = None
        manager.last_response_model = "qwen3:4b"
        chunks = []
        cancel_event = threading.Event()
        response = unittest.mock.Mock()
        def fake_stream(_history, _prompt, on_chunk, **kwargs):
            kwargs["on_response"](response)
            self.assertIs(manager._active_response, response)
            on_chunk("streamed")
            kwargs["on_response"](None)
            return "Hello there"
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=manager.config), \
             patch("vice.supplied_ui.vice_backend.build_conversation_context", return_value=[
                 {"role": "user", "content": "Hello"}
             ]), \
             patch("vice.supplied_ui.vice_backend.select_model_for_request", return_value="qwen3:4b"), \
             patch("vice.supplied_ui.vice_backend.should_use_think", return_value=False), \
             patch.object(manager, "_system_prompt", return_value="You are VICE"):
            manager._client.chat_stream.side_effect = fake_stream
            answer = manager.respond(
                [{"role": "user", "content": "Hello"}],
                request="Hello",
                conversation_id="chat-1",
                mode="auto",
                on_chunk=chunks.append,
                cancel_event=cancel_event,
            )
        self.assertEqual(answer, "Hello there")
        manager._client.chat_stream.assert_called_once()
        args = manager._client.chat_stream.call_args.args
        kwargs = manager._client.chat_stream.call_args.kwargs
        self.assertTrue(callable(args[2]))
        self.assertEqual(chunks, ["streamed"])
        self.assertIs(kwargs["cancel_event"], cancel_event)
        self.assertIsNone(manager._active_response)

    def test_desktop_ollama_manager_keeps_legacy_non_streaming_path_without_callback(self):
        manager = OllamaManager.__new__(OllamaManager)
        manager.config = {
            "model": "qwen3:4b",
            "ollama_base_url": "http://127.0.0.1:11434",
            "request_timeout_seconds": 30,
        }
        manager._client = unittest.mock.Mock()
        manager._client.model = "qwen3:4b"
        manager._summary_cache = {}
        manager._active_response = None
        manager.last_response_model = "qwen3:4b"
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=manager.config), \
             patch("vice.supplied_ui.vice_backend.build_conversation_context", return_value=[]), \
             patch("vice.supplied_ui.vice_backend.select_model_for_request", return_value="qwen3:4b"), \
             patch("vice.supplied_ui.vice_backend.should_use_think", return_value=False), \
             patch.object(manager, "_system_prompt", return_value="You are VICE"):
            manager._client.chat.return_value = "Legacy answer"
            answer = manager.respond(
                [], request="Hi", conversation_id=None, mode="auto"
            )
        self.assertEqual(answer, "Legacy answer")
        manager._client.chat.assert_called_once()
        manager._client.chat_stream.assert_not_called()

    def test_desktop_ollama_manager_can_close_an_active_stream(self):
        manager = OllamaManager.__new__(OllamaManager)
        response = unittest.mock.Mock()
        manager._active_response = response
        manager.cancel_generation()
        response.close.assert_called_once_with()
        manager._active_response = None
        manager.cancel_generation()
        response.close.assert_called_once_with()

    def test_ollama_context_size_is_explicit_and_bounded(self):
        default_client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        small_client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b", num_ctx=512)
        large_client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b", num_ctx=999999)
        self.assertEqual(default_client.num_ctx, 8192)
        self.assertEqual(small_client.num_ctx, 1024)
        self.assertEqual(large_client.num_ctx, 32768)

    def test_non_streaming_chat_also_sets_num_ctx_explicitly(self):
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b", num_ctx=6144)
        response = _FakeJsonResponse({"message": {"content": "ok"}})
        with patch.object(client.session, "post", return_value=response) as post:
            self.assertEqual(client.chat([{"role": "user", "content": "hi"}], "prompt"), "ok")
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["options"]["num_ctx"], 6144)

    def test_unload_model_requests_zero_keep_alive_and_verifies_absence(self):
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        with patch.object(client.session, "post", return_value=_FakeJsonResponse({})) as post, \
             patch.object(client.session, "get", return_value=_FakeJsonResponse({"models": []})) as get:
            self.assertTrue(client.unload_model())
        self.assertEqual(post.call_args.kwargs["json"]["keep_alive"], 0)
        self.assertTrue(get.call_args.args[0].endswith("/api/ps"))

    def test_unload_model_fails_if_model_remains_loaded(self):
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        with patch.object(client.session, "post", return_value=_FakeJsonResponse({})), \
             patch.object(client.session, "get", return_value=_FakeJsonResponse({
                 "models": [{"name": "qwen3:4b"}]
             })):
            with self.assertRaisesRegex(OllamaError, "still loaded"):
                client.unload_model()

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
        self.assertEqual(chunks, ["Hello", " there."])
        self.assertTrue(post.call_args.kwargs["stream"])
        payload = post.call_args.kwargs["json"]
        self.assertFalse(payload["think"])
        self.assertEqual(payload["options"]["num_predict"], 512)
        self.assertEqual(payload["options"]["num_ctx"], 8192)

    def test_stream_never_emits_inline_or_separate_reasoning_channel(self):
        lines = [
            json.dumps({"message": {"content": "Public answer. <thi"}, "done": False}),
            json.dumps({"message": {"thinking": "separate private reasoning", "content": "nk>private plan</think> Final answer."}, "done": True, "done_reason": "stop"}),
        ]
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        chunks = []
        with patch.object(client.session, "post", return_value=_FakeResponse(lines)):
            answer = client.chat_stream(
                [{"role": "user", "content": "Hi"}], "You are VICE.", chunks.append
            )
        self.assertEqual(answer, "Public answer. Final answer.")
        self.assertEqual("".join(chunks), answer)
        self.assertNotIn("private", answer)
        self.assertNotIn("<think>", answer)

    def test_stream_drops_echoed_tool_protocol_lines_in_any_chunking(self):
        text = 'Reading the page now. [called read_window {"target":"browser"}]\nIt says hi.'
        for chunk_size in (1, 2, 3, 7, 1000):
            lines = [
                json.dumps({"message": {"content": text[index:index + chunk_size]}, "done": False})
                for index in range(0, len(text), chunk_size)
            ]
            lines.append(json.dumps({"message": {"content": ""}, "done": True, "done_reason": "stop"}))
            client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
            chunks = []
            with self.subTest(chunk_size=chunk_size), patch.object(
                client.session, "post", return_value=_FakeResponse(lines)
            ):
                answer = client.chat_stream(
                    [{"role": "user", "content": "What is on screen?"}],
                    "You are VICE.", chunks.append,
                )
            self.assertEqual(answer, "Reading the page now.\nIt says hi.")
            self.assertEqual("".join(chunks), answer)
            self.assertNotIn("[called", answer)

    def test_non_streaming_think_uses_larger_generation_budget(self):
        client = OllamaClient("http://127.0.0.1:11434", "qwen3.5:4b")
        response = _FakeJsonResponse({"message": {"thinking": "private reasoning", "content": "Final answer."}})
        with patch.object(client.session, "post", return_value=response) as post:
            answer = client.chat(
                [{"role": "user", "content": "Explain this carefully."}],
                "You are VICE.",
                think=True,
            )
        self.assertEqual(answer, "Final answer.")
        payload = post.call_args.kwargs["json"]
        self.assertIs(payload["think"], True)
        self.assertEqual(payload["options"]["num_predict"], THINK_NUM_PREDICT)

    def test_non_streaming_chat_strips_inline_reasoning(self):
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        response = _FakeJsonResponse({
            "message": {"thinking": "private field", "content": "<think>private</think>Visible"}
        })
        with patch.object(client.session, "post", return_value=response):
            self.assertEqual(
                client.chat([{"role": "user", "content": "Hi"}], "You are VICE."),
                "Visible",
            )

    def test_continuation_overlap_removes_only_exact_repeated_boundary(self):
        previous = "The important point is that Python functions can return values."
        continuation = "functions can return values. You can use that result later."
        self.assertEqual(
            _continuation_delta(previous, continuation),
            " You can use that result later.",
        )

    def test_continuation_overlap_preserves_nonmatching_text(self):
        previous = "A function can return a value."
        continuation = "A function may also print a value."
        self.assertEqual(_continuation_delta(previous, continuation), continuation)

    def test_continuation_overlap_ignores_boundary_punctuation_and_case(self):
        previous = "Python functions can return values."
        continuation = "functions can return values, and callers can use them."
        self.assertEqual(
            _continuation_delta(previous, continuation),
            ", and callers can use them.",
        )

    def test_continuation_overlap_preserves_apostrophes_and_following_space(self):
        previous = "A function's return value can be reused later."
        continuation = "return value can be reused later. Then inspect it."
        self.assertEqual(
            _continuation_delta(previous, continuation),
            " Then inspect it.",
        )

    def test_stream_buffers_and_deduplicates_continuation_before_emitting(self):
        responses = [
            _FakeResponse([json.dumps({
                "message": {"content": "The important point is that Python functions can return values."},
                "done": True, "done_reason": "length",
            })]),
            _FakeResponse([json.dumps({
                "message": {"content": "functions can return values. You can use that result later."},
                "done": True, "done_reason": "stop",
            })]),
        ]
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        chunks = []
        with patch.object(client.session, "post", side_effect=responses) as post:
            answer = client.chat_stream(
                [{"role": "user", "content": "Explain this fully"}],
                "You are VICE.", chunks.append,
            )
        self.assertEqual(
            answer,
            "The important point is that Python functions can return values. "
            "You can use that result later.",
        )
        self.assertEqual(chunks[-1], " You can use that result later.")
        self.assertNotIn("functions can return values.", chunks[-1])
        continuation_instruction = post.call_args_list[1].kwargs["json"]["messages"][-1]["content"]
        self.assertIn("complete text already displayed to the user", continuation_instruction)
        self.assertIn("Do not repeat, paraphrase, summarize, recap", continuation_instruction)
        self.assertIn("shortest genuinely new completion", continuation_instruction)

    def test_multiple_continuations_deduplicate_each_boundary(self):
        responses = [
            _FakeResponse([json.dumps({
                "message": {"content": "Python functions can return values."},
                "done": True, "done_reason": "length",
            })]),
            _FakeResponse([json.dumps({
                "message": {"content": "functions can return values. Callers can store them."},
                "done": True, "done_reason": "length",
            })]),
            _FakeResponse([json.dumps({
                "message": {"content": "Callers can store them. They can also pass them onward."},
                "done": True, "done_reason": "stop",
            })]),
        ]
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        chunks = []
        with patch.object(client.session, "post", side_effect=responses) as post:
            answer = client.chat_stream(
                [{"role": "user", "content": "Explain functions"}],
                "You are VICE.", chunks.append,
            )
        self.assertEqual(
            answer,
            "Python functions can return values. Callers can store them. "
            "They can also pass them onward.",
        )
        self.assertEqual(post.call_count, 3)
        self.assertEqual(
            chunks[-2:],
            [" Callers can store them.", " They can also pass them onward."],
        )

    def test_continues_when_ollama_reports_output_length_limit(self):
        responses = [
            _FakeResponse([
                json.dumps({
                    "message": {"content": "The first part."},
                    "done": True,
                    "done_reason": "length",
                })
            ]),
            _FakeResponse([
                json.dumps({
                    "message": {"content": " The conclusion."},
                    "done": True,
                    "done_reason": "stop",
                })
            ]),
        ]
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        chunks = []
        with patch.object(client.session, "post", side_effect=responses) as post:
            answer = client.chat_stream(
                [{"role": "user", "content": "Explain this fully"}],
                "You are VICE.", chunks.append,
            )
        self.assertEqual(answer, "The first part. The conclusion.")
        self.assertEqual(chunks, ["The first part.", " The conclusion."])
        self.assertEqual(post.call_count, 2)
        continuation_messages = post.call_args_list[1].kwargs["json"]["messages"]
        self.assertIn(
            {"role": "assistant", "content": "The first part."},
            continuation_messages,
        )
        self.assertIn("exact point where the output stopped", continuation_messages[-1]["content"])
        self.assertIn("Do not repeat, paraphrase, summarize, recap", continuation_messages[-1]["content"])

    def test_unterminated_stream_preserves_partial_text_and_marks_it_incomplete(self):
        response = _FakeResponse([
            json.dumps({"message": {"content": "Partial answer"}, "done": False})
        ])
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        chunks = []
        with patch.object(client.session, "post", return_value=response):
            answer = client.chat_stream(
                [{"role": "user", "content": "Explain this"}],
                "You are VICE.", chunks.append,
            )
        self.assertTrue(answer.startswith("Partial answer"))
        self.assertIn("text above is partial", answer)
        self.assertEqual(chunks[-1], answer[len("Partial answer"):])

    def test_repeated_output_limit_is_bounded_and_marks_partial_answer(self):
        responses = [
            _FakeResponse([json.dumps({
                "message": {"content": part}, "done": True, "done_reason": "length"
            })])
            for part in ("Part one.", " Part two.", " Part three.")
        ]
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        chunks = []
        with patch.object(client.session, "post", side_effect=responses) as post:
            answer = client.chat_stream(
                [{"role": "user", "content": "Explain at length"}],
                "You are VICE.", chunks.append,
            )
        self.assertEqual(post.call_count, 3)
        self.assertIn("Part one. Part two. Part three.", answer)
        self.assertIn("reached the output limit repeatedly", answer)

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


    def test_chat_json_streaming_can_be_cancelled_and_closes_response(self):
        event = threading.Event()
        class CancellableResponse(_FakeResponse):
            def __init__(self, lines):
                super().__init__(lines)
                self.closed = False
            def close(self):
                self.closed = True
        def lines():
            yield json.dumps({"message": {"content": '{"kind": "plan",'}, "done": False})
            event.set()
            yield json.dumps({"message": {"content": '"steps": []}'}, "done": True})
        response = CancellableResponse(lines())
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        handles = []
        with patch.object(client.session, "post", return_value=response) as post:
            with self.assertRaises(InterruptedError):
                client.chat_json(
                    [{"role": "user", "content": "open Notepad"}], "Return JSON.",
                    cancel_event=event, on_response=handles.append,
                )
        self.assertTrue(post.call_args.kwargs["stream"])
        self.assertTrue(response.closed)
        self.assertIs(handles[0], response)
        self.assertIsNone(handles[-1])

    def test_chat_json_strips_reasoning_tags_and_json_fence(self):
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        payload = {"message": {"content": "<think>reasoning text</think>\n```json\n{\"kind\":\"chat\",\"steps\":[],\"explanation\":\"\"}\n```"}}
        with patch.object(client.session, "post", return_value=_FakeJsonResponse(payload)):
            self.assertEqual(
                client.chat_json([{"role": "user", "content": "hello"}], "Return JSON."),
                {"kind": "chat", "steps": [], "explanation": ""},
            )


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
        self.assertEqual(payload["options"]["num_predict"], THINK_NUM_PREDICT)



    def test_user_cancellation_returns_partial_answer_and_clears_response_handle(self):
        event = threading.Event()

        def lines():
            yield json.dumps({"message": {"content": "Partial answer"}, "done": False})
            event.set()
            yield json.dumps({"message": {"content": "must not be appended"}, "done": False})

        response = _FakeResponse(lines())
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        chunks = []
        response_handles = []
        with patch.object(client.session, "post", return_value=response):
            answer = client.chat_stream(
                [{"role": "user", "content": "Explain"}],
                "You are VICE.", chunks.append,
                cancel_event=event, on_response=response_handles.append,
            )
        self.assertTrue(answer.startswith("Partial answer"))
        self.assertIn("Generation stopped by you", answer)
        self.assertNotIn("must not be appended", answer)
        self.assertEqual(chunks[0], "Partial answer")
        self.assertIn("Generation stopped by you", chunks[-1])
        self.assertIs(response_handles[0], response)
        self.assertIsNone(response_handles[-1])

    def test_pre_cancelled_stream_does_not_send_an_ollama_request(self):
        event = threading.Event()
        event.set()
        client = OllamaClient("http://127.0.0.1:11434", "qwen3:4b")
        chunks = []
        with patch.object(client.session, "post") as post:
            answer = client.chat_stream(
                [{"role": "user", "content": "Explain"}],
                "You are VICE.", chunks.append, cancel_event=event,
            )
        post.assert_not_called()
        self.assertIn("Generation stopped by you", answer)
        self.assertEqual(chunks, [answer])
    def test_current_prompt_policy_overrides_stale_custom_refusal_wording(self):
        manager = OllamaManager.__new__(OllamaManager)
        manager.config = {
            "system_prompt": "Old prompt: tell users VICE cannot access files.",
            "vice_ui_personalization": {"instructions": "Keep answers concise."},
        }
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=manager.config):
            prompt = manager._system_prompt(
                runtime_facts="RUNTIME CAPABILITY FACTS: bounded file search is supported."
            )
        self.assertIn("Old prompt: tell users VICE cannot access files.", prompt)
        self.assertIn("Distinguish a supported capability", prompt)
        self.assertIn("Never say VICE lacks a capability", prompt)
        self.assertIn("bounded file search is supported", prompt)
        self.assertIn("Keep answers concise.", prompt)


if __name__ == "__main__":
    unittest.main()
