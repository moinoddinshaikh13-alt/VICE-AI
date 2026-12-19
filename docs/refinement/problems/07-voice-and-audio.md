# Category 07 — Voice and Audio

**Status:** SOURCE IMPLEMENTATION COMPLETE — Tier 1 fast CI passed; Tier 2 comprehensive milestone validation pending; hardware/benchmark acceptance pending  
**Priority range:** P0–P2  
**Problem IDs:** VOICE-001…VOICE-010

## Desired experience

Voice should behave like a reliable conversational interface to the same VICE assistant, not a separate command engine. Listening, transcription, interruption, speaking and recovery states must be observable and truthful.

## VOICE-001 — Single shared audio ownership
**Priority:** P0 · **Status:** RECORDED

**Expected:** Maintain one authoritative Windows audio capture owner using the existing Core Audio endpoint resolution. Avoid competing microphone streams.

**Acceptance:** Device enumeration and stream ownership tests; no duplicate capture.

## VOICE-002 — Wake-word reliability and recovery
**Priority:** P1 · **Status:** RECORDED

**Expected:** Wake-word start/stop/restart is repeatable; button state matches actual listener and stream state; failures recover without restarting VICE where safe.

**Acceptance:** Repeated toggle, crash, device removal, permission and resume tests.

## VOICE-003 — Windows Core Audio endpoint changes
**Priority:** P0 · **Status:** RECORDED

**Expected:** Detect default endpoint identity changes, map endpoint to capture device, reopen stream on headset removal/change, and use same resolver for push-to-talk.

**Acceptance:** Windows device switch/unplug/replug hardware acceptance.

## VOICE-004 — Push-to-talk and wake-word parity
**Priority:** P1 · **Status:** RECORDED

**Expected:** Both use the same endpoint identity and shared conversation/action pipeline. Clearly show capture start, active capture, transcription and failure.

**Acceptance:** Same spoken and typed request leads to equivalent intent and policy.

## VOICE-005 — ASR accuracy and language coverage
**Priority:** P1 · **Status:** RECORDED

**Expected:** Benchmark configured ASR providers on English, Hindi, Hinglish, accents, noise and technical vocabulary. Preserve timestamps where needed. Do not claim a provider is installed/ready without checking.

**Acceptance:** Reproducible benchmark corpus, WER/CER and latency; hardware acceptance on the target laptop.

## VOICE-006 — TTS and interruption
**Priority:** P1 · **Status:** RECORDED

**Expected:** Natural speech output; Stop Speech interrupts promptly; no overlapping TTS workers; text remains available if speech fails.

**Acceptance:** Interrupt, rapid send, audio device change and TTS failure tests.

## VOICE-007 — Voice conversation continuity
**Priority:** P1 · **Status:** RECORDED

**Expected:** Voice and Chat share the same conversation identity, context, clarification state, memory rules and action outcomes.

**Acceptance:** Cross-modal multi-turn tests.

## VOICE-008 — Honest listening indicators and privacy
**Priority:** P0 · **Status:** RECORDED

**Expected:** UI clearly distinguishes wake-word enabled, listener alive, microphone stream open, audio frames arriving and push-to-talk active. No false “listening” claim.

**Acceptance:** Capability-state tests for all transitions and shutdown.

## VOICE-009 — Resource and latency management
**Priority:** P2 · **Status:** RECORDED

**Expected:** Measure CPU/GPU/VRAM and latency before changing models or loading strategies. Respect user's installed model and disk constraints; no automatic large model downloads.

**Acceptance:** Target laptop benchmark with exact model/version/config recorded.

## VOICE-010 — Wake-word stream recovery handles audio-buffer errors consistently
**Priority:** P1 · **Status:** RECORDED

**Problem:** During the 17 December 2026 test, the wake-word listener repeatedly logged “reconnecting: a bytes-like object is required”, sometimes followed immediately by “Wake-word listener ready”, then reported that the microphone could not be reopened after three recovery attempts.

**Expected:** Trace the exact exception source and expected buffer type through capture, conversion and wake-word inference. Correct the type mismatch at the boundary; make listener/stream state transitions atomic and truthful; ensure a ready state is emitted only after a valid stream is open and frames are flowing. Bound retries, avoid duplicate/misleading notifications, and recover without restarting VICE where safe. Keep microphone endpoint identity handling intact.

**Acceptance:** Unit tests for accepted buffer types and malformed frames; simulated device removal/re-addition; repeated recovery; three failed attempts; state/notification idempotency; Windows Core Audio hardware test.


## Source reconciliation — 2026-12-20

The IDs below were checked against the active refinement branch, current callers and regression tests. "Implemented in source" is not a claim of physical-device acceptance.

