# Phase 2 and Phase 3 status

Last reviewed: 2026-12-06
Development snapshot: 0.85.0-dev
Canonical roadmap: [docs/VICE_MASTER_ROADMAP.md](VICE_MASTER_ROADMAP.md)
Voice setup and catalogue: [docs/VOICE_SETTINGS.md](VOICE_SETTINGS.md)
Target-device procedure: [docs/PHASE2_3_ACCEPTANCE.md](PHASE2_3_ACCEPTANCE.md)

## Phase 2 — Conversational intelligence

**Status: PARTIAL — CI PASSED; DEVICE ACCEPTANCE PENDING**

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

## Phase 3 — Voice-first experience

**Status: PARTIAL — SOURCE FOUNDATIONS; DEVICE ACCEPTANCE PENDING**

Implemented in source with automated coverage:
- Faster-Whisper preferred push-to-talk with variable-length adaptive RMS VAD, Vosk fallback recognition and opt-in Vosk wake-word listener. The wake-word UI reports ACTIVE only after the audio stream opens.
- Local queued TTS, Stop Speech and speech-completion handling.
- Piper-first voice manager with Windows TTS fallback.
- Voice discovery, preview, selection and persisted engine/voice/speed/style preferences.
- English US/UK and Hindi, Malayalam, Marathi and Telugu profile foundations.
- Voice setup/readiness checks and tests for Faster-Whisper selection, missing packages, incomplete Vosk model files, wake-word partial results, fallback, preference handling, VAD start/silence/max-duration behavior and typo-tolerant app-command resolution.

Still required:
- Run `setup_voice_model.bat` on the target Windows laptop; verify the Faster-Whisper model's first-use download and Vosk wake-word model installation.
- Verify CUDA inference and CPU fallback on the target RTX 4050; measure real microphone accuracy and latency.
- Verify real microphone permissions, selected voices, audio output and Windows TTS fallback.
- Verify “open notepad”, “open settings”, “open VICE settings” and “open recycle bin” on the target PC. Plain “open settings” now means Windows Settings; the explicit “open VICE settings” phrase opens VICE's internal settings drawer.
- Test wake-word false triggers/accuracy, adaptive VAD start/end detection, speech interruption, barge-in, device disconnect/reconnect and recovery. Test common spelling/transcription errors and partially recognized application names.
- Validate multilingual recognition and mixed-language behavior.
- Faster-Whisper push-to-talk adapter is implemented; continuous streaming STT, streaming turn-taking and barge-in remain future work.

## CI evidence

The latest previously verified full matrix [run #883](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47676528537) passed 13/13 jobs on the preceding commit. The current application/test HEAD `efef62fae1b00b7aec8608af931fa1bccb1d6d51` is awaiting validation in runs [#898](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47678095919) and [#899](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/47678102680). This validates the automated runner matrix when complete, not the user's local model quality or physical audio devices.

## Acceptance rule

Do not mark either phase complete until the automated verification script and all applicable live-device checks in `docs/PHASE2_3_ACCEPTANCE.md` pass. Record unavailable voices or unsupported hardware honestly; do not count a source-level implementation as a successful hardware test.
