# Hey VICE wake-word training status

## Repository pipeline

The hosted CPU training workflow is in `.github/workflows/hey-vice-training.yml`. It runs on pushes to `feature/vice-wakeword-training-pipeline` that touch training files, and can also be manually dispatched. It does not use self-hosted runners.

The pipeline uses the correct upstream components:
- `dscripka/openWakeWord` trainer.
- `dscripka/piper-sample-generator` fork, which supplies the `generate_samples.py` API expected by the trainer.
- Piper LibriTTS high generator checkpoint.
- Pinned openWakeWord false-positive validation features (11-hour general-purpose feature set).

## First-pass training scope

To fit a standard hosted runner, this is a 5,000-step CPU prototype with 10,000 synthetic positive/adversarial-negative samples and 2,000 synthetic held-out samples. It omits the 17+ GB ACAV100M feature file and external background/RIR audio. It therefore must not be represented as production-grade or as RTX 4050 GPU training.

The workflow exports ONNX, evaluates generated held-out clips, records provenance and checksums, and uploads a 30-day artifact.

## Target-device baseline

Previously measured on the local Windows device:
- Live Sherpa positive detection: 7/10 (70%).
- Live negative trials: 0/4 false activations.
- Median live activation latency: 875 ms; observed range 719–3128 ms.
- Offline Sherpa corpus: 10/20 positives (50%); 0/120 negative phrase clips activated.
- After leading-silence trim on 18 usable positives: 12/18 (66.7%); 0/120 negatives activated.

These small samples are diagnostics only. The 140 local recordings remain private and are not committed. Once a candidate artifact exists, it must be tested on the Windows target microphone and long ambient audio before any production switch.
