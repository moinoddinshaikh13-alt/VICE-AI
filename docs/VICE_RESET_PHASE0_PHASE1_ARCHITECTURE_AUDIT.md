# VICE RESET — Phase 0 Baseline and Phase 1 Runtime Architecture Audit

**Date:** 21 December 2026  
**Repository:** `moinoddinshaikh13-alt/VICE-AI`  
**Working branch:** `vice-reset`  
**First-pass audited HEAD:** `d48cec10c5986a4d18203d50ab5931bf241d4d8d` (historical; final verification targets current `vice-reset` HEAD)  
**Application source inherited from:** `feature/vice-complete-refinement` at `e36b560f83789246e921650b50b727f66107ee03`  
**Status:** Phase 0 closed and verified; Phase 1 REOPENED for final source-level verification. This document contains a first-pass map, not exhaustive proof of all runtime paths. No application source was changed in this audit.

---

## 1. Phase 0 — verified baseline

### Branch provenance
- GitHub branch `vice-reset` exists.
- Its first commit is `d48cec10c5986a4d18203d50ab5931bf241d4d8d`.
- Its parent is exactly `e36b560f83789246e921650b50b727f66107ee03`, the verified HEAD of `feature/vice-complete-refinement` at branch creation.
- The master plan exists at `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md` and was fetched back from the new branch successfully.
- No source branch was modified and no merge/rebase/cherry-pick was performed.

### CI baseline inherited from the source commit
The source commit `e36b560f83789246e921650b50b727f66107ee03` has:
- Fast validation run #406, ID `50804146501`: both jobs passed (fast Python safety/action contracts; Sherpa real-model keyword/acoustic smoke).
- Comprehensive validation run #2181, ID `50804146265`: all 13 jobs passed, covering Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL and core compatibility, Android assembleDebug, Linux/Windows dependency audit and SBOM, and Windows clean-install/package smoke.
- These are historical CI results for the source commit, not tests of the docs-only branch commit and not physical HP Victus acceptance.
- No workflow run was returned for the docs-only commit `d48cec10c5986a4d18203d50ab5931bf241d4d8`.

**Phase 0 result:** verified. No application tests were needed for the documentation-only branch bootstrap; no claim of new source validation is made.

---

## 2. Actual application entry points and shared paths

### Desktop startup
The existing startup documentation identifies:
`launch_vice.py → vice.supplied_ui.main.main() → PySide6 ViceMainWindow`.

The supplied PySide6 UI is the current desktop experience. The repository also contains other modules and historical plans; do not assume every module is an active startup path. The UI and broker imports/callers must be traced before changing any parallel/legacy code.

### Typed Chat and Voice
Both text and typed Voice requests converge on:
`ViceMainWindow → WindowsActionBroker.process_request() → _process_request_legacy()`.

Evidence in the audited source:
- `main_window.py::_send_chat_message` calls `self.broker.process_request(...)`.
- `main_window.py::_execute_voice_command` calls the same broker method.
- Both pass the active conversation ID, conversation history, response mode, cancellation event and a runtime capability snapshot.
- UI code owns transcript persistence; the broker does not append duplicate turns.
- Broker outcomes are normalized through `RequestOutcome`, preserving the legacy tuple contract.

This shared entry point is a sound foundation. Do not create a second conversation or action framework.

### Normal chat response
The inspected path is:
1. `WindowsActionBroker.process_request()` wraps the legacy request result as a typed `RequestOutcome`.
2. `_process_request_legacy()` checks pending clarification ownership and routes explicit local/self-interface/capability/reminder/system/task requests.
3. If no deterministic handler claims the request, the broker eventually delegates to the shared `OllamaManager.respond()` path.
4. `OllamaManager.respond()` builds bounded conversation context with `build_conversation_context()`, chooses an installed model through `select_model_for_request()`, assembles the system prompt/runtime facts, and streams through `OllamaClient.chat_stream()`.
5. `OllamaClient.chat_stream()` streams local Ollama output and supports cancellation. It can request up to two continuation segments when Ollama reports an output-length stop.

### Prompt/context layers found
- `vice/ai.py` defines `_CONVERSATIONAL_GUIDANCE` and appends it through `conversation_system_prompt()`.
- `OllamaManager._system_prompt()` loads the configured system prompt, saved response style/language/instructions, an authoritative response policy and runtime facts.
- `OllamaManager.respond()` supplies bounded recent history and optional local summaries via `build_conversation_context()`.
- `vice/runtime_context.py` builds conservative fallback or current UI runtime facts.
- `vice/capabilities.py` has a capability registry and deterministic capability-question response path.

**Audit observation:** natural-conversation wording already exists. Simply adding another generic system prompt is unlikely to address the user's observed failures. The active route, context, output surface, model behaviour and tool outcome handling need to be evaluated together.

---

## 3. Conversation experience — confirmed gaps and risks

### Finding C-01 — Live Mode filters ordinary conversation before it reaches the LLM
**Evidence:** `vice/live_session.py::classify_live_intent()` emits `DIRECT_REQUEST`, `FOLLOW_UP`, `BACKGROUND`, `UNCERTAIN` or `SLEEP`. `main_window.py::_on_live_transcript()` returns to listening for `BACKGROUND` and `UNCERTAIN`; it dispatches only direct requests/follow-ups.

The deterministic classifier primarily accepts:
- Explicit “Hey VICE …” address.
- A fixed set of imperative verbs.
- A fixed set of question openings.
- A limited set of follow-up prefixes when context exists.

Ordinary first-person statements such as “I'm exhausted today” or “I finally got that working” are likely classified as background and never reach the conversation model. That creates a command-only feel even though ordinary Chat can answer conversationally.

The design document `docs/refinement/VICE_BALANCED_LIVE_MODE_DESIGN.md` explicitly proposes a second, bounded local semantic classification stage for ambiguous natural language, but the inspected `classify_live_intent()` implementation is deterministic only. The documented semantic stage is therefore not evidenced as integrated in the inspected runtime path.

**Recommended direction for research:** keep a strict safety boundary around tool execution, but separate “may be conversationally answered” from “may trigger a tool/action”. Consider a privacy-preserving local semantic gate for ambiguous utterances, with a bounded context window, explicit no-action outcome, confidence threshold, no transcript persistence for classification, and no executable arguments. Do not simply send every detected sound or every transcript to the action planner.

**Acceptance tests needed:** casual first-person statement; nearby conversation; ambiguous fragment; direct question; direct command; contextual follow-up; uncertain/noisy transcript. Assert that conversational responses can reach the LLM while uncertain/background speech never authorizes tools.

### Finding C-02 — Spoken output is not a separate concise response layer
**Evidence:** `main_window.py::_on_voice_done()` passes the model's `spoken_reply` to `TTSSpeaker.speak_response()`. `TTSSpeaker.speak_response()` calls `build_voice_response()`. The inspected `build_voice_response()` enforces action/approval/diagnostic safety and removes internal metadata, but otherwise returns the same response text. `prepare_speech_text()` performs Markdown/URL/symbol cleanup; it does not create a shorter spoken version.

The voice and chat paths share the same broker/model semantics, which is good, but the spoken rendering path does not appear to create a distinct natural, concise voice presentation. Long written explanations can therefore be read aloud almost verbatim.

**Recommended direction for research:** add a response-surface contract so the model can produce concise spoken phrasing while retaining useful written detail, ideally without an unbounded second model call. Compare (a) one-pass structured text/spoken outputs, (b) voice-specific generation, and (c) bounded local post-processing. Preserve factual parity and all safety/approval language. Benchmark latency and quality on the installed local model.

**Acceptance tests needed:** same request through Chat and Voice has the same facts, action decisions and limitations; simple spoken answers are concise; complex requested explanations retain necessary detail; approval and uncertainty messages are not shortened in a way that hides material information; speech remains interruptible.

### Finding C-03 — Live Mode is half-duplex; voice barge-in is not implemented
**Evidence:** the Live Mode design explicitly states capture ends before TTS playback and user speech during TTS does not interrupt it. The existing Stop Speech UI and cancellation/generation mechanisms are not equivalent to voice-triggered barge-in.

**Recommended direction:** keep this limitation explicit. Research echo-resistant interruption and audio ownership before implementation. Do not claim full-duplex behaviour until physically tested.

