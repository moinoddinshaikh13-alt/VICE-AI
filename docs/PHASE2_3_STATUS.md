# Phase 2 and Phase 3 status

Last reviewed: 2026-12-02
Development snapshot: 0.85.0-dev
Canonical roadmap: [docs/VICE_MASTER_ROADMAP.md](VICE_MASTER_ROADMAP.md)
Voice setup and catalogue: [docs/VOICE_SETTINGS.md](VOICE_SETTINGS.md)
Target-device procedure: [docs/PHASE2_3_ACCEPTANCE.md](PHASE2_3_ACCEPTANCE.md)

## Phase 2 — Conversational intelligence

<badge>PARTIAL — CI PASS, DEVICE ACCEPTANCE PENDING</badge>

Implemented in source with automated coverage:
- Local Ollama streamed chat.
- Quick / Auto / Think response-mode routing and fast/reasoning model selection.
- Safe fallback when optional models are not installed; no silent model downloads.
- Bounded, chronology-preserving recent conversation context.
- Tests for routing, context trimming, streaming and ordinary conversation/action separation.

Still required:
- Run the acceptance procedure with the actual Ollama models installed on the HP Victus.
- Measure first-token latency and answer quality in Quick, Auto and Think modes.
- Validate GPU/VRAM behavior, model fallback, malformed/partial outputs and difficult follow-ups.
- Add user-controlled long-conversation summaries and complete adversarial prompt-injection testing.

## Phase 3 — Voice-first experience

<badge>PARTIAL — SOURCE FOUNDATIONS, DEVICE ACCEPTANCE PENDING</badge>

Implemented in source with automated coverage:
- Vosk push-to-talk and opt-in wake-word listener foundations.
- Local queued TTS, Stop Speech and speech-completion handling.
- Piper-first voice manager with Windows TTS fallback.
- Voice discovery, preview, selection and persisted engine/voice/speed/style preferences.
- English US/UK and Hindi, Malayalam, Marathi and Telugu profile foundations.
- Voice setup/readiness checks and tests for missing packages, incomplete Vosk model files, fallback and preference handling.

Still required:
- Run `setup_voice_model.bat` on the target Windows laptop and explicitly choose any optional model downloads.
- Verify real microphone permissions, selected voices, audio output and Windows TTS fallback.
- Test wake-word false triggers/accuracy, speech interruption, barge-in, device disconnect/reconnect and recovery.
- Validate multilingual recognition and mixed-language behavior.
- Optional streaming/partial STT (such as Faster Whisper) is not implemented.

## CI evidence

The latest integrated application-code commit, `3d6778daaa8498308ccb413b1814ea669e9a7418`, passed [GitHub Actions run #699](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46859113020), 13/13 jobs. This validates the automated runner matrix, not the user's local model quality or physical audio devices.

## Acceptance rule

Do not mark either phase complete until the automated verification script and all applicable live-device checks in `docs/PHASE2_3_ACCEPTANCE.md` pass. Record unavailable voices or unsupported hardware honestly; do not count a source-level implementation as a successful hardware test.
