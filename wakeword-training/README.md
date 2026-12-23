# Hey VICE wake-word training

The target phrase is **"hey vice"** only. This workflow runs on GitHub-hosted Ubuntu CPU runners; it does not require or configure a self-hosted runner.

## Training execution

A push changing this directory or its workflow triggers training. The workflow:
1. Installs CPU-only PyTorch and audio dependencies.
2. Clones the upstream openWakeWord trainer and the correct dscripka Piper Sample Generator fork (the trainer imports `generate_samples.py`; the rhasspy package CLI is not API-compatible).
3. Downloads the LibriTTS Piper generator checkpoint.
4. Downloads the pinned openWakeWord ~11-hour false-positive validation feature array and verifies its SHA-256.
5. Generates 10,000 synthetic positive and adversarial-negative samples, plus 2,000 held-out synthetic samples.
6. Applies signal augmentation, trains a 5,000-step first-pass classifier and exports ONNX.
7. Evaluates the generated held-out positive and negative clips and uploads the candidate plus provenance and checksums.

## Important limitations

- GitHub-hosted runners are CPU-only here. This is not RTX 4050 training.
- The first-pass workflow intentionally omits the 17+ GB ACAV100M feature array and external RIR/background audio to stay within hosted-runner disk/time constraints. Signal augmentation and synthetic adversarial negatives are used, but the candidate is a prototype.
- The upstream false-positive feature set represents approximately 11 hours, used for the openWakeWord trainer's false-positive model selection. It is general-purpose, not device-specific.
- Synthetic held-out metrics are not proof of real-world reliability. The local 140-clip corpus remains private and should be evaluated on the Windows device after downloading the artifact. Live microphone acceptance and a long ambient soak remain mandatory before changing VICE's default engine.
- Do not commit personal recordings, microphone captures, model checkpoints, access tokens, or virtual environments.

## Local evidence baseline

Current Sherpa baseline on the target Windows microphone: 7/10 live positives, 0/4 negative trials, median activation latency 875 ms. Offline corpus: 10/20 positives; after onset trimming 12/18. These small samples are diagnostic only; background false activations per hour are not yet measured.