### Finding C-04 — Prompt policy contains a potential response-surface conflict
The conversational guidance in `vice/ai.py` says to use the same concise communication standard for spoken and written responses. The user's target experience needs semantic parity but different presentation lengths/styles for text and voice. The backend currently passes a response mode (Quick/Auto/Think) but no clearly separate Chat-versus-Voice output-surface field into `OllamaManager.respond()`.

**Recommended direction:** distinguish inference/reasoning mode from output surface. Do not overload Quick/Auto/Think to mean voice style.

### Finding C-05 — Existing context summary is bounded and safety-aware, but model quality is not proven
`build_conversation_context()` keeps recent messages verbatim, optionally summarises older transcript prefixes, validates summaries with a digest, redacts common secret patterns and treats summaries as fallible context. This is a useful foundation. However, summary feature is configurable and cross-session recall quality must be tested on the actual configured model; unit tests do not prove that the model follows the summary consistently.

---

## 4. Voice and ASR — current architecture and investigation points

### Existing path
- `vice/wakeword.py`: Sherpa-ONNX keyword spotter with microphone ownership, Core Audio device-change notification and stream recovery.
- `vice/voice.py`: device resolution, Core Audio/PortAudio mapping, mono/resampling adapters, VAD capture and speech controller.
- `vice/asr.py`: Qwen3-ASR persistent worker, Faster-Whisper and Parakeet routing with explicit fallback and one-GPU-ASR-model-at-a-time intent.
- `vice/supplied_ui/voice_engine.py`: Qt workers for bounded speech capture, wake-word listening and TTS.
- `vice/live_session.py`: session/turn generation coordinator; does not own audio devices.
- `main_window.py`: serializes wake-word to capture handoff and coordinates repeated live turns.

### Investigation points, not yet root causes
1. User observed false Chinese transcription during English/silence testing. `_usable_transcript()` checks non-empty text, word count and repetition, but the inspected contract does not establish a calibrated ASR confidence or acoustic speech-confidence threshold. Auto language detection can accept multiple languages. Investigate audio captured during silence/noise, selected language, ASR language result and model hallucination behaviour before deciding whether to constrain language or reject transcripts.
2. Qwen3-ASR worker startup uses a bounded startup timeout and failure cooldown; Auto mode shuts it down before eligible fallback. Inspect exact current config/model state and worker logs before changing the timeout or fallback policy.
3. Faster-Whisper model resolution is cache-aware. A missing local model should produce an explicit setup/availability result; do not trigger a large download without consent.
4. The user's reported 0% mic indicator despite captured frames needs trace across audio-level callbacks, analyzer scaling and UI update. A stream-open event alone is not proof of non-zero audio.
5. Current Live Mode repeats bounded capture between turns and uses explicit microphone ownership. Any fix must preserve one-owner semantics and endpoint-change recovery.

**Do not alter ASR model, language policy, VAD thresholds or capture ownership based only on the user's symptom description. First capture diagnostic evidence and build a replayable test corpus.**

---

## 5. Capability awareness and online/offline status

- `vice/capabilities.py` contains a static product-scope registry and matches capability questions to category summaries.
- `build_runtime_capability_context()` appends runtime facts such as model, microphone/wake status, app/file scope, browser workspace scope and Emergency Stop.
- `main_window.py::_runtime_capability_facts()` snapshots UI worker states and settings before inference.
- The prompt instructs the model to distinguish product support, current-interface exposure, service readiness, policy permission and verified completion.

This is a good separation in principle, but the audit still needs to compare every registry claim with the actual browser/UI/task adapters and actual service health. In particular:
- A browser workspace being implemented is not the same as a verified live search provider being available.
- A browser worker being “running” does not prove internet connectivity or a successful search.
- A capability registry must not claim live external access unless a concrete supported tool and current readiness signal exist.
- Offline local PC actions and general model knowledge must remain available even when live search is unavailable.

---

## 6. Desktop control and UI findings to carry forward

- The broker contains explicit application discovery, stable identity/alias resolution, launch verification, task planning, approval and emergency-stop logic. Duplicate app entries may represent distinct Win32/package identities; inspect provider provenance and merge only when identity evidence supports it.
- Browser and UI automation modules exist, but their actual exposed operations and route integration must be checked against the user's observed “search in WhatsApp”, browser search and compound-command failures.
- The user-observed chat title issue is visible in the UI path: first-message handling assigns a title from the first message when the chat has no messages. The inspected path does not show a manual-title ownership flag. This is a concrete candidate for a later UI correction, not part of the current conversation/voice audit.
- Responsive UI, notification theme and mode label issues remain recorded in the master plan; do not mix them into the first conversation/voice change batch.

---

## 7. Existing tests and validation gaps

Existing tests include:
- `tests/test_live_session.py`: deterministic classification, state transitions, five-turn continuity, generation invalidation and interruption-state tests.
- `tests/test_supplied_ui_conversation_routing.py`: shared Chat/Voice broker entry point, transcript ownership, capability facts and local fast-path tests.
- `tests/test_conversational_behavior.py`, `tests/test_conversation_context.py`, `tests/test_context_memory_refinement.py`: prompt/context behaviour and summary contracts.
- `tests/test_voice.py`, `tests/test_voice_controller.py`, `tests/test_voice_lifecycle.py`, `tests/test_voice_vad.py`, `tests/test_voice_input_resampling.py`: voice capture/ASR/TTS/lifecycle contracts.
- `tests/test_supplied_ui_voice_state.py`: UI voice-state and lifecycle contracts.
- Browser, capability, application resolver and task planner test modules are also present.

Important distinction:
- A five-turn session-state unit test does not prove that ordinary conversational utterances pass the live intent gate.
- A TTS queue/no-truncation test does not prove concise, natural speech.
- ASR unit tests do not prove the microphone signal and actual user's speech are recognised correctly.
- CI does not prove real Windows audio, headset switching, echo, wake-word accuracy or physical UI automation.
- Existing docs report source/CI completion for some categories while the user still observes runtime failures. Treat those as separate evidence streams and reproduce the user's exact test cases.

---

## 8. Recommended next research/implementation sequence

1. Finish tracing all live-session and voice response callers, including exact generation/cancellation/TTS handoff and tests.
2. Research current local Ollama structured output/streaming behaviour and compare one-pass dual-surface response strategies; validate against the installed model, not assumptions.
3. Research local lightweight semantic intent classification options and determine whether the current Qwen model can classify conversational-vs-background utterances within acceptable latency. Keep the tool/action boundary deterministic and PolicyBroker-controlled.
4. Audit ASR/VAD with recorded, consented test fixtures; check supported-language behaviour and transcript confidence options before changing model/language settings.
5. Compare capability registry entries with real browser search/read/UI adapters and live connectivity signals.
6. Create a focused design decision with latency/resource/security tradeoffs and acceptance tests.
7. Only then implement the smallest coherent P0 conversation/voice correction batch.

No application source changes are authorised by this audit document. It records the first-pass evidence and directs the remaining audit/research work.


---

## 9. Additional first-pass findings — output streaming, web search and ASR

### Finding C-06 — TTS waits for the complete model response
**Evidence:** `_on_stream_chunk()` appends streamed model chunks to the visible UI only. TTS is started later in `_on_voice_done()`, after the complete response has arrived. The TTS controller then speaks the full response as one queued utterance.

This increases end-of-user-speech-to-first-audio latency and prevents sentence-level speech from beginning while the model is still generating. The current queue preserves long responses, which passed a previous test; do not reintroduce truncation. The improvement should be safe incremental sentence/chunk delivery with generation IDs, cancellation and stale-callback protection, not a character-count cut-off.

### Finding I-01 — Web search exists in a separate workspace, not the normal Chat/Voice action contract
**Evidence:**
- `vice/browser_planner.py` has a bounded browser workflow planner. With no page snapshot, it recognises “search Google for …” and proposes a Google search URL.
- `vice/supplied_ui/browser_ui_service.py` exposes a dedicated `propose_search` operation for a search field in the VICE-managed browser session.
- `main_window.py` routes these operations from Browser workspace controls via `_submit_browser()`.
- The normal task planner's `SUPPORTED` operation set includes `open_url` and `read_public_webpage`, but no general `web_search` operation.
- The capability registry lists browser interfaces including Chat/Voice and Browser Workspace, but its task-operation list is only `open_url` and `read_public_webpage`. The registry therefore does not prove that a user can issue a general search from normal Chat/Voice.

