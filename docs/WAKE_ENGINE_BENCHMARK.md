# VICE wake-engine candidate benchmark

This is a research workstream. Sherpa-ONNX remains the production baseline until a candidate wins the same target-device tests. Nothing in this document changes VICE's default detector.

## openWakeWord: Windows prototype

The upstream project documents Windows ONNX Runtime inference. Its streaming API accepts 16-bit, 16 kHz audio and recommends 80 ms frames; the project's model API also exposes consecutive-frame patience and score thresholds. The official pre-trained classifiers do not include a Hey VICE model, so a different classifier can validate only runtime integration and throughput, not wake-word accuracy.

Create a separate Python 3.12 environment so experiments cannot change VICE's shared interpreter:

```powershell
py -3.12 -m venv .venv-wakebench
.\.venv-wakebench\Scripts\python.exe -m pip install -r wakeword-experiments-requirements.txt
```

Prepare a local corpus folder containing 16 kHz mono PCM16 WAV clips. Prefix known positive clips with `positive_` and negative/near-word clips with `negative_`. Keep unlabelled background clips unprefixed. Do not upload private recordings.

Run the offline throughput benchmark:

```powershell
.\.venv-wakebench\Scripts\python.exe scripts\wakeword_engine_benchmark.py --model C:\path\to\hey_vice.onnx --audio-dir C:\path\to\wake-corpus --threshold 0.5 --patience 2 --json-out C:\path\to\openwakeword-report.json
```

The benchmark validates mono PCM16/16 kHz inputs, processes 80 ms frames, and records per-clip scores, recall/false activation counts for explicitly prefixed clips, processing real-time factor, per-frame inference latency, CPU time relative to one logical core, and process RSS. It reads audio into memory and does not save or upload PCM. It is an offline benchmark: microphone capture, endpoint recovery, idle CPU and wake-to-ack latency still need a separate Windows test.

## microWakeWord: Windows prototype

The upstream microWakeWord project trains models intended for TensorFlow Lite Micro. For desktop evaluation, the Open Home Foundation's separate `pymicro-wakeword` package provides a streaming Python API backed by a precompiled TensorFlow Lite C library. Its wheel bundles the Windows x86-64 runtime, while `pymicro-features` supplies the 10 ms streaming audio frontend. This avoids installing the full TensorFlow training stack in VICE.

Install the same isolated benchmark environment above. Use a microWakeWord JSON model config with its adjacent `.tflite` model and run:

```powershell
.\.venv-wakebench\Scripts\python.exe scripts\microwakeword_engine_benchmark.py --config C:\path\to\hey_vice.json --audio-dir C:\path\to\wake-corpus --json-out C:\path\to\microwakeword-report.json
```

The harness follows the candidate's native 10 ms PCM16 streaming interface and records model load time, per-chunk processing, CPU time, RSS, and labelled-corpus recall/false activations. Keep its model threshold in the JSON config for the baseline run; an override is recorded explicitly in the report.

The upstream project still describes custom training as an advanced/early workflow. Its built-in phrases are for checking runtime compatibility only. A custom Hey VICE model and a representative positive/near-word/background corpus are required before accuracy can be judged. Do not install TensorFlow or the model-training toolchain into VICE's production environment.

## Candidate selection gate

- Run the identical labelled positive, near-word-negative and background corpus against the Sherpa baseline and the candidate.
- Keep detector thresholds fixed per reported run; report threshold sweeps separately.
- Measure warm and cold model load, RSS, sustained CPU use, p50/p95 frame inference, positive recall, negative false accepts and background false triggers.
- Run live microphone tests and endpoint-disconnect/reconnect tests on the HP Victus.
- Do not replace Sherpa until a custom Hey VICE model meets the agreed recall/false-accept targets and wins the resource/latency comparison.


## Building the labelled Hey VICE corpus

The repository does not contain a user-recorded corpus. Do not substitute built-in Hey Jarvis/Alexa clips or generated speech for real Hey VICE positive samples. Use the local, consent-based collector after installing VICE's existing `sounddevice` and `numpy` dependencies:

```powershell
.\.venv\Scripts\python.exe scripts\collect_wakeword_corpus.py --output "$env:LOCALAPPDATA\ViceAI\wake-corpus" --speaker-id speaker_01 --takes 10
```

It records 10 takes each of the positive phrase, near-word negatives and background speech by default. Use pseudonymous speaker IDs, obtain each speaker's consent, avoid bystanders, and keep the corpus local. The collector writes mono 16 kHz PCM16 WAVs plus a JSONL label manifest. It does not upload audio or train a model. Add separate speakers and quiet/noisy-room conditions before drawing conclusions.

Compare each model on the same corpus:

```powershell
.\.venv\Scripts\python.exe scripts\compare_wakeword_engines.py --engine sherpa --model "$env:LOCALAPPDATA\ViceAI\models\sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20" --corpus "$env:LOCALAPPDATA\ViceAI\wake-corpus" --json-out sherpa-corpus-report.json
.\.venv\Scripts\python.exe scripts\compare_wakeword_engines.py --engine openwakeword --model "C:\path\to\hey_vice.onnx" --melspec "C:\path\to\melspectrogram.onnx" --embedding "C:\path\to\embedding_model.onnx" --corpus "$env:LOCALAPPDATA\ViceAI\wake-corpus" --json-out openwakeword-corpus-report.json
.\.venv\Scripts\python.exe scripts\compare_wakeword_engines.py --engine microwakeword --model "C:\path\to\hey_vice.json" --corpus "$env:LOCALAPPDATA\ViceAI\wake-corpus" --json-out microwakeword-corpus-report.json
```

The comparison runner reports per-label hits, misses/false activations, first detection offset and frame-processing latency. Sherpa is the baseline. Thresholds must be calibrated and reported separately; a model comparison is valid only when the same held-out recordings are used. The scripts prepare and evaluate the corpus, but actual recording and model training remain local steps because VICE needs your voice, consenting additional speakers, and representative room/background audio.
