# VICE speech and dictation architecture

## Current implementation

- **Capture:** Audio is opened at 16 kHz when supported, otherwise at the selected device's native rate and resampled to 16 kHz. Stereo is selected only when the device accepts two channels at that exact capture rate; otherwise capture falls back to mono. The strongest input channel is retained. When the pinned Silero VAD ONNX model and Sherpa-ONNX runtime are available, VICE uses neural speech-boundary detection with a short pre-roll and configurable end-of-speech silence; an RMS trigger protects speech start. If the model/runtime is unavailable or its frame-processing API fails, the existing adaptive RMS detector remains the fallback. Microphone read/device failures are surfaced rather than hidden by VAD fallback. Capture duration is bounded and audio remains in memory.
- **Microphone identity:** When optional Pycaw support is installed, Windows Core Audio endpoint identity is preferred; the stable endpoint property is used when exposed, with the ordinary IMMDevice endpoint ID as compatibility fallback. PortAudio WASAPI inputs are mapped through PaWasapi_GetIMMDevice and exact endpoint-ID equality when the installed DLL exports that extension. Older PortAudio builds permit only one unique WASAPI friendly-name match; ambiguous mappings fail closed and MME/WDM aliases are never substituted. Without Pycaw, VICE retains the PortAudio default and host-API-qualified explicit-device selection.
- **Wake word:** When the optional Sherpa-ONNX runtime and model are installed, open-vocabulary keyword spotting is primary. The local keyword list contains `VICE` and `HEY VICE`; the model runs on CPU using 100 ms frames. Vosk remains a compatibility fallback for wake-word detection only.
- **Speech recognition:** `voice_recognition_engine=auto` routes to Qwen3-ASR first when its separate Python 3.12 environment and local model are ready. If Qwen fails or returns unusable output, Parakeet is eligible only when the selected/detected language is in its supported-language list and the platform Auto policy allows it. Windows Auto currently skips Parakeet because an open sherpa-onnx issue reports empty NeMo-TDT outputs on Windows; explicit Parakeet selection remains available for controlled testing. Faster-Whisper is the multilingual final fallback. If optional Qwen/Parakeet components are not installed, Faster-Whisper remains the working default. Vosk is explicitly rejected as a full-sentence ASR engine.
- **Qwen3-ASR:** The 0.6B Hugging Face checkpoint runs in a persistent worker process with a separate Transformers/PyTorch environment under `%LOCALAPPDATA%\ViceAI\asr-environments`. Model weights are cached under `%LOCALAPPDATA%\ViceAI\models`. The worker disables optional Hugging Face Hub kernel integration (`use_kernels=False`) and uses the standard PyTorch implementation for Windows compatibility. It uses CUDA only when it detects at least 2.5 GiB free VRAM; otherwise it runs on CPU. If CUDA loading fails, it retries on CPU. This is a conservative initial gate, not a measured optimum or a guarantee that concurrent inference will fit.
- **Parakeet:** NVIDIA Parakeet TDT 0.6B v3 int8 ONNX runs through the existing `sherpa-onnx` runtime on CPU. It is eligible for its supported European-language set and does not support Hindi.
- **Faster-Whisper:** The cached `small` multilingual model remains the fallback. It tries CUDA and retries on CPU after a CUDA initialization/inference failure. The current router releases Qwen3-ASR before loading Faster-Whisper, but does not yet demonstrate a shared VRAM reservation against an Ollama conversational model that remains resident; GPU coexistence must be measured and guarded.
- **Language selection:** Voice Settings exposes Auto, English, Hindi, Marathi, Urdu, Gujarati, Bengali, Tamil, Telugu, Kannada, Punjabi and Malayalam. Qwen supports Hindi and English but not every language in the UI; unsupported selections route to Faster-Whisper. Parakeet is restricted to its declared supported languages. Auto is the recommended starting point for English/Hindi/Hinglish until target-device samples are benchmarked.
- **Engine selection:** Voice Settings exposes Auto, Qwen3-ASR, Parakeet TDT v3 and Faster-Whisper. Selecting an engine explicitly does not silently switch to a different recognizer; Auto is the mode that performs fallbacks.
- **PCM normalization:** Qwen and Parakeet share the validated PCM conversion path. Normalized floating-point input is converted to signed 16-bit PCM, and malformed odd-length byte buffers are rejected before the Parakeet native recognizer is initialized. Regression tests cover both cases.
- **Hinglish display normalization:** Conversational voice can transliterate Devanagari Hindi output to Romanized Hindi locally after ASR. This deterministic script conversion uses a small vocabulary map for common spoken English loanwords and VICE-specific names; it does not call an LLM or modify the ASR worker. If normalization fails, the original transcript is retained.
- **Dictation:** The chat DICTATE control uses the same capture/ASR path without the VICE command-vocabulary prompt and explicitly bypasses Romanization. It copies the transcript verbatim to the composer for user review. No LLM rewriting, automatic keystroke injection, or transcript persistence is performed.
- **Speech output:** Existing Piper/Windows TTS selection is unchanged.

## Optional model installation