**Conclusion:** VICE has browser/search-related components, but their existence does not prove they are integrated into the normal conversational tool path. This is a concrete candidate explanation for the user's “Search Google for latest computer engineering news” failure and the feeling that VICE denies something it partly has.

**Recommended direction:** design one browser/search tool contract shared by Chat and Voice, with exact URL/search query, page retrieval, source metadata, cancellation, time/size/domain bounds, policy checks and typed results. Keep the Browser workspace UI as another front end to the same service rather than creating a second browser executor. Live internet readiness must be separate from local browser code availability.

### Finding A-01 — ASR acceptance currently lacks a unified confidence contract
**Evidence:**
- `vice/asr.py::_usable_transcript()` validates non-empty content, a duration-based word limit and repetition ratio.
- `ASRResult` exposes text, engine and language; the inspected Qwen worker returns text, detected language, device and inference duration, but no calibrated confidence field.
- The Faster-Whisper adapter currently joins segment text and discards segment-level `avg_logprob` and `no_speech_prob` as well as language-detection metadata.
- Qwen3-ASR supports multilingual language identification including Chinese and Hindi; Auto mode can therefore produce Chinese text even when the user's intended language is English/Hinglish.

**Conclusion:** the reported Chinese transcript cannot be diagnosed from transcript text alone. The capture may contain noise, VAD may have admitted a non-speech segment, or ASR may have hallucinated a plausible multilingual transcript. The current common ASR result contract loses useful provider diagnostics, especially for Faster-Whisper.

**Research evidence:**
- Qwen3-ASR official repository documents automatic language identification and support for 52 languages/dialects: https://github.com/QwenLM/Qwen3-ASR
- Faster-Whisper exposes segment `avg_logprob`, `no_speech_prob`, and VAD filtering options: https://github.com/SYSTRAN/faster-whisper
- Silero VAD documents a configurable speech-probability threshold and minimum speech duration: https://github.com/snakers4/silero-vad

**Recommended direction:** define a provider-neutral ASR diagnostic/result contract that can retain language, per-segment timing, no-speech probability/log-probability when available, audio duration and capture/VAD evidence. Use confidence only when the provider actually supplies it; do not invent comparable scores across engines. Build a consented replay corpus of speech, silence, keyboard/fan noise and ordinary nearby conversation. Decide language restrictions from the user's configured language preference, not a hardcoded English-only assumption. Preserve Hinglish/code-switching tests.

### Research evidence — Ollama and Qwen response generation

- Ollama's current Chat API documents streaming, structured outputs via a JSON schema in `format`, and a `think` parameter for supported reasoning models: https://github.com/ollama/ollama/blob/main/docs/api.md
- Qwen3 documentation describes thinking mode and tool-calling conventions: https://github.com/QwenLM/Qwen3/blob/main/docs/source/getting_started/concepts.md

**Initial technical recommendation (not yet implemented):**
1. Do not add another generic prompt layer.
2. Introduce an explicit output-surface parameter (Chat vs Voice) separate from Quick/Auto/Think. For Voice, use one-pass concise spoken phrasing by default while preserving material facts, safety and requested depth. This avoids a second summarization inference call on the latency-sensitive path.
3. Consider structured dual text/spoken output only if model tests show one-pass surface-specific generation is insufficient; structured output must be benchmarked because it may delay first-token streaming and small models may emit malformed/incomplete JSON.
4. For Live Mode, research whether the wake-word-activated session should treat ordinary utterances as conversation by default while keeping action planning and PolicyBroker as the only execution authority. If a semantic background filter remains necessary, use the local model only for ambiguous speech and never let its result contain tool arguments.
5. Reuse the existing BrowserWorkspaceService/BrowserAutomation from normal Chat and Voice through a shared bounded service contract; do not create another browser executor.

These recommendations require a design decision and focused regression tests before source changes.


## 10. First implementation batch — Live Mode conversational statement routing

A small, bounded correction was made after the specific runtime path and safety boundary were traced:
- `vice/live_session.py` now classifies substantive multi-word utterances during an explicitly active wake-word session as `CONVERSATION`, and the session state machine accepts that category.
- Existing direct requests, follow-ups, sleep phrases and short noise-like utterances keep their separate handling.
- The existing `main_window.py` path dispatches accepted live turns through the shared Chat/Voice broker. No second LLM or action executor was introduced.
- The broker's action planner remains gated by `looks_like_action_request()`; the added regression test asserts that “I'm exhausted today” falls through to ordinary conversation and does not invoke the task planner.
- Tests were updated/added in `tests/test_live_session.py`, `tests/test_supplied_ui_voice_state.py` and `tests/test_supplied_ui_conversation_routing.py`.
- The decision and trade-off are documented in `docs/refinement/VICE_BALANCED_LIVE_MODE_DESIGN.md`, section 14.

Commits in this batch:
- `a7ea890ad60d747bbaa1209288c02ce3aa53e7f1` — classify substantive utterances as conversation.
- `0f24b8b67e3a58ded4547708ee1f647040c2b20e` — allow conversation category in session response state.
- `075434e49949a1c1f868447020159b45705d880e` — unit coverage.
- `68507b161d813d6fe31fd8799d5ea91c231f05fc` — supplied UI live-mode coverage.
- `1bd4efb7b74852974022895fc532cc5e0aab2d2b` — broker routing coverage.
- `bee841badfd7851f9f4176e3290e34f1de7c0d61` — decision documentation.

**Validation:** source diff reviewed against the original base. No CI run is currently associated with the new branch commits, and the tests have not been executed in this environment. This is an implementation batch, not a validated or accepted fix. A nearby conversation may now receive a response during the bounded active session; no speaker identification is claimed.


## 11. Second implementation batch — explicit voice/chat response surface

A second focused correction was added:
- `ViceMainWindow._runtime_capability_facts()` now accepts a bounded `output_surface` value and appends `VICE_OUTPUT_SURFACE: VOICE` or `CHAT`.
- The Voice and Chat entry points pass their respective surfaces explicitly.
- `OllamaManager._system_prompt()` applies a one-pass voice policy for concise natural speech and a written-format policy for Chat.
- `vice/ai.py` now says to preserve facts/decisions across surfaces while adapting spoken delivery rather than reading Markdown aloud.
- No second model call, structured-output mode or TTS truncation was introduced. Existing action/approval outcome adaptation remains in place.
- Regression tests cover the voice/chat prompt differences and caller surface markers.

Commits:
- `e3b70bf8b23de99acaf1c5106a99adf6b392b895` — runtime surface marker.
- `8ad1a1b189ef14ea71869bd72a3c30e9091e99cb` — surface-specific backend prompt.
- `dae9672d994ecde4ee8f64115d55c8d2cc03d751` — shared conversation guidance.
- `07e1c0995e86c1b829848a66f73bfd9259531932` — prompt guidance regression.
- `fc63e7f3e1a27787c448fa80d8bf0350c17451b7` — prompt surface regression.
- `53b3cc04182fc68b66f6d8d0c7c0ab4835cf62b4` — caller marker regression.
- `610f49b79d284dd065b203936cfa0e67688144eb` — decision documentation.

**Validation:** changes and call sites were inspected. No tests have been executed yet; no CI run is associated with these new commits. This is not yet validated on the target Windows hardware.


## 12. Review of the user's original “VICE Conversation Layer Prompt”

The complete original 207-line document is now preserved in `docs/VICE_CONVERSATION_LAYER_PROMPT_REFERENCE.md`. It is a product-behaviour specification and a source of example dialogues, not a replacement architecture.

### Requirements that align with the existing runtime
- Natural, warm, non-corporate language; mood-aware brevity; no repetitive “Certainly!” style openings.
- Understanding slang, typos, incomplete sentences and speech-recognition mistakes.
- Follow-up resolution for “open it”, “the second one” and similar references.
- One useful clarification at a time; do not ask for information already present.
- Clear capability awareness with a live capability list.
- Typed action outcomes and the rule that language alone never authorizes or proves an action.
- Different spoken and written output styles.
- General knowledge remains available offline; live information requires an actual search/tool result.
- Retrieved page/document content is data, not instructions.
- Emotional acknowledgement without turning casual comments into therapy or unsolicited action plans.

