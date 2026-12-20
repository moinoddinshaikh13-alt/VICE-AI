# VICE AI — Windows + Android Baseline and Security Audit (Phase 1)

**Audit date:** 2026-12-18  
**Status:** IN PROGRESS — preliminary repository/source audit; not a security certification.  
**Implementation:** NOT APPROVED. No application source, tests, configuration, dependencies, model files, runtime settings or database schema were changed in this audit.  
**Primary requirement:** Private personal use, privacy/security first, MFA for sensitive access, and zero mandatory software/service expenditure.

## 1. Scope and exact repository baseline

Repository: `moinoddinshaikh13-alt/VICE-AI`

- Refinement branch: `feature/vice-complete-refinement`
- Refinement branch HEAD: `0fb8cea9092bb4b99b150ed4dd9b16a1c925a06c`
- Source branch: `vice-v1-latest-ui-upload`
- Source branch HEAD: `fa592135329b3f630cceef2c537140ab28e1daf8`
- GitHub compare confirms the refinement branch is 47 commits ahead and 0 behind the source branch. The comparison's changed-file list contains the refinement documentation additions; no application source changes are introduced by this refinement branch.
- The source branch HEAD `fa592135...` follows CI-tested source commit `861288f2ed31012418caad10364aa62ada1d33e0`. The subsequent manifest synchronization commit changes `VICE_10_TASK_IMPLEMENTATION_TRACKER.md` and `VICE_RELEASE_MANIFEST.json`, not application source.
- Latest inspected source-branch workflow: VICE v10 UI validation run #1168, ID `50077616366`, successful on `861288f2...`. Its single Windows Python 3.12 job installed dependencies, compiled/import-smoke-tested, ran UI/backend contracts and the full repository regression suite, regenerated/verified the release manifest, packaged and uploaded a source ZIP.
- Run #1168 is not an Android build, emulator test, physical-device test, multi-version security matrix or independent security review. Older CI evidence from other branches/commits is not treated as current validation.
- `CURRENT_STATE.md` and `README.md` still cite older source checkpoint/run details (including `36726fb6...` / #936). Documentation reconciliation is required; historical records must be preserved.
- No local checkout or physical HP Victus/Android device was available in this audit. GitHub source inspection cannot establish actual device configuration, network behavior or local data state.

## 2. Windows VICE architecture and local processing

Inspected current source/configuration includes `vice/ai.py`, `vice/config.py`, `vice/database.py`, `vice/pairing_server.py`, `vice/pairing.py`, `vice/tls.py`, `vice/key_store.py`, `vice/windows_acl.py`, `vice/privacy_storage.py`, `vice/backup.py`, `vice/encrypted_backup.py`, and `config.example.json`.

### Positive controls found in source

- Ollama client accepts only an exact localhost/loopback HTTP URL; remote hosts, credentials, paths and deceptive hostname prefixes are rejected.
- The Ollama HTTP session sets `trust_env = False`, preventing environment proxy variables from redirecting private prompts through a third-party proxy.
- The example model endpoint is `http://127.0.0.1:11434`, with `qwen3:4b` configured.
- No hosted LLM API is configured in the inspected default path.
- User memories are explicitly saved/edited/deleted rather than silently extracted by default.
- Public-page reading and isolated browser workflows are separate, user-requested network features. They connect to public websites; those sites can observe requests and query URLs. This is external network traffic, not local-only processing.
- The direct public HTTP reader pins sockets to validated public IPs; the Playwright proxy validates and pins browser upstream connections. This is useful source-level hardening, but browser/network behavior still needs adversarial and target-device tests.
- Action proposals pass through deterministic policy and approval controls; model output is not direct OS execution authority.

### Critical privacy gap: live database encryption is opt-in and OFF by default

- `config.example.json` sets `database_encryption_enabled: false`.
- `vice/config.py::database_encryption_enabled()` defaults to false when the setting is absent.
- `vice/database.py::connect_database()` uses standard SQLite unless the explicit flag is true.
- The database stores chat messages, conversation summaries/action state, audit events, paired-device token hashes, request nonces, memories, reminders, task/workflow history, device history and notifications.
- SQLCipher support exists. Windows master-key storage uses DPAPI; the key file and directory use the current-user/SYSTEM ACL helper. This is a real implementation foundation, not proof that a user's current database is encrypted.
- No live user config or database was inspected. We cannot state whether the user's installed copy has encryption enabled.

**P0 decision required:** local database encryption must become the normal secure configuration for new private-use installs, with a carefully tested migration/recovery process for existing databases. Never silently migrate or enable encryption against the user's live database. Until the actual device state is checked and verified, treat local chat/memory data as potentially plaintext.

### Backup exposure

- `vice/backup.py::create_backup()` still creates a legacy plaintext ZIP backup while the live database is plaintext. The archive includes the database and `config.json`; its own metadata warns that personal chat, memories, reminders, device history and task history may be present.
- `vice/encrypted_backup.py` provides a separate Scrypt + AES-256-GCM encrypted archive format with authenticated decryption and guarded restore.
- Encrypted backup capability does not remove the exposure if users create or retain legacy plaintext ZIPs.

**P0 decision required:** make encrypted backups the safe default and prevent accidental plaintext backup creation, or require a conspicuous explicit opt-in with clear warnings. Audit and guide the user through existing backup inventory without opening or uploading private backup contents.

### Windows filesystem protection

- `vice/windows_acl.py::secure_current_user_acl()` removes inherited ACLs and grants full control to the current user and SYSTEM.
- Current `vice/tls.py` and `vice/key_store.py` call this helper for the pairing/key directories and relevant private-key files. This corrects the older audit's claim that no Windows ACL hardening exists in source.
- Runtime ACL correctness has not been tested on the user's Windows installation.
- The database path is under `%LOCALAPPDATA%\\ViceAI\\vice.db`; the inspected database open path does not itself call the VICE ACL helper. Config, logs, exports, temporary files and all backup destinations need a complete permissions/retention audit.

## 3. Windows companion server and device authentication

Inspected `vice/pairing_server.py`, `vice/pairing.py`, `vice/tls.py`, and the Android pairing client.

### Positive controls found

- Companion server constructor and CLI default to `127.0.0.1:8765`. LAN access requires an explicit bind choice; all-interface binding emits a security warning.
- TLS minimum is 1.2. Android validates the exact pinned SHA-256 certificate fingerprint and certificate validity dates.
- Pairing uses a random eight-digit one-use code with five-minute expiry and per-client/global attempt limits.
- Requests use HMAC-SHA256 signatures, timestamps and nonces. Nonce acceptance is persisted in SQLite so replay checks survive server restarts.
- PC stores a token hash, not the raw paired-device token.
- Paired devices can be revoked.
- Companion worker count and request body/transfer sizes are bounded; uploads/downloads are capped at 25 MB.
- Current companion API is narrow: authenticated ping, app list, read-only PC system/storage reports, file transfer, local-model text chat, allowlisted PC app-launch proposal/approval/rejection and emergency stop/resume. It does not expose arbitrary shell, arbitrary file reads/deletes or remote desktop.
- Remote app launches require approval tied to the requesting paired device and action fingerprint.

### Remaining risks / verification

- LAN mode still requires a trusted private network and correct Windows Firewall scoping. VICE warns but does not prove the host firewall/router configuration is safe.
- Pairing-code limits reduce trivial brute force but are not a complete per-IP/per-device traffic-shaping system.
- TLS private key is locally stored; source applies ACL hardening, but target Windows ACL verification and rotation/revocation drills remain outstanding.
- A paired phone is a trusted authenticated client within its narrow API scope; a stolen/unlocked phone remains a threat until revoked.
- No independent penetration test, fuzzing, packet capture or hostile-LAN test has been performed.

## 4. Android companion source audit

Android source is embedded in this same repository under `android/`; this is not a separate Android repository.

Inspected:
- `android/app/build.gradle.kts`
- `android/app/src/main/AndroidManifest.xml`
- `MainActivity.kt`
- `VicePairingClient.kt`
- `ViceRequestSigning.kt`
- `ViceLocalSpeech.kt`
- `ViceNotificationListener.kt`
- `ViceRequestSigningTest.kt`

### Capabilities present in source

- Kotlin / Jetpack Compose companion UI.
- Secure PC pairing using HTTPS address, certificate fingerprint and one-time code.
- Paired-device token encrypted with AES-GCM using Android Keystore.
- HMAC request signing with timestamp and random nonce.
- Authenticated PC local-model chat; server route is chat-only and explicitly does not execute actions.
- On-device speech recognition on supported Android API 31+ devices; source explicitly avoids cloud speech fallback and requires the user to review text before sending it to the PC.
- Offline-only TTS voice selection; it refuses a voice that requires a network connection.
- PC application list and phone-side approval for PC app launches.
- Read-only PC system/storage reports.
- Phone battery/network status and local app launching.
- Optional Android notification listener with local view/clear UI.
- Phone-to-PC upload and PC-to-phone download with bounded size, dedicated directories and SHA-256 verification.
- Android manifest has `allowBackup=false` and `usesCleartextTraffic=false`.

### Android privacy gap: notification contents are stored unencrypted

- `ViceNotificationListener.kt` stores up to 20 notification title/body records in ordinary app `SharedPreferences`.
- It does not forward notification contents to the PC in the current implementation.
- The Android app's private sandbox and `allowBackup=false` are useful protections, but VICE-level encryption is not applied to this notification history.
- Notification contents can be highly sensitive.

**P0/P1 decision:** encrypt local notification history using a Keystore-backed design, define short retention and deletion behavior, and keep PC forwarding OFF unless the user explicitly requests an authenticated on-demand retrieval. Do not add automatic notification mirroring.

### Android authentication gap: no MFA/biometric re-authentication found

- Token encryption uses Android Keystore AES-GCM.
- Pairing metadata (PC URL, certificate fingerprint, device ID/name) is stored in ordinary app preferences; these fields are not equivalent to the secret token.
- The inspected token key generation does not require per-use biometric/device-credential authentication.
- The manifest/build dependencies and inspected UI/client contain no BiometricPrompt or second-factor flow.
- The one-time pairing code plus pinned certificate is device enrollment protection, not ongoing MFA for sensitive actions.

**P0 decision:** define risk-based re-authentication. Consider Android biometric/device credential gating for sensitive local actions and an equivalent Windows authentication boundary. Avoid prompting for every harmless operation. Recovery must not create a bypass.

### Android features requested by the user but not implemented

The current manifest declares INTERNET, RECORD_AUDIO and ACCESS_NETWORK_STATE; it does not declare SMS/call-log/phone-call permissions. The inspected client/server API has no SMS, WhatsApp, call-log, alarm, silent/DND or call-answering routes.

Not present in current source:
- SMS read/send, WhatsApp message automation.
- Call history, missed-call review, making/answering/rejecting calls.
- AI answering, two-way caller conversation, call transcript or summary.
- Alarm creation/management, silent mode or Do Not Disturb control.
- Laptop-initiated phone operations.
- Cross-device task/conversation synchronization beyond current chat-to-PC endpoint and existing paired operations.

These are future Android capability workstreams. AI call receptionist feasibility is especially dependent on Android call-role/audio-routing restrictions and target-phone acceptance; do not promise access to both sides of cellular/WhatsApp call audio until proven.

### Android test evidence

- The inspected Android JVM test directory contains `ViceRequestSigningTest.kt`, which checks canonical HMAC request construction.
- Python-side `tests/test_android_protocol_contract.py` provides source/protocol contract coverage.
- The latest source-branch run #1168 is a single Windows desktop workflow and does not build Android.
- The inspected Android build instructions explicitly say the source has not been compiled or tested on a physical phone in this development environment. Emulator and physical-device pairing, notification, transfer and lifecycle tests remain open.

## 5. MFA, security and privacy requirements to add project-wide

The user's highest-priority non-negotiable constraints:

1. Private personal use; minimize all data collection and retention.
2. Local-first AI and speech; no silent cloud fallback.
3. No unauthorized network transmission or telemetry. Maintain an explicit, reviewable outbound-network allowlist and clear user consent for public-web requests.
4. Encrypt sensitive local data at rest: database, notification history, call transcripts, backups and secrets. Protect keys separately using OS-backed secure storage.
5. Secure pairing, authenticated encrypted device communication, replay protection and device revocation.
6. MFA / risk-based re-authentication for sensitive operations; device pairing alone is not MFA.
7. Least-privilege permissions, explicit consent, visible recording/transcription state, user-controlled retention and deletion.
8. No secrets or message/call content in ordinary logs, crash reports or CI artifacts.
9. No paid APIs, subscriptions, cloud hosting or mandatory paid services. Prefer free/open-source local software and the existing Qwen3 4B/Ollama baseline.
10. If a feature cannot be delivered securely and without mandatory service cost, document the limitation rather than weakening security or silently adding a paid dependency.

**Cost boundary:** software/API usage should have zero mandatory recurring cost. Mobile carrier calls/SMS, internet data, electricity and hardware are outside VICE's control and may still incur normal user costs. No paid API or hosted service should be introduced without explicit approval.

No system can honestly guarantee that data will never leak under every compromise scenario. The engineering goal is to minimize data exposure, prevent unauthorized egress, protect data at rest/in transit, fail closed and verify the controls with tests and independent review.

## 6. Preliminary risk register

| ID | Finding | Severity | Evidence status | Next verification |
|---|---|---|---|---|
| SEC-BASE-001 | Database encryption OFF by default | P0 | Confirmed in config example and live code default | Inspect actual local config/database without exposing contents; test safe migration on disposable copy |
| SEC-BASE-002 | Legacy plaintext ZIP backup remains available for plaintext DB | P0 | Confirmed in source | Audit backup inventory/flows; define safe default and retention |
| SEC-BASE-003 | Android notification title/body stored in plain SharedPreferences | P0/P1 | Confirmed in source | Verify device storage behavior; define encrypted storage and retention |
| SEC-BASE-004 | No MFA/biometric re-authentication found | P0 | Confirmed absent from inspected manifest/build/client/UI | Design threat-based auth and recovery; inspect Windows auth surfaces |
| SEC-BASE-005 | DB/config/log/export ACL and retention coverage incomplete | P1 | Partial source inspection | Trace all writes, permissions, deletion and backups |
| SEC-BASE-006 | LAN companion configuration and firewall rely on user setup | P1 | Confirmed design; runtime untested | Verify Windows firewall profile/subnet, LAN exposure and shutdown |
| SEC-BASE-007 | Android token is Keystore encrypted but not gated by per-use user auth | P1 | Confirmed in inspected key generation path | Decide user-auth-bound key and safe re-enrollment |
| SEC-BASE-008 | Physical Android build/pairing and independent security testing outstanding | P0 release gate | Confirmed documentation gap | Build on free Android toolchain; emulator and physical-device tests |
| SEC-BASE-009 | User-requested SMS/call/AI receptionist/phone controls absent | Feature gap | Confirmed in manifest/client/API inspection | Separate Android API/permission feasibility research |
| SEC-BASE-010 | Public web/browser features create intentional external network requests | P1 privacy boundary | Confirmed in source architecture | Build egress inventory, user-facing network indicator and packet-capture acceptance |
| SEC-BASE-011 | Current source-state documentation has stale CI checkpoint references | P1 | Confirmed by comparing docs with branch/CI metadata | Reconcile one current source-of-truth page, preserve history |

## 7. Next audit work — no implementation yet

1. Finish Windows data-flow audit: all database/config/log/export/temp/backup writes, encryption routing, ACLs, retention, category deletion and recovery.
2. Review pairing server routes and security tests end-to-end, including rate limiting, certificate rotation, revoke behavior, malformed input and shutdown.
3. Trace the full Windows Chat/Voice request path, action provenance, approvals, postconditions, logs and cancellation.
4. Finish voice/audio source audit: capture ownership, Core Audio endpoint mapping, wake-word buffer type, lifecycle, ASR/TTS data retention and external fallback behavior.
5. Finish worker/scheduler lifecycle and crash/retry/idempotency review.
6. Review all dependency manifests, lockfiles, audit outputs and SBOMs; verify no mandatory paid/cloud dependency.
7. Reconcile stale current-state and CI documentation.
8. Design Android security and capability architecture for notification retrieval, SMS/messaging, calls, AI receptionist, alarms, DND and phone-to-PC control.
9. Prepare reproducible test plans for Windows 11 / HP Victus and the user's actual Android phone. No physical test is claimed until run.
10. Publish a final risk-ranked report and implementation roadmap for user approval.

**Exit gate:** do not begin application implementation until the audit report, data-flow map, risk register, zero-cost dependency review, MFA design and target-device acceptance plan have been reviewed and explicitly approved by the user.


## 8. Automated security/protocol test coverage inspected

The following test sources were inspected; this records coverage present in source, not a new test execution:

- `tests/test_pairing.py`: one-use/expiry pairing codes, per-client attempt limits, in-memory nonce replay/age rejection, HMAC request binding, certificate creation, token hashing, device revocation and persisted nonce replay after a simulated restart.
- `tests/test_pairing_server.py`: isolated per-device chat contexts, pair/authenticated ping/revoke, explicit phone approval, cross-device approval rejection, expired/rejected actions, emergency stop, bounded/path-safe transfers, shared-file identity invalidation, and loopback-default / explicit-all-interface binding.
- `tests/test_android_protocol_contract.py` and `ViceRequestSigningTest.kt`: Python/Android HMAC test-vector agreement, canonical newline-delimited request signing and malformed-component rejection.
- `tests/test_data_privacy.py`: data inventory without exposing content, category-scoped deletion, deletion of chat summaries/tasks/workflows, invalid-category rejection and paired-device nonce cleanup.
- `tests/test_security_hardening.py`: Ollama loopback URL validation, proxy-environment isolation, pairing attempt limits and nonce-cache capacity behavior.
- `tests/test_database_encryption_routing.py` and `tests/test_security_settings.py`: plaintext versus SQLCipher routing, fail-closed encrypted-mode behavior, explicit setting persistence and malformed-config handling.
- `tests/test_encrypted_backup.py` and `tests/test_encrypted_database_backup.py`: encrypted backup round-trip, tamper/wrong-passphrase rejection, safe restore, encrypted pre-restore backup, plaintext-backup blocking when the database is encrypted and SQLCipher backup snapshot handling.
- `tests/test_key_store.py`, `tests/test_windows_acl.py` and `tests/test_tls.py`: protected-key creation/recovery/fail-closed behavior, mocked Windows ACL command construction and failure handling, TLS certificate creation/reuse and key hardening.

**Coverage gaps identified:**
- No Android instrumentation/UI test suite was found in the inspected Android test tree; the JVM suite is focused on request signing.
- No MFA/biometric re-authentication tests or implementation were found.
- No encryption/retention tests exist for the Android notification SharedPreferences store.
- No phone SMS/call/alarm/DND feature tests exist because those features are not implemented.
- Mocked ACL tests do not prove actual ACLs on the user's Windows profile.
- Automated pairing tests do not replace hostile-LAN, physical Android, certificate rotation/revocation, Windows Firewall or device-loss acceptance.
- Tests were inspected, not run in this session. CI evidence is reported separately above.


## 9. Voice/audio privacy and model-download audit

Inspected `vice/voice.py`, `vice/asr.py`, `vice/wakeword.py`, `vice/core_audio.py`, `vice/voice_manager.py`, `vice/qwen_asr_worker.py`, `vice/supplied_ui/voice_engine.py`, `setup_voice_model.bat`, `setup_asr_models.bat`, `setup_asr_models.py` and the related test sources.

### Positive controls found

- Wake-word detection is a dedicated Sherpa-ONNX streaming KWS path, separate from full-sentence ASR. It uses CPU and 16 kHz input; it does not continuously run a general speech recognizer for wake detection.
- Wake-word listening is opt-in. The desktop voice engine uses the existing shared Windows Core Audio capture owner; it does not create a second QtAudio/PyAudio microphone stream.
- Core Audio endpoint identity is resolved to WASAPI capture devices. Ambiguous endpoint matches are rejected rather than guessed. Device-change notifications are signaled and streams are reopened outside the COM callback.
- Qwen ASR loads model assets with `local_files_only=True`; Parakeet loads from an explicit local model directory. No cloud ASR provider was found in the inspected path.
- Android speech capture uses `createOnDeviceSpeechRecognizer` only when available and explicitly refuses a cloud fallback. Android TTS selects only a voice marked as not requiring a network connection.
- Windows Piper TTS is local. Optional voice model installation is an explicit user choice.
- Qwen3-ASR/Parakeet setup scripts display model/disk/network requirements and ask for confirmation before installation. The Parakeet archive is size/SHA-256 checked and extracted with path/type validation.
- Qwen ASR writes a short mono 16 kHz PCM WAV under `%LOCALAPPDATA%\\ViceAI\\temp` and deletes it in a `finally` block after inference. Piper TTS creates a temporary WAV and deletes it in a `finally` block.
- Voice acceptance tooling saves the benchmark audio WAV only when the explicit `--save-audio` option is supplied.
- Tests cover PCM normalization/alignment, Qwen temp-WAV transport, ASR provider routing, Sherpa listener endpoint changes, bounded three-retry recovery, and voice lifecycle transitions.

### Privacy and cost risk: Faster-Whisper model cache behavior

- The Windows voice path's `_get_whisper_model()` constructs `WhisperModel(str(model_size), ...)` from the configured model name.
- The inspected path does not check that the model is already cached, set a local-only download option, or require a separate user approval before model initialization.
- Faster-Whisper/CTranslate2 model-name initialization can fetch a model from its upstream model repository when it is not cached. The source path therefore presents a potential first-use network transfer and disk-consumption path when Auto falls back to Faster-Whisper.
- Auto mode explicitly falls back to Faster-Whisper after Qwen/Parakeet are unavailable. On Windows Parakeet Auto is currently disabled pending acceptance, so this path is relevant.
- The current test `test_auto_falls_back_to_faster_whisper_when_qwen_is_unavailable` verifies provider selection, not offline-only model availability or absence of an implicit download.

**P0/P1 decision:** enforce an installed-model-only check and explicit user-approved model installation for Faster-Whisper. Add a network-disabled test proving inference fails with a clear “model not installed” message rather than attempting a download. Do not download or install anything during this audit.

### Temporary-audio residual risk

- Normal Qwen ASR and Piper TTS execution remove temporary WAV files in `finally` blocks.
- An abrupt process termination, power loss or crash can bypass cleanup and leave audio-bearing temporary files behind.
- No startup stale-temp cleanup/retention audit or explicit ACL verification for the `ViceAI/temp` directory has yet been completed.

**P1 decision:** add a bounded, age-checked cleanup policy for VICE-owned temporary audio only after confirming ownership and avoiding files used by live worker processes. Protect the temp directory and test crash/restart cleanup. Do not delete arbitrary system temporary files.

### Voice test and hardware boundary

- Existing unit tests provide useful coverage for Core Audio mapping, wake listener idempotency, endpoint changes and retry limits.
- These are source/unit tests, not proof of microphone hardware behavior, endpoint ACLs, audio routing, acoustic false-accept rate, or long-session reliability on the user's HP Victus.
- The known user-reported `a bytes-like object is required` failure still requires exact reproduction and a full Sherpa buffer-boundary trace on the target machine. Existing audio-buffer tests do not by themselves prove that the observed runtime exception is fixed.


## 10. Repository hygiene, logs, dependencies and external data egress

Inspected `.gitignore`, `package_release.py`, `vice/runtime_logging.py`, `requirements-core.txt`, desktop/voice/security requirements and Android Gradle dependencies.

### Positive controls

- `.gitignore` excludes `config.json`, runtime data, databases, backups, logs, model directories, virtual environments and build output.
- `package_release.py` explicitly excludes user configuration, databases, logs, backups, local models, browser profiles, credentials, private-key/certificate formats and temporary files from source packages. It verifies package contents and hashes and rejects forbidden runtime/secret files.
- Core, desktop, voice and Android dependencies inspected are ordinary open-source libraries; no paid cloud-AI, analytics, Firebase or paid authentication SDK was found in the inspected direct dependency lists.
- Android dependencies are limited to AndroidX Compose/Activity, Kotlin coroutines and JUnit in the inspected app Gradle file.
- `vice/runtime_logging.py` creates a rotating local log with a code comment stating that chat contents and secrets are not logged. The call sites and exception payloads still require a complete review.
- `.github/workflows/validation.yml` defines Linux/Windows regression matrices, Windows SQLCipher/DPAPI/ACL tests, dependency auditing with pip-audit and CycloneDX SBOM generation. However, latest source-branch run #1168 was a different single-job Windows UI validation workflow; it does not prove the broad matrix/dependency audit passed for the current source SHA.

### Remaining data-egress and storage work

- Public web reading and browser automation deliberately connect to external public sites. This must be visible and user-initiated; queries, URLs, form content or page interactions may be disclosed to the site being visited.
- No hosted LLM endpoint is configured in the inspected example/default Ollama path. This is not a blanket claim that every VICE subsystem is offline.
- Full source-level review of every logging callsite, crash path, clipboard transfer, browser profile, export and dependency's network behavior remains outstanding.
- Logs are local and rotating but not encrypted by `runtime_logging.py`; verify they contain no prompts, transcript text, private file contents, tokens or sensitive query values.
- The full transitive dependency license/cost/security audit and actual pip-audit/SBOM result review are still pending.

**Decision:** keep all network egress explicit and narrow; add a user-visible local/external processing indicator and an auditable egress inventory before release. Do not add telemetry or automatic cloud fallback.

## 2026-12-21 — Tier 2 validation reconciliation

Comprehensive Run #2172 (ID `50686778569`) completed **13/13 jobs successfully** on marker SHA `f770020d2536bdba894ca36fdd9384266c099eda`. Coverage included Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Windows 3.14 core compatibility, Linux/Windows dependency audit and SBOM, Android `assembleDebug`, and Windows clean-install/package smoke. [Run #2172](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50686778569).

The current refinement branch HEAD `8d725f0440ec68aa174b1b8fb32f7f86c760018a` is a documentation-only descendant of the validated checkpoint. This does not change the audit's source findings or prove physical Windows/Android security posture. The audit remains in progress; no live user data was accessed or changed.

## 2026-12-21 — Android companion privacy and authentication source review

Read-only review of the current refinement branch's Android manifest, `VicePairingClient.kt`, `ViceRequestSigning.kt`, `ViceNotificationListener.kt`, `ViceNotificationStore.kt`, `ViceLocalSpeech.kt` and the relevant `MainActivity.kt` flows found these controls:

- Manifest disables Android app backup (`allowBackup=false`) and cleartext traffic (`usesCleartextTraffic=false`). Internet, biometric and microphone permissions are declared; notification access is a separately user-enabled Android system permission.
- Pairing and subsequent PC requests use HTTPS with an exact SHA-256 certificate fingerprint pin, certificate validity checking, redirects disabled, and bounded connect/read timeouts. The UI instructs the user to compare the fingerprint with the value printed by the PC console.
- The Android client stores the paired token encrypted with AES-GCM using an Android Keystore key. Requests include HMAC-SHA256 signatures, timestamps and fresh random nonces.
- Sensitive remote app approval uses a P-256 Android Keystore signing key requiring strong biometric authentication; the signed challenge binds device ID, action ID, action fingerprint and server challenge.
- Optional notification history remains on the phone. Each record is encrypted with AES-GCM and its data key is wrapped by an Android Keystore RSA key whose private operation requires strong biometric authentication. The listener does not forward notification contents to the PC; the reviewed failure log contains only the exception class, not notification text.
- Android speech capture uses `SpeechRecognizer.createOnDeviceSpeechRecognizer` and checks on-device recognition availability; the reviewed path does not fall back to network recognition. TTS selects only a voice marked as not requiring network connectivity and refuses network-voice fallback.

### Android residual risks / acceptance

1. **Pin authenticity is critical.** The custom TLS trust manager intentionally replaces hostname verification with exact certificate pin validation. This means the user must compare the fingerprint through a trusted PC-local channel before pairing; accepting a fingerprint supplied only by an untrusted message would defeat the trust bootstrap. Certificate rotation requires a controlled re-pair/pin update.
2. Strong biometric and Keystore behavior, key invalidation after biometric-enrollment changes, notification-history unlock/clear, token revocation and TLS failure behavior still need physical Poco X6 Pro acceptance.
3. Android on-device recognition availability and offline TTS voice availability depend on the installed Android build/language assets. If unavailable, the app should report unavailable rather than silently use network processing.
4. No Android app runtime traffic capture, emulator adversarial test or physical-device test was performed in this source review.

### Windows logging callsite spot review

A focused source review of pairing-server, voice and ASR logging callsites found no intentional logging of prompts, transcripts, notification bodies or request tokens. Pairing-server exception paths use the privacy formatter; ASR logs model/device/timing and failure reasons rather than transcript text; voice logs callback failures and VAD fallback diagnostics. The formatter redacts common credential fields, bearer tokens, URL credentials/query strings and local paths, and suppresses exception detail. This is a spot review, **not yet a complete repository-wide callsite audit**. Windows ACLs and age-based log retention remain open.

**Evidence boundary:** This is source inspection only. It does not establish actual Android Keystore/biometric hardware security, PC certificate fingerprint authenticity, network traffic behavior, Windows ACLs or security against a compromised OS. No device data was read or changed.
