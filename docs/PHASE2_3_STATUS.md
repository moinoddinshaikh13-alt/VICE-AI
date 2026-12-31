# Phase 2 and Phase 3 status

Last reviewed: 2026-12-23
Development snapshot: 0.85.0-dev
Canonical roadmap: [docs/VICE_MASTER_ROADMAP.md](VICE_MASTER_ROADMAP.md)
Voice setup and catalogue: [docs/VOICE_SETTINGS.md](VOICE_SETTINGS.md)
Target-device procedure: [docs/PHASE2_3_ACCEPTANCE.md](PHASE2_3_ACCEPTANCE.md)

## Phase 2 — Conversational intelligence

**Status: IMPLEMENTATION COMPLETE — TESTING / ACCEPTANCE PENDING**

The repository implementation and automated validation scope for Phase 2 are complete for this development milestone. This is an implementation milestone, not a claim of fully tested or production-accepted behavior.

Completed on `feature/phase2-conversation-quality`:
- Conversation continuity and active-chat routing foundations, including conversation-ID-scoped context and summary isolation.
- Production prompt and Chat/Voice response-surface policies, bounded context handling and response-quality diagnostics.
- Hinglish transliteration foundations and focused regression coverage.
- Read-only local conversation evaluation harness for controlled model comparison; it does not download models or mutate runtime configuration.
- Approved model selection preserved: `qwen3.5:4b` default and `qwen3:4b-instruct-2507-q4_K_M` fallback.
- Final-head hosted CI passed: fast validation #973 (2/2 jobs) and full validation #2261 (13/13 jobs) on commit `8057cce3da1e6ad6a1bd709c1ecf7eac2e6e6c5a`.

Testing / acceptance still pending:
- Run and manually review the default and fallback model evaluations on the user's local Ollama installation.
- Verify conversation isolation, restart persistence, model behavior and response quality on the target Windows PC.
- Complete actual microphone, Hinglish ASR, TTS, headset reconnect and model/ASR coexistence checks.
- Record results and close any reproducible defects with regression tests.

**Phase 2 implementation is marked complete. Its testing and final acceptance remain pending; do not report those tests as passed.**

Implemented in source with automated coverage:
- Local Ollama streamed chat.
- Quick / Auto / Think response-mode routing and fast/reasoning model selection.
- Safe fallback when optional models are not installed; no silent model downloads.
- Bounded, chronology-preserving recent conversation context.
- Tests for routing, context trimming, streaming and ordinary conversation/action separation.
- Optional incremental local-model long-conversation summaries with chronology preservation, recent messages kept verbatim and `/summary` on/off/status/show/clear controls. The summary cache is process-local and regenerated after restart.

Still required:
- Run the acceptance procedure with the actual Ollama models installed on the HP Victus.
- Measure first-token latency and answer quality in Quick, Auto and Think modes.
- Validate GPU/VRAM behavior, model fallback, malformed/partial outputs and difficult follow-ups.
- Validate summary quality/latency with the user's local model and complete adversarial prompt-injection testing across chat, documents, web pages and task plans. Durable/user-editable summary storage remains open.

## Phase 3 — Quick / Think / Auto

**Next phase — not started in this Phase 2 workstream.**

The canonical ten-phase roadmap defines Phase 3 as Quick / Think / Auto. The older voice-first material below is retained as a legacy Phase 2/3 execution note and must not be treated as the canonical Phase 3 scope. Use `docs/VICE_MASTER_ROADMAP.md` for the canonical phase order.

### Legacy voice-first execution note (separate acceptance workstream)

**Status: SOURCE FOUNDATIONS; DEVICE ACCEPTANCE PENDING**

Implemented in source with automated coverage:
- Push-to-talk and DICTATE use the shared local ASR router: Auto prefers Qwen3-ASR when its isolated Python 3.12 environment/model are installed; Faster-Whisper remains the multilingual fallback with cached model loading and CUDA-to-CPU fallback. Parakeet TDT v3 is integrated for its supported European languages, but Windows Auto skips it pending target-device decode acceptance.
- Sherpa-ONNX open-vocabulary keyword spotting is the primary wake-word engine; Vosk is a compatibility fallback. The wake-word UI reports ACTIVE only after the audio stream opens.
- Windows default capture now queries IMMDeviceEnumerator.GetDefaultAudioEndpoint (eConsole, then eCommunications), maps the IMMDevice endpoint ID to WASAPI via PaWasapi_GetIMMDevice when available, and uses a fail-closed unique-name fallback only for older PortAudio builds.
- Wake-word and push-to-talk share the same microphone resolver. Push-to-talk registers for Core Audio endpoint changes and reopens capture if the Windows default changes during recording.
- Local queued TTS, Stop Speech and speech-completion handling.
- Piper-first voice manager with Windows TTS fallback.
- Voice discovery, preview, selection and persisted engine/voice/speed/style preferences.
- English US/UK and Hindi, Malayalam, Marathi and Telugu profile foundations.
- Voice setup/readiness checks cover Sherpa model setup, Vosk compatibility model layout, endpoint identity, default-device selection, endpoint-change recovery, wake-word partial results, VAD boundaries and fallback behavior.
- The current DICTATE action copies the selected local recognizer's transcript verbatim to the clipboard. Global hotkey dictation, focused-app context, cleanup/formatting and automatic text insertion remain incomplete.

Still required:
- Run `setup_voice_model.bat` on the target Windows laptop; verify the Faster-Whisper model's first-use download, Sherpa KWS model installation and Vosk wake-word compatibility model. Then opt in to `setup_asr_models.bat` and verify Qwen's isolated Python 3.12 environment/model and the pinned Parakeet model cache.
- Verify CUDA inference and CPU fallback on the target RTX 4050; measure real microphone accuracy and latency.
- Verify real microphone permissions, selected voices, audio output and Windows TTS fallback.
- Verify “open notepad”, “open settings”, “open VICE settings” and “open recycle bin” on the target PC. Plain “open settings” now means Windows Settings; the explicit “open VICE settings” phrase opens VICE's internal settings drawer.
- Test Sherpa wake-word false triggers/accuracy, Silero VAD start/end detection and RMS fallback, speech interruption, barge-in, default microphone switching, selected-device disconnect/reconnect and recovery. Test common spelling/transcription errors and partially recognized application names.
- Compare Qwen3-ASR, Parakeet and Faster-Whisper on the same English, Hindi and Hinglish recordings; record reference transcripts, WER/CER, code-switch preservation, latency, peak RAM/VRAM and Ollama coexistence. Verify Qwen CPU fallback when VRAM headroom is insufficient.
- Explicitly test Parakeet on Windows with a known English sample. Do not enable Windows Auto routing until it returns a correct non-empty transcript consistently.

## CI evidence

The latest verified full PR matrix is [run #1359](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/48547371827) on source HEAD `b018feca`; all 13 jobs passed. Linux and Windows Python 3.11–3.14 regression suites passed 687 tests each, the Windows 3.14 core compatibility job passed, Android debug build and both dependency audits/SBOMs passed, and the clean Windows install/package smoke passed 687 tests. This validates automated source, packaging and CI behavior; microphone/wake-word, GUI, physical Android and independent security acceptance remain separate gates.
## Acceptance rule

Do not mark either phase complete until the automated verification script and all applicable live-device checks in `docs/PHASE2_3_ACCEPTANCE.md` pass. Record unavailable voices or unsupported hardware honestly; do not count a source-level implementation as a successful hardware test.