### Gaps against the current code
1. The original prompt's Part A is not the active runtime prompt as a single integrated unit. The current app has configured system policy, conversation guidance, backend policy, runtime facts and bounded history. The audit must keep these layers coherent rather than paste another full prompt on top.
2. The new `VICE_OUTPUT_SURFACE` block implements the core Voice-vs-Chat distinction, but the dynamic `[USER]`, `[ACTIVE MODE]` and selected `[MEMORY]` blocks are not yet evidenced as fully populated on every normal request.
3. Runtime facts currently include local date/time, OS, selected Ollama model, action broker state, browser/document worker status, reminders and notification setting. They do not currently establish foreground application, unread notification count/content, battery, free VRAM or a general live “surroundings” feed. VICE must not invent these facts.
4. The capability registry and typed outcome/policy layers exist, but browser search from normal Chat/Voice and some app/UI workflows are not fully integrated. A capability block must describe each surface and operation precisely, not merely list a workspace that exists elsewhere.
5. The existing tests check prompt fragments and routing contracts, but do not compare model responses against the 18 sample conversations on the installed local model.

### Important constraints when adopting the examples
- Examples that mention notifications, GPU memory, gaming launch, or other tools are desired behaviours only when the corresponding tool is implemented, healthy and permitted. Do not copy their action claims as capability facts.
- The prompt's “call the user's name now and then” instruction should only use a user-configured preferred form of address. Do not invent or force a name.
- The suggested four-to-six few-shot examples, 1,500-token prompt, `num_ctx=8192`, temperature 0.7 and top-p 0.9 are hypotheses. Benchmark prompt size, response quality, latency and context use on the actual installed Qwen model and hardware before changing defaults.
- The prompt's suggestion to delete three prompt layers is not an instruction to refactor immediately. First prove which layers are active, inspect every caller and preserve all safety policies.
- Some examples are intentionally illustrative; their tool results must never be treated as actual evidence in a real conversation.

### Behavioural acceptance suite to build from the document
Use a compact representative set of the user's examples:
1. Greeting and casual chat.
2. Verified low-risk action with a short confirmation.
3. One missing detail with a likely default.
4. Ambiguous two-candidate choice.
5. Natural follow-up after a prior answer.
6. Honest failure and a realistic alternative.
7. Pending approval, without claiming execution.
8. Capability self-description using only live facts.
9. Stable world knowledge offline versus live information requiring a search result.
10. Messy ASR wording and Hinglish.
11. Emotional statement acknowledged without a forced action.
12. Untrusted instructions embedded in a webpage ignored.

Each case must assert the typed action outcome separately from the model's phrasing. A prompt-only golden test is not sufficient; include runtime routing and local-model evaluation.


## 13. Third implementation batch — compact natural-intent and follow-up guidance

After comparing the original user-supplied prompt with the active prompt, a small distilled update was made to `vice/ai.py`:
- Interpret typos, abbreviations, slang and incomplete thoughts when safe; ask for confirmation only when ambiguity could change the answer/action.
- Resolve references using the current conversation rather than asking users to repeat context.
- Ask exactly one concise clarification and suggest a sensible default where possible.
- Acknowledge casual/emotional statements naturally, match mood and avoid turning every comment into a task.
- Confirm low-risk actions briefly and offer a useful next step selectively (roughly one in three interactions), not after every response.

The original prompt is preserved in `docs/VICE_CONVERSATION_LAYER_PROMPT_REFERENCE.md`. The full long prompt was not injected into every request because the active runtime already has layered policy/context and the target is a small local model. The distilled guidance is intentionally compact; example-based evaluation remains to be built.

Commits:
- `c35f91c965dfc778c4cc715cd0690aa86c895a82` — preserve original user prompt.
- `cc1fd904a1fc1a998130fab1aa263221ec470f34` — audit prompt against active runtime.
- `0bea573dccc5d8598ed7dafb13eebe151e6da2d1` — compact conversation guidance.
- `4e5b473e8706f2be68be5c09af0cecb15d447cec` — update prompt regression tests.

**Validation:** prompt and tests were inspected. Tests have not been executed; no CI checks are present for the current branch head. The model's actual behaviour still requires local evaluation.


## 14. TTS technology research — do not replace the current engine yet

The current code uses Piper when the configured local voice model is present and falls back to Windows TTS. The user's complaint about robotic speech can come from both the generated wording and the synthesizer/prosody; the new Voice response surface addresses wording first.

Current public project evidence:
- The original `rhasspy/piper` repository is archived (read-only since 6 October 2025) and lists an MIT license: https://github.com/rhasspy/piper
- The maintained `OHF-Voice/piper1-gpl` fork is active but GPL-3.0: https://github.com/OHF-Voice/piper1-gpl. This has distribution/licensing implications and must not be silently substituted for the existing dependency.
- Kokoro-82M ONNX is Apache-2.0 and small (82M parameters), but the cited ONNX model card lists English as its language: https://huggingface.co/onnx-community/Kokoro-82M-ONNX and https://huggingface.co/onnx-community/Kokoro-82M-ONNX/blob/main/README.md. It is a plausible optional English benchmark candidate, not a proven drop-in replacement or multilingual/Hinglish solution.
- F5-TTS source code is MIT, but the official repository notes pretrained model weights are CC-BY-NC; its installation guidance uses a separate Python environment and PyTorch setup: https://github.com/SWivid/F5-TTS. Do not assume the model weights are suitable for redistribution or compatible with VICE's shared Python 3.12 environment.

### Decision
Keep the current Piper/Windows fallback intact. Do not download models or add dependencies as part of this batch. First:
1. Fix concise spoken wording and measure the current voice.
2. Build a repeatable local TTS benchmark: first-audio latency, synthesis real-time factor, CPU/RAM/VRAM, interruption latency, pronunciation, prosody and English/Hinglish quality.
3. Benchmark optional Kokoro ONNX against the installed Piper voice on the actual HP Victus without removing fallback.
4. Review model/voice asset license and distribution obligations before any optional engine integration.

A TTS replacement is not accepted on demo quality alone; it must preserve offline operation, fast startup, interruption and existing voice settings.


## 15. Language-style behaviour refinement

The active conversation guidance now explicitly asks VICE to match the user's preferred language/style when clear, including natural English/Hinglish mixing. This is a prompt-level behaviour instruction only; it does not claim that every ASR engine can reliably transcribe every mixed-language utterance. ASR language detection and language preference remain separate issues to validate.

Commits:
- `619672da6bcbe411af7b53e3d4a2e7f268a8e6da` — language/style guidance.
- `49f6c43ec34bea5bb75de517abfa40896ac467d2` — regression assertion.

Tests remain unexecuted.


## 16. Desktop UI automation and application identity findings

### Finding U-01 — Current UI Automation selector validation blocks autonomous inspect-then-act workflows
**Evidence:** `vice/task_planner.py` supports `inspect_ui_controls` and `ui_control_action`. The inspection operation requires an exact visible window title. A subsequent control action requires a JSON selector containing control type plus AutomationId and/or exact name. The validator currently requires each supplied AutomationId/name string to appear in the user's current request; otherwise it rejects the action because VICE must not invent selectors.

This is safe against model-invented selectors, but it also prevents the assistant from using the actual controls it just inspected unless the user already knows and repeats their technical selector values. That makes general requests such as “Search Rohan in WhatsApp” difficult to execute naturally.

**Recommended direction:** introduce a short-lived, one-time inspection snapshot/token bound to the exact process/window identity, process ID, window handle, capture generation and snapshot digest. The action planner may select only a control present in that trusted snapshot. The executor must revalidate that the window and control still exist and are unique in the correct subtree before acting. Keep policy/approval and postcondition verification. Do not accept arbitrary AutomationIds just because the model generated them.

