# VICE conversation stream: reference reverse-engineering and implementation

Date: 2026-12-22  
Branch: `vice-reset`  
Scope: model response isolation shared by desktop Chat and Voice

## Reference behavior inspected

### Roamies

The inspected response path in `showcase/tauri/sidecar/sidekick.mjs` is an event pipeline, not a direct token-to-widget callback:

1. Model events are consumed as a stream.
2. `ThinkFilter` separates internal `<think>...` material from user-facing text, including tags split across token boundaries.
3. `EchoFilter` handles repeated/echoed output.
4. `ReplyStream` turns text and emote events into response events.
5. The same filtered text events are sent to the UI and speech output.
6. Turn completion flushes pending filters and the reply stream before ending speech.

The repository also has focused tests for fragmented tags, different chunk sizes, repeated output and turn completion. Roamies' package-level agent and model adapters are separate dependencies; VICE does not copy those dependencies or their runtime.

### OpenUltron

The inspected agent modules use explicit orchestration boundaries:

- a shared agent interface,
- separate simple/tool/research/complex strategies,
- a model → tool execution → tool result → model loop,
- memory retrieval/context injection separated from the final response.

VICE already has its own action broker, approval policy, task execution and conversation state. This change does not replace that architecture or transplant OpenUltron's agent framework.

## VICE's corresponding runtime before this change

The desktop's shared conversational route is:

`Supplied UI / voice request → OllamaManager.respond → OllamaClient.chat_stream → on_chunk callback`

`vice/supplied_ui/vice_backend.py::OllamaManager.respond` is used by the common request processor. It passes the same `on_chunk` callback through to the model client, so a filter at the Ollama client boundary protects both Chat and Voice without creating separate implementations.

Previously, `vice/ai.py::OllamaClient.chat_stream` forwarded `message.content` directly to `on_chunk`. It ignored Ollama's separate `message.thinking` field, but inline thinking tags could still leak when emitted in `content`, including when a tag was split across streamed chunks. The non-streaming `chat` path also returned content directly.

## Implemented adaptation

- Added `vice/response_stream.py::ThinkStreamFilter`, an incremental, case-insensitive parser for inline `<think>`, `<thinking>` and `<thought>` tags.
- Partial tag prefixes are held until they can be classified; a tag split across arbitrary token boundaries is not exposed.
- Reasoning text is discarded while the filter is inside a thinking region. An unterminated reasoning region is discarded at flush rather than leaked; stray closing tags are discarded and post-thought whitespace is normalized.
- Added `EchoFilter` for the narrowly defined `[called ...]`, `Tool use: ...` and `Tool result: ...` transcript echoes. It buffers partial prefixes across chunks and preserves ordinary bracketed prose.
- Added `sanitize_response_text` so non-streamed replies use the same thinking and tool-echo policy.
- The Ollama adapter intentionally reads only `message.content`; it never forwards `message.thinking`.
- Each generation segment gets a fresh filter. Continuation overlap removal is applied to filtered user-visible text, and only that filtered segment is added to the continuation history.
- The same filtered text is used for the returned answer and the existing shared `on_chunk` callback, so Chat and Voice cannot diverge by exposing a separate thought or copied tool-protocol channel.
- Non-streaming chat and image-chat responses also pass through the same inline-thought sanitizer.
- The conversation acceptance harness mirrors the runtime filter so its saved transcripts measure what the user-facing runtime would display.

No external dependency or paid service was added. Existing continuation limits, cancellation handling, connection-failure notices, and the model router remain in place.

## Regression coverage added

- Fragmented opening and closing tags.
- Case-insensitive tags.
- Safe trailing text before and after a reasoning region.
- Unterminated reasoning is discarded.
- Incomplete tag text that never forms a delimiter is preserved.
- Streamed chat does not expose inline reasoning or the separate thinking field.
- The callback output and returned answer are identical after filtering.
- Non-streaming chat sanitizes inline reasoning.
- Benchmark output uses the same filtering behavior.

## Deliberate boundaries / remaining work

This is the first isolated part of the Roamies response pipeline, not a claim that the entire Roamies stack has been ported.

- The Roamies `ReplyStream` per-agent-turn duplicate suppression and emote-event dispatch are not ported. VICE's Ollama adapter exposes one text callback per generation segment, not the same agent/tool event boundaries; suppressing repeated full turns without those boundaries could delete legitimate repeated answers. VICE retains its existing continuation-boundary overlap remover.
- VICE's existing task/action orchestration remains unchanged; OpenUltron's agent loop is not copied.
- The benchmark still needs human quality review for naturalness, Hinglish, factual honesty and conversational follow-ups.
- A model's `done_reason=stop` is a transport stop signal, not proof that a natural-language sentence is complete. The earlier unfinished-sentence observation remains an evaluation issue; this patch does not claim to solve semantic completeness.
- Actual Ollama model behavior, audio capture, TTS playback and Windows UI behavior must still be accepted on the HP Victus. GitHub CI cannot prove those hardware-specific behaviors.

## Validation status

- Fast Validation Run #488: **passed** — 1,895 Python tests, source/test compilation, and the Sherpa real-model keyword/acoustic smoke passed. The tested source/test commit is `3234e70c8667b7f5e003296210cde256d10f1fd4`.
- The response-filter tests passed for fragmented reasoning tags, separate thinking-channel isolation, echoed tool transcript removal, ordinary text preservation and sanitizer behavior.
- This validates the Linux CI path. Physical HP Victus Ollama behavior, actual voice playback and Windows UI acceptance remain unverified.
- PR #28 remains draft and unmerged.
