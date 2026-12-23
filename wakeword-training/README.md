# Hey VICE wake-word training

This directory contains the reproducible training configuration and hosted-runner workflow for the single wake phrase **"hey vice"**.

## Privacy and execution model

- Personal microphone recordings and the local wake corpus are never committed or uploaded automatically.
- Virtual environments, caches, downloaded TTS checkpoints, and generated WAVs are machine-local and are not repository assets.
- Training is dispatched on a GitHub-hosted runner only. No self-hosted runner is required.
- Standard GitHub-hosted runners do not expose an NVIDIA GPU. The workflow therefore uses CPU execution and conservative resource limits. It must not claim RTX 4050/CUDA acceleration.
- The 140-clip personal corpus is an evaluation seed, not a production training corpus. Keep it local and use it as a held-out set.

## Important model-quality gate

A model is not considered test-ready merely because training completes. Before promoting a candidate, evaluation must include:
1. A held-out positive set with varied speakers, distances, speaking rates and microphone conditions.
2. Diverse negative speech, including near-confusions such as "vice versa".
3. Real background audio of sufficient duration to calculate false activations per hour.
4. Live microphone acceptance on the target Windows device.

Do not report false-accepts/hour from short phrase clips. The upstream openWakeWord trainer assumes a long false-positive validation set; a short corpus cannot satisfy that requirement.

## Upstream trainer

The trainer source is cloned by the workflow from [openWakeWord](https://github.com/dscripka/openWakeWord). Its synthetic positive generation uses [Piper Sample Generator](https://github.com/rhasspy/piper-sample-generator). Upstream source is fetched at workflow time; it is not vendored into VICE.

The complete upstream trainer also requires negative feature data, room impulse responses, background audio and a long false-positive validation recording. Supply appropriately licensed assets before running a full training job. Do not substitute empty or fabricated feature/validation files.

## Local assets

Expected private/local corpus location:
`%LOCALAPPDATA%\ViceAI\wake-corpus`

Expected training output is kept outside the source tree until reviewed:
`%LOCALAPPDATA%\ViceAI\wakeword-candidates\hey-vice`

Never commit personal recordings, API keys, access tokens, or virtual-environment folders.
