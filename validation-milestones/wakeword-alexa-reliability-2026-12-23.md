# Wake-word reliability milestone — 2026-12-23

- Branch: `feature/wakeword-alexa-reliability`
- Pull request: [#33](https://github.com/moinoddinshaikh13-alt/VICE-AI/pull/33)
- Fast-validated source commit: `1d2b9c4362ee737e3b824d1f655b7563297a629e`
- Fast validation run: [#1118](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51328088695)

## Fast validation

**Passed.**

- Complete Python regression suite: **2,110 passed, 19 skipped**.
- Python compile check: passed.
- Read-only AST/config/process audit: passed.
- Sherpa real-model acoustic smoke: upstream English positive samples passed; the custom `Hey VICE` positive test was skipped because eSpeak NG did not produce a usable positive sample. The calibration log shows no custom-phrase detection across all 13 tested chunk/precision/score/threshold combinations. This is inconclusive for user speech, not a successful custom wake-word acceptance.

## Source changes in this milestone

1. Added an optional Picovoice Porcupine custom `Hey VICE` backend. It uses the existing exclusive microphone capture, Core Audio endpoint resolution, resampling, device-change notifications and listener recovery. Porcupine's native 512-sample frame is used for capture batching; the existing Sherpa 80 ms path remains unchanged.
2. Auto mode selects Porcupine only when the optional package, local Windows `.ppn` model and Picovoice AccessKey in the isolated Windows Credential Manager service namespace are available. If Porcupine cannot initialize, auto mode falls back to Sherpa; explicit Porcupine mode reports an error.
3. Added `scripts/setup_porcupine_wakeword.py`. It prompts for the AccessKey with hidden input, stores it in Windows Credential Manager and requests a custom Windows model. The one-time request sends the phrase text `Hey VICE`; it does not collect microphone audio. Runtime audio inference is local. AccessKey authentication may have vendor connectivity/usage requirements, so fully offline startup is not assumed.
4. Expanded the wake acknowledgement pool to 23 phrases. First wake after app startup says `Hello sir. How can I help you today?`; subsequent activations choose varied phrases without immediately repeating. The existing TTS-before-microphone handoff remains intact.
5. Enhanced offline acceptance with engine selection and per-attempt RMS/peak/clipping diagnostics.
6. Added `scripts/wakeword_live_acceptance.py` to exercise the production listener on the real microphone, measure approximate voice-onset-to-wake latency, positive recall, negative false activations and long-session frame continuity. It saves no PCM audio.
7. Added regression coverage for Porcupine frame processing, shared microphone capture/release, service credential storage, acknowledgement variety and live latency calculation.

## Comprehensive validation

This milestone commit triggers the final 13-job Comprehensive validation workflow. Its outcome must be recorded against the exact milestone commit. Do not mark hosted validation complete until every job succeeds.

## HP Victus acceptance remains mandatory

Hosted CI cannot validate the user's microphone acoustics or real wake latency. After generating the custom model and installing the optional runtime, run:

```powershell
python scripts/wakeword_live_acceptance.py --engine auto --attempts 30 --negative-attempts 30
python scripts/wakeword_live_acceptance.py --engine auto --soak-seconds 600
```

Record recall, false activations, approximate voice-onset-to-wake latency, selected input endpoint, microphone signal level, reconnects and any frame stalls. Repeat with the built-in microphone and each headset. The custom Porcupine model is not committed to Git. No Alexa-equivalent accuracy claim is made until these target-device checks pass.
