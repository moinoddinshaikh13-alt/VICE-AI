# Category 10 — Target-device acceptance checklist

**Status:** Required before Category 10 can be closed. CI is not physical-device acceptance.

**Active branch:** `feature/vice-complete-refinement`  
**Source/test correction commit:** `fbcd9d7f569b2ac831100807618aa82263194e67`  
**Latest comprehensive package/source HEAD:** `ec08e2c7ab3529656999a116649fd2c780ec4823`  
**Fast validation:** [Run #130 — 1,675 passed, 16 skipped](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50624929132)  
**Comprehensive validation:** [Run #2159 — 13/13 jobs passed](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50624929114)  
**Windows Phase 1 package:** artifact `17366450186`; version `0.85.0.dev0`; manifest file_count `495`; inner SHA-256 `a47a197b61d0ffe183a13344ba34f3501066afbda617efb1a9e5d786519cd951`; outer SHA-256 `3b1c8d95069af140d6b03f427f5b309a45045c734f63fc592334c76b859bafe5`.  
**Android debug APK:** artifact `17365124583`; version `0.79.0-dev (69)`; SHA-256 `b879e5ef908256d43ad7f9facb218f332c34138abd0a4abe52194ab569e96c90`.  
These are development/test artifacts, not production releases. Active Windows database encryption remains OFF; do not migrate the live database.

## 1. HP Victus — Windows Hello

Record the exact Windows version/build using `winver` before testing. The user's previously recorded build family is 26300; a public report on 26300.9711 describes an `E_NOINTERFACE` result for the desktop interop interface, but another independent unpackaged test succeeded. Treat the result as unresolved until tested on this exact device.

- [ ] Confirm Windows Hello PIN or biometric sign-in is configured in Windows Settings.
- [ ] Launch VICE normally in the interactive desktop session.
- [ ] Run an ordinary low-impact action (minimize/restore a window or change volume). Confirm no additional Windows Hello prompt appears.
- [ ] In a disposable test folder, propose a sensitive/destructive action against a disposable test file. Confirm VICE asks for its normal explicit approval first and then displays the Windows Hello system prompt.
- [ ] Complete Windows Hello verification. Confirm only the exact approved action executes once.
- [ ] Repeat and cancel the Windows Hello prompt. Confirm the action does not execute.
- [ ] Repeat with Emergency Stop while the prompt is pending. Confirm the proposal is invalidated and no action executes.
- [ ] Approve a disposable sensitive action, then activate Emergency Stop and Resume before execution begins. Confirm the old approval remains invalid and a fresh request/approval is required.
- [ ] If VICE reports `interface_unavailable`, `NotConfiguredForUser`, `DisabledByPolicy`, timeout or any native error, record the status and stop. Do not bypass the step-up or substitute a weaker confirmation.
- [ ] Confirm no PIN, biometric template or credential material is written to VICE logs/config/database.

## 2. HP Victus — sleep/resume and network transitions

Use a non-sensitive browser page and do not leave a payment, message or form submission pending.

- [ ] Start VICE voice capture and verify the selected Windows Core Audio endpoint.
- [ ] Suspend/resume Windows. Confirm capture re-synchronizes and the microphone control remains responsive.
- [ ] Disconnect/reconnect the active Wi-Fi adapter or move between two trusted networks.
- [ ] Renew the DHCP address and exercise a default-route change where safe.
- [ ] Confirm VICE debounces the interface/address/route notification, refreshes local model discovery and browser-session status, and does not reload the current page or replay an upload/form/action.
- [ ] Perform a new, explicit browser navigation after connectivity returns and confirm the browser can establish a fresh connection.
- [ ] Confirm the paired companion can reconnect using the configured private-network policy; do not widen the server bind address or firewall scope for testing.

## 3. HP Victus — REL-012 long-session responsiveness

- [ ] Leave VICE running for a representative extended session.
- [ ] Repeat microphone and Neural Orb start/stop interactions, including at least 25 consecutive cycles.
- [ ] Exercise wake-word, push-to-talk, TTS interruption, notification dismissal, reminder updates and chat switching.
- [ ] Disconnect/reconnect the selected headset and switch the Windows default input endpoint.
- [ ] Run a backup/restore or other serialized database operation in a disposable test profile while monitoring UI responsiveness.
- [ ] Confirm the Qt event loop remains responsive, controls remain connected, worker errors recover visibly, and no stale worker callback mutates a newer chat/session.
- [ ] Record duration, device/driver details, any UI stall and sanitized logs. Do not retain complete voice recordings unless explicitly authorized.

## 4. Poco X6 Pro — Android companion acceptance

- [ ] Install the exact companion APK from the validated package/build.
- [ ] Pair and verify the P-256 step-up public key registration.
- [ ] Approve a test PC action with strong biometric authentication; verify the action/device/fingerprint-bound challenge.
- [ ] Approve a disposable phone-triggered app launch, then activate Emergency Stop and Resume before execution begins. Confirm the old phone approval cannot launch the app.
- [ ] Reject/cancel a prompt and confirm no PC action executes.
- [ ] Verify three invalid signatures cancel the pending proposal.
- [ ] Verify notification history decrypts only after strong biometric authentication and hides after the 60-second window.
- [ ] Verify biometric enrollment changes invalidate the protected key without silently deleting encrypted history.
- [ ] Verify unpair/revoke invalidates the PC token and pending device-scoped actions.

## 5. Database encryption — explicit migration gate

- [ ] Keep active Windows database encryption OFF until a separately approved migration plan is executed.
- [ ] Create and verify an encrypted recovery backup.
- [ ] Close all VICE processes and inspect WAL/SHM state.
- [ ] Migrate a disposable copy first; compare SQLite integrity, schema, table/row counts and configuration.
- [ ] Test restore, key loss and rollback on the disposable copy.
- [ ] Only after all checks pass, obtain explicit user approval before changing the live database setting or migrating live data.

## 6. Independent security review and release closeout

- [ ] Have an independent reviewer examine the Windows Hello COM boundary, Android Keystore/biometric flow, action approval provenance, network exposure, database migration/recovery and deletion semantics.
- [ ] Record findings, severity, remediation commit and retest evidence.
- [ ] Run Tier 3 against the exact final release-candidate SHA; inspect the manifest, package checksum, dependency audit/SBOM and clean-install/upgrade behavior.
- [ ] Close Category 10 only when every applicable physical/security gate above has recorded evidence. Do not infer device acceptance from GitHub Actions.

## Safety boundaries

- Do not use real user files, accounts, messages, payment methods or personal voice recordings in these tests.
- Do not disable Windows Hello, Emergency Stop, PolicyBroker checks, firewall protections or privacy safeguards to make a test pass.
- Do not enable active database encryption or migrate the live database without explicit approval and a verified recovery plan.
- No paid service, hosted API, telemetry or automatic external-network retry is introduced by this acceptance procedure.


## 7. REL-002 approval-generation acceptance

The generation-bound cancellation implementation is already covered by regression tests and passed Fast Run #91 and Tier 2 Run #2151. The physical acceptance session should still confirm the expected user-facing behavior on both endpoints:

- [ ] On desktop, a proposal approved before Emergency Stop cannot execute after Stop followed by Resume.
- [ ] On the companion, a biometric-approved proposal from before Stop cannot execute after Stop followed by Resume.
- [ ] Confirm a new user request creates a new proposal and normal approval flow works again after Resume.
- [ ] Confirm Emergency Stop does not cause routine, unrelated low-risk actions to acquire unnecessary confirmation prompts.


## Live handoff update — 2026-12-20

The previous checklist checkpoint is historical. Current refinement branch source checkpoint before documentation reconciliation: `475e60b9cded869cf71df81359080159de06189c`. Fast Run #103 (ID `50613065111`) passed on that exact source SHA: 1,664 tests run, 14 skipped, compilation passed. Comprehensive Tier 2 has not yet validated this exact source checkpoint.

**Wake-word behavior to test:** current CI setup output says both `VICE` and `HEY VICE` keywords are regenerated. The user deferred the wake phrase change; standalone VICE is therefore still accepted by current source and is not marked fixed.

Use this checklist for physical testing after checking out the refinement branch. Start with non-destructive smoke tests and disposable test data. Preserve the live database/configuration. Do not enable live database encryption or bypass Windows Hello, Emergency Stop or policy checks. Record the exact branch commit and device evidence. Category 10 remains open until the physical and independent-review gates are completed.


## 2026-12-20 — Voice/wake-word and Qwen3-ASR post-closeout correction

This section supersedes earlier live-status statements above where they conflict. Historical Category 07 closeout evidence is retained; the following is an additional runtime correction on the same refinement branch.

- Exact source/test HEAD: `fbcd9d7f569b2ac831100807618aa82263194e67`.
- Fast validation Run #127 (ID `50623071874`) passed on this exact HEAD: **1,675 tests passed, 16 skipped; compileall passed**. The separate Sherpa real-model job also passed.
- **Wake-word result lifecycle:** the listener now reads Sherpa's keyword result immediately after each `decode_stream` call and resets the stream as soon as a result is returned. Previously it decoded all queued frames before reading the result, allowing a transient keyword result to be overwritten by a later frame. A regression test reproduces that exact transient-result case and asserts detection/reset occurs on the first decode.
- **Wake-word model assets:** production now uses the accuracy-oriented chunk-16 INT8 encoder/joiner with the FP32 decoder. The real-model CI smoke validated the upstream English sample audio using both the chunk-16 FP32 and production chunk-16 INT8 variants.
- The custom eSpeak-generated `Hey VICE` acoustic test was **skipped**, not passed or failed: the same eSpeak voice could not pass the model's known-keyword `LIGHT UP` control, so it was not a valid acoustic proxy. This does not prove the user's microphone/pronunciation works. Real `Hey VICE` recognition and false-trigger behavior remain HP Victus acceptance items.
- The keyword configuration still accepts both `VICE` and `HEY VICE`. The user previously deferred removing standalone `VICE`; do not claim that removal is complete.
- **Qwen3-ASR transport:** the worker uses UTF-8 standard streams and ASCII-escaped JSON-lines output. Regression coverage verifies Hindi/Unicode transcription round-trips without Windows ANSI encoding failures.
- **Qwen3-ASR resource/latency policy:** 2.5 GiB free-VRAM threshold is tested (3 GiB selects CUDA; 2 GiB selects CPU); model-load and inference durations/device are logged; worker startup is bounded to 60 seconds; inference timeout scales from 20 to 60 seconds with audio duration; failed workers are stopped before fallback and temporarily cooled down for 60 seconds to prevent repeated stalls and ASR model overlap.
- Sherpa remains the low-resource CPU wake detector. Qwen3-ASR is the preferred ASR engine; Faster-Whisper is a fallback, not a concurrently resident second ASR model. The main Ollama conversational model remains separate.
- Added the Sherpa CLI's missing `click==8.5.1` dependency to the voice optional requirements and project voice extra; the real-model CI job installs the pinned pronunciation/compiler dependencies.
- No branch merge, main update, live database migration or database-encryption activation was performed. Active Windows database encryption remains OFF.

### Remaining acceptance gates

1. Run comprehensive Tier 2 against the exact milestone HEAD and verify the Windows Phase 1 package and Android debug APK artifacts.
2. On the HP Victus, test actual spoken `Hey VICE`, repeated wake cycles, ordinary-speech false triggers, orb/PTT microphone handoff and listener restoration, headset/default-device changes, TTS self-trigger prevention, sleep/resume and long-session responsiveness. Capture only sanitized diagnostics; do not upload raw voice.
3. Measure Qwen3-ASR model-load/inference latency and actual CPU/GPU choice on the RTX 4050; verify fallback remains bounded and does not leave Qwen ASR and Faster-Whisper resident together.
4. Complete Poco X6 Pro acceptance, independent security review and the separately approved live database-encryption decision/migration. Category 10 remains active until these gates have evidence.



## Combined HP Victus voice and Qwen3-ASR acceptance sequence

Perform these checks together after installing the current Windows test package. Keep the existing VICE data directory and database intact; make a backup first. Do not enable database encryption during this session.

- [ ] Confirm the wake listener shows ON, the intended Intel Smart Sound microphone endpoint and a live signal percentage while speaking.
- [ ] Say `Hey VICE` naturally at normal speaking distance for 10 separate attempts; record successes, misses and response latency. Do not click the orb during this first wake-only check.
- [ ] Because standalone `VICE` is still accepted by the current keyword list, separately record whether ordinary words such as “voice”, “device” or “advice” cause an activation. Do not assume false-trigger immunity until standalone VICE is removed and retested.
- [ ] After a successful wake, issue a short command, wait for response/TTS to finish, then confirm wake listening automatically resumes. Repeat for at least 10 consecutive cycles.
- [ ] While wake listening is ON, click the orb for push-to-talk, finish the command and confirm the listener restores automatically. Repeat with an empty/failed capture and after TTS.
- [ ] Test English, Hindi and Hinglish commands. Confirm the actual ASR engine used, CPU/GPU choice, model-load time, inference time and any fallback reason in local diagnostics.
- [ ] Confirm a Qwen3-ASR timeout/error falls back within its configured bound, stops the Qwen worker before Faster-Whisper starts, and does not leave both ASR models resident together.
- [ ] Run a 30-minute session with repeated voice commands; verify no Unicode encoding error, no listener death, no growing UI delay and no microphone percentage becoming stuck.
- [ ] Test microphone endpoint change/headset removal and reconnection, Windows sleep/resume, and a network transition; confirm the listener and companion reconnect without duplicate workers.
- [ ] Speak while VICE is using Piper TTS; confirm the assistant does not repeatedly wake itself from its own output.
- [ ] Preserve sanitized diagnostic logs only. Do not upload raw microphone recordings or private conversation content.

## Combined Poco X6 Pro acceptance sequence

- [ ] Install the current companion debug APK and record Android version/build.
- [ ] Pair using the one-time pairing flow; verify certificate pinning, request signing, device identity and approval boundaries.
- [ ] Test biometric step-up for sensitive actions, cancellation and device revocation.
- [ ] Verify notification history remains protected at rest and that dismissal/unread state behaves correctly.
- [ ] Test Wi-Fi/network changes, reconnection, duplicate request prevention and desktop Emergency Stop interaction.
- [ ] Confirm ordinary actions do not trigger unnecessary biometric/approval prompts.

