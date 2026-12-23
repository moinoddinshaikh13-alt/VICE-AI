# Hey VICE wake-word training status

## Current baseline evidence

The Sherpa-ONNX production listener remains the fallback and default until a candidate passes acceptance.

Previously measured on the local Windows device:
- Live positive detection: 7/10 (70%).
- Live negative trials: 0/4 false activations.
- Median activation latency: 875 ms; observed range 719–3128 ms.
- Offline Sherpa corpus: 10/20 positives detected (50%); 0/120 negative phrase clips activated.
- After trimming leading silence on 18 usable positives: 12/18 (66.7%); 0/120 negatives activated.

These are small-sample diagnostic results, not release-level reliability evidence. No long ambient recording set was measured, so false activations/hour is unknown.

## Work completed locally

- Isolated candidate inference environment with openWakeWord and microWakeWord runtimes.
- Isolated Python 3.12 training environment and CUDA-enabled PyTorch verified on the local RTX 4050.
- openWakeWord trainer source inspected.
- Correct Piper Sample Generator repository identified as the generator expected by the upstream trainer.
- Local positive/negative recordings remain private and are not part of this repository.

## Remaining blockers

1. A sufficiently large and diverse licensed negative/background corpus.
2. A real long-duration false-positive validation recording and matching features.
3. Sufficient varied positive utterances for training and held-out evaluation.
4. A reproducible hosted-runner training execution and exported candidate model.
5. Model evaluation on the Windows target microphone, followed by live latency/false-trigger soak testing.

## Execution constraint

The requested no-self-hosted-runner constraint means GitHub-hosted standard runners are used. Those runners do not provide the user's RTX 4050. CPU training is possible but slower and constrained by runner time and memory. Do not represent a hosted CPU run as local GPU training.

A model is **not ready for device testing** until its exported model and dependencies pass runtime smoke tests. It is **not production-ready** until held-out and long-duration false-activation acceptance passes.
