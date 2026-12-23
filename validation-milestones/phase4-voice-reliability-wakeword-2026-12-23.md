# Phase 4 Voice Reliability — Comprehensive Validation

- Source branch: `feature/phase4-voice-reliability`
- Source commit: `a07b5fcfb85aa2db99ea071bf8529abd6d7b256d`
- Pull request: [#32](https://github.com/moinoddinshaikh13-alt/VICE-AI/pull/32)
- Fast validation run: [#1066](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51319657313)

## Fast validation evidence

**Passed.**

- Fast Python safety and action contracts: passed.
- Python compile check: passed.
- Read-only AST/config/process audit: passed.
- Complete Python regression suite: **2,099 tests passed, 19 skipped**.
- Sherpa real-model keyword/acoustic smoke: passed. Official recorded English model samples passed with the active phonetic chunk-8 model. The synthetic eSpeak `Hey vice` custom phrase test was skipped as inconclusive: eSpeak did not produce a usable positive sample for the custom phrase. This is not evidence of real-user wake-word recall.

## Source corrections

1. Default Sherpa KWS uses the existing phonetic Chinese-English model, with the low-latency chunk-8 int8 encoder/joiner assets. The dedicated English GigaSpeech candidate was rejected after it failed the custom synthetic wake phrase calibration. The previous candidate model directory is not deleted.
2. Wake phrases are regenerated with the English phone lexicon and phrase-specific boost/threshold values: `VICE` score 2.0 / threshold 0.15; `HEY VICE` score 2.0 / threshold 0.12.
3. Wake detection speaks one initial welcome greeting and then rotates short, non-repeating acknowledgements.
4. Follow-up microphone capture begins only after the acknowledgement finishes. A bounded timeout stops stuck playback before microphone capture, preventing VICE from transcribing its own TTS.
5. A local wake acceptance tool records positive and near-word negative attempts using the production capture/resampling/Core Audio path. It stores no audio and uploads nothing.

## Target-device acceptance required

The eSpeak synthetic positive test is inconclusive and must not be reported as a pass. Run on the HP Victus:

```powershell
python scripts/wakeword_acceptance.py --attempts 10
```

This records 10 spoken `Hey VICE` attempts plus negative controls (`voice`, `device`, `advice`) and reports recall, false activations and offline clip-processing time. It does not save or upload the recordings.

Still required on the actual target machine:

- Real Indian-English pronunciation hit rate and false-activation rate in quiet and noisy conditions.
- End-to-end wake-to-acknowledgement latency.
- Default microphone, headset removal/reconnection, endpoint switching and sleep/resume recovery.
- Continuous listener reliability across repeated sessions.
- TTS acknowledgement timing and user follow-up capture without clipping or self-transcription.

Do not mark Alexa-equivalent acoustic reliability as verified until those measurements pass.

## Comprehensive validation

This commit triggers the final repository Comprehensive workflow. Record its exact run result before declaring the hosted validation gate complete.
