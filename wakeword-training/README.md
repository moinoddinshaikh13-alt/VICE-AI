# Hey VICE wake-word training

Target phrase: **"hey vice"** only. GitHub-hosted Ubuntu CPU runner only; no self-hosted runner.

The workflow installs the openWakeWord source checkout and its explicit training dependencies, downloads the Piper LibriTTS checkpoint and a pinned 11-hour general-purpose false-positive feature set (SHA-256 verified), generates synthetic positive and adversarial-negative speech, computes features, trains a compact first-pass classifier, exports ONNX, evaluates held-out generated clips, and uploads the model/evidence with checksums.

## Hosted CPU prototype constraints

- 1,000 synthetic training positives, 1,000 synthetic training negatives, 200 held-out positives and 200 held-out negatives.
- 1,500 training steps.
- CPU-only; no RTX 4050 GPU.
- The large ACAV100M negative-feature array and external RIR/background recordings are deliberately omitted to fit standard hosted runners.
- This is an initial technical candidate, not production-quality training or proof of Alexa-level wake-word reliability.
- Synthetic held-out results do not replace target-device microphone acceptance or a long ambient false-activation soak.
- Personal recordings remain local and are not committed.
