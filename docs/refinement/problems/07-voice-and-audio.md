# Category 07 — Voice and Audio

**Status:** RECORDED / AUDIT REQUIRED  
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
