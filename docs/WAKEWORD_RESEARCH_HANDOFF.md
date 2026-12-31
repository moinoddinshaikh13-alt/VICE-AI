# VICE Wake-Word Research & Recovery Handoff

**Purpose:** preserve the complete known wake-word investigation so it can be resumed later without repeating setup, benchmarks or diagnostic work.  
**Status:** ON HOLD by user; resume after the other VICE reset phases, with wake-word work deliberately scheduled last.  
**Last consolidated:** 24 December 2026  
**Production baseline:** Sherpa-ONNX streaming keyword spotting (CPU)  
**Experimental candidate:** custom openWakeWord ONNX model for the exact phrase **“Hey VICE”**  
**Do not treat this document as proof that the candidate is production-ready.**

---

## 1. Resume instructions — read this first

When wake-word work is resumed:

1. Read this document completely, then inspect the referenced branch heads and artifacts before running anything.
2. Do not repeat the old benchmarks or regenerate the synthetic corpus unless a specific missing artifact or changed hypothesis requires it.
3. Do not replace, retrain over, delete or overwrite the current candidate artifact.
4. Do not change the production Sherpa engine while investigating the openWakeWord candidate.
5. Keep the production and experimental environments isolated.
6. First restore/verify the saved artifacts and reproduce the last known scoring report. Then continue with the **per-clip diagnostic analysis** described in Section 12.
7. Do not claim Alexa-equivalent performance from synthetic data. The actual target is reliable, low-latency activation on the HP Victus, with very low false activations in ordinary speech and background noise.

**User's requested activation phrase:** only “Hey VICE”. The user does not want standalone “VICE” to activate the assistant. A wake acknowledgement should follow quickly, for example a varied short phrase such as “VICE: Hello! How can I help?” The user explicitly compared the desired immediacy to Alexa.

---

## 2. Original problem statement

The user reported that wake-word detection was failing roughly **4 out of 5 attempts** in normal use. The experience was inconsistent: sometimes VICE detected a phrase, sometimes it did not; on some tests it appeared to detect before the user began speaking or while unrelated speech was occurring. The user wanted:

- One phrase only: **“Hey VICE”**.
- Fast activation, comparable in feel to Alexa.
- A natural, immediate acknowledgement after activation, with several randomized acknowledgement phrases rather than one repetitive response.
- Reliable repeated activation without restarting VICE.
- No spurious activations from ordinary speech, near-sounding words or background audio.
- Stable microphone ownership and recovery when Windows changes the default input device or a headset is removed/reconnected.

The initial production listener used Sherpa-ONNX. The later openWakeWord work is an experimental custom model investigation, not a proven replacement.

---

## 3. Branches and source history

The following branch names and heads were observed in the repository. They represent distinct stages of the wake-word work; do not assume they are all merged into `vice-reset`.

| Branch | Observed head | Role / notes |
|---|---|---|
| `vice-reset` | `5acbbaed84beca1ffbde10e3464ef0324b46fb49` | Current project branch at the time this handoff was written. Contains the production Sherpa implementation and its regression tests. |
| `feature/vice-wake-engine-rebuild` | `79a03fec6636180863f9b2eacc8f3097b0dd0c89` | Engine evaluation/rebuild work. Contains engine comparison tools, openWakeWord and microWakeWord candidate runtime support, live acceptance scripts, and the 23 Dec wake reliability milestone. |
| `feature/vice-wakeword-training-pipeline` | `d2c5f1693372c76ec1192d2916f1798f66e7cf81` | Hosted CPU openWakeWord training pipeline. Includes `.github/workflows/hey-vice-training.yml`, `wakeword-training/hey-vice.yml`, training status and evaluation tooling. |
| `feature/wakeword-alexa-reliability` | `578f3c755f3a0f2f7f537c4ae0e61fa71dc06e0a` | Earlier production wake reliability acceptance/diagnostic work: live latency, long-session soak, Credential Manager setup and reliability tests. |
| `feature/wakeword-rebuild` | `bbe3a4919741524f1d3f58fc15a7073cab5c23a3` | Earlier Sherpa wake service rebuild: stream lifecycle, microphone-change recovery, status reporting and model validation. |
| `feature/vice-wake-engine-rebuild` history | commit `ed5feab0c47805322aab061b73302f96913974e6` | Candidate model validation hardening; hosted Run #1156 passed the three stated jobs. |
| `feature/vice-complete-refinement` | `fbcd9d7f569b2ac831100807618aa82263194e67` | Production voice/wake-word and Qwen3-ASR source/test checkpoint documented in the 20 Dec validation milestone. |