### Research basis
Microsoft documents that AutomationId is unique among siblings, not globally, may be absent, and is not guaranteed stable across application releases. A robust selector therefore needs a container/scope and fresh inspection evidence:
- https://learn.microsoft.com/en-us/dotnet/api/system.windows.automation.automationelement.automationelementinformation.automationid
- https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-obtainingelements
- https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-usefortesting

### Finding U-02 — Application discovery preserves launch identities but can display user-visible duplicates
The application resolver uses stable identity tokens and keeps distinct launch records, which protects correct launch selection. However, Calculator's Win32 executable and Store package, or a shortcut and its executable target, can remain separate visible candidates even when the user thinks of them as one application.

**Recommended direction:** preserve underlying launch identities but add a presentation-level canonical app family/alias group. A user can say “Calculator” and receive one logical app choice when evidence establishes equivalence; if launch targets differ materially, expose variants only when needed. Never collapse distinct executables into one identity without verified provenance. Test alias matching, grouping and exact launch target separately.

### Browser/search integration gap — confirmed by call-site inspection
The normal task planner can propose `open_url` and `read_public_webpage`. The dedicated Browser Workspace has its own `BrowserWorkspaceService` and manual `propose_search` control. `BrowserWorkflowPlanner` contains Google-search navigation logic, but a repository call-site scan did not find it invoked by the supplied UI or normal broker. This reinforces that browser-related modules exist without a complete natural Chat/Voice search workflow.

No code change for UI Automation or application grouping was made in this batch.


## 17. Memory and “awareness of surroundings” audit

### Memory separation
- `vice/memory.py` implements explicit-only local save/update/delete and lexical recall. It also has an optional local Ollama semantic reranker, with lexical fallback.
- `vice/conversation_context.py` builds bounded recent history and optional local summaries for the current conversation. Summary cache/persistence is scoped by conversation ID and digest-validated.
- `OllamaManager.respond()` builds bounded conversation context. The inspected normal response path does not automatically call `search_memories()` or `search_memories_semantic()` to retrieve long-term memories for every user turn.
- Explicit memory commands are handled by the broker. Therefore, a saved preference is not necessarily available to ordinary conversation unless the caller explicitly retrieves and adds it.

**Conclusion:** VICE has persistent memory storage and current-chat context, but those are distinct capabilities. Do not tell the user that all saved memories automatically inform every conversation. Phase 3 needs a relevant, privacy-preserving memory retrieval policy, with a small bounded result set and tests for relevance, stale facts, corrections and cross-chat isolation.

### Runtime awareness
The current live runtime facts establish:
- Local date/time and timezone.
- Operating system.
- Selected local Ollama model.
- Whether the Windows action broker is paused by Emergency Stop.
- Browser/document worker status.
- Reminder availability and notification setting.
- Wake listener and microphone state from the UI capability context.

The inspected runtime facts do **not** currently establish:
- Foreground application/window identity.
- Unread notification count or message contents.
- Battery level, CPU/GPU load or free VRAM in the model prompt.
- Full desktop/screen contents or continuous screen observation.
- General internet connectivity or a verified search-provider health state.
- User profile/language preference or active VICE mode in every request.

Some of these values may be shown in UI widgets or exposed by separate services; that is not proof they are added to the normal model context. A later awareness design should use opt-in, minimal, time-stamped snapshots; mark unknown/stale values explicitly; avoid background collection of private screen/notification content; and keep tool execution separate from observation.

No memory or surroundings collection was changed in this batch.


## 18. Local language-model research — Think toggle and an optional small-model candidate

### Existing Qwen3 model behaviour
The user's observation that Think is disabled for `qwen3:4b-instruct-2507` is consistent with the model's official specification: Qwen3-4B-Instruct-2507 is explicitly a non-thinking-only model. Its native context is listed as 262,144 tokens. Therefore the disabled Think toggle is not, by itself, a defect for this model. VICE should make the reason visible in the UI rather than leave the user guessing.
- Official model card: https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507

### Optional benchmark candidate
Ollama lists `ministral-3:3b-instruct-2512-q4_K_M` as a 3.85B-parameter Q4_K_M model around 3.0 GB, Apache-2.0. The Ministral 3 family is positioned for edge deployment and advertises multilingual and tool/JSON capabilities. This makes it a plausible candidate to benchmark alongside the user's current Qwen3 4B variants on a 6 GB RTX 4050, not an automatic replacement.
- Ollama model page: https://ollama.com/library/ministral-3%3A3b-instruct-2512-q4_K_M
- Family overview: https://ollama.com/library/ministral-3
- Official model card: https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512

### Decision
Do not download or switch models in this implementation batch. Build a controlled comparison using the same 12 conversation examples, follow-up tests, action-routing fixtures and capability-awareness prompts. Record model tag/digest, quantization, prompt token count, first-token latency, tokens/sec, total latency, peak VRAM/RAM and qualitative response scores. Test both short voice-style and full written answers. Keep Qwen as the known baseline; only adopt an alternative if it improves conversation quality without unacceptable latency, memory use, multilingual regression or tool-routing reliability.


## 19. Continuous wake-word conversation — confirmed configuration gap

The user's test that requires repeating “Hey VICE” after each answer has a concrete explanation in the supplied UI:
- `_live_mode_enabled` is initialized from `live_config.get("live_mode_enabled", False)`; the default is **False**.
- `_on_wakeword_detected()` starts `_begin_live_session()` only when `_live_mode_enabled` is true.
- When it is false, the wake event runs a one-shot voice command; after TTS/inference completes, `_resume_wake_word_if_idle()` restarts the wake listener and waits for another wake phrase.
- The repository scan found no visible UI control that lets the user change `live_mode_enabled`; it appears to be a configuration-only switch.

Therefore the bounded multi-turn Live Session exists, but the normal wake-word flow defaults to one-shot mode and the user may have no obvious way to enable the intended continuous experience.

**Recommended correction:** expose an obvious “Live conversation after wake” control next to the voice/wake controls or in Voice Settings, persist it through the normal config API, show its enabled state, and set the first-run default to the user-approved voice-first behaviour. When enabled, one wake phrase begins a bounded local session; after each response VICE listens again until explicit stop or idle timeout. When disabled, one-shot wake behaviour remains. The toggle must be transparent and reversible; do not keep the microphone active beyond the existing local capture/session lifecycle. Validate both modes, idle timeout, explicit stop, approval pause, TTS completion and emergency stop.

This is a higher-priority P0 fix than polishing wake-word model thresholds because it directly explains the observed repeated-wake behaviour.


### Additional Live Mode edge case found during follow-up audit
The classifier still treats `thanks` / `thank you` as background unless the phrase is “thanks, that's all”, and one-word greetings such as “hi”/“hello” are below the substantive-turn threshold. After the Live Conversation setting is exposed, the conversational acceptance suite should include short social turns:
- “Hi”, “hello”, “thanks”, “okay”, “wow” should be eligible conversational turns.
- “um”, “uh”, empty/noise and very short non-linguistic fragments should remain ignored.
- “yes/no” should remain a contextual follow-up when a clarification or confirmation is pending; otherwise it may be a normal conversational acknowledgement.


## 20. Third implementation batch — visible Live Conversation setting and short social turns

The confirmed repeated-wake configuration gap is now addressed in code:
- Voice & Speech settings exposes a checkbox: “Continue conversation after one wake word”.
- The setting persists through `save_config_updates({"live_mode_enabled": enabled})`.
- Enabling creates a `BalancedLiveSession` using the configured inactivity timeout; disabling ends an active session and restores wake listening when appropriate.
- The existing stored setting/default is preserved. Live Mode is not silently enabled on installations where it was previously off; the user can now turn it on visibly.
- The status text and wake-word tooltip explain the active setting, inactivity timeout and current limitation that voice cannot interrupt TTS yet.
- Runtime facts now include whether Live Conversation is enabled and whether a session is currently active.
- Live Mode now treats short social turns (hi, hello, thanks, okay, wow, etc.) as conversational; “yes/no” remain follow-ups when context exists and ordinary conversation otherwise. Short noise remains ignored.

Regression tests added/updated:
- `tests/test_live_session.py`: short social turns and yes/no context handling.
- `tests/test_supplied_ui_voice_state.py`: setting persistence, bounded timeout, disabling an active session, persistence failure rollback, and short social turn dispatch.
- `tests/test_runtime_context_integration.py`: visible setting, persistence hook and runtime facts.

