# VICE local voice recognition

## Recognition engines

- **Push-to-talk:** Push-to-talk and DICTATE share the local ASR router. The default `auto` engine tries Qwen3-ASR 0.6B first when its optional isolated runtime and local model are ready. Faster-Whisper `small` is the multilingual fallback and retains cached model loading, CUDA-to-CPU fallback and the existing adaptive RMS VAD.
- **Qwen3-ASR:** Qwen runs in a persistent worker process using a separate Python 3.12 environment under `%LOCALAPPDATA%\ViceAI\asr-environments`. The model is cached under `%LOCALAPPDATA%\ViceAI\models`. The sidecar pins Transformers 5.27.0 and Hugging Face Hub 2.6.0; PyTorch 2.11.0 is installed from the official CUDA 12.8 index first, with a forced clean CPU-wheel reinstall if that attempt fails. Qwen is the preferred Auto recognizer for English/Hindi and its other supported languages. The worker uses CUDA only when at least 4 GiB of free VRAM is detected; otherwise it runs on CPU.
- **Parakeet TDT v3:** NVIDIA Parakeet 0.6B v3 int8 ONNX is integrated through Sherpa-ONNX for its supported European languages. It does not support Hindi. It requires an explicitly selected supported language when selected directly. Windows Auto currently skips Parakeet because an open sherpa-onnx issue reports empty NeMo-TDT output on Windows; explicit Parakeet selection remains available for controlled target-device testing. Do not enable Windows Auto routing for Parakeet until it produces accurate non-empty transcripts on the HP Victus.
- **Faster-Whisper:** The cached multilingual `small` model is the always-available fallback. In Windows Auto mode, if Qwen is missing, unavailable or returns unusable output, VICE uses Faster-Whisper rather than guessing that the audio belongs to Parakeet's supported language set. Explicit Faster-Whisper selection runs only Faster-Whisper.
- **Recognition language:** The Voice Settings language dropdown stores a language code in `asr_language`. Auto is recommended for English/Hindi/Hinglish until the target-device benchmark is complete. Qwen supports Hindi and English, plus its published language catalogue; unsupported language selections bypass Qwen and use Faster-Whisper. Parakeet is limited to its published European-language list. The separate `voice_language` preference controls VICE's spoken reply language and does not change ASR recognition.
- **Engine selection:** Voice Settings exposes Auto, Qwen3-ASR, Parakeet TDT v3 and Faster-Whisper. Auto performs eligible fallbacks; an explicit engine selection does not silently switch to another recognizer. Selecting Parakeet requires an explicit supported language such as English.
- **Dictation:** The separate DICTATE button uses the same local capture and ASR path, but removes the VICE command-vocabulary prompt. The recognized text is copied verbatim to the Windows clipboard; VICE does not run an LLM rewrite or inject keystrokes into another application. Paste it into the target app with Ctrl+V. A global hotkey and automatic insertion are not enabled.
- **Wake word:** The explicit `wake_word_engine` selector supports Sherpa, openWakeWord ONNX CPU and microWakeWord TFLite CPU. Sherpa remains the default and production baseline. openWakeWord and microWakeWord are opt-in research adapters and require their own local custom Hey VICE models; selection fails closed when assets/runtime are missing and never falls back silently. The downloaded English/Chinese Zipformer model is configured only for the phrase "HEY VICE" without retraining; it runs on CPU with 80 ms audio frames. Wake-word activation accepts only the exact Hey VICE keyword; standalone VICE is not an activation phrase. The listener and push-to-talk capture both register Windows Core Audio endpoint notifications and reopen their capture streams when the selected/default capture endpoint changes. If a selected headset is disconnected, VICE retries that same endpoint instead of silently switching to the laptop microphone. The UI reports ACTIVE only after a valid microphone frame reaches the keyword detector and shows RECONNECTING while recovery is in progress. Wake-word listening is OFF by default. Detection threshold and false-trigger rate still require target-device acceptance testing.
- **Microphone input:** Push-to-talk and wake-word capture share `voice_input_device`, selected from the Microphone Input dropdown in Voice Settings. The default `default` uses Windows' default input. When the optional Pycaw bridge is available, VICE prefers the opaque `PKEY_AudioEndpoint_StableId` when exposed (Windows 11 24H2+), and falls back to the ordinary Core Audio endpoint ID when it does not. The default Core Audio endpoint is resolved with IMMDeviceEnumerator.GetDefaultAudioEndpoint (eConsole first for voice commands, then eCommunications). VICE maps the endpoint to WASAPI by exact IMMDevice endpoint-ID equality through PortAudio's PaWasapi_GetIMMDevice extension when exported. Older PortAudio builds use a unique WASAPI friendly-name match; if the match is ambiguous or no WASAPI device exists, VICE refuses to guess. Legacy friendly-name settings remain supported. Without Pycaw, the selector falls back to host-API-qualified device names; stable-ID restoration and automatic Core Audio change notifications are unavailable, and VICE does not silently switch to another microphone.
- **Speech output:** This recognition upgrade does not change Piper, Windows TTS, voice profiles, speech rate or the speech queue.

