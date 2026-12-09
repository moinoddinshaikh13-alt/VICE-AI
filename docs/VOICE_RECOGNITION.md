# VICE local voice recognition

## Recognition engines

- **Push-to-talk:** Faster-Whisper is preferred when installed. The default model is multilingual `small`; the loaded model is cached for later captures. Audio is captured with adaptive RMS voice activity detection rather than a fixed seven-second timer.
- **Fallback:** Vosk is English-only. In `auto` mode, VICE uses Vosk only when the recognition language is explicitly English and Faster-Whisper fails to load or transcribe. For Auto/Hindi/Hinglish or another non-English language, VICE reports the Faster-Whisper failure rather than returning plausible-looking English-only misrecognition. Explicit `vosk` mode is also restricted to English.
- **Dictation:** The separate DICTATE button uses the same local capture and ASR path, but removes the VICE command-vocabulary prompt. The recognized text is copied verbatim to the Windows clipboard; VICE does not run an LLM rewrite or inject keystrokes into another application. Paste it into the target app with Ctrl+V. This is the safe first dictation workflow; a global hotkey and automatic insertion are not enabled.
- **Wake word:** Sherpa-ONNX open-vocabulary keyword spotting is the primary detector when its model is installed. The downloaded English/Chinese Zipformer model is configured for the custom phrases "VICE" and "HEY VICE" without retraining; it runs on CPU with 100 ms audio frames. Vosk remains the fallback when the Sherpa model is missing or cannot initialize, with exact-token and confidence checks. The listener and push-to-talk capture both register Windows Core Audio endpoint notifications and reopen their capture streams when the selected/default capture endpoint changes. If a selected headset is disconnected, VICE retries that same endpoint instead of silently switching to the laptop microphone. The UI reports ACTIVE only after a microphone stream opens and shows RECONNECTING while recovery is in progress. Wake-word listening is OFF by default. Detection threshold and false-trigger rate still require target-device acceptance testing.
- **Recognition language:** The Voice Settings language dropdown stores a language code in `asr_language`. Auto is the recommended setting for English/Hindi code-switching; selecting English also enables the bundled Vosk fallback if Faster-Whisper fails. Hindi and other configured languages do not fall back to the English-only Vosk model. The separate `voice_language` preference controls VICE's spoken reply/response language and does not change ASR recognition.
- **Microphone input:** Push-to-talk and wake-word capture share `voice_input_device`, selected from the Microphone Input dropdown in Voice Settings. The default `default` uses Windows' default input. When the optional Pycaw bridge is available, VICE prefers the opaque `PKEY_AudioEndpoint_StableId` when exposed (Windows 11 24H2+), and falls back to the ordinary Core Audio endpoint ID when it does not. The default Core Audio endpoint is resolved with IMMDeviceEnumerator.GetDefaultAudioEndpoint (eConsole first for voice commands, then eCommunications). VICE maps the endpoint to WASAPI by exact IMMDevice endpoint-ID equality through PortAudio's PaWasapi_GetIMMDevice extension when exported. Older PortAudio builds use a unique WASAPI friendly-name match; if the match is ambiguous or no WASAPI device exists, VICE refuses to guess. Legacy friendly-name settings remain supported. Without Pycaw, the selector falls back to host-API-qualified device names; stable-ID restoration and automatic Core Audio change notifications are unavailable, and VICE does not silently switch to another microphone.
- **Speech output:** This recognition upgrade does not change Piper, Windows TTS, voice profiles, speech rate or the speech queue.

## Installation

Run `setup_voice_model.bat` after the normal VICE installation. It installs `voice-requirements.txt` and attempts the optional `voice-optional-requirements.txt` packages (Pycaw Core Audio support and Sherpa-ONNX). If the optional packages cannot be installed, VICE retains the PortAudio/Vosk fallback path. The script downloads the Vosk fallback model and, when Sherpa is available, installs the Sherpa KWS model under `%LOCALAPPDATA%\ViceAI\models`. The KWS archive is SHA-256 verified and its model/keyword files are cached outside the application folder, so VICE updates do not download them again. If Sherpa model setup fails, Vosk remains available. If Core Audio support cannot initialize, VICE retains the host-API-qualified PortAudio selection path. Faster-Whisper downloads its selected model weights on first push-to-talk use.

Python 3.12 is recommended for the Windows CUDA/DLL configuration exercised on the target HP Victus. The app tries CUDA first when the required NVIDIA pip runtime DLLs are present, and falls back to CPU if CUDA initialization or inference fails. CPU fallback can be slower.

## Configuration

The following optional keys are in `config.json` and `config.example.json`:

| Key | Default | Purpose |
|---|---|---|
| `voice_recognition_engine` | `auto` | `auto`, `faster-whisper` or `vosk` |
| `voice_model_size` | `small` | Faster-Whisper model size |
| `voice_device` | `auto` | Try CUDA then CPU, or select CPU |
| `voice_input_device` | `default` | Windows default input or a saved Core Audio endpoint selector |
| `wake_word_model_path` | empty | Optional override for the local Sherpa keyword model folder |
| `voice_compute_type` | `int8_float16` | CUDA compute type |
| `voice_initial_prompt` | VICE command vocabulary | Helps recognize the VICE name and common desktop commands |

The recognizer uses `asr_language` plus these capture settings. Audio is buffered in memory for transcription; it is not saved as a recording. Dictation output is also held in memory and copied to the clipboard only after transcription completes.

| Key | Default | Purpose |
|---|---:|---|
| `voice_max_capture_seconds` | `30` | Maximum speech capture duration (safety bound) |
| `voice_silence_seconds` | `0.85` | Silence hangover before the utterance is finalized |
| `voice_start_timeout_seconds` | `8` | Maximum wait for speech to begin |

A 300 ms pre-roll preserves the beginning of speech. The current VAD is a lightweight adaptive energy detector, not a neural VAD; microphone sensitivity and room noise still need target-device tuning. The legacy `voice_capture_seconds` key is no longer used.

## Verification and limitations

Run:

```powershell
.\.venv\Scripts\python.exe -m py_compile .\main.py .\setup_wakeword_model.py .\vice\core_audio.py .\vice\voice.py .\vice\wakeword.py
.\.venv\Scripts\python.exe -m unittest tests.test_voice tests.test_voice_vad tests.test_wakeword tests.test_wakeword_setup tests.test_core_audio tests.test_dictation -v
.\.venv\Scripts\python.exe -m pip check
```

Test push-to-talk and wake-word behavior separately. A correctly transcribed command or generated action plan does not prove that the requested application actually opened. Verify the action result and preserve the existing PolicyBroker approval path.

Sherpa-ONNX is the dedicated keyword-spotting path; Vosk is retained only as a compatibility fallback. A successful unit test proves model configuration and stream wiring, not acoustic accuracy. Measure false accepts, missed wake words, response latency, and headset reconnection on the target Windows laptop in quiet and noisy conditions before treating wake-word acceptance as complete.