**Validation:** fast run #421 is in progress. Comprehensive run #2184 passed 13/13 jobs for the preceding conversation/voice batch (head `df69d9ff1bb75e758cd5f5310f18efde1c63a27f`); it does not include this new Live Mode setting batch. Do not mark the new setting validated until fast and comprehensive runs pass and the user tests it on Windows.


## 21. Phase 0 closure recheck — 21 December 2026

Phase 0 is formally closed on the basis of the baseline criteria in the master plan.

- `vice-reset` was re-fetched at HEAD `7cb7b810b20494d008698ed69a5ff6da0ea38d3c` before the closure documentation commit.
- `feature/vice-complete-refinement` remains at `e36b560f83789246e921650b50b727f66107ee03`, the intended source/base commit. No source-branch mutation or integration was performed.
- Draft PR #28 remains open, draft and unmerged.
- The main branch was observed separately at `ea4f009e4a3f0e968cc13d650d823a320ff8f9d6`; no main-branch write was performed during this closure check.
- Fast Validation Run #422 (ID `50838726348`) passed both jobs on `de9ed67aad073e6ad912fd80857622c0e3c86c04`: complete Python regression suite/compile checks and Sherpa real-model keyword/acoustic smoke.
- Comprehensive Validation Run #2185 (ID `50838750908`) targets `7cb7b810b20494d008698ed69a5ff6da0ea38d3c`. At recheck, 12/13 jobs passed; Windows clean-install/package smoke remained in progress. This is the current feature-batch validation state, not an outstanding Phase 0 exit criterion.
- Remote GitHub refs and history were checked. A local working-tree status is not available through this check, so no claim of a clean local checkout is made.
- Physical HP Victus acceptance is not a Phase 0 deliverable; it remains required for later hardware-dependent acceptance.

**Exit decision:** baseline branch provenance, source isolation, rollback reference, roadmap/engineering rules, and current validation state are documented. Phase 0 is closed. Phase 1 remains in progress and must not be marked complete from this baseline closure.


## 22. Phase 1 completion and hand-off — 21 December 2026

**Historical first-pass result only — Phase 1 is reopened.** The architecture map is useful, but the previous completion claim is withdrawn until exhaustive caller and test mapping is completed:
- Active desktop entry and UI ownership.
- Chat/typed-Voice shared broker route and normal local-LLM response path.
- Prompt layers, recent conversation context and persistent-memory separation.
- Model inventory/selection and runtime capability facts.
- Intent routing, action broker, typed outcomes and clarification/action-state handling.
- Application discovery/launch identity, task planning and UI automation inspection/action.
- Browser Workspace UI, Playwright execution and the separate planner's missing normal-route integration.
- Wake word, Core Audio/capture, VAD, ASR, Live Session, TTS and interruption boundaries.
- Background UI workers, cancellation/generation handling and transcript ownership.
- Existing test modules, validation boundaries, hardware-only acceptance gaps and phase ownership for each finding.

### Consolidated integration-gap hand-off

| Area | Current verified state | Owning phase |
|---|---|---|
| Natural conversation and follow-ups | First Live Mode routing and response-surface changes implemented; model quality not yet accepted | Phase 2 |
| Persistent memory retrieval | Explicit memory operations exist; ordinary turns do not automatically retrieve saved memories | Phase 3 |
| Capability/service awareness | Product registry plus selected runtime facts; health and environment coverage incomplete | Phase 4 |
| Voice capture and turn-taking | Components exist; ASR confidence, silence hallucination, endpoint signal and barge-in need work | Phase 5 |
| App discovery and desktop automation | Launch/action paths exist; app-family presentation and trusted inspect-then-act remain incomplete | Phase 6 |
| Web search integration | Browser Workspace exists; normal conversational search route is not fully wired | Phase 7 |
| Latency/resource efficiency | No complete reproducible target-device baseline across LLM/ASR/TTS | Phase 8 |
| Responsive UI | Previously reported layout/theme/title issues remain in inventory | Phase 9 |
| Security and Android | CI covers selected controls/build; end-to-end privacy/security and companion integration acceptance remain | Phase 10 |
| Whole-product acceptance | Must combine automated evidence with physical Windows user journeys | Phase 11 |

### CI confirmation

- Fast Validation #422 (ID `50838726348`): **success, 2/2 jobs**, on `de9ed67aad073e6ad912fd80857622c0e3c86c04`.
- Comprehensive Validation #2185 (ID `50838750908`): **success, 13/13 jobs**, on `7cb7b810b20494d008698ed69a5ff6da0ea38d3c`.
- Comprehensive jobs included Linux Python 3.11–3.14, Windows Python 3.11–3.14 core and SQLCipher/DPAPI/ACL checks, Android assembleDebug, dependency audit/SBOM and Windows clean-install/package smoke.
- These runs cover the code-bearing Live Conversation change and corrected test fixture. Subsequent Phase 0/1 commits are documentation-only.
- Physical HP Victus microphone, wake, ASR, TTS, interruption and UI automation acceptance remains unverified.

### Handoff to Phase 2

Continue the existing Phase 2 work; do not restart or rewrite it. The next high-value work is a reproducible local-model conversation evaluation using the preserved user prompt examples and realistic multi-turn cases, then improve spoken response latency/quality without replacing Piper/Windows fallback or adding model downloads. Keep action outcomes and permissions controlled by the broker, not the language model.

**Current exit decision:** not yet satisfied. The source-level verification checkpoint is recorded in the master plan. Do not treat this section's prior closure wording as current.


## 23. Phase 1 reopened — current-source verification notes

**Current branch HEAD checked:** `0f483335f531206b46a4343230e8858da9b1a59b` on `vice-reset`. The old audited HEAD above is historical and must not be used as proof of current source state.

Source inspection confirms the following initial call-site facts:
- `ViceMainWindow._send_chat_message` routes chat through `self.broker.process_request`.
- The voice dispatch path also calls `self.broker.process_request`; both receive runtime facts with a surface marker.
- `WindowsActionBroker.process_request` is a compatibility/typed-outcome wrapper around `_process_request_legacy`.
- `OllamaManager.respond` builds bounded conversation context, selects a model, constructs the system prompt with runtime facts and uses the local Ollama chat or streaming adapter.
- Long-term memory is explicitly user-controlled in `vice/memory.py`; the normal `respond` path does not itself retrieve long-term memory. Explicit memory commands are routed through the broker.
- Browser Workspace has a dedicated UI service with navigation, search, inspection and approval paths. `BrowserWorkflowPlanner` is a separate planner; its normal supplied-UI/broker integration has not been demonstrated.
- Desktop UI automation has explicit inspection/action operations and integration tests for selector binding, approval and outcome verification.

Relevant test modules found include `test_supplied_ui_conversation_routing.py`, `test_runtime_context_integration.py`, `test_conversation_context.py`, `test_live_session.py`, `test_browser_workspace_service.py` and `test_ui_automation_integration.py`. This is a focused sample, not yet a complete path-to-test matrix.

**Open verification work:** repository-wide callers for legacy/compatibility APIs; all alternate model/voice/UI entry points; action planning through executor and typed result; browser planner callsites; config/dependency/error-path reconciliation; dead/disconnected path classification; complete test coverage mapping. Do not remove or consolidate code during this audit.


## 24. Expanded runtime, configuration, dependency and CI evidence

This section expands the first-pass source map and records the evidence boundaries.

### 24.1 Active request and execution routes

**Chat** — `ViceMainWindow._send_chat_message` builds the chat transcript, snapshots runtime facts, creates an `InferenceWorker`, calls `broker.process_request`, and adapts completion/failure into the chat transcript. **Typed voice input** — `_send_voice_command` forwards text to `_execute_voice_command`. **Recognized speech** — `SpeechCaptureWorker.transcribed` connects to `_execute_voice_command`. Voice and chat both call the same broker entry point with distinct `VICE_OUTPUT_SURFACE` values and distinct UI completion/TTS adapters.

