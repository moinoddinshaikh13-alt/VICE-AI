# VICE AI — Comprehensive Windows + Android Refinement Audit

**Audit date:** 2026-12-18  
**Audit status:** **SOURCE-LEVEL COMPREHENSIVE AUDIT COMPLETE**  
**Operational/security acceptance:** **PENDING** — target-device execution, current-SHA CI, live dependency scan, real Windows ACL/DPAPI acceptance, Android build/device acceptance and independent security review have not been performed.  
**Implementation status:** No application source, tests, configuration, manifests, dependencies, runtime data, database, key, model or Android permission was changed as part of this audit.  
**Repository:** `moinoddinshaikh13-alt/VICE-AI`  
**Branch audited:** `feature/vice-complete-refinement`  
**Audited branch HEAD:** `4cfe50eba9cae4e18d0fb23f9d847ad3cd693902`  
**Source branch:** `vice-v1-latest-ui-upload` — HEAD `fa592135329b3f630cceef2c537140ab28e1daf8`  
**Master working charter:** [VICE_AI_MASTER_WORKING_DOCUMENT.md](../VICE_AI_MASTER_WORKING_DOCUMENT.md)  
**Master tracker:** [VICE_COMPLETE_REFINEMENT_TRACKER.md](../../../VICE_COMPLETE_REFINEMENT_TRACKER.md)

> This is a source-level engineering and security audit, not a penetration test, code-signing review, independent security certification, or proof of the state of the user's PC/phone. All claims below are tied to inspected repository code, test definitions, CI workflow definitions or official Android platform documentation. Tests are explicitly labelled as inspected versus executed.

---

## 1. Executive conclusion

VICE has a meaningful local-first architecture and several strong security/reliability foundations. It is not a blank project and does not need to be rebuilt. The current code already contains:
- A single Windows Chat/Voice request broker and shared conversation persistence.
- A constrained action planner, one-use action-bound approvals, emergency-stop generation, bounded executors and explicit target provenance checks.
- A loopback-only Ollama client that rejects remote endpoints and ignores environment proxy settings.
- Public-web URL validation with DNS/IP pinning and redirect revalidation.
- An isolated Playwright browser context with explicit persistent-profile opt-in and a loopback pinned proxy.
- A local SQLite persistence layer, SQLCipher support, DPAPI key storage, encrypted backup and staged key migration/rotation.
- Windows Core Audio endpoint identity mapping, a shared microphone capture owner, Sherpa wake-word lifecycle and bounded reconnect logic.
- An Android Kotlin/Compose companion with certificate-pinned HTTPS pairing, encrypted token storage, HMAC request signatures, replay protection, local speech, bounded file transfer and a narrow PC API.

However, the source audit also confirms that **VICE should not yet be treated as production-secure for highly sensitive personal data**. The most important unresolved matters are:
1. Database encryption is OFF by default, and a legacy plaintext backup path remains available in that default state.
2. Encrypted backup restore can create a plaintext on-disk staging database that can survive a process crash.
3. Data deletion/inventory omits `conversation_action_state`; temporary files, SQLite sidecars and user-selected exports are not fully represented in the storage inventory.
4. Windows notification and action-audit histories have no age-based retention/pruning in the inspected DB path.
5. Android notification content is stored in ordinary SharedPreferences, without encryption or age-based expiry.
6. There is no risk-based biometric/Windows Hello step-up authentication (MFA/re-authentication) in the inspected paths.
7. Faster-Whisper fallback may initialize from a model name and fetch a model when it is not cached; this conflicts with the no-surprise-download requirement.
8. The Android API advertises version 2 but the client does not negotiate or validate a protocol version. Android has no current CI build/instrumentation job.
9. The Android companion's chat history is isolated per device and in-memory; it is not a shared persistent conversation with Windows VICE.
10. The current Think toggle switches between two Qwen model IDs rather than simply toggling the Ollama `think` parameter on one selected Qwen3 4B model. Quick mode exists in the router but is not exposed as a distinct UI mode.
11. The refinement branch has no CI run on its current HEAD. The existing workflows do not trigger automatically on this refinement branch, and the current validation workflow has no Android build job.
12. Repository documentation contains stale validation checkpoints and claims that do not match the currently inspected workflow definitions.

**Recommended decision:** keep the existing architecture and proceed with a staged, evidence-driven remediation plan. Do not perform a live DB migration, key rotation, model download, broad permission change, LAN exposure change or branch merge until the relevant design, tests and explicit user approval are complete.

---

## 2. Audit scope and evidence standard

### 2.1 Areas covered

**Windows**
- Startup and supplied PySide6 architecture.
- Ollama URL validation, model discovery/routing, Quick/Auto/Think behavior and conversation context.
- Shared Chat/Voice action request path, planner, policy, approval provenance, cancellation and emergency stop.
- App/window operations, file boundaries, browser and public-web networking.
- Database schema, encryption routing, key lifecycle, backup/restore, deletion, inventory, logs, temporary files and exports.
- Voice capture, Core Audio, wake-word, ASR, TTS, model installation and audio retention.
- Scheduler, workflows, workers, retries, shutdown and gaming transitions.
- Dependency manifests, install scripts, package and CI workflows.

**Android**
- Gradle build configuration, manifest, MainActivity, local speech/TTS, notification listener, pairing client, HMAC signer and JVM test.
- PC companion API, TLS, pairing, replay protection, app approval, chat, file transfers and emergency stop.
- Requested phone capability feasibility: notifications, SMS, WhatsApp, calls, call logs, alarms, DND and AI call receptionist.
- Windows–Android API and data compatibility.

### 2.2 Evidence labels

- **Source-confirmed:** observed in current branch source.
- **Test exists:** test definition inspected; this does not mean it was run in this audit.
- **CI-confirmed:** exact GitHub Actions run and source SHA are identified.
- **Platform-documented:** official Android developer documentation reviewed.
- **Target-device pending:** requires the HP Victus, Poco X6 Pro or a real emulator/device and has not been performed.
- **Not established:** insufficient evidence; do not assume success or failure.

### 2.3 Limitations

- No local Git checkout is attached to this session.
- No direct access to the user's HP Victus or Poco X6 Pro.
- No live user database, backup, log, key or phone notification content was opened.
- No test suite or Android Gradle build was executed during this audit.
- No current-SHA pip-audit/SBOM was generated by this audit.
- No hostile-LAN penetration test, independent security assessment or physical-device acceptance was performed.

---

## 3. Repository and CI baseline

### 3.1 Branch evidence

At audit time:
- Refinement branch HEAD: `4cfe50eba9cae4e18d0fb23f9d847ad3cd693902`.
- Source branch HEAD: `fa592135329b3f630cceef2c537140ab28e1daf8`.
- The refinement branch's latest commits are audit/master-document/tracker documentation commits. The current source implementation remains the source-branch baseline; no application source was edited by the audit.
- The refinement branch is a documentation and audit workspace. No PR merge, main update, rebase or branch integration was performed.

