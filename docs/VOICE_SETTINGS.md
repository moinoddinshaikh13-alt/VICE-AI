# VICE voice settings and model status — 0.85.0-dev

This section tracks the conversational-intelligence and voice-first phases from the current VICE master development roadmap. Source implementation is not the same as Windows hardware acceptance.

## Phase 2 — Conversational intelligence

### Implemented in this branch
- Three response modes: Quick always uses the fast model, Auto routes by request complexity, and Think always prefers the reasoning model.
- Quick-first model selection: everyday requests prefer the configured fast local model.
- Conservative automatic reasoning-model routing for longer or explicitly complex requests.
- Explicit Think mode always prefers the configured reasoning model, even for short requests.
- Missing optional fast/reasoning models fall back to an installed configured model; no model is downloaded automatically.
- Existing streamed responses and natural-conversation guidance are retained.
- Add a bounded, chronology-preserving recent-message window to avoid sending oversized conversation histories.
- Expanded routing regression coverage for greetings, plan-related casual questions, complex tasks, explicit Think and missing models.

### Still requires validation or future work
- Measure first-token latency and answer quality on the user's actual Ollama models and RTX 4050 laptop.
- Validate all routing combinations against the user's installed Ollama version.
- Add model-generated summaries for conversations that exceed the recent-message window, and improve user-editable memory relevance without losing important context.
- Add user-editable memory ranking/expiry and semantic/vector memory only after storage/deletion lifecycle review.
- Proactive suggestions remain opt-in future work.

## Phase 3 — Voice-first experience

### Implemented in this branch
- Modular local voice catalogue for Piper neural voices and installed Windows system voices.
- Piper is preferred when the selected model and runtime are installed; Windows pyttsx3 remains the fallback.
- Voice discovery, preview and explicit selection in Personalization → Voice & Speech. The page exposes response/spoken language, installed Windows and Piper profiles, delivery style, speaking speed and volume; optional Piper downloads run in a managed background worker.
- Persisted voice engine, selected voice, speaking speed and delivery-style preferences.
- Natural, Friendly, Professional and Calm delivery presets; Piper adjusts pace/voice variation and Windows TTS adjusts pacing.
- Six voice models in the optional starter pack: US English Amy/Ryan, UK English Alba/Alan, and Hindi (India) Pratham/Priyamvada.
- Additional on-demand Indian-language profiles: Hindi Rohan, Malayalam Arjun/Meera, Marathi Google, and Telugu Maya/Padmavathi/Venkatesh.

| Language / accent | Available Piper profiles |
|---|---|
| American English | Amy (female), Ryan (male) |
| British English | Alba (female), Alan (male) |
| Hindi (India) | Pratham (male), Priyamvada (female), Rohan (male) |
| Malayalam (India) | Arjun (male), Meera (female) |
| Marathi (India) | Google (multi-speaker model) |
| Telugu (India) | Maya, Padmavathi, Venkatesh |
| Indian-English accent | An installed Windows system voice, if available; no Indian-English Piper profile is included |

Windows voices are discovered dynamically from the PC rather than bundled with VICE.
- Explicit spoken controls for voice name, male/female voice, supported accents, speaking speed, delivery style, response mode and restoring the default voice.
- Selecting Hindi, Malayalam, Marathi or Telugu sets the response language to match; selecting an English/system voice returns the language preference to Auto.
- Optional Piper voice installation requires an explicit user action; no voice model is downloaded silently.
- The ASR router integrates Qwen3-ASR 0.6B, Parakeet TDT 0.6B v3 and Faster-Whisper. Windows Auto uses Qwen then Faster-Whisper; Parakeet is available for explicit testing until NeMo-TDT passes target-device acceptance. Sherpa-ONNX is the primary wake-word detector, with Vosk retained as a wake-word compatibility fallback. Wake-word listening remains opt-in; Stop Speech and auto-speak flows remain in place.
- Push-to-talk and DICTATE use Sherpa-ONNX Silero VAD when the pinned ONNX model is installed, with an RMS speech-start guard and adaptive RMS fallback when the model/runtime is unavailable.

### Known limits and acceptance work
- Piper's Indian catalogue entries are Hindi voices, not Indian-English accent voices. The UI can also expose an Indian-English Windows voice if one is installed, but does not fabricate one.
- Delivery presets adjust pacing and synthesis variation; they are not emotional voice cloning. Pitch adjustment is not exposed because the current Piper and Windows TTS integration does not provide a reliable cross-engine pitch control.
- Run setup_voice_model.bat first on the target Windows PC to install the shared Sherpa-ONNX runtime, wake-word model and optional Silero VAD model; then run setup_asr_models.bat to install Qwen3-ASR and Parakeet into persistent model caches. Qwen uses an isolated Python 3.12 environment. Faster-Whisper streaming STT and Android voice assistant/TTS are not implemented by this increment.
- Optional Alexa-style custom wake detection: install `pvporcupine==4.0.3` through `voice-optional-requirements.txt` and run `scripts/setup_porcupine_wakeword.py`. It prompts for the Picovoice AccessKey and stores it in Windows Credential Manager, then creates the local custom `Hey VICE` model. In auto mode, VICE uses Porcupine only when all prerequisites are present; otherwise it retains Sherpa. See `docs/PORCUPINE_WAKEWORD_SETUP.md`. The one-time model-generation request sends the phrase text only; microphone inference is local.
- Vosk and Windows TTS setup remain independent; Piper is installed from piper-requirements.txt only if you opt in. The setup downloads six starter voices and continues with Windows TTS if Piper installation or a voice download fails.
- After Piper is installed, choose any additional Indian-language profile in Voice Settings and use Preview or Use Voice to download that model on demand.
- To add Piper later, run setup_voice_model.bat again and opt in, or install piper-requirements.txt in VICE's virtual environment. Then use Preview or Use Voice to download an individual catalogue model.
- Verify Piper playback, voice switching while speaking, Windows fallback, audio-device loss/recovery, wake-word interruption/rearming and microphone permissions on the target PC.
- Verify Piper installation on the target Python version and measure CPU/GPU use and response latency.
- Voice model files are downloaded separately from source code. Review each upstream model card/license before redistribution.
- Upstream catalogue: https://github.com/hawkhai/piper-tts/blob/main/docs/VOICES.md
- Model repository and per-voice cards: https://huggingface.co/rhasspy/piper-voices
- The Piper Python package is GPL-3.0-or-later; review its package license before redistributing VICE with Piper bundled.

## Verification rule

Do not mark either phase complete until the new automated tests pass in CI and the voice/audio/model-routing acceptance checks pass on the target Windows laptop. The branch is a development candidate, not a release declaration.
