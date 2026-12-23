# Optional Porcupine wake-word engine — Hey VICE

## Why this option exists

The current Sherpa-ONNX open-vocabulary KWS model is small and fully local, but its custom `Hey VICE` acoustic acceptance test has not demonstrated reliable detection. The test has been skipped when the synthetic positive phrase is not recognized. Do not treat that skip as a successful wake-word accuracy result.

Porcupine is an optional dedicated wake-word engine intended for always-listening interfaces. It supports custom phrase models and processes microphone frames locally. VICE keeps Sherpa as its offline fallback; no existing ASR model or conversation model is changed.

## Privacy and account requirements

- Picovoice requires an AccessKey. Create one in the Picovoice Console.
- The one-time model-generation request sends the phrase text `Hey VICE` to Picovoice to create the Windows `.ppn` file. This setup script does not record or upload microphone audio.
- Runtime wake-word inference is performed on-device by Porcupine. The AccessKey is read just in time from Windows Credential Manager.
- Picovoice controls AccessKey authentication and usage terms. Audio inference is local, but do not assume first-run or ongoing AccessKey validation works without connectivity; offline-start behaviour must be tested before treating this backend as fully offline.
- VICE stores the AccessKey in its isolated `ServiceCredentialVault` namespace in Windows Credential Manager. It is not written to the BYOK provider picker, app config, environment, SQLite, logs, backups or Git.
- The generated model is stored under `%LOCALAPPDATA%\ViceAI\models\porcupine\` and is not committed to the repository.
- Porcupine is optional. Without the key, model file or optional package, VICE continues to use the existing Sherpa detector.

## Setup on Windows

1. Install the optional dependency into the same Python environment used by VICE:

   ```powershell
   python -m pip install -r voice-optional-requirements.txt
   ```

2. Generate the custom Windows model:

   ```powershell
   python scripts/setup_porcupine_wakeword.py
   ```

   The script prompts for the AccessKey with hidden input, stores it in Windows Credential Manager, then requests the model. It does not echo or save the key to a file.

3. Restart VICE. In auto mode, VICE selects Porcupine only when the package, Credential Manager key and local `.ppn` model are all available. If Porcupine still cannot initialize, VICE logs a sanitized warning and falls back to Sherpa; explicit `porcupine` mode reports the error instead.

5. To force a specific backend for diagnosis, set `VICE_WAKEWORD_ENGINE=porcupine` or `VICE_WAKEWORD_ENGINE=sherpa`. Remove the variable to use the configured default (`auto`). This variable selects a backend only; it never contains a secret.

## Sensitivity and performance

VICE starts with Porcupine sensitivity `0.55`. Higher sensitivity can reduce missed detections but can increase false activations; tune only against both positive and negative speech samples. The engine's native frame size is used instead of the Sherpa 80 ms frame, reducing capture batching overhead. This does not guarantee Alexa-equivalent performance: the actual microphone array, driver, room acoustics and speaker pronunciation still need live testing.

## Acceptance requirements

Run the live acceptance test on the HP Victus with the built-in microphone and each headset used in practice. Record at least 30 positive `Hey VICE` attempts and at least 30 negative/near-sounding controls in a quiet room and a normal-use room. Report:

- Recall and false activations per hour.
- Time from the end of the phrase to activation.
- Actual input endpoint and host API.
- Per-attempt RMS/peak/clipping and whether audio frames continue arriving.
- Whether detection continues after 10, 30 and 60 minutes.
- Device removal/reconnection and Windows default endpoint changes.

Use the live acceptance tool on the laptop (run it from the VICE Python environment):

```powershell
python scripts/wakeword_live_acceptance.py --engine auto --attempts 30 --negative-attempts 30
python scripts/wakeword_live_acceptance.py --engine auto --soak-seconds 600
```

The first command measures live wake recall and approximate latency from the first captured frame above a configurable mic-energy threshold to the wake callback. The second checks continuous microphone-frame progress for ten minutes and fails on stalls or unexpected wake triggers. Both tools retain no PCM audio.

A passing unit test or hosted CI run is not proof of acoustic accuracy. Do not claim Alexa-equivalent performance until these measurements pass on the target laptop.
