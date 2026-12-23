# VICE wake-engine candidate benchmark

This is a research workstream. Sherpa-ONNX remains the production baseline until a candidate wins the same target-device tests. Nothing in this document changes VICE's default detector.

## openWakeWord: Windows prototype

The upstream project documents Windows ONNX Runtime inference. Its streaming API accepts 16-bit, 16 kHz audio and recommends 80 ms frames; the project's model API also exposes consecutive-frame patience and score thresholds. The official pre-trained classifiers do not include a Hey VICE model, so a different classifier can validate only runtime integration and throughput, not wake-word accuracy.

Create a separate Python 3.12 environment so experiments cannot change VICE's shared interpreter:

\`\`\`powershell
py -3.12 -m venv .venv-wakebench
.\.venv-wakebench\Scripts\python.exe -m pip install -r wakeword-experiments-requirements.txt
\`\`\`

Prepare a local corpus folder containing 16 kHz mono PCM16 WAV clips. Prefix known positive clips with \`positive_\` and negative/near-word clips with \`negative_\`. Keep unlabelled background clips unprefixed. Do not upload private recordings.

Run the offline throughput benchmark:

\`\`\`powershell
.\.venv-wakebench\Scripts\python.exe scripts\wakeword_engine_benchmark.py --model C:\path\to\hey_vice.onnx --audio-dir C:\path\to\wake-corpus --threshold 0.5 --patience 2 --json-out C:\path\to\openwakeword-report.json
\`\`\`

The benchmark validates mono PCM16/16 kHz inputs, processes 80 ms frames, and records per-clip scores, recall/false activation counts for explicitly prefixed clips, processing real-time factor, per-frame inference latency, CPU time relative to one logical core, and process RSS. It reads audio into memory and does not save or upload PCM. It is an offline benchmark: microphone capture, endpoint recovery, idle CPU and wake-to-ack latency still need a separate Windows test.

## microWakeWord: feasibility gate

microWakeWord's upstream project is designed to produce TensorFlow Lite Micro models for low-power embedded targets, and its documented training flow is an early-release/advanced workflow. It is not treated as a Windows desktop Python runtime. Before adding it to VICE, prove a supported Windows host-side inference bridge for its exported model and measure the bridge overhead against ONNX Runtime. Do not add TensorFlow or embedded toolchains to VICE's production dependencies just to test feasibility.

## Candidate selection gate

- Run the identical labelled positive, near-word-negative and background corpus against the Sherpa baseline and the candidate.
- Keep detector thresholds fixed per reported run; report threshold sweeps separately.
- Measure warm and cold model load, RSS, sustained CPU use, p50/p95 frame inference, positive recall, negative false accepts and background false triggers.
- Run live microphone tests and endpoint-disconnect/reconnect tests on the HP Victus.
- Do not replace Sherpa until a custom Hey VICE model meets the agreed recall/false-accept targets and wins the resource/latency comparison.