**Important:** the exact training branch head above is the branch head observed during repository review, not proof that the local Run #47 candidate was produced from that exact commit. The local candidate run and artifacts have their own provenance; preserve the artifact metadata when resuming.

Useful repository files on the wake-engine branch:
- `docs/WAKE_ENGINE_BENCHMARK.md`
- `validation-milestones/wakeword-alexa-reliability-2026-12-23.md`
- `scripts/wakeword_engine_benchmark.py`
- `scripts/compare_wakeword_engines.py`
- `scripts/wakeword_live_acceptance.py`
- `scripts/collect_wakeword_corpus.py`
- `scripts/evaluate_openwakeword_candidate.py`
- `vice/wakeword.py`
- `vice/wakeword_engines.py`
- `vice/wake_acknowledgements.py`
- `tests/test_wakeword.py`
- `tests/test_wakeword_real_model.py`
- `tests/test_wakeword_live_acceptance.py`
- `tests/test_wake_acknowledgements.py`

Training branch files:
- `.github/workflows/hey-vice-training.yml`
- `docs/WAKEWORD_TRAINING_STATUS.md`
- `wakeword-training/README.md`
- `wakeword-training/hey-vice.yml`
- `scripts/evaluate_openwakeword_candidate.py`

---

## 4. Production Sherpa baseline — keep intact

### Architecture

- Production wake detection is a dedicated **Sherpa-ONNX streaming KeywordSpotter**, running on CPU.
- It is separate from full-sentence ASR. Once the wake event is confirmed, the existing voice pipeline takes over speech recognition.
- The listener owns one microphone stream and reports health from its capture worker.
- The production implementation uses 16 kHz audio, mono PCM16 frames of 1,280 samples (80 ms), one CPU thread and bounded stream retry/recovery.
- The current checked-in `vice/wakeword.py` validates model assets and currently requires both `@VICE` and `@HEY_VICE` keyword entries.
- The current source's accepted phrase set is `WAKE_PHRASES = {"vice", "hey vice"}`; the constructor's configuration label is still `vice`. Therefore **standalone VICE has not been removed from the current production implementation**.
- The current model files use chunk-16 encoder INT8, decoder FP32 and joiner INT8 assets.

### Production model location

The user's Sherpa model directory previously referenced:
`%LOCALAPPDATA%\\ViceAI\\models\\sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20`

Model assets expected by the source:
- `tokens.txt`
- `encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx`
- `decoder-epoch-13-avg-2-chunk-16-left-64.onnx`
- `joiner-epoch-13-avg-2-chunk-16-left-64.int8.onnx`
- `keywords.txt`

### Important source correction already made

At commit `fbcd9d7f569b2ac831100807618aa82263194e67`, the Sherpa loop was corrected to inspect `get_result()` immediately after each `decode_stream()` call and reset the stream as soon as a result is returned. Previously it decoded all queued frames before checking the result, which could allow a transient keyword result to be overwritten by a later frame. A regression test reproduced that exact lifecycle failure.

The production assets were also changed to the accuracy-oriented chunk-16 INT8 encoder/joiner with FP32 decoder. The real-model CI smoke passed official English sample audio with both chunk-16 FP32 and production chunk-16 INT8 variants.

### Existing validation evidence and limits

- Fast validation Run #127, ID `50623071874`, passed on `fbcd9d7f569b2ac831100807618aa82263194e67`: 1,675 tests passed, 16 skipped, compileall passed.
- Sherpa real-model smoke passed on that exact source tree.
- The custom eSpeak-generated “Hey VICE” test was **skipped**, not passed: the same eSpeak voice could not pass the known-keyword “LIGHT UP” control, so it was not a valid acoustic proxy.
- This evidence validates source/regression behavior and an official sample smoke. It does **not** establish that the user's microphone, voice, pronunciation or room conditions are accepted reliably.

### Prior Sherpa live acceptance measurements

