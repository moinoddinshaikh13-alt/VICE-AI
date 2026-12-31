# VICE Balanced Live Mode — Architecture and Implementation Design

**Target branch:** `feature/vice-complete-refinement`  
**Status:** Multi-turn half-duplex source implementation is present. Regression coverage includes five consecutive turns, interruption-generation invalidation, TTS stop/stale-completion handling, and resume-after-TTS. Barge-in and physical hardware acceptance remain incomplete.  
**Operating principle:** Local-first, preserve existing voice, ASR, Ollama, TTS, task-planning, approval, and UI paths.

## 1. User-visible behaviour

Balanced Live Mode starts when the existing wake-word service confirms `HEY VICE` (the existing `VICE` phrase remains configured unless separately changed). VICE then opens a bounded conversation session:

- The user can speak successive turns without repeating the wake word.
- VICE retains the current conversation context and accepts natural follow-ups.
- Current implementation is half-duplex: VICE listens between spoken responses. User-triggered Stop Speech and Emergency Stop remain available; voice-triggered barge-in is not implemented.
- Speech that is not a plausible request to VICE does not invoke tools or desktop actions.
- Silence eventually closes the session and returns to standby wake-word detection.
- “Go to sleep, VICE” and the existing UI stop control close the session immediately.
- All audio remains in memory for processing; no continuous recording is persisted.

This is a best-effort command-intent filter, not speaker identification. It cannot guarantee that every background conversation is ignored. The safety boundary is that uncertain speech may be answered conversationally only when the session policy allows it, but it must never directly authorize an action.

## 2. Existing architecture to preserve

The branch already has the following components and contracts:

- `vice/wakeword.py`: opt-in Sherpa-ONNX KWS on CPU, with `VICE` and `HEY VICE`; Vosk compatibility fallback; one owned microphone stream and device-change recovery.
- `vice/voice.py`: bounded microphone capture, VAD/silence handling, ASR routing and Core Audio/PortAudio selection.
- `vice/asr.py` and `vice/qwen_asr_worker.py`: local ASR routing; Qwen3-ASR worker, then eligible local fallbacks under the existing policy.
- `vice/voice_lifecycle.py`: validated device/output lifecycle states. Extend carefully rather than replace it.
- `vice/supplied_ui/voice_engine.py` and existing UI/backend: current voice orchestration and user-visible controls.
- Existing Ollama streaming/cancellation in the backend, Piper/Windows TTS, task planner, PolicyBroker/approval checks, Windows Hello step-up authentication, and emergency stop.

Do not introduce a second microphone owner, duplicate ASR worker, hosted speech dependency, or a parallel PC-action executor. Do not load Qwen and Faster-Whisper simultaneously just to support live mode.

## 3. Proposed orchestration boundary

Add a small session coordinator at the existing voice orchestration layer (or a focused module imported by it), not inside the wake-word detector and not inside the UI widget.

Responsibilities:

1. Receive the existing confirmed wake event.
2. Acquire/transfer microphone ownership safely from standby KWS to active-session capture.
3. Run successive bounded VAD-delimited utterances using the existing capture and ASR APIs.
4. Track session state, inactivity deadline, cancellation token and turn generation ID.
5. Route accepted utterances into the existing conversation/backend path with the existing conversation ID and context.
6. Deliver response chunks to existing TTS/UI pathways.
7. Handle barge-in, session exit, endpoint changes, errors and cleanup.
8. Return microphone ownership to KWS only after active capture has stopped and released its stream.

The KWS service must not compete with active ASR capture for the same microphone. Use an explicit handoff/ownership contract and a single serialized transition. Never leave both streams open on the same endpoint.

## 4. Session state machine

Keep device lifecycle separate from conversation-session state. The session coordinator should own these states:

| State | Meaning | Allowed next states |
|---|---|---|
| `STANDBY` | KWS owns microphone; no full-sentence transcription | `ACTIVATING`, `ERROR` |
| `ACTIVATING` | KWS stopped/released; active capture being opened | `LISTENING`, `STANDBY`, `ERROR` |
| `LISTENING` | Waiting for one VAD-delimited user turn | `TRANSCRIBING`, `SLEEPING`, `ERROR` |
| `TRANSCRIBING` | One bounded utterance is being sent to selected local ASR | `INTENT_CHECK`, `LISTENING`, `ERROR` |
| `INTENT_CHECK` | Transcript classified as VICE-directed, unrelated, or uncertain | `THINKING`, `LISTENING`, `SLEEPING` |
| `THINKING` | Existing Ollama/backend conversation request is running | `SPEAKING`, `LISTENING`, `INTERRUPTED`, `SLEEPING`, `ERROR` |
| `SPEAKING` | TTS output is active; microphone remains half-duplex and does not monitor barge-in | `LISTENING`, `SLEEPING`, `ERROR` |
| `INTERRUPTED` | Current response/TTS cancelled; discard stale chunks by turn ID | `LISTENING`, `SLEEPING`, `ERROR` |
| `SLEEPING` | Close active capture and restore KWS ownership | `STANDBY`, `ERROR` |
| `ERROR` | Fail-safe cleanup and user-visible diagnostic | `STANDBY`, `ACTIVATING` |

All transitions must be serialized. Every active turn receives a monotonically increasing generation ID; callbacks from an older generation are ignored after interruption, timeout, endpoint change or session closure.

## 5. Balanced intent gate

Do not rely on an LLM alone to decide whether speech is a command. Use a cheap deterministic first stage and a bounded semantic second stage only when needed.

### Deterministic stage

- Reject empty, VAD-noise, extremely short and ASR-placeholder transcripts.
- Recognize explicit VICE address phrases and explicit session-control phrases.
- Recognize clear command/imperative patterns and direct questions.
- Treat obvious third-person narration and conversational statements as unrelated when confidence is high.
- Preserve short contextual follow-ups (e.g. “close it”, “do that”, “what about tomorrow?”) when a prior accepted turn establishes a referent.
- Never let transcript classification grant permission or skip PolicyBroker, Windows Hello, or other existing checks.

### Semantic stage

For ambiguous natural language, use the existing local Ollama model with a compact classification prompt and strict structured output:

- `DIRECT_REQUEST`: user appears to be asking VICE to answer or do something.
- `FOLLOW_UP`: context-dependent continuation of the active VICE exchange.
- `BACKGROUND`: likely unrelated speech; no response and no action.
- `UNCERTAIN`: do not execute tools; remain listening or provide a short neutral prompt only if repeated uncertainty warrants it.

The classifier must not produce an executable plan or tool arguments. Its only output is the category and a bounded confidence/reason code. The existing task planner remains responsible for planning, and the existing policy layer remains responsible for authorization.

### Privacy and false-activation controls

- No speaker diarization or cloud voice identity service is required for the first version.
- No audio or transcript history is persisted solely for intent classification.
- Maintain a short in-memory context window and clear it on sleep/timeout according to the existing conversation retention policy.
- Add a UI indicator while live capture is active and an immediate stop/mute control.
- If confidence is low, prefer no action over executing a desktop operation.

## 6. Barge-in and full-duplex behaviour

**Not implemented in the current integration.** Current Live Mode is half-duplex: capture ends before response playback, and speech during TTS does not interrupt it. Configuration validation now rejects `live_barge_in_enabled: true` so a manually edited config cannot imply unsupported functionality. Keep it false until the interruption path below is implemented and physically tested. True full duplex is not assumed. The future implementation should use half-duplex audio ownership with a separately validated interruption monitor:

1. While TTS speaks, monitor microphone frames using a lightweight VAD path.
2. Require sustained near-end speech evidence (not a single noisy frame) before interrupting.
3. On barge-in, cancel TTS playback and set the current response cancellation event.
4. Close the active Ollama streaming response using the existing cancellation contract.
5. Increment the turn generation ID so late callbacks cannot append speech or UI text.
6. Capture the interrupting utterance and resume the normal ASR/intent path.
7. Add echo-resistant thresholds and a short post-TTS tail; do not treat VICE's own speaker output as user speech.

If the selected audio backend cannot safely capture during TTS, first stop TTS on a strong speech-start signal, then capture the user turn. Do not claim simultaneous two-way audio until loopback/echo testing proves it.

## 7. Latency and resource policy

- Standby: Sherpa KWS CPU only; no full-sentence ASR.
- Active turn: use the existing configured ASR route and worker policy.
- Keep the Qwen worker persistent where current policy permits; preserve current VRAM admission threshold, startup timeout, inference timeout and cooldown.
- Do not eagerly preload a second large recognizer.
- Stream Ollama text through existing callbacks; TTS should speak sentence-sized chunks when the existing TTS API supports safe incremental playback.
- Measure wake-to-listening, end-of-speech-to-first-text, end-of-speech-to-first-audio, total turn latency, CPU/RAM/VRAM and model residency.
- Provide a responsive non-voice UI while ASR/LLM/TTS work runs off the Qt UI thread.