## Installation

Run `setup_voice_model.bat` after the normal VICE installation. It installs `voice-requirements.txt` and attempts the optional `voice-optional-requirements.txt` packages (Pycaw Core Audio support and Sherpa-ONNX). If the optional packages cannot be installed, VICE retains the PortAudio path. The script does not download a Vosk model and, when Sherpa is available, installs the Sherpa KWS model under `%LOCALAPPDATA%\ViceAI\models`. The KWS archive is SHA-256 verified and its model/keyword files are cached outside the application folder, so VICE updates do not download them again. If Core Audio support cannot initialize, VICE retains the host-API-qualified PortAudio selection path. Faster-Whisper downloads its selected model weights on first push-to-talk use.

Run `setup_asr_models.bat` to opt in to Qwen3-ASR and Parakeet. This creates the separate Python 3.12 Qwen environment and downloads both models into LocalAppData. Qwen's checkpoint is pinned to immutable revision `7f1569a48a89f3e3f4dc3a5c9d28bddd903bc76c`. The Parakeet archive is pinned to the 2026-11-07 upstream export (487,211,443 bytes; SHA-256 `1495e91b59d7fc53ddca91f3431758ec99f8fa253fdb0e1e851be0f72b14b0f9`). The setup script validates the archive before safe extraction and reuses completed model caches after VICE source updates.

Python 3.12 is recommended for the Windows CUDA/DLL configuration exercised on the target HP Victus. Qwen checks free VRAM before loading on CUDA and otherwise runs in its sidecar on CPU. Faster-Whisper tries CUDA first when the required NVIDIA pip runtime DLLs are present, and falls back to CPU if CUDA initialization or inference fails. CPU fallback can be slower.

## Configuration

The following optional keys are in `config.json` and `config.example.json`:

| Key | Default | Purpose |
|---|---|---|
| `voice_recognition_engine` | `auto` | `auto`, `qwen3-asr`, `parakeet` or `faster-whisper`; `vosk` is not a full-sentence ASR option |
| `voice_model_size` | `small` | Faster-Whisper model size |
| `voice_device` | `auto` | Faster-Whisper: try CUDA then CPU, or select CPU |
| `voice_input_device` | `default` | Windows default input or a saved Core Audio endpoint selector |
| `wake_word_model_path` | empty | Optional override for the Sherpa keyword model folder |
| `wake_word_engine` | `sherpa` | Explicit detector: `sherpa`, `openwakeword`, or `microwakeword`; no automatic fallback |
| `wake_word_candidate_model_path` | empty | Local Hey VICE ONNX classifier (openWakeWord) or JSON config (microWakeWord) |
| `wake_word_openwakeword_melspec_path` | empty | Local ONNX melspectrogram feature model for openWakeWord |
| `wake_word_openwakeword_embedding_path` | empty | Local ONNX embedding feature model for openWakeWord |
| `wake_word_candidate_threshold` | `null` | Optional threshold override for a candidate model |
| `wake_word_candidate_patience` | `2` | Consecutive 80 ms frames above threshold for openWakeWord |
| `voice_compute_type` | `int8_float16` | Faster-Whisper CUDA compute type |
| `voice_initial_prompt` | VICE command vocabulary | Helps recognize the VICE name and common desktop commands |