### 3.2 CI trigger gaps

Current `.github/workflows/validation.yml`:
- Automatic `pull_request` target branches are `main`, `feature/vice-reliability-release-candidate` and `vice-v1-latest-ui-upload`; the refinement branch is not listed as a target.
- Documentation-only changes under `docs/**` and root `*.md` are ignored by the PR trigger.
- `workflow_dispatch` exists, but no manual run was started during this audit.
- The workflow defines Linux/Windows Python regression matrices, Windows SQLCipher/DPAPI/ACL checks, dependency audit/SBOM, clean Windows installer/package smoke. It does not define an Android Gradle build or Android instrumentation job.

Current `.github/workflows/vice-v10-ui.yml`:
- Push branches are `feature/vice-v10-ui-rebuild` and `vice-v1-latest-ui-upload`, not `feature/vice-complete-refinement`.
- It is a Windows Python 3.12/PySide6 workflow, not Android CI.

GitHub Actions lookup:
- No push or pull-request workflow run was returned for refinement HEAD `4cfe50e...`.
- No run was returned for source HEAD `fa592135...`.
- Older source commit `861288f2ed31012418caad10364aa62ada1d33e0` has successful VICE v10 UI run #1168, run ID `50077616366`. That was a single Windows Python 3.12 UI workflow, not the broad validation matrix, Android build, physical-device acceptance or independent security review.
- Historical README/CURRENT_STATE references to run #936 and earlier SHAs are not current evidence for this refinement HEAD.

**Finding CI-01 — P1: refinement branch can accumulate source changes without automatic validation.** Add the refinement branch to the correct validation trigger before source implementation begins, or require an explicitly approved workflow_dispatch on every implementation commit. The workflow must also build/test Android.

---

## 4. Architecture and Windows product audit

### 4.1 Core architecture

Source confirms the supplied desktop entry path:
`launch_vice.py` → `vice.supplied_ui.main.main()` → PySide6 `ViceMainWindow`.

Chat and Voice share `WindowsActionBroker.process_request()`; the UI does not create an unrelated second chat database or unrestricted shell executor. The planner creates bounded proposals, PolicyBroker validates one-use action-bound fingerprints, and deterministic executors perform the approved operation. Conversation history is SQLite-backed. Modes are profiles/workflows rather than separate assistant identities.

**Assessment:** preserve and refine this shared architecture. Do not replace it with another agent loop or a separate alias/action system without demonstrated need.

### 4.2 Local AI and network egress

Positive controls:
- `OllamaClient` validates an exact loopback endpoint and rejects remote hosts.
- Its Requests session sets `trust_env=False`, so proxy environment variables cannot redirect local Ollama traffic.
- The normal model path uses the local Ollama API; no hosted LLM SDK or paid inference service is part of the inspected core path.
- The model router does not automatically download an alternate Ollama model. It checks available models and falls back to the configured default when optional fast/reasoning models are absent.
- Conversation summaries are optional and disabled by default; memory writes are explicit user commands, not automatic memory extraction.
- Retrieved memory and untrusted document/page text are explicitly framed as untrusted context in prompts.

Findings:
- **AI-01 — P1: configured model can be misreported as installed.** `OllamaManager.discover_models()` inserts `active_model` into the returned list when Ollama does not report it. A configured-but-missing model can therefore appear installed in the UI. Separate configured model, actual `/api/tags` inventory, server reachability, loaded model and inference readiness.
- **AI-02 — P1: Quick/Auto/Think UI does not match the requested single-model behavior.** `model_router.py` supports Quick, Auto and Think; `OllamaClient.chat()` sends an explicit `think` boolean to Ollama. However, the supplied UI exposes a Think toggle that sets OFF to Auto and ON to Think, and `_toggle_think()` also switches the model combo between `qwen3:4b` and `qwen3:4b-instruct-2507-q4_K_M`. `config.example.json` sets those as separate reasoning and fast models. The user requested using the existing Qwen3 4B model and having the Think button control that model's think mode. The current behavior is not yet aligned with that decision. Confirm exact installed model/template support, keep the selected model stable, and test the actual Ollama request payload for Quick/Auto/Think before changing it.
- **AI-03 — P2: model routing quality is heuristic.** Auto uses regex/length/question/connector signals. It is deterministic and inexpensive but can misclassify requests; add a benchmark set and record selected mode/model for diagnostics without logging prompt content.

### 4.3 Conversation and follow-up handling

Positive controls:
- Bounded chronological context and optional digest-bound summaries.
- Chat and Voice use one broker entry point and avoid duplicate transcript persistence.
- Structured conversation action state is context-only and cannot grant authorization.
- Unresolved pronouns can trigger clarification; action reference resolution is bounded.
- Creative requests beginning with verbs are tested not to become accidental actions.

Gaps:
- Unsupported planner outcomes still use a generic unsupported result rather than a fully structured clarification/unsupported taxonomy.
- Android chat sessions are separate from desktop history; see Section 7.
- The `conversation_action_state` deletion/inventory omission is a P1 privacy finding in Section 5.

### 4.4 Windows action policy and safety

Positive controls:
- PolicyBroker proposals are one-use, short-lived (default 60 seconds), action-bound by a fingerprint, and invalidated by emergency-stop generation changes.
- Unknown operations default to confirmation.
- Direct low-risk actions skip the second dialog only when the current user request explicitly identifies the operation and target.
- Window-action provenance tests verify verb/target matching; tests cover exact window identity and ambiguous target rejection.
- File operations are bounded to configured roots; symlink paths are rejected; permanent deletion is not offered (Recycle Bin path is used).
- Desktop typing/shortcuts bind to the foreground window identity and are allowlisted.
- Browser interactions, file mutations, desktop input and external submissions have explicit approval classes.
- Emergency Stop blocks new actions and cancels pending proposals.

Important clarification:
- `task_plan_requires_per_step_approval()` groups only a small set of read-only actions; state-changing/unknown steps remain on the individual approval path.
- Explicit window actions such as close/minimize/restore can skip the extra approval dialog only when the current user text explicitly grounds the exact action and target. The underlying broker proposal is still validated and consumed before execution.
- Tests exist for this provenance behavior, but actual HP Victus window matching and user experience still need target-device acceptance.

Remaining gaps:
- No MFA/biometric/Windows Hello step-up re-authentication was found for high-risk local or companion actions.
- Approval policy is not a substitute for user re-authentication when the PC/phone is already unlocked.
- Every action path needs continued postcondition verification and accurate completed/failed/cancelled/unverified feedback.
- Do not weaken approvals globally to fix a single prompt.

### 4.5 Browser and public-web security