## 8. Session defaults (configurable)

Initial conservative defaults for a first implementation; validate on the HP Victus before tuning:

| Setting | Initial value | Purpose |
|---|---:|---|
| `live_mode_enabled` | `false` | Opt-in until acceptance passes |
| `live_session_idle_seconds` | 25 s | Return to standby after silence |
| `live_turn_start_timeout_seconds` | 8 s | Avoid indefinite waits |
| `live_turn_max_seconds` | 30 s | Reuse bounded capture safety |
| `live_barge_in_enabled` | `false` | Keep interruption disabled until implemented and accepted |
| `live_intent_uncertain_policy` | `ignore` | Fail closed for ambiguous speech |
| `live_show_listening_indicator` | `true` | Make microphone state visible |

These are starting defaults, not measured performance claims. Respect existing config validation and settings UI patterns; do not add duplicate settings if equivalent keys already exist.

## 9. Failure and recovery rules

- Endpoint change/removal: cancel active turn, release stream, resolve the configured endpoint using existing Core Audio logic, reopen only the selected endpoint; never silently switch to another microphone.
- ASR failure: use only the existing Auto fallback rules; surface a clear error if no eligible engine remains.
- Ollama unavailable: remain in session only if retry is bounded; otherwise return to listening with a concise diagnostic.
- TTS failure: show text response and return to listening.
- Timeout, explicit sleep, emergency stop or app shutdown: cancel ASR/LLM/TTS, release capture, clear transient buffers and restore KWS.
- Stale async callbacks: discard by session/turn generation ID.
- Any uncertain or malformed intent classification: no tool execution.

## 10. Implementation sequence

1. **Baseline and contracts:** inspect the complete current wakeword, capture, voice-engine, lifecycle, backend, TTS and UI paths plus their tests. Record exact branch SHA and current test results.
2. **Session coordinator:** add state transitions, generation IDs, timeout and deterministic cleanup with fake audio/clock tests. Do not yet alter ASR internals.
3. **KWS-to-session handoff:** serialize microphone ownership and prove exactly one stream is open; test start/stop, endpoint change, failed open and app shutdown.
4. **Multi-turn loop:** reuse existing bounded capture and ASR for each turn; preserve conversation ID/context; test multiple commands after one wake.
5. **Balanced intent gate:** deterministic classifier first, local semantic classifier for ambiguous cases; no tool execution from classifier output.
6. **Streaming response and barge-in:** wire existing Ollama cancellation and TTS stop support; test stale chunk suppression and echo-resistant interruption.
7. **UI/config integration:** visible Standby/Live Listening/Thinking/Speaking/Interrupted states, stop/sleep control, configurable idle timeout and opt-in toggle.
8. **Regression and performance:** run targeted unit tests, full fast validation, then comprehensive CI.
9. **Physical acceptance:** test on HP Victus with English/Hindi/Hinglish, quiet/noisy rooms, ordinary nearby conversation, speaker echo, headset changes, repeated turns, interruptions and long sessions. Keep Live Mode opt-in until accepted.

## 11. Required regression and acceptance tests

### Automated
- One wake event starts one session and transfers microphone ownership once.
- At least 5 consecutive turns work without another wake word.
- Background-like transcripts never reach the task planner/action executor.
- Follow-up references are preserved across accepted turns.
- Uncertain classifier output never triggers a tool.
- Explicit sleep and idle timeout return to standby.
- Five consecutive turns: verify one session generation can complete five request/response cycles without another wake phrase.
- Interruption generation: verify old callbacks cannot update state after a turn is interrupted, while the active session context remains available.
- TTS stop/replacement: verify stopping or replacing speech invalidates stale completion callbacks and emits one completion notification.
- TTS-to-listening handoff: verify a completed or manually stopped TTS response returns Live Mode to its listening handoff.
- Future voice barge-in: after echo-resistant detection is implemented, verify TTS and Ollama cancellation and stale-chunk suppression. Current build does not provide speech interruption during TTS.
- Device change/removal cancels the turn and safely recovers the selected endpoint.
- Failure in ASR, Ollama or TTS does not strand the microphone or session state.
- Emergency stop and app shutdown cancel all workers and release audio resources.
- Existing push-to-talk, dictation, wake-word and standard chat tests remain green.