The recognizer uses `asr_language` plus these capture settings. Audio is buffered in memory for transcription; it is not saved as a recording. Dictation output is also held in memory and copied to the clipboard only after transcription completes.

| Key | Default | Purpose |
|---|---:|---|
| `voice_max_capture_seconds` | `30` | Maximum speech capture duration (safety bound) |
| `voice_silence_seconds` | `0.85` | Silence hangover before the utterance is finalized |
| `voice_start_timeout_seconds` | `8` | Maximum wait for speech to begin |

A 300 ms pre-roll preserves the beginning of speech. The current VAD is a lightweight adaptive energy detector, not a neural VAD; microphone sensitivity and room noise still need target-device tuning. The legacy `voice_capture_seconds` key is no longer used.

## Optional wake-candidate runtime setup

Sherpa remains installed by the normal voice setup and remains VICE's default detector. The two candidate adapters are opt-in and their runtimes are **not** installed by `install_and_run.bat` or `setup_voice_model.bat`.

To enable local A/B testing inside the VICE desktop environment, run `setup_wakeword_candidates.bat` once. It installs the separately pinned ONNX Runtime/openWakeWord and microWakeWord packages into VICE's existing `.venv`; it does not change the default detector or select a candidate automatically.

For openWakeWord, also obtain the matching ONNX feature assets `melspectrogram.onnx` and `embedding_model.onnx` from the upstream [openWakeWord v0.5.1 release](https://github.com/dscripka/openWakeWord/releases/tag/v0.5.1). Set their absolute file paths in `wake_word_openwakeword_melspec_path` and `wake_word_openwakeword_embedding_path`. Set `wake_word_candidate_model_path` to a custom single-class Hey VICE ONNX classifier. For microWakeWord, set that same candidate path to the custom Hey VICE JSON config whose referenced TFLite model is beside it.

Only after all local assets exist, set `wake_word_engine` to `openwakeword` or `microwakeword`. Missing dependencies or assets produce a visible error; VICE never silently switches detector. Return the key to `sherpa` to restore the default baseline. Do not point these settings at the benchmark's built-in Hey Jarvis model: it is a runtime smoke fixture, not a Hey VICE detector.

## Verification and limitations

Run:

```powershell
.\.venv\Scripts\python.exe -m py_compile .\main.py .\setup_wakeword_model.py .\setup_asr_models.py .\vice\core_audio.py .\vice\voice.py .\vice\asr.py .\vice\qwen_asr_worker.py
.\.venv\Scripts\python.exe -m unittest tests.test_voice tests.test_voice_vad tests.test_wakeword tests.test_wakeword_setup tests.test_core_audio tests.test_dictation tests.test_asr tests.test_asr_setup tests.test_qwen_asr_worker -v
.\.venv\Scripts\python.exe -m pip check
```

Test push-to-talk and wake-word behavior separately. A correctly transcribed command or generated action plan does not prove that the requested application actually opened. Verify the action result and preserve the existing PolicyBroker approval path.

Sherpa-ONNX is the current production keyword-spotting baseline. The openWakeWord and microWakeWord adapters use the same Windows Core Audio capture owner and explicit detector selector, but require local custom Hey VICE models before live accuracy testing. A successful unit test proves model configuration and stream wiring, not acoustic accuracy. Measure false accepts, missed wake words, response latency, and headset reconnection on the target Windows laptop in quiet and noisy conditions before treating wake-word acceptance as complete.

The ASR unit tests validate routing, supported-language guards, ASR routing, model artifact pins, safe extraction and cache reuse. They do not measure real speech recognition accuracy. Compare the three recognizers on identical English, Hindi and Hinglish samples with manually checked reference transcripts before calling the multilingual voice experience accepted.