Positive controls:
- Browser automation uses a VICE-owned Playwright context and does not attach to the user's personal browser profile.
- Session state is temporary by default; persistence is explicit opt-in and uses a VICE-only profile.
- Public URL validation rejects credentials, non-HTTP(S) schemes, local/private/reserved IPs and non-default ports.
- `safe_http_get` resolves DNS and pins the socket to a validated public IP; redirects are revalidated and HTTPS-to-HTTP downgrade is blocked.
- Browser proxy binds to loopback, resolves and pins public IPs, bounds connection/idle timeouts, rejects request bodies and only permits GET/HEAD/OPTIONS at the proxy layer.
- Browser main-frame navigation is restricted to the session's allowed domains; typed-data sessions further restrict cross-domain navigation and WebSockets.
- External network access is explicit user-requested browsing, not silent AI fallback.

Residual risks:
- Browser page resources may still access third-party public hosts when allowed by the page guard; this is expected web behavior but must be disclosed as user-requested external network activity.
- Persistent browser cookies/session data are sensitive local data; retention, ACL and cleanup acceptance remain required.
- No adversarial browser/LAN test was run in this audit.

---

## 5. Windows data protection and privacy audit

Detailed supporting reports:
- [Phase 2 — Windows Data-Flow, Storage, Backup & Deletion](2026-12-18-windows-data-flow-storage-audit-phase2.md)
- [Phase 3 — SQLCipher Key Lifecycle, Rotation & Recovery](2026-12-18-sqlcipher-key-lifecycle-audit-phase3.md)
- [Phase 1 — Windows/Android Baseline Security](2026-12-18-windows-android-baseline-security-audit-phase1.md)

### 5.1 Database encryption and backups

**P0 — DATA-01: database encryption OFF by default.**
- `config.example.json` sets `database_encryption_enabled: false`.
- Missing config flag defaults false.
- Standard SQLite is used unless explicitly enabled.
- DB stores chat/messages/summaries/action state, audit events, paired-device token hashes, replay nonces, memories, reminders, battery history, task/workflow history and notifications.
- SQLCipher support and DPAPI key storage exist, but they do not encrypt the user's live database unless migration is completed.

**P0 — DATA-02: plaintext legacy ZIP backup remains available in default plaintext DB mode.**
- `vice/backup.py::create_backup()` can create a ZIP with DB snapshot/config while encryption is off.
- The archive contains sensitive user history even though paired-device records are excluded.
- Encrypted backup support using Scrypt + AES-256-GCM exists.

**P1 — DATA-03: encrypted restore can leave a plaintext staging DB after crash.**
- Restore decrypts to memory, writes a plaintext SQLite staging file to disk for validation, then may migrate it to SQLCipher.
- Normal finally cleanup removes it, but process crash/power loss bypasses finally.
- Use a protected staging location or memory-backed validation where practical; add crash injection and stale-stage recovery.

**Required boundary:** do not flip the encryption setting, migrate the live DB, rotate keys or restore a backup without a verified recovery path, disposable-copy tests and explicit user approval.

### 5.2 SQLCipher and key lifecycle

Positive controls:
- Windows key store creates a random 32-byte master key and protects it with user-scoped DPAPI.
- No plaintext key fallback; missing key fails closed.
- Key directory/file and TLS key path use Windows ACL helpers.
- SQLCipher connection validates the encrypted schema and integrity.
- Plaintext-to-SQLCipher migration requires a recognized encrypted backup, checkpoints WAL, validates table counts/integrity and atomically replaces a staged encrypted DB.
- Key rotation uses a staged encrypted copy, DPAPI-protected old/new key journal and restart recovery.
- Recovery envelope uses Scrypt + AES-256-GCM and refuses overwriting an existing recovery file.

Findings:
- **P1/P2 — DATA-04:** key-rotation encrypted DB stage is copied with `shutil.copy2` and does not explicitly invoke ACL hardening. Actual inherited ACL behavior is unverified.
- **P2 — DATA-05:** rotation creates the new-key recovery file before DB/key commit. Failure/crash before commit can leave an orphan recovery file for a key that is not active.
- **P2 — DATA-06:** fault injection does not cover every durable-write, ACL, file-lock and power-loss boundary on real Windows.

### 5.3 Deletion, inventory and retention

**P1 — DATA-07: conversation action state is omitted from chat deletion and inventory.**
- `_DATA_TABLES["chat"]` deletes messages, summaries and conversations but not `conversation_action_state`.
- `data_inventory()` also omits this table.
- It can retain `last_app`, `last_file`, search results, prior plan and pending-question context after the user deletes chat history.
- Add it to inventory/deletion and add regression tests.

**P1 — DATA-08: managed storage inventory is incomplete.**
It omits:
- ASR temporary WAV directory.
- Piper's platform temp WAV path.
- Restore-stage/rollback files.
- Key-rotation stage/journal artifacts.
- SQLite `-wal` and `-shm` sidecars.
- User-selected plaintext exports and downloaded files outside the managed directories.
- Some setup/model cache and isolated environment directories.
The UI must not imply that its current inventory covers every VICE-created or user-selected data copy.

**P1 — DATA-09: notification and action-audit rows have no age-based pruning.**
- Notifications are inserted into SQLite and dismissed rows remain in the table; list APIs limit displayed rows but do not bound stored history.
- `audit_events` are appended with action IDs/events/details; the display query is limited to 1–200 rows but no retention cleanup was found.
- Action details can contain app/window/file targets or transfer names. Retention must be explicit and user-configurable, preserving a deliberate audit export where needed.

**P1/P2 — DATA-10: temp-file cleanup is normal-path only.**
- Qwen ASR temp WAV is removed in finally.
- Piper TTS WAV uses the platform temp directory and is removed in finally.
- Crashes can bypass cleanup. No comprehensive startup stale-temp inventory/cleanup or temp ACL policy was found.

**P1 — DATA-11: logs have size rotation but no demonstrated ACL/age/encryption policy.**
- Runtime log is under application root and rotates at 1 MB with three backups.
- The logger docstring says prompts/secrets are not logged, but there is no redaction filter in the logger module.
- Selected logger callsites in voice/wakeword/ASR/scheduler use fixed messages or exception information; the full repository callsite and exception-content review remains incomplete.
- Apply ACLs and age retention; test for accidental prompt, transcript, notification, token, file-path and exception leakage.

**P2 — DATA-12: config, logs and backups under application root create conditional cloud-sync exposure.**
If VICE is run from a synced/shared directory, these files may be copied by the sync client. This is conditional; the user's actual install path was not inspected. Prefer a stable per-user runtime data root with a migration plan.

**P2 — DATA-13: memory/reminder JSON export can overwrite an existing destination.**
It uses `Path.write_text()` without exclusive-create/no-overwrite semantics. The exported JSON is plaintext.