### Physical acceptance
- Wake-word recognition: measure misses and false accepts separately for both existing phrases; do not claim a percentage without a repeatable test corpus and recorded trial counts.
- Live multi-turn: at least 20 consecutive turns in each test environment without repeated wake phrase.
- Background conversation: scripted nearby conversation produces no unintended actions; report false responses separately from false tool execution.
- Barge-in: interrupt VICE at different points in TTS; measure stop latency and verify no stale continuation.
- Latency: report median and p95, not a single best run.
- Resource use: verify model residency and no simultaneous large ASR model load.
- Confirm audio is not written to disk by the live-session path.

## 12. Non-goals for the first release

- Hosted realtime speech or cloud transcription.
- Speaker biometrics/voiceprint authentication.
- Removing existing wake phrases or changing their keyword model without acoustic evidence.
- Replacing Ollama, Qwen3-ASR, Faster-Whisper, Piper, task planner, PolicyBroker or Windows Hello.
- Claiming perfect background speech discrimination or true acoustic full duplex without target-device evidence.

## 13. Completion criteria

Balanced Live Mode is complete only when implementation, automated regression tests, fast and comprehensive CI, and HP Victus physical acceptance all pass. Until then it remains a design/implementation workstream and must not be marked complete in the master tracker.


## 14. VICE RESET decision D-001 — conversational turns inside an active session (2026-12-21)

The first-pass VICE RESET audit found that the deterministic intent gate only forwarded imperatives, questions and known follow-ups. Ordinary multi-word statements were classified as `BACKGROUND` and silently discarded, even after the user had explicitly activated Live Mode with the wake word.

For the first correction, an active wake-word session is treated as an explicit bounded conversation:
- Empty/very short noise-like input and explicit session-close phrases retain their existing handling.
- Clear commands, questions and contextual follow-ups retain their existing categories.
- Other substantive multi-word utterances are classified as `CONVERSATION` and passed through the same existing Chat/Voice broker path.
- This classification does **not** produce tool arguments, grant permission or bypass the task planner/PolicyBroker. Ordinary statements such as “I'm exhausted today” do not match the action-request gate and fall through to normal local conversation.
- A spoken imperative may still be treated as a command as it was before this change; existing target validation, approval and execution verification remain authoritative.

This intentionally favours natural interaction after an explicit wake event over silently ignoring every non-imperative statement. It may cause VICE to answer some nearby speech during the active session; the session remains bounded by its inactivity timeout and can be ended explicitly. The change does not claim speaker identification or perfect background-speech rejection.

### Automated regression coverage added
- A substantive statement is classified as `CONVERSATION`.
- A short noise-like utterance remains `BACKGROUND` and does not enter response state.
- A conversation statement enters the Live Session response state.
- The supplied UI dispatches a natural statement through the existing shared command path.
- The broker routes “I'm exhausted today” to ordinary conversation without invoking `NaturalLanguageTaskPlanner`.

### Validation status — updated 21 December 2026
Fast Validation Run #422 (ID `50838726348`) passed both jobs, including the complete Python regression suite/compilation and Sherpa real-model keyword/acoustic smoke. Comprehensive Validation Run #2185 (ID `50838750908`) passed 13/13 jobs on `7cb7b810b20494d008698ed69a5ff6da0ea38d3c`, including Windows clean-install/package smoke. This validates the automated code contracts on that code-bearing commit; physical HP Victus testing remains required.


## 15. VICE RESET decision D-002 — separate spoken and written presentation (2026-12-21)

The audit confirmed that voice requests used the same model response as Chat and that `build_voice_response()` mainly applies action/approval/diagnostic safety checks and text cleanup. It does not create a shorter spoken response. The UI streams generated text to the display, but TTS starts after the complete response is available.

