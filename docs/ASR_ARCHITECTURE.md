# VICE speech and dictation architecture

## Current implementation

- **Capture:** 16 kHz mono microphone capture, adaptive speech/silence detection, bounded capture duration, and in-memory audio buffers.
- **Microphone identity:** When optional Pycaw support is installed, Windows Core Audio endpoint identity is preferred; the stable endpoint property is used when exposed, with the ordinary endpoint ID as compatibility fallback. PortAudio is opened only after the endpoint maps to one unambiguous capture device. Without Pycaw, VICE falls back to host-API-qualified PortAudio names and does not silently choose between ambiguous devices.
- **Wake word:** When the optional Sherpa-ONNX runtime and model are installed, open-vocabulary keyword spotting is primary. The local keyword list contains `VICE` and `HEY VICE`; the model runs on CPU using 100 ms frames. Vosk remains a compatibility fallback when Sherpa is unavailable.
- **Speech recognition:** Faster-Whisper small is the current default multilingual ASR. It can use CUDA and retries on CPU after a CUDA inference failure. In `auto` mode, Vosk is not used as a blind fallback for unknown-language audio; the bundled Vosk model is English-only.
- **Language selection:** Voice Settings exposes Auto, English, Hindi, Marathi, Urdu, Gujarati, Bengali, Tamil, Telugu, Kannada, Punjabi and Malayalam through the separate `asr_language` preference. The `voice_language` preference remains dedicated to spoken replies and does not change ASR routing. Auto is the recommended choice for code-switching until the user's own Hinglish samples are benchmarked.
- **Dictation:** The DICTATE control uses the same capture/ASR path without the VICE command-vocabulary prompt. It copies the transcript verbatim to the clipboard. No LLM rewriting, automatic keystroke injection, or transcript persistence is performed.
- **Speech output:** Existing Piper/Windows TTS selection is unchanged.

## ASR model decision

### Faster-Whisper remains the default

It is already integrated into the current VICE voice pipeline, supports multilingual transcription, and has a CUDA-to-CPU fallback. Keeping it as the default avoids adding a second large ML runtime to the shared VICE environment before comparative tests exist.

### Qwen3-ASR-0.6B-HF is the Hindi/multilingual evaluation candidate

The official model card lists Hindi among its supported languages, describes offline and streaming inference, and documents native Transformers support from version 5.13.0. The checkpoint is listed as 0.8B parameters in BF16. See the [official model card](https://huggingface.co/Qwen/Qwen3-ASR-0.6B-hf).

Do not install the older `qwen-asr` Python package into VICE's main environment for this checkpoint: its current project metadata pins Transformers 4.57.6, while the native HF checkpoint requires Transformers 5.13.0 or newer. See the [Qwen3-ASR repository](https://github.com/QwenLM/Qwen3-ASR) and the [native Transformers model instructions](https://huggingface.co/Qwen/Qwen3-ASR-0.6B-hf).

If Qwen is added, it should live in a separate cached Python environment and model cache. It must be benchmarked against Faster-Whisper on the same English, Hindi and Hinglish clips, including:
- transcription accuracy and preservation of code-switching;
- end-of-speech to final-text latency;
- cold-start and warm-start latency;
- peak GPU and system RAM use while Ollama is loaded;
- CPU fallback behaviour when GPU memory is constrained.

Qwen is not silently enabled by this change. No accuracy or speed advantage is assumed without target-device measurements.

## Acceptance still required on the target Windows laptop

1. Select each available microphone and verify that the correct physical endpoint is used.
2. Change the Windows default input while VICE is listening; confirm the wake listener reopens.
3. Disconnect and reconnect the selected Bluetooth/USB microphone; confirm VICE remains in RECONNECTING and returns to ACTIVE without switching to another microphone.
4. Measure wake-word false accepts and missed detections for `VICE` and `HEY VICE` in quiet and noisy rooms.
5. Compare Faster-Whisper English, Hindi and Hinglish output with manually checked transcripts.
6. Verify DICTATE copies the transcript exactly and that Ctrl+V inserts it into the intended application.
7. Measure cold/warm latency and VRAM while VICE's Ollama model is loaded.

Automated tests cover routing, model configuration, endpoint notifications, retries, language guards and clipboard handling. They cannot replace these physical microphone and acoustic acceptance checks.