Run `setup_voice_model.bat` first to install the shared sherpa-onnx runtime, phonetic Chinese-English KWS model and optional Silero VAD model; then run `setup_asr_models.bat` to install Qwen3-ASR and Parakeet. The VAD model is cached at `%LOCALAPPDATA%\ViceAI\models\silero-vad\silero_vad.onnx` and verified at 643,854 bytes with SHA-256 `9e2449e1087496d8d4caba907f23e0bd3f78d91fa552479bb9c23ac09cbb1fd6`. All model artifacts are cached under `%LOCALAPPDATA%\ViceAI`, so a VICE source update does not require downloading complete models again. If VAD setup fails, VICE continues with adaptive RMS capture.

Qwen uses native Transformers support (Transformers 5.27.0, Hugging Face Hub 2.6.0) in an isolated Python 3.12 environment. The installer prefers the official CUDA 13.0 PyTorch 2.13.0 wheel and force-reinstalls the official CPU wheel if CUDA installation fails. The Qwen model is pinned to immutable Hugging Face revision `7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c`. The separate environment avoids upgrading/downgrading dependencies in VICE's primary application environment.

Parakeet is downloaded as a pinned sherpa-onnx int8 ONNX model archive. The upstream `asr-models` asset was republished on 2026-11-07; the installer pins that current export at 487,211,443 bytes with SHA-256 `1495e91b59d7fc53ddca91f3431758ec99f8fa253fdb0e1e851be0f72b14b0f9`. It rejects mismatched archives and unsafe archive entries, extracts to a staging directory and verifies the required encoder/decoder/joiner/tokens files before publishing the model directory.

## Model routing details

1. **Auto:** Try Qwen3-ASR when the selected language is supported or language is Auto. If Qwen returns a usable transcript, return it.
2. If Qwen is unavailable or unusable and a known selected/detected language is supported by Parakeet, try Parakeet only where the platform Auto policy permits it. Windows Auto skips this step pending a successful Windows decode acceptance test.
3. If Parakeet is unavailable or unusable, try Faster-Whisper.
4. If all eligible local engines fail, return an actionable error. Do not use Vosk to transcribe a full utterance.
5. **Explicit engine:** Qwen, Parakeet and Faster-Whisper selections run only the requested recognizer. Unsupported language/engine combinations fail with a clear message.

For Auto language detection, Qwen is the recognizer that can identify a language before Parakeet routing. If Qwen is unavailable and the user leaves language on Auto, VICE falls back to Faster-Whisper rather than guessing that the audio belongs to Parakeet's language set. On Windows, Auto also skips Parakeet for explicitly selected supported languages until the open empty-output issue is resolved or target-device acceptance proves the pinned runtime works.

## Acceptance still required on the target Windows laptop

1. Install Qwen3-ASR and Parakeet through the optional setup script and verify cached re-runs do not redownload complete artifacts.
2. Select each available microphone and verify that the correct physical endpoint is used.
3. Change the Windows default input while VICE is listening; confirm the wake listener reopens.
4. Disconnect and reconnect the selected Bluetooth/USB microphone; confirm VICE remains in RECONNECTING and returns to ACTIVE without switching to another microphone.
5. Measure wake-word false accepts and missed detections for `VICE` and `HEY VICE` in quiet and noisy rooms, using the English GigaSpeech model's phrase-specific trigger thresholds.
6. Compare Qwen, Parakeet and Faster-Whisper on identical English, Hindi and Hinglish clips with manually checked transcripts. Report WER/CER and code-switch preservation.
7. Measure end-of-speech latency, cold/warm startup, peak RAM/VRAM, and coexistence with Ollama loaded.
8. Verify DICTATE copies the transcript exactly and Ctrl+V inserts it into the intended application.
9. Verify Silero VAD on quiet speech, noisy rooms, natural pauses and clipped sentence starts; compare with adaptive RMS fallback when the model/runtime is unavailable.
10. Verify CPU fallback and failure messages when the Qwen environment/model or Parakeet runtime/model is missing.
11. On Windows, explicitly select Parakeet with a known English test clip and verify that the pinned sherpa-onnx runtime returns a correct non-empty transcript before enabling it in Auto mode.

Automated tests cover deterministic routing and language guards; they cannot prove acoustic accuracy or target-device performance. Do not call the voice subsystem production-ready until CI and the physical acceptance checks pass.


### Target-PC benchmark

Run `python scripts/voice_acceptance.py` after both setup scripts. Run `python scripts/wakeword_acceptance.py --attempts 10` to measure real local `Hey VICE` recall and near-word false activations (`voice`, `device`, `advice`) on the selected Windows microphone. This wake-word check keeps clips in memory and does not save or upload recordings. The tool records one local microphone sample and runs each selected ASR provider against identical audio, reports latency/real-time factor and optional WER/CER against `--reference`, captures the resolved Core Audio/PortAudio device identity, and records optional `nvidia-smi`/`ollama ps` context. Its recording path uses the production sample-rate/channel negotiation, mono conversion, resampling, exclusive microphone ownership and Core Audio device-change notification path rather than forcing a separate 16 kHz mono recording mode. It saves a JSON report under `%LOCALAPPDATA%\\ViceAI\\diagnostics`; raw audio is only saved with `--save-audio`.