### 5.4 Memory, reminders, workflow history

Positive controls:
- Memory save/edit/delete is explicit; semantic reranking is local and disabled by default.
- Reminder parsing requires explicit reminder phrasing and bounded content.
- Workflow task history intentionally stores summaries, not full browser page/document contents.
- Workflow recovery marks uncertain or failed steps for inspection; automatic replay is disabled.
- Retry guidance does not replay state-changing or non-idempotent operations.

Remaining:
- User-created memories, reminders, task runs, workflow definitions, notifications and audit records need documented retention/export/deletion semantics.
- Category deletion should be tested against every current table, including future schema migrations.
- A "delete chat" action should clearly define whether it also deletes related action-state, summaries, task references and audit evidence.

---

## 6. Windows voice, audio and lifecycle audit

Positive controls:
- Shared `MicrophoneCaptureCoordinator` prevents overlapping microphone capture ownership and supports cancellable waits.
- Core Audio resolves the Windows default capture endpoint using IMMDevice identity, maps it to WASAPI/PortAudio, handles ambiguous mappings by failing closed and registers endpoint-change notifications.
- Wake word and push-to-talk use the shared resolver.
- Sherpa-ONNX streaming keyword spotting is local CPU inference and uses the shared microphone owner.
- Wake-word stream reconnect attempts are bounded (three ordinary retries), and device changes trigger a fresh resolution.
- Qwen3-ASR runs in an isolated Python 3.12 environment and requires local model files.
- Parakeet uses installed local Sherpa-ONNX assets; Windows Auto intentionally skips it until target-device acceptance.
- Piper/Windows TTS are local; Android TTS selects only offline voices.
- Voice setup scripts are opt-in and include model setup/validation; raw benchmark audio is not saved unless explicitly requested.
- Tests cover endpoint mapping, ambiguous device rejection, endpoint-change reopening, wake lifecycle and bounded retries.

**P1 — VOICE-01: Faster-Whisper Auto fallback may download model assets.**
- `WhisperModel(str(model_size), ...)` uses the model name path without a cache-only guard.
- If the model is not cached, initialization may contact the model repository.
- Auto ASR can reach this fallback when Qwen/Parakeet are unavailable.
- Require installed-cache-only behavior by default and explicit user approval before model download. Do not silently use network fallback.

**P1 — VOICE-02: Sherpa buffer-type issue remains unverified on target hardware.**
- The user's reported `a bytes-like object is required` error needs exact runtime reproduction and a trace at the sounddevice/PortAudio/Sherpa boundary on the HP Victus.
- Current source tests do not prove the actual target microphone/device/driver combination.

**P1/P2 — VOICE-03: audio temp files can survive crash and lack complete ACL/inventory coverage.**
- See DATA-08 and DATA-10.

**P2 — VOICE-04: worker shutdown acceptance remains incomplete.**
- `FunctionWorker.stop()` does not forcibly interrupt a callback already running; callers must join the QThread.
- `DesktopActionWorker.shutdown()` uses executor shutdown with `wait=False`; cancellation cannot retract keystrokes already sent.
- Tests cover worker thread affinity, stale callbacks and tracked/joined inference workers, but real shutdown/sleep/resume and audio-device transitions need target-device acceptance.

---

## 7. Android companion audit

### 7.1 Existing implementation

Current Android build configuration:
- Kotlin 2.0.21, Android Gradle Plugin 8.7.3, Compose BOM 2024.12.01.
- `compileSdk=35`, `targetSdk=35`, `minSdk=26`.
- JDK 17 bytecode.
- Direct Android dependencies are version-pinned in `android/app/build.gradle.kts`.
- Manifest requests INTERNET, RECORD_AUDIO and ACCESS_NETWORK_STATE; cleartext traffic is disabled; app backup is disabled.
- The only service declared is the optional user-enabled NotificationListenerService.
- Current source tree has one JVM test file: `ViceRequestSigningTest.kt`. No `androidTest` instrumentation suite was found.
- No Gradle wrapper files were found in the Android project tree.

Implemented:
- Pairing to PC via HTTPS, exact SHA-256 certificate fingerprint pinning, one-use 8-digit code.
- Token encrypted with AES-GCM using Android Keystore.
- HMAC-SHA256 request signing, timestamp and random nonce.
- Local-model chat to PC; chat-only endpoint explicitly says no actions executed.
- On-device SpeechRecognizer API 31+ with no cloud fallback; transcript review before send.
- Offline-only TTS voice selection.
- Phone-side approval for allowlisted PC app launch.
- Read-only PC system/storage reports.
- Phone app launch/status and battery/network details.
- Explicit file upload confirmation; 25 MB limit; safe generated destination and SHA-256 check.
- Manual PC share-folder downloads; app-private phone destination and SHA-256 verification.
- Emergency stop/resume for companion API.
- Local-only optional notification access; no PC forwarding in current release.

### 7.2 Android security findings

**P1 — AND-01: Android notification content is stored unencrypted.**
- `ViceNotificationListener` stores package/title/text/time in ordinary SharedPreferences.
- It keeps at most 20 records but has no age-based expiry.
- `onNotificationRemoved()` does not remove the corresponding record.
- The user can clear local history manually.
- Protect notification content using encrypted local storage backed by Keystore, provide retention and deletion controls, and keep PC forwarding off by default.

**P1 — AND-02: Android Keystore token encryption is not user-authentication-bound.**
- AES-GCM key generation does not set user-authentication requirements.
- Pairing metadata (server URL, fingerprint, device ID/name) is in ordinary SharedPreferences; these are not the token secret but still need integrity/validation.
- Add step-up BiometricPrompt/device-credential re-authentication for sensitive actions, not every harmless interaction.

**P1 — AND-03: no API version negotiation.**
- PC responses include `api_version: 2`.
- Android pairing client reads token/device ID but does not validate the version field; ping does not enforce compatibility either.
- No protocol-version header or minimum/maximum negotiation exists.
- Add a versioned contract and tests for compatible, unsupported-newer and unsupported-older versions. Reject incompatible versions before exposing controls.

**P1 — AND-04: Android is not built/tested in current CI.**
- No Android Gradle build/test job in `.github/workflows/validation.yml`.
- The Android test tree contains only the signer vector test.
- No instrumentation/UI tests, lifecycle tests, notification-storage tests, biometric tests, or device tests.
- Add a free GitHub Actions Android build/test job (JDK 17 + Android SDK) and a local emulator/physical-device acceptance suite. Do not claim Android build success until it is actually run.

**P2 — AND-05: per-device chat context is in-memory, not shared/persistent.**
- Companion server stores up to 32 per-device chat sessions in memory, each bounded to 24 messages.
- These transcripts do not enter the desktop conversation DB and are not shared with desktop Chat/Voice.
- Sessions are not evicted on idle/revocation; they disappear on server restart.
- Design an explicit, user-controlled shared conversation feature with per-device access, encrypted DB persistence and deletion semantics; do not merge histories silently.

