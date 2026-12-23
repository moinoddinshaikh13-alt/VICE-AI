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

### Phase 4 reliability follow-up — 2026-12-23

The VICE Reset Phase 4 audit rechecked the wake-word, microphone, Core Audio,
VAD, ASR language-routing, transliteration and TTS paths before changing code.
Most of the core lifecycle and endpoint-recovery contracts were already
implemented and covered by the existing regression suite. Two additional
source defects were confirmed and corrected:

| Finding | Correction | Regression evidence |
|---|---|---|
| Channel negotiation used the device's default sample rate even after capture had selected another rate. A device could accept stereo at 48 kHz but reject stereo at 16 kHz, causing stream-open failure on an otherwise usable microphone. | Select stereo/mono using the exact sample rate that will be passed to PortAudio. Applied to push-to-talk and wake-word capture. | `test_channel_selection_uses_the_actual_capture_sample_rate` |
| Silero VAD initialization failures fell back to RMS, but a native VAD error during active frame processing escaped and aborted the voice turn. | Convert detector-processing failures into the existing VAD-unavailable path so adaptive RMS can continue. Microphone read/device errors remain visible and are not swallowed. | `test_silero_runtime_processing_failure_falls_back_to_adaptive_rms` |
| Hinglish code-switch routing needed an explicit regression case. | Verify Qwen Auto keeps a mixed Hindi/English transcript and does not route Hindi to Parakeet; verify the Romanization layer preserves English tokens. | `test_auto_preserves_mixed_hinglish_transcript_from_qwen`, `test_preserves_code_switched_hinglish_sentence` |
| The ASR acceptance harness recorded at hard-coded 16 kHz mono with `sounddevice.rec`, bypassing the production device-rate/channel negotiation and resampling path. | Record through the production sample-rate/channel helpers, mono conversion/resampler, exclusive capture ownership and Core Audio device-change monitor. | `test_recording_uses_production_rate_channel_and_resampling_negotiation` |

### Wake-word sensitivity and acknowledgement follow-up — 2026-12-23

The repeated low wake-word hit rate prompted a focused model and handoff correction:

- The dedicated English GigaSpeech Zipformer KWS candidate was tested against generated `HEY VICE` samples but failed to detect the phrase across the tested score/threshold settings. It was rejected as the default; the existing Chinese-English Zipformer model remains selected because its English phone lexicon gives explicit phoneme coverage for `VICE`.
- Wake phrases are regenerated with the model's `phone+ppinyin` lexicon. Phrase-specific boosting and thresholds are applied: `VICE` uses score 2.0 / threshold 0.15; `HEY VICE` uses score 2.0 / threshold 0.12. The lower-latency chunk-8 int8 encoder/joiner assets are selected; Sherpa documents approximately 160 ms chunk-8 model latency versus 320 ms for chunk-16, with a potential accuracy trade-off. Lower thresholds improve recall but require false-activation checks; target-device measurements remain mandatory.
- The real-model acoustic smoke uses the multilingual model's official English samples as a positive control before evaluating generated `HEY VICE` audio against near-sounding negative words.
- A first-use greeting and a non-repeating pool of short acknowledgements are played after wake detection. VICE waits for TTS completion before opening the follow-up microphone, preventing its own acknowledgement from being transcribed as the user's command. A bounded timeout prevents a failed TTS engine from blocking the microphone handoff.

The conversational ASR model selection is unchanged. The previous GigaSpeech candidate is retained only as a tested alternative and is not the active wake model. Acoustic performance with the user's Indian-English pronunciation, microphone gain, room noise and headset must still be measured on the HP Victus before claiming Alexa-equivalent reliability or latency.

### Rechecked components retained without unnecessary rewrites

- Sherpa-ONNX CPU keyword spotting, exact configured phrase filtering, transient
  result handling and bounded stream recovery.
- Exclusive microphone ownership and Core Audio endpoint identity mapping,
  including endpoint-change notifications and WASAPI mapping.
- Shared capture path for wake word and push-to-talk, native-rate capture,
  mono conversion and 16 kHz resampling.
- Silero VAD with adaptive RMS fallback, bounded utterance capture and
  first-valid-frame listening indicators.
- Qwen3-ASR-first Auto routing, language capability checks, Qwen worker
  lifecycle/timeouts and Faster-Whisper fallback; Parakeet remains language
  gated and disabled in Windows Auto pending its Windows decode acceptance.
- Single-worker queued TTS, utterance-scoped completion callbacks and Stop
  Speech queue barriers.

### Acceptance boundaries

The source fixes and regression tests do not prove acoustic accuracy on the
HP Victus. Standalone `VICE` / `HEY VICE` miss/false-activation rates,
Bluetooth/headset switching, sleep/resume, real Hinglish and multilingual WER/CER,
TTS interruption latency, and Ollama/Qwen-ASR GPU coexistence still require
the target-device acceptance run. Hosted CI's Sherpa sample smoke is not a
substitute for those measurements. Phase 4 must not be marked fully accepted
until Fast validation and the final Comprehensive validation pass, with
hardware-only checks clearly left pending.

