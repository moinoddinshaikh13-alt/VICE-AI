# Wake-word reliability milestone — 2026-12-23

**Current implementation branch:** `feature/vice-wake-engine-rebuild`

This milestone supersedes the earlier optional third-party wake-backend experiment. The supported production baseline is Sherpa-ONNX; the optional candidate engines are openWakeWord ONNX CPU and microWakeWord TFLite CPU. No vendor credential or external wake-model service is required.

## Current implementation

- Exact activation phrase: `Hey VICE`; standalone `VICE` is a negative control.
- Sherpa remains the default and is not replaced automatically.
- Candidate selection is explicit and fails closed if local runtimes or model assets are missing.
- Candidate model identity, local model files, finite probability thresholds and stream reset/recovery are validated.
- The live acceptance script measures actual listener behavior without saving microphone audio.
- The corpus collector and same-corpus comparison runner are local-only tools. The user must collect consenting-speaker recordings before accuracy can be assessed.

## Hosted validation

Run #1156 passed all three jobs on commit `ed5feab0c47805322aab061b73302f96913974e6`: full Python regression/AST audit, Sherpa real-model acoustic smoke, and Windows candidate CPU-runtime smoke.

Run #1157 was interrupted by the next commit while its audit step was being introduced. Run #1158 validates the subsequent manifest checks and audit cleanup; its final result must be recorded before this milestone is closed.

## Remaining acceptance

Hosted smoke tests do not establish recall or false-activation performance on the HP Victus. Collect a balanced local corpus across consenting speakers, microphone/headset types, and quiet/noisy conditions. Evaluate all engines on identical held-out clips. Then run live 30-positive/30-negative trials, endpoint removal/reconnect checks, and a long-session soak on the target laptop. Do not claim Alexa-equivalent behavior or the ten-hour false-activation target until those measurements exist.