The first presentation correction adds an explicit runtime output-surface marker:
- Chat caller supplies `VICE_OUTPUT_SURFACE: CHAT`.
- Voice caller supplies `VICE_OUTPUT_SURFACE: VOICE`.
- `OllamaManager._system_prompt()` appends a surface-specific presentation policy after the authoritative runtime facts.
- Voice defaults to one to three short spoken sentences for simple turns; complex or explicitly detailed requests retain needed explanation.
- Material caveats, uncertainty, approval requests and verified action outcomes must never be removed for brevity.
- Chat retains readable written formatting and sufficient detail.
- Quick/Auto/Think remains an inference/model-routing choice, not an output-surface setting.
- No second summarization model call or JSON mode was introduced, so the existing streaming path and first-token behaviour are preserved.

This is a prompt-level presentation change, not a claim that Piper/Windows TTS has become more expressive or that voice barge-in is implemented. Physical listening tests are still required to assess prosody, pacing and perceived naturalness.

### Research basis
Ollama's official Chat API documents streaming and structured output support. We chose a single-pass surface-specific system policy first to avoid an additional inference call and preserve incremental text streaming. Structured dual-output generation remains an alternative only if measured tests show that the one-pass approach is insufficient:
- https://github.com/ollama/ollama/blob/main/docs/api.md

### Automated regression coverage added
- Voice surface prompt contains concise spoken-response rules and preserves caveats.
- Chat surface prompt retains written formatting rules and does not receive voice-only instructions.
- Both UI callers set the correct surface marker.
- Conversational prompt guidance now requires semantic consistency with presentation adapted to the active surface.

### Validation status — updated 21 December 2026
Fast Validation Run #422 passed both jobs and Comprehensive Validation Run #2185 passed 13/13 jobs on the code-bearing commit `7cb7b810b20494d008698ed69a5ff6da0ea38d3c`. Automated tests and cross-platform/package CI passed; this does not establish voice naturalness, prosody or interruption on the HP Victus. Physical listening and latency measurements remain outstanding.


## 16. VICE RESET decision D-003 — expose the existing continuous-session preference

The audit found that continuous Live Mode is not the default and is not exposed by a visible UI setting:
- Config migration adds `live_mode_enabled: false` for installations without an explicit value.
- When false, a wake-word event runs one command and restarts the wake listener afterward.
- When true, one wake word begins the bounded Live Session, which listens for the next conversational turn after each response until idle timeout or explicit stop.

The correction should:
- Add a clear persisted “Continue conversation after one wake word” checkbox in Voice & Speech settings.
- Show a concise explanation of the local bounded session and its inactivity timeout.
- Preserve the existing config value; do not silently turn continuous microphone capture on for installations that have it disabled.
- When enabled, one wake phrase starts the Live Session; when disabled, one-shot wake behaviour remains.
- Expose the setting in runtime facts so VICE can explain its current mode accurately.
- Keep explicit stop, idle timeout, approval pause, Emergency Stop and microphone ownership semantics intact.
- Make short social turns (Hi, Hello, Thanks, Okay, Wow) eligible conversation turns while keeping empty/noise-like utterances ignored.
- Do not claim full-duplex barge-in; it remains unsupported.

This is a UI/integration correction to an existing opt-in capability, not a new audio engine. It should be validated with both setting states, persistence across restart and actual wake-word use on Windows.


### D-003 implementation record — 21 December 2026

Implemented on `vice-reset`:
- Voice & Speech settings now exposes “Continue conversation after one wake word”.
- The toggle persists `live_mode_enabled` with the existing config API and preserves the stored value; it does not silently change a user's opt-in preference.
- Enabling creates the bounded `BalancedLiveSession`; disabling an active session ends it and restores wake listening when appropriate.
- Runtime facts expose enabled/active state; the UI status and wake-word tooltip explain the inactivity timeout and that voice barge-in is not available yet.
- Short greetings/acknowledgements are accepted as conversation while short noise remains ignored.

Tests were added for state persistence, session timeout configuration, disabling an active session, save-failure rollback and short social turns. Fast validation is running; comprehensive validation and physical Windows acceptance are still required.


### D-003 implementation validation — updated 21 December 2026

The visible Live Conversation setting and short social-turn handling are implemented on `vice-reset`. Fast Validation Run #422 passed both jobs; Comprehensive Validation Run #2185 passed 13/13 jobs on code-bearing commit `7cb7b810b20494d008698ed69a5ff6da0ea38d3c`. The regression suite includes persistence, bounded timeout, disable-active-session, save-failure rollback, runtime facts and short social turns. Physical HP Victus validation is still required for actual wake handoff, repeated turns, timeout and microphone recovery. Voice-triggered barge-in remains unsupported.
