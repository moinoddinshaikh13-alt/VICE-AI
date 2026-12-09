# VICE local voice recognition

## Recognition engines

- **Push-to-talk:** Faster-Whisper is preferred when installed. The default model is multilingual `small`; the loaded model is cached for later captures. Audio is captured with adaptive RMS voice activity detection rather than a fixed seven-second timer.
- **Fallback:** In `auto` mode, Vosk is used when Faster-Whisper is unavailable or fails to import, load its native runtime (including CTranslate2), initialize a model, or transcribe. The configuration can also explicitly select Vosk. Explicit `faster-whisper` mode reports its failure instead of silently switching engines.
- **Dictation:** The separate DICTATE button uses the same local capture and ASR path, but removes the VICE command-vocabulary prompt. The recognized text is copied verbatim to the Windows clipboard; VICE does not run an LLM rewrite or inject keystrokes into another application. Paste it into the target app with Ctrl+V. This is the safe first dictation workflow; a global hotkey and automatic insertion are not enabled.
- **Wake word:** Sherpa-ONNX open-vocabulary keyword spotting is the primary detector when its model is installed. The downloaded English/Chinese Zipformer model is configured for the custom phrases "VICE" and "HEY VICE" without retraining; it runs on CPU with 100 ms audio frames. Vosk remains the fallback when the Sherpa model is missing or cannot initialize, with exact-token and confidence checks. The listener registers Windows Core Audio endpoint notifications and reopens its capture stream when a capture endpoint changes. If a selected headset is disconnected, VICE retries that same endpoint instead of silently switching to the laptop microphone. The UI reports ACTIVE only after a microphone stream opens and shows RECONNECTING while recovery is in progress. Wake-word listening is OFF by default. Detection threshold and false-trigger rate still require target-device acceptance testing.
- **Microphone input:** Push-to-talk and wake-word capture share `voice_input_device`, selected from the Microphone Input dropdown in Voice Settings. The default `default` uses Windows' default input. On Windows, VICE prefers the opaque `PKEY_AudioEndpoint_StableId` when the endpoint exposes it (Windows 11 24H2+), and falls back to the ordinary Core Audio endpoint ID when it does not. The selected Core Audio endpoint is mapped to one unique WASAPI capture entry; if PortAudio exposes multiple indistinguishable entries, VICE refuses to guess. Legacy friendly-name settings remain supported. Without Core Audio support, the selector falls back to host-API-qualified device names.
- **Speech output:** This recognition upgrade does not change Piper, Windows TTS, voice profiles, speech rate or the speech queue.

## Installation

Run `setup_voice_model.bat` after the normal VICE installation. It installs `voice-requirements.txt` (including the Windows Core Audio bridge and Sherpa-ONNX runtime), downloads the Vosk fallback model, and installs the Sherpa KWS model under `%LOCALAPPDATA%\ViceAI\models`. The KWS archive is SHA-256 verified and its model/keyword files are cached outside the application folder, so VICE updates do not download them again. If Sherpa model setup fails, Vosk remains available. If Core Audio support cannot initialize, VICE retains the host-API-qualified PortAudio selection path. Faster-Whisper downloads its selected model weights on first push-to-talk use.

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

The recognizer uses `voice_language` plus these capture settings. Audio is buffered in memory for transcription; it is not saved as a recording. Dictation output is also held in memory and copied to the clipboard only after transcription completes.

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