An earlier training-status document records a small diagnostic baseline of:
- 7/10 live positive trials.
- 0/4 negative trials.
- Median activation latency 875 ms, with a 719–3,128 ms range.
- Offline corpus: 10/20 positive; 12/18 after leading-silence trim; 0/120 negative phrase clips.

These were explicitly described as small diagnostic sets, not production acceptance. Do not combine them with the later openWakeWord Run #47 metrics; they are different engines/experiments and different datasets.

---

## 5. openWakeWord custom “Hey VICE” candidate — exact paused experiment

### Why it exists

Because the production wake experience was not reliable enough, a separate custom openWakeWord model was trained as an alternative candidate. It must remain isolated from the production Sherpa path until it passes the same target-device evaluation.

openWakeWord uses an ONNX classifier/runtime and is **not directly interchangeable with the Sherpa model format**. A model file cannot simply be dropped into the Sherpa model directory.

### Local candidate environment and files

Candidate ONNX:
`C:\\Users\\moino\\OneDrive\\Pictures\\VICE-AI\\hey-vice-candidate-run47\\hey_vice.onnx`

Isolated Python environment:
`C:\\Users\\moino\\VICE-Wakeword-Test\\.venv`

Do not install experimental openWakeWord dependencies into VICE's shared production Python environment.

The candidate is a separate local artifact. It was not found in the current `vice-reset` repository tree, and the ONNX file should not be assumed to be committed to Git.

### Run and artifact provenance recorded in the investigation

- Training run: **Run #47**.
- Dataset-generation artifact: **artifact ID `17766412722`**, generated in Run #42; retention was reported to expire on **31 December 2026**.
- Candidate clips ZIP artifact: **artifact ID `17766412722`** was referenced for the generated clip artifact in the conversation record; verify its actual artifact name/contents before relying on it.
- Feature checkpoint artifact: **artifact ID `17770423603`**.
- Preserve original run metadata, training logs, model export, held-out predictions and checksums. If artifact IDs or retention have expired, do not silently regenerate; first determine what is missing and whether the local candidate remains reproducible.

**Artifact ID caution:** the prior investigation notes associate ID `17766412722` with the Run #42 generated dataset/clip archive. Verify the artifact listing and contents on resume because the exact archive naming was not independently re-opened while compiling this handoff.

### Training approach and known configuration concerns

The repository training workflow uses the upstream `dscripka/openWakeWord` trainer and the matching `dscripka/piper-sample-generator` fork. It pins CPU PyTorch 2.5.1 for checkpoint compatibility and SciPy 1.15.3 for the upstream acoustics dependency.

The training config on the training branch includes:
- Target phrase: `hey vice`.
- Negative phrases: `vice versa`, `hey device`, `hey voice`.
- 5,000 synthetic positive samples and 1,000 validation positives.
- 1,500 training steps.
- 56 Piper generation batch size; augmentation batch size 8.
- DNN model, layer size 32.
- `rir_paths: []`.
- `background_paths: []`.
- `feature_data_files: {}` in the checked-in YAML snapshot.
- Target false positives/hour parameter 0.2.

The hosted training pipeline was iteratively improved to use a bounded ACAV100M negative-feature subset. A source audit found an earlier workflow downloaded the subset but left `feature_data_files={}`, so an earlier run did not actually train on ACAV100M. The workflow was corrected to register the subset as an `ACAV100M_sample` negative class with 512 examples per batch, alongside 32 adversarial negatives and 32 positives. The subset was described as 300,000 feature windows (~6.7 hours at 80 ms stride), not 120 hours. This training-pipeline correction is distinct from the local Run #47 candidate unless its provenance confirms that it used the corrected configuration.

No custom RIR or background recordings were configured in the YAML snapshot. This is a plausible robustness gap, not a proven cause of the candidate's false negatives. Do not retrain merely because this hypothesis exists.

---

## 6. Run #47 evaluation findings — do not lose these

### Synthetic evaluation

At threshold **0.5**, the candidate's reported synthetic held-out evaluation was:
- Positive recall: **0.785 (785 / 1,000)**.
- Negative false activations: **9 / 1,000 (0.009)**.

This is not acceptable evidence for deployment. About 21.5% of positive examples scored below the threshold, while a small number of negatives scored above it. A threshold change alone cannot simultaneously recover all missed positives and remove all false activations unless the distributions separate better than the reported result suggests.

