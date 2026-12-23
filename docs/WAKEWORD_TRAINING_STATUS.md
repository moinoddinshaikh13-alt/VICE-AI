# Hey VICE wake-word training status

The hosted CPU workflow is on `feature/vice-wakeword-training-pipeline`; no self-hosted runner is configured.

The workflow uses the upstream `dscripka/openWakeWord` trainer and the matching `dscripka/piper-sample-generator` fork. It pins CPU PyTorch 2.5.1 to preserve the checkpoint loading behavior expected by the upstream Piper generator, pins SciPy 1.15.3 for the upstream acoustics dependency, and installs the trainer's runtime imports explicitly.

## Current training profile

- Target phrase: Hey VICE.
- 1,000 synthetic positive training clips.
- 1,000 synthetic hard-negative training clips.
- 200 held-out positive and 200 held-out negative clips.
- 1,500 CPU training steps.
- Pinned 11-hour general-purpose false-positive feature set, SHA-256 verified.
- No ACAV100M 2000-hour feature corpus or separate RIR/background audio in this hosted-runner prototype.
- ONNX export, synthetic held-out evaluation, provenance and checksums are required before artifact upload.

This reduced dataset is an initial feasibility candidate only. It is not production-grade, does not establish real-world false activations/hour, and must not replace the current Sherpa production engine without Windows device and ambient-soak acceptance.

## Target-device baseline

Previously measured: 7/10 live positive trials, 0/4 negative trials, median activation latency 875 ms (719–3128 ms range). Offline corpus: 10/20 positive; 12/18 after leading-silence trim; 0/120 negative phrase clips. These small diagnostic sets are not production acceptance evidence. Personal recordings remain private.