**P2 — AND-06: server read endpoints have no general per-device rate limit.**
- Chat has a 1.5-second per-device throttle.
- Pairing has attempt limits; request workers are capped at eight.
- Other authenticated GET routes/downloads are bounded by worker count and body/file size but do not show an equivalent per-device rate limiter. Add fair per-device quotas and request budgets.

**P2 — AND-07: chat-session/rate-limit dictionaries are not pruned.**
- Max 32 sessions prevents unbounded growth but revoked/idle device entries remain until service restart.
- Add safe TTL/eviction and cleanup on revoke without deleting any user's desktop history.

### 7.3 PC companion API and LAN security

Positive controls:
- PC server defaults to `127.0.0.1:8765`; LAN/all-interface binding is explicit.
- TLS minimum 1.2, self-signed certificate and manually compared SHA-256 pin.
- Certificate key directory uses Windows ACL helper.
- Pairing code is one-use, eight digits, five-minute expiry, bounded attempts.
- Device token is random; PC stores token hash, not raw token.
- HMAC binds method/path/timestamp/nonce/body hash; timestamps have a bounded window; nonces are checked in memory and persisted to SQLite to prevent replay after restart.
- Revocation is supported.
- Request body limits, 25 MB transfer limits, 8 worker cap and 20-second socket timeout exist.
- Uploads validate SHA-256, reject path-like names, generate their own filename and save to a dedicated folder.
- Downloads expose only regular files manually placed in `Documents/ViceShare`; file IDs are validated and changed files invalidate the previous listing.
- The API does not expose arbitrary shell commands, arbitrary path reads/deletes or remote desktop.

Remaining:
- LAN firewall/private-network configuration and hostile-LAN acceptance remain untested.
- No ongoing MFA/step-up auth after pairing.
- Certificate rotation is a manual out-of-band re-pair operation; test interrupted rotation and revocation behavior.
- General request rate limits and session cleanup need improvement.
- Server logs are intentionally disabled at the HTTP handler; audit event details still record transfer names/metadata.
- File-transfer destination ACL and stale `.uploading` crash cleanup need target-PC acceptance.
- API version is returned but not negotiated (AND-03).

---

## 8. Android requested-feature feasibility

The current manifest/client/server have no SMS, call-log, call, exact-alarm or DND permission/API routes. The following is a feasibility classification, not a claim that any feature exists today.

| Requested feature | Platform feasibility | Safe VICE design boundary |
|---|---|---|
| View phone notifications on PC | Feasible with user-enabled NotificationListenerService plus a new authenticated API | Off by default; on-demand retrieval only; encrypt at rest; filter apps/content; no continuous forwarding |
| SMS send | Technically possible with SMS APIs/permissions, but SEND_SMS is dangerous and hard-restricted; Google Play policy generally requires default SMS handler or an exception | Prefer opening the SMS app with recipient/body prefilled and user sends. Direct send only after distribution/permission feasibility and explicit per-message confirmation |
| Read SMS/unread messages | Sensitive SMS permissions and default-handler/exception constraints | Do not request broad SMS access by default; prefer user-mediated message-app handoff |
| WhatsApp text message | Can hand off to WhatsApp/share or a chat link when installed; no VICE implementation or verified send receipt exists | Treat as user-mediated app handoff; user must review and tap Send; never report sent until verified |
| Call log/missed calls | READ_CALL_LOG is hard-restricted; Google Play policy restricts access to default handlers/exceptions | Defer until distribution and device permission feasibility are proven; request only narrowly and explain data scope |
| Set an alarm/timer | Android AlarmClock intents can hand off to the user's alarm app; VICE can also implement its own alarms | Prefer system Clock handoff; if VICE schedules exact alarms itself, handle SCHEDULE_EXACT_ALARM special access, revocation and reboot/reschedule |
| Silent mode / DND | Do Not Disturb policy changes require user-granted Notification Policy Access | Explain and request access only when the user enables this feature; always show current state and restore prior state |
| Initiate normal phone call | User-mediated ACTION_DIAL is feasible; direct ACTION_CALL requires additional permission | Default to opening dialer with number prefilled; user places call |
| Answer/reject/end normal call | InCallService/default dialer role is the supported general Telecom route for full call UI/control; role and OEM behavior must be tested | Major opt-in dialer feature; do not promise without actual Poco testing |
| WhatsApp call control | No general Android Telecom API for VICE to control arbitrary WhatsApp calls | Treat as unsupported except user-mediated launch into WhatsApp if a supported intent exists |
| AI call receptionist with two-way audio | Not supported by the current companion. Call screening APIs expose screening/identification and call response, not a general public downlink/uplink audio stream. CAPTURE_AUDIO_OUTPUT is not available to ordinary third-party apps (signature/privileged). | Do not promise or implement covert audio capture. A real receptionist requires a lawful, consent-based and platform-supported call-audio architecture; absent that, document as infeasible on stock third-party app APIs |