The positive score distribution had a substantial low-scoring subset (215 below 0.5); nine negative examples exceeded the threshold. The per-clip identity and score details need to be recovered from the saved report/artifacts.

### Live microphone evaluation

- One live run: **7/10** trials reached at least 0.5.
- A later 20-trial run after a 60-second warm-up: only **7/20** reached at least 0.5.
- The user reported that all recorded attempts audibly contained “Hey VICE”.
- Replay was deterministic.
- Frame-alignment investigation found that best-per-recording alignment improved scores, but no single fixed frame shift solved the failures.
- Resampling method changes did not explain the problem.
- The observed behavior was not simply a cold-start-only problem because the later run was performed after a 60-second warm-up.

Do not overstate these results: 7/20 is a diagnostic observation, not a stable estimate of real-world recall.

### What the findings rule out or weaken

- **A single fixed frame offset:** not supported; no one shift repaired all recordings.
- **Resampling choice alone:** not supported by the tested variants.
- **Cold startup as the sole cause:** weakened by the warmed 20-trial run.
- **A simple threshold-only fix:** not supported by the synthetic score overlap.
- **Nondeterministic model replay:** weakened by deterministic replay of the same recording.

### What remains plausible but unproven

- Acoustic mismatch between synthetic Piper training voices and the user's real voice/microphone/room.
- Missing or insufficient room impulse response (RIR), noise and background augmentation.
- Training corpus phonetic/prosodic diversity or positive clip quality.
- A mismatch between generated training examples and the live microphone distribution.
- Specific speaker, syllable timing, pronunciation, pause or leading-silence effects.
- Model score calibration and feature-window aggregation behavior.

These are hypotheses to test against per-clip evidence, not conclusions. Do not retrain until the diagnostic step in Section 12 identifies a supported failure pattern.

---

## 7. Important separate experiments — do not conflate them

### Earlier Porcupine experiment

- `pvporcupine==4.0.3` was installed and verified.
- Porcupine requires a Picovoice access key, which introduces an account/key setup dependency.
- This was not selected as the production path.
- The later 23 Dec wake-engine milestone superseded the optional third-party backend experiment: the supported baseline is Sherpa, with openWakeWord ONNX and microWakeWord TFLite as optional candidate engines. No vendor credential is required for the chosen baseline/candidate path.

### microWakeWord

- microWakeWord is a separate TFLite-oriented candidate runtime, not the same model format as openWakeWord ONNX or Sherpa-ONNX.
- The repository has a Windows evaluation path using `pymicro-wakeword` and `pymicro-features`.
- No evidence in the preserved Run #47 record establishes a custom microWakeWord Hey VICE candidate passing the target device. Treat it as an alternative to evaluate only if the openWakeWord path is abandoned for a documented reason.

### Sherpa reliability milestone — 23 Dec

The `feature/vice-wake-engine-rebuild` milestone says:
- Exact activation phrase target is “Hey VICE”; standalone VICE is intended as a negative control in that experimental work.
- Sherpa remains default and is not automatically replaced.
- Candidate selection is explicit and fails closed if assets/runtimes are absent.
- Model identity, local assets, finite thresholds, stream reset/recovery are validated.
- Live acceptance does not save microphone audio.
- Local corpus collection is consent-based and not uploaded.
- Hosted Run #1156 passed three jobs on `ed5feab0c47805322aab061b73302f96913974e6`: full Python regression/AST audit, Sherpa real-model acoustic smoke, and Windows candidate CPU-runtime smoke.
- Run #1157 was interrupted by a subsequent commit; Run #1158 was intended to validate subsequent manifest/audit cleanup. Verify its final result before claiming the milestone fully closed.
- Target-device acceptance still requires a balanced corpus and live 30-positive/30-negative trials, endpoint removal/reconnect and a long-session soak.

---

## 8. Existing commands and test procedures

### Sherpa live acceptance command previously used

From the repository's Windows environment:
```powershell
.venv\Scripts\python.exe .\scripts\wakeword_live_acceptance.py --engine sherpa --attempts 10 --negative-attempts 10 --timeout 5
```

This was used in the earlier Sherpa investigation. It produced variable latency observations, including a reported first hit around 724 ms and another around 3,282 ms. These were not a full acceptance result.

