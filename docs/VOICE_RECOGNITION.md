# VICE local voice recognition

## Recognition engines

- **Push-to-talk:** Faster-Whisper is preferred when installed. The default model is multilingual `small`; the loaded model is cached for later captures. Audio is captured with adaptive RMS voice activity detection rather than a fixed seven-second timer.
- **Fallback:** In `auto` mode, Vosk is used when Faster-Whisper is unavailable or fails to import, load its native runtime (including CTranslate2), initialize a model, or transcribe. The configuration can also explicitly select Vosk. Explicit `faster-whisper` mode reports its failure instead of silently switching engines.
- **Wake word:** The opt-in wake-word listener continues to use Vosk and its configured English model. It accepts final results with word-level confidence above the configured threshold, or an exact wake-word token repeated in three consecutive partial hypotheses. Partial matches use exact word boundaries, so words such as "device" do not match "vice". The UI reports ACTIVE only after the microphone stream opens. Wake-word listening is OFF by default.
- **Microphone input:** Push-to-talk and wake-word capture share `voice_input_device`. The default `default` uses Windows' default input. Set it to an exact input device name (for example, `Headset (Vice 🎧)`) to select that microphone by name. When duplicate names exist, VICE prefers Windows WASAPI. A missing configured device reports an error rather than silently switching microphones.
- **Speech output:** This recognition upgrade does not change Piper, Windows TTS, voice profiles, speech rate or the speech queue.

## Installation

Run `setup_voice_model.bat` after the normal VICE installation. It installs `voice-requirements.txt` and downloads the Vosk model required for wake-word detection and fallback recognition. Faster-Whisper downloads its selected model weights on first push-to-talk use.

Python 3.12 is recommended for the Windows CUDA/DLL configuration exercised on the target HP Victus. The app tries CUDA first when the required NVIDIA pip runtime DLLs are present, and falls back to CPU if CUDA initialization or inference fails. CPU fallback can be slower.

## Configuration

The following optional keys are in `config.json` and `config.example.json`:

| Key | Default | Purpose |
|---|---|---|
| `voice_recognition_engine` | `auto` | `auto`, `faster-whisper` or `vosk` |
| `voice_model_size` | `small` | Faster-Whisper model size |
| `voice_device` | `auto` | Try CUDA then CPU, or select CPU |
| `voice_input_device` | `default` | Windows default input, or exact microphone device name |
| `voice_compute_type` | `int8_float16` | CUDA compute type |
| `voice_initial_prompt` | VICE command vocabulary | Helps recognize the VICE name and common desktop commands |

The recognizer uses `voice_language` plus these capture settings. Audio is buffered in memory for transcription; it is not saved as a recording.

| Key | Default | Purpose |
|---|---:|---|
| `voice_max_capture_seconds` | `30` | Maximum speech capture duration (safety bound) |
| `voice_silence_seconds` | `0.85` | Silence hangover before the utterance is finalized |
| `voice_start_timeout_seconds` | `8` | Maximum wait for speech to begin |

A 300 ms pre-roll preserves the beginning of speech. The current VAD is a lightweight adaptive energy detector, not a neural VAD; microphone sensitivity and room noise still need target-device tuning. The legacy `voice_capture_seconds` key is no longer used.

## Verification and limitations

Run:

```powershell
.\.venv\Scripts\python.exe -m py_compile .\main.py .\vice\voice.py .\vice\wakeword.py
.\.venv\Scripts\python.exe -m unittest tests.test_voice tests.test_voice_vad tests.test_wakeword -v
.\.venv\Scripts\python.exe -m pip check
```

Test push-to-talk and wake-word behavior separately. A correctly transcribed command or generated action plan does not prove that the requested application actually opened. Verify the action result and preserve the existing PolicyBroker approval path.

The partial-result improvement does not turn Vosk into a dedicated neural wake-word detector. Accuracy still depends on the installed model, microphone, room noise and wake phrase pronunciation. Full target-Windows acceptance remains required.
