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


## ACAV100M negative-feature hardening (2026-12-24)

The first 1,000-positive / 1,000-adversarial-negative experiment reached 93% held-out synthetic recall but had an unacceptable 11–13% false-activation rate on 200 synthetic negatives. The upstream trainer's broad ACAV100M negative feature stream had been disabled in the earlier workflow override.

The hosted CPU workflow now downloads a bounded 1 GiB prefix of the official ACAV100M precomputed feature array, validates its NPY header, dtype and dimensions, rewrites a correctly shaped memory-mappable subset, and supplies it as a third negative training class (512 ACAV windows per batch alongside 32 adversarial negatives and 32 positives). This is approximately 6.7 hours of broad speech/noise/music features. It does not upload the 1 GiB data subset as an artifact.

Dataset attribution and license: David Scripka, openWakeWord precomputed features, ACAV100M subset, https://huggingface.co/datasets/davidscripka/openwakeword_features, CC BY-NC-SA 4.0. ACAV100M source: https://acav100m.github.io/. The candidate must retain this non-commercial/share-alike attribution. The dataset is not redistributed in the candidate artifact.

This is an experiment, not an acceptance result. Candidate readiness still requires held-out synthetic evaluation, long ambient false-activation testing, and Windows microphone acceptance.


## Training-input audit correction

A source audit found that the ACAV100M subset was downloaded in the training job but the generated training config still set `feature_data_files={}`. Therefore successful run #39 did **not** actually train on ACAV100M, despite the earlier workflow description. This is corrected in the workflow: the ACAV100M subset is now registered as the `ACAV100M_sample` negative class with 512 examples per batch, alongside 32 adversarial negatives and 32 positives. The subset is 300,000 feature windows (about 6.7 hours at the model's 80 ms frame stride), not 120 hours. Run #39 metrics are a synthetic-only baseline; the next run is the first ACAV100M-backed training experiment.