### Isolated openWakeWord benchmark setup

The repository benchmark documentation recommends a separate Python 3.12 environment:
```powershell
py -3.12 -m venv .venv-wakebench
.\.venv-wakebench\Scripts\python.exe -m pip install -r wakeword-experiments-requirements.txt
```

For the local Run #47 environment, the known path is:
`C:\\Users\\moino\\VICE-Wakeword-Test\\.venv`

Do not assume `.venv-wakebench` and `VICE-Wakeword-Test\.venv` are the same environment.

### Offline candidate benchmark

The documented benchmark command shape:
```powershell
.\.venv-wakebench\Scripts\python.exe scripts\wakeword_engine_benchmark.py --model C:\path\to\hey_vice.onnx --audio-dir C:\path\to\wake-corpus --threshold 0.5 --patience 2 --json-out C:\path\to\openwakeword-report.json
```

The benchmark processes mono PCM16/16 kHz audio in 80 ms frames and records per-clip scores, labelled recall/false activations, real-time factor, per-frame inference latency, CPU time and process RSS. It is offline evaluation only; it does not measure microphone capture, endpoint recovery or wake-to-ack latency.

### Candidate runtime smoke

Use the branch's documented candidate runtime smoke script only after inspecting its current arguments and dependencies:
`scripts/wakeword_candidate_runtime_smoke.py`

### Corpus collection

The repository collector is designed for local, consent-based recordings:
```powershell
.\.venv\Scripts\python.exe scripts\collect_wakeword_corpus.py --output "$env:LOCALAPPDATA\ViceAI\wake-corpus" --speaker-id speaker_01 --takes 10
```

It records positive phrase, near-word negatives and background speech, writes mono 16 kHz PCM16 WAVs plus a JSONL label manifest, and does not upload audio. Use pseudonymous speaker IDs and obtain consent from every participant. Keep personal recordings local.

### Same-corpus comparison

The benchmark guide documents the following comparison shape:
```powershell
.\.venv\Scripts\python.exe scripts\compare_wakeword_engines.py --engine sherpa --model "$env:LOCALAPPDATA\ViceAI\models\sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20" --corpus "$env:LOCALAPPDATA\ViceAI\wake-corpus" --json-out sherpa-corpus-report.json

.\.venv\Scripts\python.exe scripts\compare_wakeword_engines.py --engine openwakeword --model "C:\path\to\hey_vice.onnx" --melspec "C:\path\to\melspectrogram.onnx" --embedding "C:\path\to\embedding_model.onnx" --corpus "$env:LOCALAPPDATA\ViceAI\wake-corpus" --json-out openwakeword-corpus-report.json

.\.venv\Scripts\python.exe scripts\compare_wakeword_engines.py --engine microwakeword --model "C:\path\to\hey_vice.json" --corpus "$env:LOCALAPPDATA\ViceAI\wake-corpus" --json-out microwakeword-corpus-report.json
```

All engines must be evaluated on the same held-out recordings. Thresholds must be fixed and recorded per run; threshold sweeps should be reported separately.

---

## 9. Audio capture and endpoint reliability requirements

A separate earlier diagnosis identified Windows Core Audio endpoint identity as a key integration requirement. Do not reduce this to matching a friendly headset name.

Required design:
- Query `IMMDeviceEnumerator.GetDefaultAudioEndpoint` for the current Windows capture endpoint.
- Obtain the endpoint's stable Windows device ID.
- Match that endpoint to the corresponding PortAudio/WASAPI capture device.
- Monitor endpoint identity changes, not only display-name changes.
- When Windows changes the default endpoint or a headset is removed, signal the active capture owner, close the old stream and reopen against the newly resolved endpoint.
- Reuse the same resolver for push-to-talk so wake listening and PTT agree on the current input device.
- Handle device removal, invalidation and reconnect without requiring an application restart.
- Keep one clear microphone stream owner; avoid two listeners competing for the same device.
- Surface health and last-error state so “listening” cannot be inferred from a living thread alone.

Also test:
- Wake listener ↔ push-to-talk handoff.
- Orb/UI start-stop toggles and repeated start/stop.
- TTS playback not being detected as a wake phrase.
- Listener re-arming after a wake event.
- Headset unplug/replug and Windows default-device changes.
- Sleep/resume and long-session stability.