| ID | Reconciled status | Source and test evidence | Remaining acceptance |
|---|---|---|---|
| VOICE-001 | Implemented in source | `vice/microphone_capture.py` provides one exclusive capture owner for wake word, voice push-to-talk and chat dictation. `tests/test_microphone_capture.py` and `tests/test_microphone_handoff_contract.py` cover exclusivity, cancellation and handoff. | Windows multi-device/long-session test. |
| VOICE-002 | Implemented in source | `vice/wakeword.py` reserves start atomically, has bounded recovery and terminal states; UI re-enables the wake control when its worker finishes. Covered by `tests/test_wakeword.py`, `tests/test_microphone_handoff_contract.py` and `tests/test_supplied_ui_voice_state.py`. | Repeated real headset removal/re-addition and sleep/resume on Windows. |
| VOICE-003 | Implemented in source | `vice/core_audio.py` resolves IMMDevice capture endpoint identity, maps exact WASAPI IMMDevice IDs through PortAudio where available, and registers device notifications. Wake word and push-to-talk both call `resolve_input_device`. Covered by `tests/test_core_audio.py`, `tests/test_voice.py` and `tests/test_wakeword.py`. | Physical Windows endpoint switch/unplug/replug acceptance. |
| VOICE-004 | Implemented in source | Push-to-talk and wake-word handoff use the same capture coordinator and Core Audio resolver; recognized voice requests enter the existing supplied-UI broker/conversation route. Covered by `tests/test_microphone_handoff_contract.py` and `tests/test_supplied_ui_conversation_routing.py`. | Target-device spoken-vs-typed intent/policy comparison. |
| VOICE-005 | Partially implemented | Local Qwen3-ASR, Faster-Whisper and Parakeet routing includes explicit language capability checks and fallback. `scripts/voice_acceptance.py` records environment/readiness, latency, RTF and optional WER/CER from reference text; metric tests include Hindi/Unicode. Covered by `tests/test_asr.py`, `tests/test_voice.py` and `tests/test_voice_acceptance.py`. | A fixed reproducible reference corpus and measured English/Hindi/Hinglish/noise/accent results on the HP Victus are not present; do not claim ASR accuracy acceptance. |
| VOICE-006 | Implemented in source | One queued `SpeechController` worker serializes Piper/Windows TTS; Stop Speech uses a queue barrier; utterance-scoped callbacks and UI generation tokens suppress stale completion. Covered by `tests/test_voice_controller.py`, `tests/test_voice.py` and `tests/test_supplied_ui_voice_state.py`. | Physical playback/interrupt latency and audio-device-change acceptance. |
| VOICE-007 | Implemented in source | Typed chat and recognized voice requests enter the same `WindowsActionBroker.process_request()` and conversation context; voice is not an independent action engine. Covered by `tests/test_supplied_ui_conversation_routing.py` and cross-modal broker contracts. | Multi-turn quality acceptance with the user's installed local model. |
| VOICE-008 | Implemented in source; state visibility strengthened in this batch | Wake-word health reports worker/listener state, stream-open state, frame count and last-frame time. Push-to-talk now distinguishes stream-open from first-valid-frame arrival; the UI stays visually idle until that first frame. Covered by wake-word lifecycle and supplied-UI voice-state tests. | Verify labels and transitions on the actual Windows desktop/headset. |
| VOICE-009 | Partially implemented | ASR benchmark tooling records platform/Python/device, readiness, environment snapshots, per-engine latency and RTF. Model lookup is local-cache-only; no implicit Faster-Whisper download or automatic large model replacement. | No measured CPU/GPU/VRAM/latency baseline for the HP Victus is recorded; no model/load-strategy change is authorized by this audit. |
| VOICE-010 | Implemented in source; PCM boundary hardened in this batch | Wake-word input is normalized to bytes at the capture/inference boundary, with complete 16-bit frame validation, bounded retries, atomic readiness only after a valid frame and idempotent reconnect UI messaging. Covered by `tests/test_wakeword.py`, including bytes/bytearray/memoryview/array/custom buffers and malformed frames. | Physical microphone recovery and endpoint-change acceptance on Windows. |

### Category 07 closeout rule

Source reconciliation is complete, but Category 07 is not closed until the category-level commit passes the complete fast Python suite on its exact SHA. The comprehensive Windows/Python/Android/dependency/package matrix and HP Victus audio acceptance remain separate milestone gates. No live microphone capture, model download or user configuration change was performed by this source audit.


## Category 07 source and Tier 1 closeout — 2026-12-20

The Category 07 implementation batch is committed as `e216787e51ec17023f7b655f7cd1ee0e4ae858ac` on `feature/vice-complete-refinement`. GitHub Actions fast validation Run #30 passed on that exact SHA: 1,528 tests passed, 13 skipped, and Python compilation passed. Evidence: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50532793858

This closes Category 07 for source implementation and Tier 1 validation. It does not close VOICE-005/009 measurement acceptance or physical Windows audio acceptance. The comprehensive 13-job validation is being triggered as a separate milestone run; its result will be recorded independently.