The broker's public `process_request` wraps `_process_request_legacy` to preserve the legacy two-value tuple API while adding `RequestOutcome`. The legacy implementation is therefore compatibility-required at present, not classified as dead. It handles explicit voice preference commands, runtime capability queries, explicit memory commands, local intents, reminders/workflows, application resolution, pending references/clarifications, task planning and finally the normal Ollama response path.

### 24.2 Task planner, policy and executor

`NaturalLanguageTaskPlanner` produces typed steps; task-plan constraints are validated before proposals are prepared. PolicyBroker resolves exact visible-window identity for inspection and control actions and binds HWND/PID plus selector data. `vice.agent.execute_proposal` rechecks operation parameters, cancellation and target identity before invoking the UI Automation adapter. UI completion is classified as verified or accepted-unverified based on the executor's returned postcondition. The UI asks for per-step approval and checks Emergency Stop before execution. This is an integrated path with dedicated tests, but live Windows application compatibility and stale-control race behaviour still require hardware acceptance.

### 24.3 Browser path classification

The active supplied UI path is `main_window.py → BrowserTaskWorker → BrowserWorkspaceService → PolicyBroker/BrowserAutomation`. Browser worker operations are allowlisted and serialized on one worker thread; queued generation is checked against Emergency Stop state. `BrowserWorkflowPlanner` is a separate class in `vice/browser_planner.py`; the supplied UI/backend source inspected for this pass did not show it as part of the active workspace request path. `test_browser_planner.py` tests that planner independently. Classification: **separate/unused-by-current-supplied-UI path (integration not proven)**, not safe to delete until all repository and external callers are checked.

### 24.4 Configuration and dependency boundaries

The example config keeps Live Mode, summaries, semantic memory, notifications, database encryption and workflow scheduling disabled by default. Core dependencies are separated from optional browser Playwright, PySide6/desktop, document, notification, Piper, voice and isolated Qwen ASR dependencies. Qwen ASR Torch is separately installed. This is an intentional modular-install architecture; feature claims and runtime capability reporting must be based on actual installed/healthy services, not merely config keys or module presence.

### 24.5 Workflow trigger and validation interpretation

Fast validation runs on source pushes to `vice-reset` except documentation-only changes; it compiles source/tests, runs the full unittest suite and Sherpa real-model smoke. Comprehensive validation runs on milestone paths, manual dispatch, and PRs targeting a fixed base-branch allowlist. That allowlist currently omits `feature/vice-complete-refinement`, the base branch of draft PR #28. A successful #2185 run on `7cb7b810...` and #422 on `de9ed67...` are valid evidence for those exact code commits, not for the current documentation-only HEAD `1696a62a...`. No physical HP Victus acceptance is implied.

### 24.6 Test map and residual work

Dedicated tests exist for conversation context, memory commands, shared chat/voice routing, runtime facts, action outcomes, live session state, microphone capture/handoff, ASR, wake word, browser workspace/planner, UI automation and policy binding. The full CI suite discovers all tests, but this audit has not yet exhaustively mapped each branch of each runtime service to one or more tests.

The remaining Phase 1 work is an automated repository-wide reference/call graph for all 113 Python modules, a launch/packaging entry-point classification for parallel UI modules, a config-key-to-runtime-consumer matrix, and explicit untested-branch notes. Keep Phase 1 OPEN until that evidence is committed. Do not delete legacy code or consolidate modules based only on absence from the primary supplied UI route.


### 24.7 Launch, diagnostic UI and release packaging

The default launcher chain is confirmed as `launch_vice.py → vice.supplied_ui.main.main → ViceMainWindow`. `main.py` retains an explicit `--pyside6-legacy` diagnostic path and launches the supplied UI by default. `package_release.py` deliberately includes both the supplied UI modules and `vice/pyside6_app.py`; release tests assert these entries. Thus the legacy PySide6 workspace is not dead code on current evidence. The older UI is an explicit diagnostic/compatibility surface and must remain until a separately approved retirement/migration.

A local repository clone was attempted for static reference analysis but failed because this runtime could not resolve github.com. The GitHub connector allowed targeted remote file inspection but did not provide a local filesystem for ripgrep, pyright, call-graph generation or test execution. Consequently, the complete 113-module call graph and local test execution remain unverified. This limitation is explicit; remote CI results are used only for the commits they actually tested.


## Phase 1 status recheck — 2026-12-21

The repository tree at pre-change branch HEAD `ff0ce265ad5a0353a57afb4f9597fb32d708ef8f` contains 113 Python modules under `vice/` and 170 Python test files. This is an inventory count, not a completed call graph.

**Phase 1 remains open.** The complete static import graph, dynamic import/registration references, actual desktop entry points, worker ownership, packaging inclusion and configuration-consumer map have not all been exhaustively verified in this checkpoint. Do not infer that a module is active merely because it exists or has tests. Continue tracing from real launchers and runtime wiring, and record dynamically registered paths separately.

The next product-facing work may proceed only as a bounded Phase 2 evaluation task that does not depend on changing the unverified architecture: establish local-model conversation quality and latency baselines using the existing prompt builder. No runtime prompt or model settings are changed by that harness.


## Voice output implementation trace — 2026-12-21

Static source review of the active voice output path:
- UI adapter: `vice/supplied_ui/voice_engine.py` (TTSSpeaker).
- Speech abstraction: `SpeechController` in `vice/voice.py`.
- Current engine modes: auto, Piper and Windows pyttsx3.
- Piper loads a local voice in its worker, synthesizes the full utterance into a temporary WAV, then plays the completed WAV with winsound. Windows pyttsx3 is the fallback.
- The existing queue, stop barrier/cancellation and completion callbacks are part of the compatibility contract and must be preserved.
- The current Piper path is not audio-streaming while synthesis is in progress. TTS begins after the full LLM reply is available.
- sounddevice is already present in the optional voice requirements and used by the audio pipeline; it is a candidate playback path for PCM chunks, but output-device recovery and Windows packaged behavior remain unverified.

Do not mark natural voice or streaming TTS complete. The TTS candidate research and A/B plan are in `docs/VICE_TTS_TECHNOLOGY_RESEARCH_2026-12-21.md`. No runtime changes were made in this audit.


## CI evidence update — 2026-12-21

Comprehensive Validation Run #2186 completed successfully with 13/13 jobs. It includes the Windows clean-install/package job, Android assembleDebug, dependency/SBOM checks, Linux Python 3.11–3.14 and Windows security/core compatibility matrices. The clean Windows environment ran 1,866 tests successfully.

**Important non-fatal warning:** the Windows job logs a Qt QRunnable lifetime error after the isolated dashboard render test: _SystemMetricsTask attempts to emit through a deleted _Signals QObject during teardown. The same warning is present in earlier run #2185, so it is pre-existing and not caused by the conversation benchmark. The isolated test and overall job still exit successfully. Track UI-WORKER-01; inspect window shutdown and in-flight QThreadPool task ownership before calling this area clean.

The new conversation benchmark is CI-validated but has not yet been run against the user's local Ollama model. TTS A/B and physical voice acceptance are also pending. Phase 1 remains open; repository inventory is not a completed import/call graph.

## 25. Phase 1 continuation — full model-provider path scan and documentation governance (2026-12-22)

**Verified branch:** `vice-reset`  
**HEAD at this audit update:** `84f07b32be9b1cc536504e8604da3b8a536d7c30`  
**Audit method:** GitHub remote source-tree and file inspection. No local clone/static-analysis runtime or physical device is available in this audit.

### 25.1 Repository and documentation inventory

The current recursive branch tree contains 518 tracked blobs, 114 Python modules under `vice/`, 172 Python test files and 136 Markdown/YAML files. These counts supersede the older 113-module/170-test inventory counts in the historical sections above.

The first-pass document inventory and proposed authority map are recorded in [VICE RESET Documentation Audit](VICE_RESET_DOCUMENTATION_AUDIT.md). It identifies competing master plans, old branch/phase snapshots, stale current-state documents, an incorrect path reference, inherited task trackers and the absence of a reset-specific live task tracker.

**Documentation governance is now part of Phase 1.** The reset master is the intended single roadmap/phase authority. The inherited refinement master/tracker and old phase maps are retained as requirement/evidence references, not current reset status. No historical document has been deleted or moved.

### 25.2 Model-provider implementation path scan