The user's prior diagnosis emphasized that Windows Core Audio endpoint integration was the likely root area for device-switch recovery—not simply Vosk, Faster-Whisper or headset-name matching. That diagnosis applies to endpoint recovery; it does not explain the separate openWakeWord model-score misses by itself.

---

## 10. Production ASR is separate from wake detection

Do not confuse the wake detector with full-sentence ASR.

The 20 Dec production voice milestone on `feature/vice-complete-refinement` records:
- Sherpa is the low-resource CPU wake detector.
- Qwen3-ASR is the preferred full-sentence ASR engine.
- Faster-Whisper is a fallback, not a concurrently resident second ASR model.
- Qwen worker uses UTF-8 standard streams and ASCII-escaped JSON-lines output for Unicode/Hindi safety.
- Qwen-ASR CUDA selection uses a 2.5 GiB free-VRAM threshold (3 GiB selects CUDA; 2 GiB selects CPU in the documented test).
- Model-load/inference duration and device are logged.
- Worker startup is bounded to 60 seconds; inference timeout scales from 20 to 60 seconds with audio duration.
- Failed workers are stopped before fallback and cooled down for 60 seconds to avoid repeated stalls and ASR model overlap.
- The main Ollama conversation model remains separate.

This is useful context for the final integration phase but is not a fix for openWakeWord classifier accuracy.

---

## 11. Acknowledgement behavior requirement

The desired user experience is not merely a detection event. After a confirmed “Hey VICE”:
1. Wake recognition should be fast and reliable.
2. The listener should hand off cleanly to the conversational voice pipeline.
3. VICE should acknowledge immediately with a short, natural phrase.
4. Acknowledgements should vary among a controlled set so they do not sound robotic.
5. Acknowledgement audio must not retrigger the detector.
6. If the wake is false or uncertain, VICE should not speak unnecessarily.

The repository contains `vice/wake_acknowledgements.py` and `tests/test_wake_acknowledgements.py` on the wake-engine branch. Inspect their current implementation before modifying; do not duplicate a second acknowledgement system.

---

## 12. Exact next diagnostic sequence when resumed

**Do not start with retraining.** Start by diagnosing the existing Run #47 candidate.

### Step 1 — Verify and preserve artifacts
- Verify the local ONNX path and compute SHA-256.
- Verify the local isolated environment and installed package versions.
- Inspect Run #47 logs/provenance and confirm the training commit/config.
- Check the Run #42 dataset-generation artifact and feature checkpoint artifact IDs.
- Preserve copies of all current artifacts and reports before running anything.
- If any artifact is expired, determine whether the local copy exists before considering regeneration.

### Step 2 — Recover per-clip scores and labels
- Extract every held-out positive and negative clip's filename, label, score and source metadata from the saved Run #47 outputs.
- Build separate score distributions for positive and negative examples.
- Identify the 215 positive misses below 0.5 and the 9 negative false accepts above 0.5.
- Do not rely only on aggregate recall.

### Step 3 — Correlate misses with clip characteristics
For each low-scoring positive, inspect:
- Speaker/voice identity and synthetic voice settings.
- Duration and leading/trailing silence.
- Speech rate, pause placement and syllable timing.
- Relative energy and clipping.
- Whether “Hey” and “VICE” are separated naturally or coarticulated.
- Recording generation batch/checkpoint and any failed/partial generation metadata.

For false positives, inspect:
- Exact negative phrase or background category.
- Phonetic similarity to “Hey VICE”.
- Whether the false activation is concentrated in a specific noise/music/speech type.
- Score margin above 0.5.

### Step 4 — Reproduce only the evidence-backed subsets
- Re-score selected clips using the same candidate, same runtime and same threshold.
- Compare frame-alignment/aggregation only for clips that show a consistent pattern.
- Retain deterministic replay.
- Do not repeat the full benchmark unless artifact integrity or reproducibility fails.

### Step 5 — Compare training coverage with observed failures
- Verify whether the actual Run #47 config used ACAV100M features or whether it only downloaded them.
- Verify the actual values of `feature_data_files`, class weighting, positive/negative batch counts and checkpoint.
- Confirm whether any RIR/background augmentation was actually used.
- Determine whether misses cluster around synthetic voices or acoustic conditions absent from training.
- Do not assume the latest checked-in training YAML equals the config used for Run #47.

