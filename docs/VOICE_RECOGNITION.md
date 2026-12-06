# VICE local voice recognition

## Recognition engines

- **Push-to-talk:** Faster-Whisper is preferred when installed. The default model is multilingual `small`; the loaded model is cached for later captures.
- **Fallback:** Vosk is used when Faster-Whisper is unavailable or when the configuration explicitly selects Vosk.
- **Wake word:** The opt-in wake-word listener continues to use Vosk and its configured English model. It checks partial hypotheses and final results. Wake-word listening is OFF by default.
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
| `voice_compute_type` | `int8_float16` | CUDA compute type |
| `voice_initial_prompt` | VICE command vocabulary | Helps recognize the VICE name and common desktop commands |

The recognizer uses `voice_language` and `voice_capture_seconds` from the existing configuration. Audio is captured in memory for transcription; this feature does not save microphone recordings.

## Verification and limitations

Run:

```powershell
.\.venv\Scripts\python.exe -m py_compile .\main.py .\vice\voice.py .\vice\wakeword.py
.\.venv\Scripts\python.exe -m unittest tests.test_voice tests.test_wakeword -v
.\.venv\Scripts\python.exe -m pip check
```

Test push-to-talk and wake-word behavior separately. A correctly transcribed command or generated action plan does not prove that the requested application actually opened. Verify the action result and preserve the existing PolicyBroker approval path.

The partial-result improvement does not turn Vosk into a dedicated neural wake-word detector. Accuracy still depends on the installed model, microphone, room noise and wake phrase pronunciation. Full target-Windows acceptance remains required.