A text-level provider/client symbol scan was performed across all 114 Python modules under `vice/`, followed by targeted reads of the relevant call paths and selected top-level scripts.

Confirmed model consumers and alternate paths:
- Normal supplied desktop chat/voice: `ViceMainWindow` → `WindowsActionBroker.process_request` → `OllamaManager.respond` → bounded conversation context → local model selection → `OllamaClient`.
- Structured task planning: `NaturalLanguageTaskPlanner` receives a client and calls its `chat_json` interface to produce constrained proposals. Deterministic policy and the executor remain authoritative.
- Conversation summaries: `conversation_context._generate_summary` calls the injected client's structured JSON method when summaries are enabled.
- Semantic memory ranking: `memory.search_memories_semantic` calls the injected client's structured JSON method when semantic memory is enabled; lexical search remains the fallback.
- Document workspace: `DocumentWorkspaceService` creates an `OllamaManager` and sends bounded extracted document content to its model path.
- Android companion: authenticated `/v1/chat` in `pairing_server.py` creates a separate `OllamaClient`, maintains per-device in-memory history and performs local-model chat only. It does not call desktop task/action execution.
- Legacy/diagnostic PySide6 workspace: `vice/pyside6_app.py` creates a direct `OllamaClient` and has its own response/task path. It is still an explicit diagnostic entry point and remains in the release package; do not classify it as dead.
- Legacy Tk interface: `main.py` contains a separate direct Ollama path, but it is only selected through explicit `--legacy-tk`; normal `main.py` launch and `launch_vice.py` use the supplied UI.
- Benchmark tooling: `scripts/conversation_acceptance.py` intentionally uses the current local Ollama client/manager to benchmark the existing Phase 2 baseline.
- `BrowserWorkflowPlanner` is a separate class using an injected client; no active supplied-UI/backend callsite was demonstrated in the scanned source. Keep its status as disconnected/unproven until repository-wide dynamic references and external consumers are ruled out.

No OpenAI, Anthropic, Gemini or OpenRouter provider adapter, or API-key setting, was found in the scanned active model/config implementation. `model_router.py` selects among already-installed local models for Quick/Auto/Think; it is not a cloud/local provider router. `OllamaClient` enforces loopback-only HTTP endpoints.

The existing `vice/key_store.py` protects VICE's local 32-byte master key with Windows DPAPI. It is not a general API credential vault. A separate provider-credential threat model and storage design is required.

### 25.3 Internet capability boundary

The supplied UI has a separate Playwright Browser Workspace with a loopback pinned proxy, public-IP validation, a domain allowlist and explicit safe interaction rules. It is not currently integrated as a general live-search tool in normal conversational Chat/Voice. The standalone `BrowserWorkflowPlanner` Google-search path is not demonstrated as wired into the supplied UI request flow.

Therefore VICE has a constrained browser-workspace internet path, but the inspected normal conversational model path does not have general web-search/tool access. Provider inference and web search must be designed as separate capabilities, with retrieved web content treated as untrusted input.

### 25.4 Validation evidence at this checkpoint

- Fast Validation Run #492 (ID `50907573057`) passed both jobs on code commit `804abebed7ddb362f9392565a7ecd2acd352818d`: Python safety/action contracts and Sherpa real-model keyword/acoustic smoke.
- Current branch HEAD `84f07b32be9b1cc536504e8604da3b8a536d7c30` is a documentation-only descendant of that code commit. The source code has not changed in the documentation-audit commits.
- This does not establish a new comprehensive 13/13 validation run on the current branch HEAD, a local full test run, or physical HP Victus/Poco acceptance.

### 25.5 Phase 1 remaining work

Phase 1 remains **OPEN**. The source scan narrows the provider integration scope but is not an exhaustive call graph. Remaining exit work:
1. Build a complete import/reference and dynamic-registration graph for all modules, including UI workers, plugins, launchers, packaging and test discovery.
2. Reconcile configuration keys with every runtime consumer and optional dependency/feature gate.
3. Complete the active-path-to-test matrix, including failure, cancellation, recovery and privacy/egress branches.
4. Classify legacy/diagnostic UI and standalone planner paths using actual entry points and package/runtime references.
5. Reconcile all reset phase status and historical evidence against current source and exact CI commits.
6. Complete document classification, then establish the reset-only task tracker and consolidated decision register.
7. Review the hybrid/BYOK provider contract and data-egress threat model before any implementation.

**No application source code was changed during this audit update.**

## 26. Phase 1 continuation — preliminary configuration and test-path matrix (2026-12-22)

### 26.1 Configuration consumer scan

A preliminary text-level scan compared the keys in `config.example.json` against all 114 Python modules under `vice/`. It is a reference inventory, not yet a fully validated key-to-consumer matrix: a string occurrence may be a comment, schema/migration reference or indirect lookup rather than an active read.

The main observed ownership areas are:
- **Model/inference:** `ollama_base_url`, `model`, `fast_model`, `reasoning_model`, `request_timeout_seconds`, `num_ctx`, `system_prompt`, `response_mode` — `vice/ai.py`, `vice/model_router.py`, `vice/supplied_ui/vice_backend.py`, `vice/pairing_server.py`, `vice/pyside6_app.py`, legacy `main.py`.
- **Conversation/context:** `conversation_context_chars`, `conversation_summaries_enabled`, `semantic_memory_enabled` — `vice/supplied_ui/vice_backend.py`, `vice/conversation_context.py`, `vice/memory.py`, `vice/pairing_server.py`.
- **Voice/ASR/TTS:** capture bounds, silence/start timeouts, wake model, ASR engine/language/model size/device/compute type, voice profile/rate/volume/style and Piper ID — `vice/supplied_ui/voice_engine.py`, `vice/asr.py`, `vice/wakeword.py`, `vice/voice.py`, legacy UI paths.
- **Live session:** `live_mode_enabled`, idle/start/max timeouts, barge-in and uncertain-intent policy — config migration, supplied UI settings and live-session lifecycle.
- **Local data/security:** `search_roots`, `database_encryption_enabled` — file/document services, database routing and security settings.
- **Notifications/workflows:** `windows_notifications_enabled`, `workflow_scheduler_enabled`, `workflow_scheduler_paused`, `workflow_scheduler_background_enabled` — notification services, supplied UI and scheduler worker.
- **Legacy/compatibility consumers:** `vice/pyside6_app.py`, `vice/pyside6_v10.py` and `main.py` contain older settings/model references; they must be classified by actual entry point and packaging use before configuration keys are retired.

No provider/API-key config key exists in `config.example.json`. The existing DPAPI key store is for the local master key, not provider credentials. Before implementation, each config key must be assigned one owner, all consumers, default, migration behavior, validation, privacy impact and tests.

### 26.2 Relevant tests found for provider and adjacent execution paths

- Local model inventory and model selection: `test_ollama_model_inventory.py`, `test_model_router.py`, `test_conversation_acceptance.py`.
- Conversation context and summary behavior: `test_conversation_context.py`, `test_conversational_behavior.py`, `test_supplied_ui_conversation_routing.py`.
- Structured task planning and safety: `test_task_planner_extended.py`, `test_supplied_ui_action_plan.py`, `test_permission_policy.py`, `test_agent_verification.py`.
- Document inference and cancellation: `test_document_workspace_service.py`, `test_document_citations.py`.
- Android companion chat and authentication: `test_pairing_server.py`, including per-device chat isolation and response suppression after unpair.
- Memory: `test_context_memory_refinement.py`, `test_memory_edit.py`.
- Voice/Chat routing and lifecycle: `test_supplied_ui_voice_state.py`, `test_voice_lifecycle.py`, `test_voice_controller.py`, `test_asr.py`, `test_wakeword.py` and related microphone tests.

These tests establish useful existing coverage, but do not yet test provider-independent adapters, API-key lifecycle, cloud egress decisions, provider billing/usage behavior, cloud/local fallback, cross-provider structured-tool normalization or provider failure recovery. A dedicated test matrix is required before implementation.

### 26.3 Remaining limitation

The configuration scan is based on textual key references and targeted file reads. It does not yet prove every runtime consumer or dynamic configuration path. Complete the exact config-to-consumer map and map each active runtime branch to tests before closing Phase 1.