### Step 6 — Only then decide whether to retrain
Retraining is justified only if the evidence identifies a correctable data/training gap. If retraining is justified:
- Preserve Run #47 as the baseline.
- Change one factor at a time.
- Keep a fixed held-out set and do not train on it.
- Include realistic consenting human positives and representative ambient negatives.
- Track positive recall, negative false accepts and background false activations separately.
- Record threshold and score calibration; do not optimize one metric by hiding the other.
- Preserve artifact provenance and checksums.

### Step 7 — Final target-device acceptance
After an offline candidate is demonstrably better:
- Compare Sherpa and openWakeWord on identical labelled clips.
- On the HP Victus, perform at least 30 positive and 30 negative live trials.
- Measure wake-to-ack latency (not merely model score time).
- Test ordinary speech, near phrases, room noise, music and TTS playback.
- Test microphone endpoint changes, headset unplug/replug, PTT handoff, repeated wake cycles and listener re-arm.
- Run a long-session soak and calculate false activations/hour.
- Keep the production detector unchanged until the candidate meets the agreed recall, false-accept, latency and resource targets.

---

## 13. Explicit unresolved questions

1. What exact speaker/voice/phonetic properties distinguish the 215 low-scoring synthetic positives?
2. Are the 9 negative false accepts clustered in one negative phrase or spread across categories?
3. Did the exact Run #47 training job really use the ACAV100M negative-feature stream, or was that only added in a later workflow revision?
4. Did Run #47 use the latest 5,000-positive/1,000-validation profile, and what exact generator/checkpoint versions were used?
5. How much of the live 7/20 miss rate is model quality versus capture/frame alignment? Replay determinism and alignment tests narrowed the possibilities but did not resolve them.
6. Does adding real consenting-speaker positives and RIR/background augmentation materially improve held-out recall without increasing false accepts?
7. Does openWakeWord outperform Sherpa on the same target-device corpus, not just synthetic clips?
8. Can Windows Core Audio endpoint changes and wake/PTT handoff recover without restart?
9. Can the full pipeline produce an immediate acknowledgement without TTS self-trigger or listener lockout?

---

## 14. What must not be done

- Do not delete or overwrite `hey_vice.onnx`.
- Do not retrain before per-clip analysis.
- Do not tune threshold based only on positive recall or only on false positives.
- Do not call synthetic eSpeak success a user-voice success.
- Do not mix Sherpa, openWakeWord and microWakeWord model formats.
- Do not install experimental training dependencies into VICE's shared production environment.
- Do not replace Sherpa automatically.
- Do not remove the current production wake path while the candidate is unaccepted.
- Do not upload private microphone recordings or personal speech corpus.
- Do not claim “Alexa-level” performance until target-device trials and long-session false-activation measurements support it.

---

## 15. Resume checkpoint

**Current state:** included in Phase 5 (Voice Pipeline and Live Interaction), but deliberately DEFERRED until the final Phase 5 workstream. Complete the other Phase 5 voice-pipeline work first. When the wake-word workstream begins, the next action is not training; it is artifact verification and per-clip analysis of Run #47. Preserve the production Sherpa path and do not retrain or change engines before evidence-backed diagnosis.

**Known local files:**
- Candidate model: `C:\\Users\\moino\\OneDrive\\Pictures\\VICE-AI\\hey-vice-candidate-run47\\hey_vice.onnx`
- Isolated environment: `C:\\Users\\moino\\VICE-Wakeword-Test\\.venv`

**Known artifact references:**
- Run #47: candidate training run.
- Run #42 / artifact `17766412722`: generated dataset/clip archive reference; verify exact artifact name/content on resume.
- Artifact `17770423603`: feature checkpoint reference; verify it is still available and matches Run #47.

**Best immediate resume task:** inspect the per-clip held-out outputs and join each low-scoring positive / high-scoring negative back to its WAV filename and metadata. This is the highest-value next step and avoids another expensive training cycle.

**Status rule:** keep this workstream DEFERRED within Phase 5 until the other Phase 5 voice-pipeline workstreams are complete. Then resume it as the final Phase 5 workstream; do not treat it as a separate phase or as abandoned.