## Category 07 closeout rule

Source reconciliation is complete, but Category 07 is not closed until the category-level commit passes the complete fast Python suite on its exact SHA. The comprehensive Windows/Python/Android/dependency/package matrix and HP Victus audio acceptance remain separate milestone gates. No live microphone capture, model download or user configuration change was performed by this source audit.


## Category 07 source and Tier 1 closeout — 2026-12-20

The Category 07 implementation batch is committed as `e216787e51ec17023f7b655f7cd1ee0e4ae858ac` on `feature/vice-complete-refinement`. GitHub Actions fast validation Run #30 passed on that exact SHA: 1,528 tests passed, 13 skipped, and Python compilation passed. Evidence: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50532793858

This closes Category 07 for source implementation and Tier 1 validation. It does not close VOICE-005/009 measurement acceptance or physical Windows audio acceptance. The comprehensive 13-job validation is being triggered as a separate milestone run; its result will be recorded independently.


### Wake-word model reliability escalation — 2026-12-23

The user reported that the listener misses roughly four out of five real `Hey VICE`
attempts and previously reported that detection can stop after several minutes
until VICE is restarted. Prior target-device notes recorded audible microphone
signal levels around 50–80%, so low input level alone is not established as the
cause. The current Sherpa real-model test can skip its custom `Hey VICE` positive
case when the synthetic positive control is not recognized. That skip is
inconclusive and must never be counted as a successful custom-phrase acceptance.

A second, optional detector path has therefore been added:

- Picovoice Porcupine can load a custom Windows `Hey VICE` `.ppn` model and
  process the same exclusive Core Audio microphone stream on-device.
- Auto mode selects Porcupine only when its optional runtime, local custom model
  and AccessKey from the isolated ServiceCredentialVault Windows Credential
  Manager namespace are all present. If Porcupine cannot initialize in auto
  mode, Sherpa remains the fallback.
- Porcupine's native frame length is used for capture batching rather than the
  Sherpa 80 ms frame. The model's actual latency and recall still require
  HP Victus measurements.
- `scripts/setup_porcupine_wakeword.py` generates the custom model. The one-time
  training request sends only the phrase text `Hey VICE` to Picovoice; this
  script does not collect or upload microphone audio. Runtime inference is
  performed locally. The AccessKey must remain outside source/config files.
- The offline wake acceptance script supports `--engine auto|sherpa|porcupine`
  and reports per-attempt RMS, peak and clipping metrics.
- `scripts/wakeword_live_acceptance.py` exercises the production listener on the
  actual microphone, estimates voice-onset-to-wake latency, measures positive
  recall and negative false activations, and provides a long-session soak that
  fails on frame stalls or unexpected wake triggers. It stores no PCM audio.
- The spoken acknowledgement pool was expanded. The first activation after
  application startup uses the initial greeting; later activations choose from
  short varied phrases without immediately repeating the previous one. The
  existing TTS-before-microphone handoff remains in place to avoid echo.

The Porcupine path is opt-in and not considered active until the AccessKey
is stored in Windows Credential Manager and the Windows `.ppn` model is
generated. The one-time training request sends phrase text only; runtime audio
inference is local. AccessKey authentication may have vendor connectivity or
usage requirements, so full offline startup is not assumed. No Alexa-equivalent
accuracy claim is made. Required physical acceptance remains 30 or more positive `Hey VICE`
attempts, negative/near-word controls, end-of-phrase-to-activation latency,
signal quality, long-session continuity, and microphone endpoint-change tests
on the HP Victus. The previous Sherpa synthetic-positive skip remains a visible
limitation of the Sherpa fallback and is not silently converted to a pass.


### Hosted validation result — 2026-12-23

- Fast validation [#1118](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51328088695) passed: **2,110 tests passed, 19 skipped**, compile check passed, and read-only AST/config/process audit passed.
- Comprehensive validation [#2284](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51328609740) passed **13/13 jobs** on commit `8294985e51e808f5505d24f0abf0f22308f5c0ac`. This includes Linux Python 3.11–3.14, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL coverage, Windows Python 3.14 compatibility, Android companion assembleDebug, Linux and Windows dependency audit/SBOM, and the disposable Windows clean-install/package smoke. The clean-install job also installed the optional voice requirements, including the pinned Porcupine runtime.
- The hosted Sherpa acoustic smoke still does not prove the custom `Hey VICE` positive. Its synthetic positive control is skipped when eSpeak NG cannot generate a usable positive sample. This remains a documented limitation of the Sherpa fallback, not a passing accuracy result.
- The optional Porcupine adapter, credential storage, setup script, live acceptance tooling and acknowledgement changes are covered by source regression tests and the Comprehensive package checks. They are not yet measured acoustically on the user's HP Victus.

Hosted CI is complete for this source milestone. The release gate for wake-word quality remains the target-device run of `scripts/wakeword_live_acceptance.py` with at least 30 positive and 30 negative trials, followed by the ten-minute soak and microphone/headset endpoint-switch tests. No Alexa-equivalent claim is made until those measurements pass.
