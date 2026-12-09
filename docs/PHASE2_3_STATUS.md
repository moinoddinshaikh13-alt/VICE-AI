# Phase 2 and Phase 3 status

Last reviewed: 2026-12-10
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
- Faster-Whisper is the active push-to-talk recognizer with variable-length adaptive RMS VAD, CUDA-to-CPU fallback and cached model loading.
- Sherpa-ONNX open-vocabulary keyword spotting is the primary wake-word engine; Vosk is a compatibility fallback. The wake-word UI reports ACTIVE only after the audio stream opens.
- Windows default capture now queries IMMDeviceEnumerator.GetDefaultAudioEndpoint (eConsole, then eCommunications), maps the IMMDevice endpoint ID to WASAPI via PaWasapi_GetIMMDevice when available, and uses a fail-closed unique-name fallback only for older PortAudio builds.
- Wake-word and push-to-talk share the same microphone resolver. Push-to-talk registers for Core Audio endpoint changes and reopens capture if the Windows default changes during recording.
- Local queued TTS, Stop Speech and speech-completion handling.
- Piper-first voice manager with Windows TTS fallback.
- Voice discovery, preview, selection and persisted engine/voice/speed/style preferences.
- English US/UK and Hindi, Malayalam, Marathi and Telugu profile foundations.
- Voice setup/readiness checks cover Sherpa model setup, Vosk compatibility model layout, endpoint identity, default-device selection, endpoint-change recovery, wake-word partial results, VAD boundaries and fallback behavior.
- The current DICTATE action copies exact Faster-Whisper output to the clipboard. Global hotkey dictation, focused-app context, cleanup/formatting and automatic text insertion remain incomplete.

Still required:
- Run `setup_voice_model.bat` on the target Windows laptop; verify the Faster-Whisper model's first-use download, Sherpa KWS model installation and Vosk compatibility fallback model.
- Verify CUDA inference and CPU fallback on the target RTX 4050; measure real microphone accuracy and latency.
- Verify real microphone permissions, selected voices, audio output and Windows TTS fallback.
- Verify “open notepad”, “open settings”, “open VICE settings” and “open recycle bin” on the target PC. Plain “open settings” now means Windows Settings; the explicit “open VICE settings” phrase opens VICE's internal settings drawer.
- Test Sherpa wake-word false triggers/accuracy, adaptive VAD start/end detection, speech interruption, barge-in, default microphone switching, selected-device disconnect/reconnect and recovery. Test common spelling/transcription errors and partially recognized application names.
- Validate multilingual recognition and mixed-language behavior.
- Qwen3-ASR 0.6B and Parakeet TDT 0.6B v3 providers are integrated behind the local ASR router, with Faster-Whisper as the multilingual fallback. Windows Auto uses Qwen then Faster-Whisper; Parakeet remains explicit/manual until NeMo-TDT passes target-device acceptance. Continuous streaming STT, streaming turn-taking and barge-in remain future work.

## CI evidence

The last verified full PR matrix was run #1151 on commit `a1ffd445` and passed 13/13 jobs. The current PR #15 HEAD includes subsequent voice, Core Audio, Vosk model-validation, version-metadata and regression-test changes. Those commits require a fresh workflow run; the previous green run does not validate the current HEAD. CI evidence must be recorded against the exact commit being reviewed.
## Acceptance rule

Do not mark either phase complete until the automated verification script and all applicable live-device checks in `docs/PHASE2_3_ACCEPTANCE.md` pass. Record unavailable voices or unsupported hardware honestly; do not count a source-level implementation as a successful hardware test.