Official Android platform references:
- [NotificationListenerService](https://developer.android.com/reference/android/service/notification/NotificationListenerService)
- [NotificationManager — notification listener and DND policy access](https://developer.android.com/reference/android/app/NotificationManager)
- [SMS and call-log permissions/default handlers](https://developer.android.com/guide/topics/permissions/default-handlers)
- [SmsManager.sendTextMessage](https://developer.android.com/reference/android/telephony/SmsManager#sendTextMessage(java.lang.String,java.lang.String,java.lang.String,android.app.PendingIntent,android.app.PendingIntent))
- [AlarmClock intents](https://developer.android.com/reference/android/provider/AlarmClock)
- [Exact alarm scheduling](https://developer.android.com/develop/background-work/services/alarms)
- [Android 14 exact-alarm permission changes](https://developer.android.com/about/versions/14/changes/schedule-exact-alarms)
- [InCallService](https://developer.android.com/reference/android/telecom/InCallService)
- [CallScreeningService](https://developer.android.com/reference/android/telecom/CallScreeningService)
- [Manifest permission CAPTURE_AUDIO_OUTPUT](https://developer.android.com/reference/android/Manifest.permission#CAPTURE_AUDIO_OUTPUT)

### Call-receptionist conclusion

A third-party Android app can potentially become the user's default dialer or call-screening app with explicit user role selection, but that does not automatically grant access to the cellular call's raw two-way audio. The platform marks `CAPTURE_AUDIO_OUTPUT` as not for third-party apps. `CallScreeningService` is for identifying/blocking/allowing/silencing calls and must respond within five seconds; it is not a general two-way conversational audio service. WhatsApp is a separate app-controlled call stack. Therefore, a fully autonomous AI receptionist on the Poco X6 Pro cannot be promised using the current public app APIs. Any alternative that records/captures speaker/microphone acoustically would need explicit user activation, disclosure to callers, lawful consent and rigorous device testing; it is not an acceptable silent workaround.

---

## 9. Dependency, cost and supply-chain audit

### 9.1 Findings

- Core Python dependencies are exact-pinned in `requirements.txt`/core requirements.
- Optional capabilities are split into desktop, browser, documents, notifications, system, voice, Piper, Qwen ASR, SQLCipher and test requirement files.
- `pyproject.toml` defines optional extras; some optional runtime packages are installed through separate requirements files/scripts rather than a single universal manifest.
- Android Gradle plugin/Kotlin/Compose and direct dependencies are version-pinned; no Gradle lockfile or wrapper was found in the Android tree.
- No committed `uv.lock` was present at the repository root at audit time. CI resolves a lock during the workflow and uploads it as an artifact; it is not a reviewed, committed reproducibility lock.
- CI's dependency-security job uses pip-audit and CycloneDX SBOM for the resolved Python extras, plus a separate Qwen ASR dependency audit.
- `audit_dependencies.bat` audits a narrower set of root/core + system-pinned + security + notification requirements; it does not include every optional voice/browser/document/Qwen dependency.
- No full third-party license compliance scan was found. pip-audit checks known vulnerabilities, not license compatibility, package provenance or malicious behavior.
- No paid hosted AI API or mandatory paid cloud dependency was found in the inspected core requirements. Ollama/local ASR/TTS are local. Internet access is used for explicit public-web browsing and user-approved dependency/model installation.

**P1 — SUPPLY-01:** Commit/review a reproducible dependency lock strategy for Windows and Android, including optional runtime sets. Do not let an unreviewed fresh transitive resolution silently change the release.
**P1 — SUPPLY-02:** Expand local dependency audit coverage to every optional manifest, and add license inventory/compatibility checks.
**P1 — SUPPLY-03:** Make Android build and dependency lock verification part of CI.
**P2 — SUPPLY-04:** Review model and package downloads for explicit user approval, pinned hashes/revisions, cache-only runtime defaults and safe archive extraction.

No vulnerability-free claim is made for the current HEAD because no current-SHA dependency scan was executed in this audit.

---

## 10. Workflow, worker and reliability audit

Positive controls:
- Scheduler is opt-in, uses a per-logon-session Windows mutex and only queues due workflows for foreground approval; it does not execute actions while VICE is closed.
- Workflow recovery treats approved/proposed/uncertain steps conservatively and does not blindly replay them.
- Retry guidance refuses automatic replay of state-changing, non-idempotent or unknown operations.
- Emergency Stop uses generation-based cancellation; resume creates a new event so old work cannot silently resume.
- Voice pipeline has explicit lifecycle states, shared microphone ownership and device-change notifications.
- UI workers use Qt signals/slots for GUI-thread dispatch; tests cover worker thread affinity, stale callback protection and shutdown joins.
- Gaming transition checkpoints scheduler state and has tests for restoration and unsent-work safeguards.

Remaining:
- One-shot UI callbacks are not forcibly interruptible; callers must join worker threads on shutdown.
- Desktop keyboard cancellation cannot undo keystrokes already sent.
- Target-device sleep/resume, shutdown, app transition, GPU unload, audio reconnect and long-running workflow acceptance are pending.
- Background scheduler notification delivery and OS startup behavior require real Windows session testing.
- Worker crash recovery, DB lock contention, SQLite WAL/SHM handling and repeated app start/stop need stress tests.

---

## 11. Test coverage inventory and evidence boundaries

### 11.1 Tests inspected

**Pairing/server**
- `tests/test_pairing.py`: one-use/expiry/rate-limited pairing, HMAC, nonce replay, persistent nonce, token hash/revoke.
- `tests/test_pairing_server.py`: per-device chat isolation, pairing/auth/revoke, action approval ownership/expiry/rejection, emergency stop, transfer validation, loopback default and explicit all-interface binding.
- `tests/test_android_protocol_contract.py`: Python/Android HMAC test vector and shared signer source contract.

**Privacy/data**
- `tests/test_privacy_storage.py`: inventory without reading content, safe category deletion, symlink refusal.
- `tests/test_data_privacy.py`: DB counts and category deletion; it does not test deletion/inventory of `conversation_action_state`.

**Policy/action**
- `tests/test_permission_policy.py`: explicit user request provenance, ambiguity/verb matching, window-action rules, external and state-changing confirmation.
- `tests/test_policy.py`: one-use approval, expiry, fingerprints, emergency stop, file-root and symlink constraints, Recycle Bin behavior, screenshot/OCR approval.
- `tests/test_supplied_ui_action_plan.py`: plan preparation, no execution before approval, direct app provenance and approved execution.
- `tests/test_supplied_ui_conversation_routing.py`: shared Chat/Voice routing, reminders, memory, action clarification, adaptive model selection, cancellation.

**Model/voice**
- `tests/test_model_router.py`: Quick/Auto/Think selection and fallback behavior.
- `tests/test_voice.py`: Core Audio endpoint mapping, WASAPI matching, ASR selection, capture cancellation/watchdog and VAD fallback.
- `tests/test_wakeword.py`: Sherpa asset checks, exact keyword, lifecycle, Core Audio device-change reopening and bounded retry.
- `tests/test_core_audio.py`: IMMDevice default endpoint, endpoint ID and notifications.

**Workflow/lifecycle**
- `tests/test_workflow_recovery.py`, `tests/test_workflow_retry.py`: no blind replay and state inspection.
- `tests/test_scheduler_worker.py`: opt-in, single-instance mutex, queue-only behavior and shutdown.
- `tests/test_worker_thread_affinity_contract.py`, `tests/test_stale_ui_callback_contract.py`, `tests/test_supplied_ui_background_workers.py`: worker/UI thread and stale callback contracts.

### 11.2 Missing or insufficient coverage

- No Android instrumentation/UI tests.
- No current Android Gradle CI build.
- No biometric/step-up MFA tests.
- No encrypted Android notification storage/retention tests.
- No Android protocol-version negotiation tests.
- No SMS/WhatsApp/call/call-log/alarm/DND implementation tests.
- No full AI receptionist tests because the feature is not implemented and platform audio access is restricted.
- No regression test for `conversation_action_state` deletion/inventory.
- No crash-injection tests covering every plaintext restore stage, key-rotation recovery file and ACL boundary.
- No comprehensive logger redaction/callsite test.
- No temp-file crash cleanup/retention tests.
- No current-SHA dependency scan result.
- No hostile-LAN, actual Windows firewall, actual Windows ACL/DPAPI, Android Keystore biometric, real microphone/headset, physical phone call or physical Poco test.
- No performance benchmark of Qwen3 4B think mode on the target RTX 4050 with real prompt set.

**Execution status:** tests above were inspected only; none were executed during this audit.

---

## 12. Consolidated risk register

| ID | Priority | Finding | Affected area | Required response |
|---|---|---|---|---|
| DATA-01 | P0 | DB encryption OFF by default | Windows data | Design safe defaults and migration; user approval |
| DATA-02 | P0 | Legacy plaintext ZIP backup in default mode | Windows backups | Encrypted backup safe default; explicit legacy opt-in |
| DATA-03 | P1 | Plaintext restore stage can survive crash | Windows restore | Protected/memory stage + crash recovery tests |
| DATA-07 | P1 | Chat deletion/inventory omits action state | Windows privacy | Add table to inventory/delete and tests |
| DATA-08 | P1 | Inventory omits temp, sidecars, staging, exports | Windows privacy | Complete data-root and inventory model |
| DATA-09 | P1 | Notifications/audit have no age pruning | Windows privacy | Explicit retention and cleanup policy |
| AND-01 | P1 | Android notification content unencrypted/no TTL | Android privacy | Keystore-backed encryption + retention |
| AND-02 | P1 | No user-auth-bound Keystore key/step-up | Android security | Biometric/device credential step-up |
| MFA-01 | P1 | No Windows/Android high-risk re-auth design | Cross-platform security | Risk-based step-up design and tests |
| VOICE-01 | P1 | Faster-Whisper fallback may download model | Voice/privacy/cost | Cache-only default; explicit install approval |
| AI-01 | P1 | Configured model can appear installed | AI/model UI | Separate configured/inventory/readiness |
| AI-02 | P1 | Think toggle switches model; Quick unavailable in UI | AI/user intent | Keep same selected Qwen model; explicit mode semantics |
| AND-03 | P1 | API version returned but not negotiated | Cross-platform protocol | Versioned handshake and compatibility tests |
| AND-04 | P1 | Android build/instrumentation absent from CI | Cross-platform quality | Add Android build/unit/instrumentation CI |
| CI-01 | P1 | Refinement branch not on automatic validation trigger | CI | Enable correct branch validation before source edits |
| SUPPLY-01 | P1 | No reviewed committed lock strategy for all runtime sets | Supply chain | Windows/Android reproducible lock |
| SUPPLY-02 | P1 | No complete license inventory; local audit script incomplete | Supply chain | Audit every optional dependency and licenses |
| DATA-11 | P1 | Logger ACL/retention/redaction not fully established | Windows privacy | Callsite audit, ACL, age policy |
| VOICE-02 | P1 | Sherpa buffer error not reproduced on HP Victus | Voice reliability | Target-hardware trace |
| DATA-04 | P2 | Key rotation stage ACL not explicit | Windows security | Apply/verify ACL |
| DATA-05 | P2 | Rotation may leave orphan recovery file | Windows recovery | Stage/publish recovery artifact transactionally |
| DATA-10 | P2 | Temp cleanup can be bypassed by crash | Windows privacy | Startup stale-file detection/retention |
| DATA-12 | P2 | Config/log/backup under app root | Windows privacy | Stable per-user data-root migration |
| DATA-13 | P2 | JSON export can overwrite destination | Windows data | Exclusive create/no-overwrite |
| AND-05 | P2 | Phone chat history isolated/in-memory | Cross-device experience | Explicit shared context design |
| AND-06 | P2 | Non-chat API routes lack per-device rate limits | Companion security | Per-device quotas |
| AND-07 | P2 | Idle/revoked chat session state not pruned | Companion privacy | TTL and revoke cleanup |
| VOICE-03 | P2 | Temp files not fully inventoried/ACL-tested | Voice privacy | Central temp root and ACL |
| VOICE-04 | P2 | Worker cancellation/shutdown hardware acceptance pending | Reliability | Stress and target-device acceptance |
| DOC-01 | P2 | README/CURRENT_STATE contain stale checkpoints/claims | Project governance | Reconcile with current branch evidence |
| AND-08 | P2 | Call receptionist not supported by ordinary public APIs | Android feature feasibility | Mark unsupported until platform-safe route exists |

P0/P1 classifications identify release-blocking design/security work, not a claim that exploitation has occurred.

---

## 13. Recommended implementation roadmap

The sequence below is based on dependency and risk, not merely UI convenience. It is a proposal for user review; source implementation is not authorized by this audit document.

### Stage 0 — establish CI and acceptance gates
1. Add `feature/vice-complete-refinement` to the correct validation path.
2. Add Android Gradle build, JVM tests and Android instrumentation tests.
3. Commit/review lock strategy and dependency/license audit.
4. Record the exact baseline source SHA and test matrix before source implementation.

### Stage 1 — protect existing personal data
1. Design encryption-on-by-default for new installs and a safe migration for existing plaintext DBs.
2. Make encrypted backup the safe default; block accidental plaintext backup creation.
3. Remove durable plaintext restore staging where possible; otherwise protect stage with ACL and crash-recovery.
4. Complete data inventory/deletion: action state, SQLite sidecars, temp, logs, restore artifacts, notification/audit history.
5. Define retention policy for notifications, audit events, task history, phone notifications and temporary audio.
6. Add risk-based MFA/step-up re-authentication for high-risk actions and sensitive data access.

### Stage 2 — restore model/voice correctness
1. Fix model discovery/readiness truth.
2. Align Quick/Auto/Think with the user's selected Qwen3 4B model and Ollama `think` parameter; no unintended model switching.
3. Make ASR installed-model-only by default; explicit model download/install.
4. Reproduce and fix Sherpa buffer issue on target HP Victus.
5. Add voice/temp ACL/cleanup, long-session and sleep/resume acceptance.

### Stage 3 — secure Windows/Android protocol
1. Add API version negotiation and compatibility tests.
2. Encrypt Android notification history, add TTL/clear semantics.
3. Add biometric/device-credential step-up for sensitive actions.
4. Add per-device rate limits and chat session TTL/revoke cleanup.
5. Design explicit on-demand notification retrieval and user-selected shared conversation context.
6. Verify transfer ACLs, stale partial uploads, certificate rotation/revoke and hostile-LAN behavior.

### Stage 4 — Android utility capabilities
1. Alarm handoff through Android Clock intents; optionally own timers if lifecycle/reboot semantics are proven.
2. DND/silent controls with explicit Notification Policy Access.
3. User-mediated SMS/WhatsApp message composition with final send confirmation and truthful send status.
4. Assess call log access, default dialer role and call-screening role on the actual Poco before implementing.
5. Do not promise AI receptionist unless genuine two-way audio access and consent/disclosure can be demonstrated through supported APIs.

### Stage 5 — product quality and release
1. Complete follow-up/clarification and action postcondition behavior.
2. Verify window operations and app launch on target PC; harmless explicit window actions should not show unnecessary high-risk dialogs.
3. Finish Gaming/Work/Study/Coding/Relax workflows without creating separate assistants.
4. Verify notification UX, mode transitions, scheduler, shutdown and cancellation.
5. Reconcile README/CURRENT_STATE/trackers, package manifests and release evidence.
6. Complete physical HP Victus + Poco acceptance and independent security review.

---

## 14. Target-device acceptance plan

### HP Victus / Windows 11
- Confirm exact Python version and installed dependencies.
- Confirm Ollama binds only to loopback; verify no environment proxy bypass.
- Verify configured model vs installed models and actual Qwen3 4B think payload.
- Verify SQLCipher driver, DPAPI key storage, ACLs for DB/config/logs/backups/temp and recovery.
- Test disposable DB migration, encrypted backup/restore, wrong passphrase, corrupt backup, interrupted restore, key rotation and interrupted rotation.
- Inspect DB/WAL/SHM, temp WAVs, logs, exports and crash leftovers without exposing private contents.
- Verify Core Audio endpoint identity, headset removal/reconnect, default device change, Sherpa bytes type, wake-word false triggers, VAD, ASR routing and TTS interruption.
- Test window minimize/restore/close exact targets without unnecessary approval; test ambiguous target rejection.
- Test browser egress, redirect/DNS rebinding, session persistence, uploads/downloads and cancellation.
- Test sleep/resume, app transition, Gaming Mode, worker shutdown, scheduler mutex and emergency stop.

### Poco X6 Pro 5G
- Record Android version/API level, OEM build, security patch and installed offline speech/TTS voice availability.
- Build/install the exact APK from the refinement commit; run JVM and instrumentation suite.
- Pair over private LAN; verify exact fingerprint, replay rejection, token encryption, revoke, re-pair and certificate rotation.
- Verify biometric/device-credential step-up, notification listener access, encrypted notification storage, TTL and local deletion.
- Verify PC retrieval of notifications is off by default and only on explicit request.
- Verify file transfer 25 MB boundaries, interrupted transfers, hash mismatch and no auto-open.
- Test AlarmClock handoff, DND policy access, dialer/WhatsApp app handoff, permissions and OEM restrictions.
- Do not test live SMS/calls to real contacts without explicit recipient/content/intent confirmation.
- AI receptionist acceptance remains blocked until supported two-way call audio and caller disclosure/consent are demonstrated.

### Acceptance record format
For every test: device/OS, app/source SHA, steps, expected result, observed result, logs with private content redacted, pass/fail, recovery result and remaining risk.

---

## 15. Final audit disposition

**Source-level comprehensive audit:** COMPLETE.  
**Implementation:** NOT STARTED / NOT APPROVED.  
**Security certification:** NOT CLAIMED.  
**Current production suitability for highly sensitive data:** NOT ESTABLISHED; P0 data-encryption/backup risks remain.  
**Windows target acceptance:** PENDING.  
**Android build/device acceptance:** PENDING.  
**Current-SHA CI/dependency scan:** PENDING.  
**Independent security review:** PENDING.

The next step is to review the risk-ranked roadmap with the user, then explicitly authorize the first implementation stage. The first source changes should address data protection and CI gates, not UI polish or new phone features.

---

## 16. Official Android references used

The platform feasibility analysis is grounded in current Android developer documentation:
- Notification listener access: https://developer.android.com/reference/android/service/notification/NotificationListenerService
- DND/notification policy access: https://developer.android.com/reference/android/app/NotificationManager
- SMS/call-log default handler policy: https://developer.android.com/guide/topics/permissions/default-handlers
- SMS API permission: https://developer.android.com/reference/android/telephony/SmsManager
- AlarmClock intents: https://developer.android.com/reference/android/provider/AlarmClock
- Exact alarm permissions and lifecycle: https://developer.android.com/develop/background-work/services/alarms
- Android 14 exact alarm changes: https://developer.android.com/about/versions/14/changes/schedule-exact-alarms
- Default dialer/InCallService: https://developer.android.com/reference/android/telecom/InCallService
- Call screening: https://developer.android.com/reference/android/telecom/CallScreeningService
- CAPTURE_AUDIO_OUTPUT permission: https://developer.android.com/reference/android/Manifest.permission#CAPTURE_AUDIO_OUTPUT


---

## Implementation and validation addendum — 2026-12-18

The earlier audit disposition is a historical pre-implementation snapshot. The user subsequently authorized bounded implementation on `feature/vice-complete-refinement`.

### Completed bounded stages
- DATA-DELETE-01: conversation action-state deletion and inventory — validated by the exact-SHA CI evidence recorded in the master working document and tracker.
- P0 encrypted restore staging — encrypted restore builds a SQLCipher-encrypted stage from an in-memory SQLite image and publishes it atomically; no plaintext SQLite restore stage is used.
- Encrypted-first Data Protection workspace and legacy plaintext export guard — implemented with explicit UI opt-in/warning, passphrase-protected encrypted backup default, destructive restore confirmation, worker lifecycle and busy-task gating.
- Legacy ZIP creation and both restore paths now use in-memory database images and avoid hidden plaintext SQLite staging/rollback files.
- Restore failure recovery uses a separate encrypted internal archive that retains the pre-restore pairing/replay state, so a failed restore can return the database to its exact pre-restore state. Normal user backups continue to exclude pairing credentials and replay nonces.

### Current-SHA evidence
- Source SHA: `2aaab54c870fdcdc91f9a19d708cac2163ea26f9`.
- Run #1898: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50241797166 — all 12 jobs succeeded.
- Linux and Windows Python 3.11–3.14 full regression jobs each reported 1,332 tests. All four Windows real SQLCipher/DPAPI/ACL jobs passed, as did dependency audit/SBOM, Windows Python 3.14 compatibility and clean-install/installer/package smoke.
- The package smoke passed its clean-install import checks and a second full 1,332-test run.
- Phase 1 artifact: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50241797166/artifacts/17202273369
- SHA-256: `4f103602f8ba6e4bc85fab45b17add9532fecf933ecd9c9251aecdf078131565`.

### Boundaries still open
- This does not authorize or perform a live database migration, enable encryption by default, rotate/export keys, or modify user data.
- Physical HP Victus and Poco X6 Pro acceptance remains pending; hosted CI is not a substitute for device testing.
- Actual power-loss/crash injection during restore remains pending.
- Internal encrypted recovery archives contain pairing state and require a retention/cleanup policy.
- Independent security review, Android protocol remediation, model/Think/ASR correctness, phone capabilities and product-quality work remain on the roadmap.

**Disposition:** the bounded backup/privacy remediation is source-implemented and current-SHA CI-validated; overall VICE project acceptance and security certification remain NOT ESTABLISHED.
