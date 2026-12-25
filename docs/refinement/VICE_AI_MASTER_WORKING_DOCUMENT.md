# VICE AI — Master Project, Decisions & Working Continuity Document

> **Scope notice — VICE RESET:** This charter governs the inherited `feature/vice-complete-refinement` workstream only. Its mandatory reading order, phase priorities and branch-specific decisions do not override VICE RESET. For the isolated reset branch, start with [docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md](../VICE_RESET_MASTER_DEVELOPMENT_PLAN.md), then its task tracker and decision register. This file remains preserved as a reference for inherited requirements.

**Document role:** Primary working charter and continuity record for all future VICE AI refinement sessions.  
**Last consolidated:** 2026-12-20  
**Repository:** `moinoddinshaikh13-alt/VICE-AI`  
**Active refinement branch:** `feature/vice-complete-refinement`  
**Historical source branch at initial audit:** `vice-v1-latest-ui-upload`  
**Canonical desktop UI:** `vice/supplied_ui/main_window.py`  
**Canonical desktop launcher:** `launch_vice.py`

> **MANDATORY START-OF-SESSION RULE — READ THIS DOCUMENT FIRST.**  
> Any future assistant, agent, contributor or work session working on VICE AI must first read this complete document, then read the current `VICE_COMPLETE_REFINEMENT_TRACKER.md`, the latest relevant audit/decision records, and the actual current source files before making recommendations or changes. Do not rely only on chat summaries, old conversations, README snapshots, assumptions or remembered plans. At the beginning of each session, verify the current branch, HEAD commit, working tree/remote state available to the tools, latest CI and relevant source files. If this document conflicts with newer explicit user instructions, ask/resolve the conflict; never silently ignore the user. Update this document and tracker when a durable decision, scope change, risk, milestone or implementation result changes.

---

## Latest verified checkpoint — 2026-12-20

The active branch is `feature/vice-complete-refinement`, exact HEAD `006545e0c884c6b8d07bb871e11f783c1456158b`. Fast validation Run #2166 passed **1,711 tests, 16 skipped**, compileall and the Sherpa real-model smoke. Comprehensive Tier 2 Run #2166 passed **13/13 jobs**, including Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Android assembleDebug/unit tests, dependency audits/SBOM and Windows clean-install/Phase 1 package smoke.

Phase 1 Windows package artifact ID `17378750043`, outer SHA-256 `c5028312c0f592a8fdf74ae1546cfdd346a758d13cfa55e7631970203fc7c4b4`. Android debug APK artifact ID `17378370652`, SHA-256 `7fbec4c3090e256bb4e759599efceca9eee38349d0cc0a9b7ba506d502d123ae`. These are test artifacts, not production releases; the Android APK has not been installed/accepted on the Poco.

Live Mode automated coverage includes five-turn continuity, interruption generation invalidation, stale TTS completion suppression and return to listening after TTS. The feature remains half-duplex; voice-triggered barge-in is not implemented.

**Still open:** physical HP Victus voice/UI/sleep-resume/long-session acceptance; physical Poco X6 Pro biometric/companion acceptance; independent security review; and the separately approved live Windows database-encryption decision/migration. Database encryption remains OFF and no live database migration occurred. Do not merge or rebase `main`.

---

## 1. Mission and project identity

VICE AI is the user's existing, local-first, voice-first personal AI assistant for Windows, with an existing Android companion foundation in the same repository. This is a continuation and systematic refinement of that project, **not a rebuild from scratch**.

The intended assistant should:
- Converse naturally like a capable general assistant, understand context and follow-up references, ask clarification when necessary, and keep one coherent assistant identity.
- Share conversation/task context across text and voice and, where practical, securely across Windows and Android.
- Operate supported Windows applications and system features through bounded, deterministic and verifiable actions.
- Use local AI, local speech recognition and local text-to-speech by default.
- Remember user preferences only through transparent, user-controlled memory behavior.
- Support distinct Standard, Gaming, Work, Study, Coding and Relax workflows without fragmenting the assistant into unrelated bots.
- Extend the existing Android companion with carefully researched phone capabilities while maintaining protocol and security compatibility.
- Be dependable, understandable, cancellable, recoverable and truthful about what it did and did not complete.

A feature is not complete merely because a class, screen, API route or test exists. Completion requires evidence appropriate to the feature, including regression coverage and target-device acceptance where hardware is involved.

## 2. Highest-priority product principles

The following principles govern all design and implementation decisions, in priority order:

1. **Privacy and security first.** Protect personal conversations, files, notifications, credentials, device access and call/message content.
2. **Local-first and user control.** Keep processing and storage local whenever practical. No silent collection, hidden telemetry, unauthorized uploads or cloud fallback.
3. **Zero mandatory software/service expenditure.** Do not introduce paid APIs, subscriptions, hosted AI, cloud hosting or other mandatory paid services. Prefer free/open-source/local capabilities. Normal costs such as the user's existing internet/mobile plan, electricity and hardware are outside VICE's control.
4. **Reliability and truthful outcomes.** Verify postconditions. Distinguish completed, failed, cancelled, pending and accepted-but-unverified actions. Never report success just because a process was launched or a request was accepted.
5. **Preserve working behavior while improving it.** Existing components may be modified, refactored, replaced or redesigned when there is a justified improvement. The requirement is not architectural immobility; it is controlled change that does not unintentionally break other features.
6. **Windows and Android evolve together.** Android is part of this refinement workstream, not a deferred second project. Maintain protocol, authentication, data-format, permissions and capability compatibility as both sides change.
7. **Transparent risk-based authorization.** Harmless, reversible actions should not receive unnecessary high-risk approval prompts. Sensitive, destructive, privacy-impacting, external or privileged actions require proportionate approval and, where appropriate, re-authentication.
8. **No unsupported promises.** Document OS/OEM/API limitations and unverified behavior. Do not claim physical device testing, security certification or zero leakage without evidence.

If a requested feature cannot be delivered while respecting privacy, safety, platform constraints and zero mandatory cost, explain the limitation and propose a safe boundary. Do not weaken a core requirement merely to claim the feature is supported.

## 3. User environment and fixed constraints

Known development/acceptance environment:
- Windows 11 desktop/laptop.
- HP Victus laptop: Intel Core i5-14450HX, 24 GB RAM, NVIDIA RTX 4050 6 GB VRAM.
- Android test phone: Poco X6 Pro 5G, 512 GB.
- Existing local model baseline: Ollama with Qwen3 4B (including the user's existing configured Qwen3 4B variant). Do not replace it, pull another model, or download large model files without explicit approval.
- Python 3.12 is the preferred validated Windows runtime in prior work; confirm the current repo-supported version and CI before changing it.
- The user has tight financial constraints. Do not recommend mandatory paid services or assume budget for cloud infrastructure.

No current tool session has direct access to the user's HP Victus or Poco device. GitHub source/CI inspection is not physical-device testing. Clearly label target-device acceptance as pending until the user runs it or a real device test is available.

## 4. Existing repository and architecture

Repository: `https://github.com/moinoddinshaikh13-alt/VICE-AI`

Branches:
- Refinement workspace: `feature/vice-complete-refinement`.
- Source baseline: `vice-v1-latest-ui-upload`.
- Do not silently switch branches, merge, rebase, cherry-pick unrelated work, update `main`, or merge a PR. Any such operation needs explicit user authorization.
- At the time of the Phase 1 baseline audit, the refinement branch was documentation-only relative to the source baseline. Recheck live branch state and commit IDs at each new session; never assume an old SHA is still HEAD.

Normal Windows startup path:
`launch_vice.py` → `vice.supplied_ui.main.main()` → PySide6 `ViceMainWindow`.

Canonical UI: `vice/supplied_ui/main_window.py`.  
Canonical launcher: `launch_vice.py`.

Major source areas (confirm actual current contents before editing):
- AI/model/context: `vice/ai.py`, `vice/model_router.py`, `vice/conversation_context.py`.
- Request/action: `vice/supplied_ui/vice_backend.py`, `vice/task_planner.py`, `vice/policy.py`, `vice/permission_policy.py`, `vice/agent.py`.
- Voice/audio: `vice/supplied_ui/voice_engine.py`, `vice/voice.py`, `vice/asr.py`, `vice/wakeword.py`, `vice/core_audio.py`, `vice/qwen_asr_worker.py`.
- Windows controls: `vice/apps.py`, `vice/application_resolver.py`, `vice/system_controls.py`, `vice/windows_control.py`, `vice/wireless_controls.py`.
- Browser/documents: `vice/browser_automation.py`, `vice/pinned_proxy.py`, `vice/safe_http.py`, `vice/documents.py`.
- Persistence/workflows: `vice/database.py`, `vice/workflow_store.py`, `vice/workflow_recovery.py`, `vice/memory.py`, `vice/notifications.py`, `vice/scheduler_worker.py`.
- Android companion: `android/` (Kotlin + Jetpack Compose; existing foundation must be resumed and evolved, not duplicated).

Chat and Voice currently share `WindowsActionBroker.process_request()`. The task planner proposes constrained operations; policy and deterministic executors mediate execution. Do not create a second independent action framework or alias engine without a demonstrated need. The existing `application_resolver.py` already contains bounded fuzzy matching and ambiguity handling; inspect and extend it rather than duplicating it.

Modes are workflows/environment profiles, not separate assistant identities. Keep one conversation/history model with mode-specific behavior.

## 5. Windows product scope

Refine the existing assistant to support:
- Natural conversation, bounded context, follow-up resolution and useful clarification.
- One coherent conversation across typed chat and voice.
- Distinct Quick, Auto and Think semantics; the UI state, router decision and Ollama request payload must agree.
- Truthful local model inventory, server reachability, loaded model and inference readiness.
- App discovery and fuzzy/alias matching with ambiguity rejection.
- Application/window launch, close, minimize, maximize, restore, focus and switching with correct risk classification and postcondition verification.
- Bounded file operations within configured roots.
- Supported Windows system/media and wireless controls through explicit routes and allowlists.
- Browser/document workflows with safe navigation, external-action approval, cancellation and source-grounded document handling.
- User-controlled memory, reminders, notifications and durable workflows.
- Voice activation, wake word, push-to-talk, ASR, TTS, interruption, device switching and long-session recovery.
- Standard, Gaming, Work, Study, Coding and Relax workflows with shared assistant identity/context.
- UI refinement, Floating Orb, notifications, app-launch transitions and consistent state presentation.

### Approval policy clarification — governing decision

The user explicitly requires confirmation **only for sensitive or consequential work**, not as a routine step for ordinary PC operations. Do not add blanket approval dialogs for all plans or ordinary state changes.

- No extra confirmation for routine, bounded, explicitly requested local operations: launching/closing/minimizing/restoring/focusing ordinary applications; file search/read; bounded copy/move/rename/folder creation without overwrite; normal volume/brightness/media controls; and ordinary browser navigation/history.
- Closing a normal application uses its standard close request. Any unsaved-work prompt is handled by that application; VICE must not add a duplicate confirmation.
- Confirmation is required for sensitive data disclosure, external communications/submissions/payments, destructive or broad-impact data/system changes, credentials/security/permission changes, camera/microphone/screen sharing/meeting joins, browser actions that may commit external state, sensitive desktop capture/OCR, privileged installation, and unknown/ambiguous operations.
- Routine actions skip confirmation only when their operation and target are grounded in the user's current request and pass existing deterministic validation. Model inference or conversation history is not authorization.
- Evaluate mixed plans step by step: routine steps run without prompts; only sensitive or ungrounded steps prompt. Do not make the user approve an entire harmless plan.
- Preserve Emergency Stop, one-use action-bound proposals, target identity checks, configured file roots, no-overwrite behavior, external URL validation and truthful postcondition reporting.
- If the risk classification or target is genuinely uncertain, clarify or fail safely rather than prompting for every action by default.

This decision supersedes the earlier narrow ACT-003 rule that required confirmation for normal window close and the old medium-risk wording that allowed broad routine prompts. See the 2026-12-18 ACT-003 correction addendum below. Do not weaken approval checks globally to fix a single nuisance prompt.

### Known Windows refinement candidates from source audit
- Quick/Auto/Think: Think OFF currently maps to Auto, which may still reason. Separate the three states and add tests.
- Model discovery: configured model can be inserted into discovery output, causing configured-but-not-installed model to look installed. Separate configured model, actual installed inventory, server reachability and readiness.
- Gaming Mode: ShellExecute handoff can be reported as success without verified game process/window, and VICE may close prematurely. Use typed launch outcomes and close only after required launch verification.
- Follow-ups: current reference resolution is limited; planner unsupported outcomes are too generic. Add first-class clarification/unsupported outcomes without making conversation history an authorization source.
- Wi-Fi/Bluetooth: bounded modules exist, but complete chat/UI routing is partial.
- Notifications: persistent history exists, but conversational retrieval/idempotency needs refinement.
- Work/Coding/Relax workflows are incomplete; Study timer activation may reset the timer; preserve state and test transitions.
- Worker lifecycle, cancellation, GUI thread affinity, shutdown, sleep/resume, scheduler idempotency and stale callbacks require audit.

These are candidates and audit findings, not blanket authorization to implement them. Revalidate current code before acting.

## 6. Android companion scope and cross-device rules

The existing Android app is under `android/`, Kotlin + Jetpack Compose. Resume and extend this foundation; do not create a separate replacement companion.

Existing documented/source-inspected foundations include:
- Pairing to the PC over a private LAN using HTTPS, a one-time pairing code and TLS fingerprint pinning.
- Authenticated requests using a paired-device token, HMAC-SHA256, timestamps and nonces.
- Token protection with Android Keystore AES-GCM.
- Authenticated chat to the PC's local model.
- On-device speech recognition on supported Android versions, without cloud fallback; offline TTS voice selection.
- Phone-side approval for allowlisted PC app launches.
- Read-only PC/system/storage reports.
- File transfer with size limits and SHA-256 verification.
- Optional notification listener/history UI, local phone app launch/status, and emergency stop/resume.
- PC companion server defaults to loopback; LAN use is explicit opt-in.

Requested Android capabilities to research and, if feasible, implement:
- Send SMS and WhatsApp messages, with recipient and message confirmation and a verifiable outcome.
- On-demand laptop retrieval of phone notifications; notification content sharing must be OFF by default and explicitly requested.
- Unread messages, missed calls and call logs where Android permissions/default-app rules allow.
- Set/change/cancel alarms and timers.
- Silent mode and Do Not Disturb controls within Android permission/policy boundaries.
- Initiate regular calls and WhatsApp calls where supported.
- Answer/reject incoming calls, speaker controls and end calls where Android roles/OEM behavior allow.
- Advanced AI call receptionist with transparent disclosure that it is an AI assistant and that transcription/recording occurs when applicable; genuine two-way conversation, user-preauthorized instructions, escalation, and post-call transcript/summary/caller purpose/action items/reminders.

### Android hard boundaries
- Android cellular call audio and answering are restricted by Android versions, default dialer roles, permissions and OEM behavior. WhatsApp calling has separate app/platform restrictions. Do not claim two-way call audio, WhatsApp call control or receptionist functionality until researched and proven on the actual Poco X6 Pro.
- Never secretly impersonate the user, record or transcribe without appropriate disclosure/consent, or bypass Android privacy/security controls.
- Do not request broad permissions without a concrete capability and user-facing explanation.
- Keep notification content local and on-demand. Do not silently forward all notifications to PC.
- Use Android BiometricPrompt/device credential for risk-based re-authentication if the design and OS support it; do not require re-authentication for harmless actions.
- Keep Android and Windows protocol contracts versioned and tested together. Any schema/auth change must have compatibility tests for both clients.
- No automatic cloud recognition or paid APIs.

## 7. Privacy, security and zero-cost requirements

Security is a release gate, not a late polish task.

Required:
- Local-first data processing and storage by default.
- No silent telemetry, analytics SDK, data harvesting or unauthorized egress.
- No cloud AI fallback. Explicit user-requested public web/browser activity is a separate, visible feature and must be bounded.
- Protect secrets with platform key stores (Windows DPAPI/ACL, Android Keystore) and encrypted transport.
- Encrypt sensitive data at rest, including conversation/history databases and backups, with safe migration and recovery.
- Minimize retention, provide deletion/export controls, and securely handle temporary audio/transcripts/logs.
- Device pairing, authentication, revocation, replay protection, rate limiting, least privilege and network exposure controls.
- Risk-based MFA/re-authentication for sensitive access and actions; pairing alone is not MFA.
- Fail closed on ambiguous identities, invalid authentication, certificate mismatch, expired authorization, malformed requests and uncertain safety state.
- Validate network egress, permissions, storage, logs, backups, temp files, package contents and dependency behavior.
- Document residual risk. Never promise absolute zero leakage or call a source audit a security certification.

### Confirmed Phase 1 security findings (source audit, 2026-12-18)
**Critical / P0**
1. Database encryption is OFF by default: `config.example.json` sets `database_encryption_enabled: false`; config defaults false; standard SQLite is used unless enabled. DB can contain chat, action/conversation state, audit events, paired-device token hashes, replay nonces, memories, reminders, workflows/tasks, device history and notifications. SQLCipher and Windows DPAPI/ACL support exist, but this does not prove the user's live database is encrypted.
2. Legacy `vice/backup.py::create_backup()` creates plaintext ZIP backups, including DB/config when used with plaintext DB. An encrypted backup implementation exists in `vice/encrypted_backup.py` using Scrypt + AES-256-GCM with guarded restore. Encrypted backups should become the safe default; any plaintext export should be explicit, warned and justified.
3. Do not silently migrate a live database. First test on disposable copies, validate backup/restore and compatibility, preserve a verified recovery path, then obtain explicit user approval before live migration or changing storage settings.

**Other material findings**
- Windows ACL hardening exists in `vice/windows_acl.py`, `vice/tls.py` and `vice/key_store.py` for pairing/TLS/DPAPI key directories. Actual ACL state on the user's machine is unverified.
- Database path is under `%LOCALAPPDATA%\\ViceAI\\vice.db`; the DB open path itself does not call the ACL helper. Config/log/export/temp/backup permissions and retention require further audit.
- Companion server defaults to `127.0.0.1:8765`; LAN is opt-in and all-interface binding warns. Host firewall and hostile-LAN behavior need testing.
- TLS minimum 1.2, Android validates SHA-256 certificate fingerprint and certificate dates.
- Pairing uses random one-time 8-digit code, 5-minute expiry, attempt limits, HMAC-SHA256, timestamps, nonces, replay persistence, token-hash storage and revocation. Rate limiting, certificate rotation/revocation and malformed-input tests need end-to-end review.
- Current companion API is narrow: authenticated ping, app list, read-only PC reports, file transfer, local-model chat, allowlisted launch proposal/approval/reject, emergency stop/resume. No arbitrary shell, unrestricted remote desktop or arbitrary path read/delete.
- No biometric/second-factor re-authentication was found in the inspected Android manifest/Gradle/client path. Pairing and certificate pinning are enrollment/authentication protections, not ongoing MFA.
- Android notification title/body were found in ordinary SharedPreferences (bounded history); they are not yet protected by VICE encrypted storage. Recommend encrypted storage, retention/deletion controls and no default PC forwarding.
- Android token uses Keystore AES-GCM, but key generation was not user-auth-bound.
- Faster-Whisper may initialize from a model name without a cache-only guard; Auto fallback could download if model is not cached. Require installed-model-only operation by default and explicit user approval before any model download. Do not download during audit.
- Temporary audio files are cleaned in normal finally paths, but process crash/power loss may leave files. Audit temp ACL and stale cleanup.
- User-reported Sherpa bytes-like buffer exception still requires exact reproduction and buffer-boundary trace on the HP Victus.
- Dependency/transitive license/security and complete egress audits remain pending.

## 8. Voice/audio requirements

- Reuse the existing shared Windows Core Audio capture owner; do not add parallel microphone streams or a second competing audio pipeline.
- Resolve default capture endpoint using Windows Core Audio/IMMDevice identity and map to WASAPI/PortAudio device. Track endpoint changes and reopen streams outside COM callbacks. Handle disconnect/reconnect and ambiguous device identity safely.
- Wake word, push-to-talk and dictation should share consistent device resolution and lifecycle behavior.
- Preserve local ASR routing and offline TTS. No cloud fallback.
- Model download/install must be explicit and opt-in. Merely selecting Auto must not silently fetch a model.
- Benchmark ASR providers on identical recordings and languages/accents before changing defaults. Keep raw audio disabled unless explicitly requested.
- Temporary audio must be permission-restricted, short-lived and cleaned after normal use; stale-file cleanup should handle crash recovery.
- Test interruption, stop speech, busy/paused state, device changes, long sessions, VAD, resampling, buffer types, worker cancellation and shutdown.
- Do not replace Sherpa with continuous Parakeet or change model routing based on assumption; require measurable benchmark and target-device acceptance.

## 9. Existing reference-project research decisions

Prior review of external projects:
- Roamies: useful ideas included wake lifecycle, adaptive noise floor, pre-roll, 16 kHz mono normalization, stale ASR work coalescing, UIA-first interaction, OCR and re-observation, speech filtering. It did not establish a fix for VICE's exact buffer exception or Core Audio recovery. Do not rewrite VICE to Tauri/Node or replace the existing ASR pipeline without benchmark evidence.
- OpenUltron: useful ideas included UI Automation, deterministic fast paths, visible cancellation, state verification and app-window reuse. Do not adopt an architecture replacement, second agent loop, hardcoded alias layer or generic microphone path.
- General rule: external project ideas are candidates only. Inspect actual code, verify fit, identify tradeoffs, and adopt only when it improves VICE without duplicating or weakening existing components.

## 10. Known audit/test evidence and its limits

The Phase 1 baseline/security report is:
`docs/refinement/audits/2026-12-18-windows-android-baseline-security-audit-phase1.md`.

The master tracker is:
`VICE_COMPLETE_REFINEMENT_TRACKER.md`.

Source tests inspected (not necessarily executed in this work session) include:
- Pairing and server: `tests/test_pairing.py`, `tests/test_pairing_server.py`.
- Python/Android signing contract: `tests/test_android_protocol_contract.py`, Android `ViceRequestSigningTest.kt`.
- Privacy/data: `tests/test_data_privacy.py`.
- Security: `tests/test_security_hardening.py`, `tests/test_database_encryption_routing.py`, `tests/test_security_settings.py`.
- Backup: `tests/test_encrypted_backup.py`, `tests/test_encrypted_database_backup.py`.
- Platform protection: `tests/test_key_store.py`, `tests/test_windows_acl.py`, `tests/test_tls.py`.
- Voice/audio: source tests cover PCM normalization, ASR routing, wake endpoint changes, retry bounds and lifecycle.

Coverage gaps:
- No Android instrumentation/UI acceptance suite was found in the inspected tree.
- No MFA/biometric re-auth test coverage.
- No encrypted Android notification-storage tests.
- No requested SMS/WhatsApp/call/alarm/DND implementation or tests.
- Mocked Windows ACL tests do not prove actual machine ACL.
- No complete hostile-LAN/rate-limit/cert-rotation acceptance.
- Physical Windows/Android tests not performed by this audit.

Prior source-branch CI evidence:
- VICE v10 UI validation run #1168, run ID `50077616366`, successful on source commit `861288f2ed31012418caad10364aa62ada1d33e0`.
- It was a single Windows Python 3.12 job with compile/import, focused contracts, full repository regression, manifest/package verification and artifact upload.
- It is not Android build/physical-device acceptance, not a security certification, and not proof that the refinement branch has been validated.
- README/CURRENT_STATE and historical tracker references have used older checkpoint/run SHAs. Preserve history but reconcile current authoritative pointers before release.

Do not state a test was run unless it was actually run in the current session or its exact CI run/source commit is identified. Distinguish: inspected test exists; test run locally now; CI passed for exact SHA; physical device acceptance; independent security review.

## 11. Required change decision process — how work is chosen

Every proposed change must be evaluated using this sequence:

### Step A — Establish the current truth
1. Read this whole document.
2. Read `VICE_COMPLETE_REFINEMENT_TRACKER.md` and the latest relevant audit/decision report.
3. Verify current branch, HEAD, source baseline and relevant CI.
4. Inspect the complete target files, all callers, imports, data models, protocols, tests and dependent UI/services.
5. Reproduce or isolate the defect where possible. Do not rely only on a screenshot, old chat or issue title.

### Step B — Define the problem and acceptance criteria
Write down:
- User-visible problem and expected behavior.
- Root cause backed by source/test/runtime evidence.
- Affected features and components.
- Security/privacy/data impact.
- Windows–Android protocol or compatibility impact.
- Risk if changed and risk if left unchanged.
- Focused regression tests and broader acceptance criteria.
- Rollback/recovery strategy if persistence, database, pairing or packaging is affected.

### Step C — Decide whether to change, refactor or replace
A change is justified when it materially improves correctness, security, privacy, usability, reliability, maintainability or a requested capability.
- Prefer the smallest coherent change when it solves the root cause.
- A larger refactor or replacement is allowed when the current design is the cause of repeated defects, unsafe boundaries, unmaintainable duplication or inability to meet requirements.
- Do not preserve bad architecture merely because it exists.
- Do not rewrite working components merely for stylistic preference.
- Before replacing a component, map its public interfaces, callers, state, persisted data, background lifecycle, platform dependencies and rollback path.
- Prefer one shared service/contract over parallel implementations.
- If the change affects Windows and Android, update both sides and compatibility tests in the same workstream.
- Do not change model, dependency, network, data-retention or permission defaults without explicit review/approval.

### Step D — Implement one coherent unit at a time
1. Agree the change and its acceptance criteria with the user when required.
2. Make one isolated change or a tightly related batch.
3. Add/adjust tests without deleting or weakening valid tests.
4. Run focused tests first; fix all failures before proceeding.
5. Run subsystem and full regression suites appropriate to the impact.
6. Run Windows/Android protocol contract tests for cross-platform changes.
7. Inspect diffs for unrelated changes, secrets, generated files and data leakage.
8. Record exact commit, test commands/results and unresolved limitations.

### Step E — Verify and close
A work item may be marked complete only when:
- Expected behavior is demonstrated.
- Regression tests pass.
- Relevant broader suite/CI passes on the exact commit.
- Security/privacy impact is checked.
- Windows–Android compatibility remains valid where applicable.
- Package/installer behavior is verified when affected.
- Hardware acceptance is recorded separately when required.
- Tracker and this document are updated with evidence, not optimism.

If a test fails, stop the sequence and fix it before starting the next dependent task. Do not stack unverified changes. If a change is not safe or cannot be validated, leave it unmerged/unreleased and document the blocker.

## 12. User approval boundaries

The user's instruction to improve VICE permits investigation, planning and documentation within the agreed scope. The following require explicit approval before action unless a later direct instruction clearly authorizes that exact action:
- Editing application source, tests, configuration, database schema or runtime defaults when implementation has not yet been approved.
- Live database migration, enabling encryption on existing user data, changing backup/retention behavior or deleting data.
- Installing/downloading models, changing the configured model or large dependency changes.
- Enabling cloud services, external APIs, telemetry or paid dependencies (these are generally disallowed by the zero-cost requirement).
- Broad permission changes, LAN exposure, firewall changes, new privileged operations or device pairing policy changes.
- PR merge, branch merge/rebase/cherry-pick, main update, release publication or replacement of user's installed package.
- Real SMS, WhatsApp messages, calls or other external communications; these always require user-directed confirmation and clear recipient/content/intent.
- Any recording/transcription or AI call answering without transparent disclosure and appropriate consent.

The user explicitly authorized staged application source and test implementation on 2026-12-18 after reviewing the pre-implementation verification and directing work to begin. This authorization is bounded by the approved refinement roadmap and all standing privacy, security, zero-cost and regression constraints. It does not authorize live database migration, changes to existing user data or runtime defaults, model downloads, broad permission/LAN changes, paid or hosted services, branch merges/rebases, main updates, release publication, or CI execution without separate explicit approval.

## 13. Current status and next work sequence

### Current state
- This is an active refinement workstream, not a new project.
- The current focus is a complete, evidence-based audit of Windows and Android foundations, privacy/security, data flows, voice, workflows, dependencies and cross-platform feasibility.
- Phase 1 baseline/security audit is preliminary and IN PROGRESS, not a certification.
- No physical Windows or Android acceptance has been performed in this audit.
- No application source changes were made by the baseline audit.
- Critical issues include default-off database encryption, plaintext legacy backups, lack of MFA/biometric re-auth, notification storage protection, possible implicit Faster-Whisper model download and incomplete data-flow/retention/egress review.

### Next audit tasks (continue in this order unless evidence changes priority)
1. Complete Windows data-flow map: DB/config/log/export/temp/backup writes, encryption routing, ACLs, retention, deletion, recovery and crash leftovers.
2. Trace companion server routes and tests end-to-end: rate limiting, malformed input, certificate rotation/revocation, device revoke, replay protection, shutdown and hostile-LAN cases.
3. Trace complete Windows Chat/Voice request path: intent provenance, action policy, approval, postconditions, cancellation, logs and recovery.
4. Complete voice capture ownership/Core Audio/wake-word buffer trace, ASR/TTS lifecycle, model cache/download behavior and audio retention.
5. Audit workers/scheduler lifecycle, crash/retry/idempotency, shutdown, sleep/resume and stale callback handling.
6. Review dependency manifests/lockfiles, transitive licenses, vulnerability audit and SBOM evidence; confirm no mandatory paid or cloud dependencies.
7. Reconcile stale README/CURRENT_STATE/CI references while preserving historical evidence.
8. Complete Android capability feasibility study for notifications, SMS, WhatsApp, call logs, regular/WhatsApp calls, AI receptionist, alarms and DND; cite Android platform/OEM constraints and mark actual-device verification needs.
9. Prepare repeatable acceptance plans for Windows 11/HP Victus and Poco X6 Pro 5G.
10. Publish final risk-ranked audit, data-flow map, zero-cost dependency review, MFA design and implementation roadmap for user review.

### Implementation planning after audit
After the audit and user review, sequence implementation by risk and dependencies. Initial candidates from the source audit:
- P0 correctness: Quick/Auto/Think semantics; truthful model inventory/readiness; Gaming launch postcondition.
- P0 security: encrypted DB/backup migration design, risk-based MFA, notification data protection, no implicit model downloads, permissions/egress/retention.
- P1 conversation/action quality: shared context, follow-up/clarification, action provenance and risk-based approvals.
- P1 Android/Windows companion: protocol versioning, encrypted notification storage and on-demand retrieval, feasible phone utilities.
- P1 voice reliability and device recovery.
- P1 mode workflows, notifications, scheduler and UI.
- P2 performance, usability and package/release hardening.

Final ordering must be based on evidence from the completed audit and user priorities, not blindly copied from this initial list.

## 14. Documentation hierarchy and update discipline

For future work:
1. **This document** — project mission, non-negotiable rules, decisions, working method, cross-platform scope and continuity.
2. **`VICE_COMPLETE_REFINEMENT_TRACKER.md`** — current status, ordered tasks, owners/dependencies, evidence and completion state.
3. **Latest dated audit reports under `docs/refinement/audits/`** — detailed source findings, test evidence and risks.
4. **Decision records under `docs/refinement/decisions/`** (create when a material architecture/security/product decision is made).
5. **Source code and tests at the verified current branch/commit** — actual implementation truth.
6. README/CURRENT_STATE and older project docs — useful user-facing or historical context; reconcile stale references, do not assume they supersede newer refinement records.

When documents disagree:
- Check timestamps, commit/branch and source evidence.
- The current source and latest explicit user decision determine actual behavior.
- Preserve historical records and mark them superseded rather than silently deleting evidence.
- Update this master document and tracker with the resolution.
- If the conflict affects security, data migration, external communication or irreversible behavior, pause and ask the user.

### Required session-start checklist
- [ ] Read this complete master document.
- [ ] Read the complete current refinement tracker.
- [ ] Read the latest audit/decision document for the task.
- [ ] Verify repository, active branch, HEAD SHA and clean/dirty state where available.
- [ ] Check recent CI and identify the exact tested commit.
- [ ] Inspect current source files, callers, tests and dependencies.
- [ ] Confirm the current task is within the user's approval boundary.
- [ ] State the next bounded task and its acceptance criteria before implementation.

### Required work-completion record
- Date and task.
- Branch and before/after commit SHA.
- Files changed and why.
- Root cause and solution.
- Focused and full test commands/results.
- CI run ID and exact SHA, if applicable.
- Windows/Android compatibility result.
- Security/privacy review result.
- Physical device acceptance status (never infer it).
- Remaining risks and next task.
- Update tracker and this document when durable decisions/status change.

---

## 15. Explicit non-goals and prohibited shortcuts

- Do not rebuild VICE from scratch or create a second Android companion.
- Do not duplicate the existing action broker, application resolver, voice pipeline, conversation store or Android protocol without proven need.
- Do not silently replace the existing local model or download models.
- Do not add paid/cloud services or silent cloud fallback.
- Do not expose unrestricted shell, arbitrary remote desktop or arbitrary file access as a shortcut.
- Do not forward phone notifications or private content automatically.
- Do not secretly record calls, impersonate the user or bypass platform permission/consent rules.
- Do not prompt for high-risk approval for every harmless reversible action.
- Do not call an unverified handoff a completed action.
- Do not delete tests, lower coverage or suppress failures to make CI green.
- Do not mark source inspection as runtime testing, CI as hardware acceptance, or an audit as certification.
- Do not make unrelated formatting/rewrite changes in a bug fix.
- Do not proceed to the next dependent change while the current one has failing tests.

## 16. Acknowledgement for future sessions

Before doing any VICE work, explicitly use this document as the working contract. If a future session cannot access this file or the current tracker, it must say so and request access rather than guessing. The user should not need to restate these decisions in every conversation.

**End of master working document.**


---

## 17. New audit evidence — Windows data-flow and storage (Phase 2)

Detailed report: [2026-12-18 Windows Data-Flow, Storage, Backup & Deletion Audit](audits/2026-12-18-windows-data-flow-storage-audit-phase2.md).

New source-confirmed findings:
- Chat data deletion and the privacy inventory omit `conversation_action_state`; saved app/file/action references may remain after chat deletion.
- Encrypted backup restore writes a plaintext SQLite staging file to disk before optional SQLCipher migration. Normal cleanup removes it, but a crash/power loss can leave it behind.
- Managed storage inventory omits ASR temporary WAVs, Piper's system-temp WAV, restore staging/rollback files and user-selected exports.
- Runtime logs rotate by size but the logger module does not apply ACLs, encryption or age-based retention; all logger callsites still need content review.
- Memory/reminder JSON export can overwrite an existing destination, unlike the PDF/calendar/email exporters.
- Config, logs and backups are rooted in the application directory; if the install directory is cloud-synced, exposure through that sync client is a conditional risk.

Positive controls and test coverage are also recorded in the Phase 2 report. These findings are source-level observations; tests were inspected but not run, and no live user data or target-PC ACLs were inspected. No source changes were made.

Next audit focus: SQLCipher migration/key rotation/recovery; complete logger callsite review; all temporary-file producers; export/import entry points; complete data deletion semantics; ACL test evidence.


## 18. New audit evidence — SQLCipher key lifecycle (Phase 3)

Detailed report: [2026-12-18 SQLCipher Key Lifecycle, Rotation & Recovery Audit](audits/2026-12-18-sqlcipher-key-lifecycle-audit-phase3.md).

Source review confirms the key-store/SQLCipher design includes Windows DPAPI, fail-closed missing-key behavior, staged plaintext-to-encrypted migration guarded by an encrypted backup, crash-recoverable key rotation journal, separately passphrase-protected recovery envelope and tests for simulated pre/post-swap interruption. Additional gaps: encrypted key-rotation DB stage does not explicitly apply ACL hardening; rotation can leave an orphan recovery file if failure/crash occurs before DB/key swap; crash/ACL/file-lock acceptance is not complete. Tests were inspected, not run. No source changes or live key/database operations were performed.


---

## 19. Comprehensive source-level audit — final consolidation (2026-12-18)

**Status:** The comprehensive source-level audit of Windows, Android, data protection, action policy, AI/model routing, voice/audio, networking/browser, companion API, workers/workflows, dependencies, CI and Android feature feasibility is complete. Operational acceptance remains pending; this is not a security certification. No application source, tests, runtime data, database, key, model, permission or dependency was changed.

Final report: [2026-12-18 VICE AI Comprehensive Windows + Android Refinement Audit](audits/2026-12-18-vice-complete-refinement-comprehensive-final-audit.md).

The report is the current detailed source-of-truth for the consolidated risk register, evidence boundaries, platform feasibility, CI/dependency findings, target-device acceptance plan and proposed implementation sequence. It supersedes earlier "next audit" lists in this document and prior tracker notes where those lists say the audit is still in progress.

### Highest-priority confirmed findings
- P0: database encryption is OFF by default; legacy plaintext ZIP backup is available in that default mode.
- P1: encrypted restore can leave a plaintext SQLite staging file after crash; chat deletion/inventory omit `conversation_action_state`; storage inventory omits SQLite sidecars/temp/staging/exports; notification and audit history lack age-based pruning.
- P1: Android notification content is unencrypted and has no time-based retention; Android Keystore token key is not user-authentication-bound; no risk-based biometric/Windows Hello step-up authentication was found.
- P1: Faster-Whisper fallback may download uncached model files; Ollama model discovery can report a configured-but-not-installed model as available.
- P1: supplied UI Think toggle switches between `qwen3:4b` and `qwen3:4b-instruct-2507-q4_K_M`, maps OFF to Auto and does not expose Quick as a distinct mode. This differs from the user's requested single selected Qwen3 4B model with Think controlling the model's think parameter.
- P1: PC advertises companion API version 2 but Android does not validate/negotiate protocol version; Android build/instrumentation is absent from current CI; refinement branch has no automatic CI run on its current HEAD.
- P1: no current-SHA dependency scan/license audit or target-device acceptance; no independent security certification.
- P2: Android chat sessions are in-memory/per-device rather than shared with desktop; general companion API routes need per-device rate limits and idle/revoked chat-session cleanup.
- Android AI call receptionist cannot be promised using ordinary public app APIs: call screening is not a two-way audio stream, and CAPTURE_AUDIO_OUTPUT is not available to ordinary third-party apps. WhatsApp call control has separate app restrictions.

### Positive controls to preserve
- Loopback-only Ollama and proxy environment isolation.
- One shared Chat/Voice broker; bounded action proposals; one-use fingerprints; risk/provenance checks; emergency stop.
- Configured-root file access, symlink rejection, Recycle Bin instead of permanent deletion.
- Isolated browser profile and DNS-pinned public HTTP/browser egress controls.
- SQLCipher/DPAPI/encrypted backup/key rotation foundation, with safe staged migration/recovery design.
- Shared Core Audio endpoint identity and microphone ownership; local ASR/TTS; bounded wake-word recovery.
- Secure Android pairing, token encryption, HMAC/replay checks, narrow API, bounded transfers and explicit phone-side PC-launch approval.
- Queue-only background scheduler and no blind replay of uncertain workflows.

### Current audit disposition and next phase
- Source-level comprehensive audit: COMPLETE.
- Application implementation: NOT STARTED / NOT APPROVED.
- Current-SHA CI/dependency scan: PENDING.
- HP Victus Windows acceptance: PENDING.
- Poco X6 Pro Android build/device acceptance: PENDING.
- Independent security review: PENDING.
- Next phase is user review/approval of the risk-ranked roadmap, followed by staged remediation. Start with CI gates and P0 data protection; do not begin new phone capabilities or UI polish ahead of those security prerequisites.

The exact CI/source SHA evidence, Android official platform references and full P0/P1/P2 risk register are recorded in the final report.


---

## 20. Implementation progress — first bounded remediation (2026-12-18)

**Implementation authorization:** The user explicitly authorized staged source/test implementation in this refinement branch after the pre-implementation verification. This supersedes the earlier planning-only approval status, within the boundaries in Section 12.

**Current verified branch:** `feature/vice-complete-refinement`  
**Before:** `a32ba7ea1c6be876d8c2fc7640e02fd431de6c74`  
**After:** `b44ab916bcb91d506e8c2ff31aa8771034e7556c`

### DATA-DELETE-01 — conversation action state privacy deletion and inventory

- **Finding:** `conversation_action_state` stores conversation-scoped app/file/search/plan/pending-question references. The chat deletion category omitted this table, and `data_inventory()` did not report its row count.
- **Change:** Added `conversation_action_state` to the chat deletion category before deleting conversations, and added its row count to the privacy inventory. Explicit deletion also cleans up any orphaned state left by legacy writes where foreign-key enforcement may not have applied.
- **Regression coverage added:** The chat privacy-deletion test now creates action state, verifies it appears in the inventory, verifies deletion reports the number removed, and verifies the inventory is zero afterward.
- **Files:** `vice/database.py`, `tests/test_data_privacy.py`.
- **Commit:** `b44ab916bcb91d506e8c2ff31aa8771034e7556c`.
- **Status:** IMPLEMENTED — TEST EXECUTION PENDING. Do not mark complete until focused and relevant regression tests pass.
- **Validation limitation:** No local Git checkout/runtime is attached to this session; a network clone attempt could not resolve GitHub. GitHub Actions has not been run because CI execution requires separate approval. No live user database, configuration, key, model or Android device was touched.

### Next gate

Run the focused privacy test and the applicable Windows/Linux regression suite on this exact commit. Review failures before starting another implementation item. The next privacy remediation must separately address encrypted restore staging and safe backup/database encryption; do not silently migrate live user data or change runtime encryption defaults.


---

## 21. Automatic CI on the refinement branch (2026-12-18)

The user approved making routine validation automatic so they do not need to manually start GitHub Actions after each implementation commit.

- Updated `.github/workflows/validation.yml` with a `push` trigger limited to `feature/vice-complete-refinement`.
- Existing pull-request validation and manual `workflow_dispatch` remain available.
- The existing validation jobs are reused: Linux Python 3.11–3.14 tests, Windows SQLCipher/DPAPI/ACL tests, Windows Python 3.14 compatibility, dependency audit and SBOM, Windows dependency audit and package/installer smoke tests.
- Workflow change commit: `0e181de4f73d4e0afbab8cdd6b429f793a70ff3a`.
- Tracker update commit: `d9452596c3fa0f389704660cfff07fd49959fd91`.
- Routine pushes to this refinement branch are now authorized to trigger CI automatically; do not ask the user to manually dispatch routine validation again.
- The workflow retains read-only repository contents permissions and the existing concurrency policy. If an open PR also targets one of the configured PR base branches, a push can produce both push and pull-request events; concurrency serializes but does not guarantee deduplication.
- This automation does not grant approval for live database/key migration, runtime encryption-default changes, broad permissions or network exposure, paid/hosted services, branch merges, releases or deployment.
- CI results must be checked against the exact commit SHA. A commit is not considered validated until the relevant jobs pass; failed jobs must be investigated and corrected before dependent work proceeds.

**Current acceptance gate:** inspect the automatic workflow run for the current branch head and validate DATA-DELETE-01. The earlier note that CI required separate approval is superseded for routine pushes to this branch only.


## CI validation findings and dependency corrections — 2026-12-18

The automatic refinement-branch CI has now exposed and received two bounded environment/dependency corrections. Run #1838 (`faf1a575940bb858c95726e6da480dbddbc5167b`) passed dependency lock/audit/SBOM but failed platform regression suites because Linux runners lacked `libEGL.so.1` and Windows test environments lacked the PyOpenGL Python package required by the supplied neural-orb UI imports.

Corrections committed:
- `8979bb5577f6a2faa85bdb117237ef880b104419`: add PyOpenGL to regression-test dependencies.
- `fbdaed4fec8a4430a155fb1e609cfd0f002b1af9`: align the project test extra with PySide6 and PyOpenGL.
- `4ff9d1967717980e3eca35096d5fd99ccc87ee7a`: install Ubuntu libegl1/libgl1 system runtime libraries in Linux test jobs.

These changes repair CI environment completeness; they do not change VICE application behavior. The latest exact-SHA CI result is pending. DATA-DELETE-01 remains implemented but not validated, and no dependent remediation should begin until focused and full regression tests pass. No live DB/key/model/settings or user device was touched.

## Remediation verification update — 2026-12-18

### DATA-DELETE-01: conversation action-state data lifecycle

**Validated.** The chat deletion and privacy inventory changes for `conversation_action_state` are covered by regression tests and passed in validation run #1843 (`a2cc254b76fe335eeb892f33344bc0ec556a86aa`). The focused test verifies inventory count, deletion count, and post-delete absence. This supersedes the earlier test-pending status recorded in the initial audit notes.

### P0 restore hardening: no plaintext staging file for encrypted databases

**Implemented and validated in CI.** For an encrypted live database, the encrypted backup restore flow now:
1. Decrypts and validates the SQLite image in memory.
2. Removes pairing/replay state in that in-memory source.
3. Reconstructs tables, rows, row identifiers, autoincrement sequence values, and indexes in a SQLCipher in-memory connection.
4. Exports that database directly to a SQLCipher-encrypted staging file using the existing database key.
5. Reopens and validates the encrypted stage, including integrity and table row counts.
6. Publishes the encrypted stage using the existing atomic replacement/rollback flow.

This removes the intentional plaintext SQLite staging file from the encrypted-database restore path. The ordinary plaintext-database compatibility path remains supported; it continues to use the original file-based validation route. Invalid in-memory database images now fail with a normalized validation error. No encryption default or live database migration was changed.

**Evidence:** corrected source commit `a002aa47e220b942cbe5552d599eb3f7f8a1266a`; VICE validation run #1853 passed all 12 jobs. The Linux Python 3.11–3.14 suites and Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL suites passed, with 1,325 tests per regression job. The real SQLCipher encrypted backup/restore test passed on all four Windows SQLCipher jobs and checks the staging file before publication. The Windows clean-install/installer smoke and Phase 1 test-package artifact generation also passed.

- [Validation run #1853](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50165834101)
- [Phase 1 test package artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50165834101/artifacts/17169172626)
- SHA-256: `600a1b9883dcc29a9af6880953d0c4e6e8dc6fda29c32c64d6f872d2042f9376`

**Remaining acceptance limits:** CI does not prove installation or runtime behavior on the user's physical HP Victus, nor does it simulate an actual power loss during restore. No live DB, DPAPI key, encryption setting, model, or device permission was changed. Live migration and changing encryption defaults remain approval-gated.


## Encrypted-first Data Protection workspace and backup hardening — 2026-12-18

**Status: IMPLEMENTED AND VALIDATED on current source SHA `2aaab54c870fdcdc91f9a19d708cac2163ea26f9`.**

### User-facing behavior
- Added a **Tools → Data Protection** workspace in the canonical supplied UI.
- Encrypted `.vicebackup` creation is the default path and requires a passphrase of at least 12 characters, entered twice at creation.
- Local encrypted and legacy ZIP backups are listed with their type clearly identified. Restore requires an explicit selection, passphrase and destructive-operation confirmation.
- Legacy plaintext ZIP export is disabled by default. It requires a dedicated opt-in checkbox plus a second warning/confirmation, and is unavailable when database encryption is enabled. The checkbox resets after an attempt.
- Legacy ZIP restore is also guarded: a 12+ character passphrase is required to create the encrypted recovery snapshot before restore.
- Backup/restore work runs through the existing background worker lifecycle. Restore is refused while chat/voice generation, dictation, other background, browser or document work is active. The UI instructs the user to restart VICE after a successful restore.
- Slash commands `/backup`, `/securebackup`, `/securebackups`, `/restoresafebackup` and `/restorebackup` now route users to Tools → Data Protection instead of implying direct execution.

### Storage and restore guarantees
- Encrypted backup snapshots and restore publication are serialized against normal VICE database writes using the existing re-entrant database lock.
- Legacy ZIP export now builds its SQLite image and ZIP payload in memory; it does not create hidden plaintext snapshot/archive/verification staging files. The final ZIP remains plaintext by definition and is written only after explicit opt-in.
- Both encrypted and legacy ZIP restore paths validate database bytes in memory and publish from memory; they no longer create plaintext SQLite restore-stage or rollback files.
- Before replacement, restore creates an encrypted internal recovery archive under the VICE recovery directory. This internal archive includes the current pairing/replay state so a failed restore can return the database to its exact pre-restore state. It is separate from the normal user backup list; ordinary user-created backups continue to exclude paired-device credentials and request nonces.
- If restore publication or initialization fails, recovery is attempted from that encrypted archive. If recovery itself fails, the encrypted recovery archive is preserved and its path is reported rather than deleting the only recovery copy.
- No live database was migrated, no database-encryption setting/default was changed, no key was exported/rotated/replaced, and no user data was touched.

### Regression coverage
- Explicit opt-in is required for legacy plaintext ZIP export.
- Legacy restore requires an encrypted pre-restore recovery passphrase.
- Legacy export excludes pairing and replay-nonce state and leaves no hidden plaintext temporary files.
- Successful restore leaves no plaintext restore staging/rollback files.
- Injected restore-initialization failures verify recovery from the encrypted internal archive and preservation of pre-restore pairing state for both plaintext SQLite and real SQLCipher databases.
- Real SQLCipher integration verifies encrypted staging before publication and successful recovery after a simulated initialization failure.
- UI and slash-command contract tests cover the Data Protection workspace, opt-in controls, background-worker use and safe restore gating.

### Exact-SHA CI evidence
- Commit: `2aaab54c870fdcdc91f9a19d708cac2163ea26f9`.
- GitHub Actions run #1898: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50241797166
- All 12 workflow jobs succeeded: Linux Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL Python 3.11–3.14, Windows Python 3.14 compatibility, Linux and Windows dependency audit/SBOM, and Windows clean-install/Phase 1 package smoke.
- Each full Linux and Windows regression suite reported **1,332 tests**. The Windows package smoke also passed the clean installer/import checks and its full 1,332-test regression run.
- The real SQLCipher restore/recovery test and both injected rollback-recovery tests passed on all four Windows Python versions.
- Phase 1 test package artifact: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50241797166/artifacts/17202273369
- Package SHA-256: `4f103602f8ba6e4bc85fab45b17add9532fecf933ecd9c9251aecdf078131565`.

### Remaining acceptance limits and follow-up
- Hosted CI and the disposable Windows installer smoke do not establish runtime acceptance on the physical HP Victus or Poco X6 Pro. Those device tests remain pending.
- Power-loss/crash injection during the full restore swap is not yet a physical-device acceptance test.
- Internal encrypted recovery archives contain pairing state and currently need a separately designed retention/cleanup policy; do not manually delete one while a restore/recovery is unresolved.
- Live database migration, changing encryption defaults, key rotation, broad permission/network changes, Android changes, merges/releases and deployment remain separately approval-gated.


---

## 21. Implementation progress — truthful action outcomes and recovery reporting (2026-12-18)

Working branch: feature/vice-complete-refinement
Latest implementation commit at this checkpoint: e3c6ec292c3b4320f29e5fa6c6520805c237289a

### Batch 1 — application and Gaming Mode launch verification

- Added a string-compatible ActionExecutionResult for application launches, with explicit completed_verified and accepted_unverified states. Legacy string consumers remain compatible.
- The supplied UI direct application-launch path now fails closed if the executor does not provide a structured result. An accepted-but-unverified launch is described as attempted but unverified, not as opened.
- Gaming Mode proceeds to its existing close/minimize transition only after a verified window-level result. An unverified handoff leaves VICE available and follows the existing recovery path.
- Multi-step plans record an unverified launch as uncertain, stop subsequent steps and do not mark the plan step completed. Workflow recovery classifies uncertain as inspect-before-retry and never automatically replays it.
- Regression coverage includes verified/unverified executor outcomes, direct launch, Gaming Mode, multi-step stopping and conservative recovery classification.
- Implementation commit: 40ec5843e1c32ca5b5973fe61f8013f1810f1c04.
- Exact-SHA validation run #1902: all four Linux Python versions and all Windows regression/security matrices passed; dependency lock/audit/SBOM jobs passed. Each full suite reported 1,336 tests. The Windows clean-install/Phase 1 package smoke was still in progress at this checkpoint.
- Scope limitation: this implements application-launch postcondition reporting only. Other operation families still need their own evidence-backed result contracts. Physical HP Victus acceptance remains pending.

### Batch 2 — workflow recovery response contract

- Fixed the recovery command to use the real assess_workflow_recovery fields: disposition, workflow status, completed, failed, uncertain, unknown and automatic-retry policy.
- Replaced the misleading always-negative Recoverable response with disposition-specific guidance and accurate step counts.
- The response explicitly states that no retry or action was executed. Uncertain actions require inspection; failed/cancelled work requires a fresh request.
- Added command-level regression tests for inspect-before-retry and fresh-request-required cases.
- Implementation commit: e3c6ec292c3b4320f29e5fa6c6520805c237289a.
- Exact-HEAD validation was pending at this checkpoint. Do not mark this batch complete until the latest branch SHA passes.

### Safety and scope confirmation

- No live Windows database, Android storage, configuration defaults, encryption keys or user data were changed.
- No Android source, permissions, network exposure, models or dependencies were changed.
- No model was downloaded or switched. No branch was merged and no release was published.
- No physical-device or security-certification claim is made.

### Next gate

1. Finish run #1902 Windows clean-install and package smoke.
2. Validate the latest branch containing Batch 2; resolve any failures before proceeding.
3. Update the tracker with exact-SHA evidence.
4. Continue with the next independently verified P0/P1 issue. Do not broaden the launch-result contract to unrelated operations without tracing their executor and postcondition semantics.


---

## 22. Validation closeout and unsupported-intent fallback — 2026-12-18

Working branch: `feature/vice-complete-refinement`  
Validated implementation/test HEAD: `a05b8ca7d393fd18bce4f9340c0e6b9000fb4af4`

### Validation of prior batches

- Application/Gaming Mode launch outcomes: commit `40ec5843e1c32ca5b5973fe61f8013f1810f1c04`, run #1902 passed all 12 jobs.
- Workflow recovery response contract: commit `e3c6ec292c3b4320f29e5fa6c6520805c237289a`, run #1903 passed all 12 jobs.
- Documentation HEAD `558f93ea33de7d5327072bcfc83c4cb78ee3a575`, run #1904 passed all 12 jobs, including package smoke.
- These results supersede the earlier checkpoint entries that recorded those gates as pending.

### ACT-001 — unsupported planner result must not end useful conversation

**Partially implemented and CI-validated.** The shared request router no longer turns a planner `unsupported` result into an immediate generic action failure. It now falls through to the ordinary conversational response path, where VICE can explain a supported limitation or request missing details using the existing runtime-aware response policy. The fallback does not create an action proposal and does not execute an operation.

- Implementation commit: `5701581ca2c1a904af775375a1b0f31f1d9077fc`.
- Regression-test syntax correction: `a05b8ca7d393fd18bce4f9340c0e6b9000fb4af4`.
- Regression test confirms conversational response is invoked and task-plan preparation is not called.
- Exact-SHA validation run #1906: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50272056089
- All 12 jobs passed. Linux Python 3.11–3.14 and Windows Python 3.11–3.14 full regression suites each reported **1,339 tests, zero failures**. Windows Python 3.14 core compatibility, Linux and Windows dependency audit/SBOM, and Windows clean-install/Phase 1 package smoke also passed.
- Phase 1 package artifact: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50272056089/artifacts/17216079038
- Artifact ID: `17216079038`; size: `1,974,314` bytes; SHA-256: `11ab65a54506fa91c97ff3c7ced4cabff536fb09c16a7f4ad87dcfda530f5704`.

**Remaining acceptance:** This test proves safe fallback routing, not the quality of the local model's real-world explanation. Confirm that VICE accurately distinguishes unavailable capability from missing details during model/device acceptance. No unsupported action may bypass the validated proposal/policy path.

### Scope confirmation

No live database, encryption/key state, Android source/storage, model selection/download, runtime defaults, permissions or network exposure were changed. No merge or release was performed. CI and disposable installer smoke are not physical HP Victus/Poco acceptance.

### Next bounded issue

The next candidate is ACT-003 (risk-based approval). Before changing it, inspect the current permission/approval policy, every caller, provenance handling and existing tests. Maintain explicit approval for destructive, external, privacy-sensitive, ambiguous and high-impact operations; Emergency Stop and current-request authorization remain hard boundaries.

## 23. ACT-003 — Risk-based window-action approval hardening (2026-12-18)

**Decision:** Implement a narrow, shared, fail-closed approval rule for window actions. Do not treat every explicitly requested window action as equally low risk.

### Confirmed behavior and implementation

The previous policy could skip confirmation for an explicitly requested window close and could use generic window-action matching when the action verb was absent or unrecognized. The legacy Tkinter and PySide6 paths also needed to forward the actual action verb to the shared confirmation decision.

The shared policy now allows the second dialog to be skipped only for explicit, exact-target `minimize`, `maximize`, `restore` and `activate` actions. Closing a window always requires confirmation because it can interrupt work or invoke an unsaved-changes prompt. Missing/unknown verbs, action mismatches, target mismatches and inferred plan actions remain gated. The close prompt describes the risk and confirms that VICE uses a normal close request, not force termination.

The legacy Tkinter path, PySide6 path and supplied UI now pass action context into the shared policy. The read-only `/permissions` output explains the special window-action rule. Emergency Stop was left unchanged.

### Source and regression changes

Changed files:
- `vice/permission_policy.py`
- `main.py`
- `vice/pyside6_app.py`
- `vice/supplied_ui/vice_backend.py`
- `tests/test_permission_policy.py`
- `tests/test_action_feedback.py`
- `tests/test_supplied_ui_action_plan.py`

Regression coverage includes explicit low-risk actions, close always requiring confirmation, missing/unknown verbs, mismatched action and target, close-specific confirmation wording, voice feedback, and a cross-interface contract that all desktop approval callers forward the action verb.

### Exact validation

- Source/test commit: `d90b7c6d5adf82192d331aa3bf52568630112db3`.
- Validation run [#1916](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50288693952): all 12 jobs succeeded.
- Eight Linux/Windows Python 3.11–3.14 regression matrices: 1,343 tests passed in each matrix.
- Windows Python 3.14 core compatibility: 1,343 tests passed.
- Windows clean-install and Phase 1 package smoke: passed, including supplied workspace import, neural-orb UI lifecycle smoke and 1,343 package regression tests.
- Linux and Windows dependency audits and CycloneDX SBOM jobs: passed.
- Package artifact ID `17223123075`, SHA-256 `b008f69f5a927699ff464193b18a9527a566a4a997204eeb0d56dc6a2fab4978`.

### Acceptance boundary

This is source and CI validation, not a claim of physical-device acceptance. Real HP Victus checks remain pending for close/unsaved-document prompts, low-risk window actions, inferred plan gating and Emergency Stop. No branch merge, PR merge, release, model download, runtime-setting change or physical-device test was performed.


## 2026-12-18 implementation checkpoint — Quick/Auto/Think mode consistency

The next confirmed P0 issue after ACT-003 is the mismatch between the canonical supplied UI's unchecked Think toggle and its Auto response mode. Auto may intentionally enable extended thinking for complex requests, so the toggle's OFF state was not a guarantee that Ollama would receive `think=false`.

A bounded correction has been prepared on `feature/vice-complete-refinement`:
- The shared model router exposes an explicit Think-toggle mapping: ON → Think; OFF → Quick.
- The supplied UI starts in Quick while its Think toggle is unchecked.
- Failed model-switch recovery returns to Quick.
- Explicit Auto remains available through the existing voice response-mode command.
- Toggle model selection reads the configured `reasoning_model` and `fast_model` values rather than hardcoded model names.
- Focused regression tests cover the mapping and supplied-UI state contract.

**Validation status:** exact-commit CI validation passed in run #1918 (12/12 jobs), including all eight Linux/Windows Python 3.11–3.14 matrices, dependency audits/SBOM and Windows clean-install/Phase 1 package smoke. Artifact ID: `17226247482`. Physical HP Victus acceptance remains pending. Physical HP Victus model/payload acceptance remains pending. No model was downloaded, no user configuration/database was changed, and no branch was merged.


## ACT-003 correction addendum — sensitive-work approval boundary (2026-12-18)

The user clarified that VICE must ask for confirmation only for sensitive or consequential work. The earlier narrow window-action exception was insufficient because the UI still showed a blanket approval dialog for otherwise low-impact plans and the shared policy classified many routine controls/local operations as confirmation-required.

The corrected shared policy and supplied UI now follow these rules:
1. Every plan step is checked against the actual current user request. A model-generated or inferred action cannot borrow authorization from another clause.
2. Explicit routine local operations execute without an extra approval dialog, including normal application close and bounded local file operations that already enforce configured roots, no-overwrite behavior and exact targets.
3. Mixed plans ask only about sensitive or ungrounded steps; no whole-plan approval dialog is shown for ordinary work.
4. Sensitive operations remain gated: destructive/recycle actions, privacy-sensitive desktop capture/OCR, potentially externally visible desktop input, browser clicks/form entry/uploads/downloads and trust/persistence changes, meetings/camera/microphone/screen sharing, external messages/email/submissions/payments, privileged software installation, and unknown actions.
5. Emergency Stop, one-use proposal fingerprints/expiry, deterministic validation and truthful result verification remain unchanged.

Source/test changes:
- `vice/permission_policy.py`
- `vice/supplied_ui/main_window.py`
- `tests/test_permission_policy.py`
- CI and exact-SHA package validation are pending; physical Windows/Android acceptance remains pending.


### Approval correction validation note — 2026-12-18

The first validation attempt identified stale approval behavior in the voice response formatter in addition to the UI dialog path. The formatter has been aligned to evaluate each task-plan step through the same shared risk/provenance policy: explicit routine actions are summarized as execution progress, while sensitive or ungrounded steps retain the approval notice. Regression expectations for normal application close and bounded file rename have been updated. The initial CI run failed and is not treated as validation; the follow-up exact-SHA run must pass.


### Workspace approval alignment — 2026-12-18

The sensitive-only approval decision also applies to explicit workspace controls. Clicking Open/Navigate, browser history controls or Close Session is already the user's direct instruction; the browser service still validates and consumes a one-use PolicyBroker proposal but no longer asks for a second approval. Domain allowlisting, page clicks, form entry, sensitive search queries, persistence changes and profile deletion remain approval-gated. Ordinary public search queries execute directly; queries containing credentials, account/medical identifiers, contact details or similar sensitive content still require approval. Selecting a local document and pressing Read Selected Document similarly authorizes that bounded read after configured-root validation; the duplicate Approve Read step is removed. Emergency Stop still invalidates pending work and clears loaded document content.


The legacy Tkinter command surface was also aligned with the risk policy: direct user commands for bounded local file operations, selected-file preview/summarization and volume/brightness controls now pass explicit request provenance rather than falling back to a generic confirmation. Sensitive/destructive actions remain gated. This does not change the canonical launcher.


The latest regression pass identified one stale voice-feedback test that still expected an approval prompt for an explicit Notepad launch. The implementation correctly returned direct-action progress; the test has been updated to match the sensitive-only policy. The exact latest-HEAD matrix remains pending.


### Desktop input risk refinement — 2026-12-18

Typing and shortcut actions are not blanket high-risk operations. A routine local input can proceed without an extra confirmation only when the current request explicitly includes the exact input/allowlisted shortcut and names the exact active local application. Sensitive text (credentials, tokens, identifiers, contact details), browser/mail/chat/payment/banking/terminal targets, ambiguous focus, unmentioned text, and risky shortcuts still require approval. Existing active-window identity, HWND/PID binding, focus revalidation, safe shortcut allowlist, and one-step-only planner restrictions are preserved.


The legacy task planner's desktop input path now checks the exact active window title and exact text/shortcut against the current request before applying the same risk-based authorization. Sensitive content and external/privileged destinations remain approval-gated.


The supplied UI action-plan contract now verifies that desktop text/shortcut metadata carries the exact input separately from the active window title, so approval classification can validate both the destination and content.


The desktop-input destination classifier also treats cloud document/storage applications and password managers as sensitive destinations, in addition to browsers, mail/chat, banking/payment and command shells.


Browser element clicks now distinguish verified allowlisted anchor navigation from buttons/state-changing controls. Safe links navigate directly after URL and domain checks; controls without a validated link destination remain approval-gated.


For bounded file copy/move/rename, both source and destination must be grounded in the same explicit user-request clause before skipping confirmation. A model-inferred or context-carried destination is not authorization.


Verified anchor links are only auto-executed when their label and destination do not indicate a consequential action (delete, sign-out, purchase/payment, submission, download/export, reset or permission change). Those links remain approval-gated even on an allowlisted domain.


The supplied UI action-plan metadata explicitly carries the original task-step text/shortcut separately from the active-window title; this prevents the destination title from being mistaken for the input payload during authorization checks.


Voice-facing plan feedback consumes the same explicit input/shortcut metadata as the UI. This keeps spoken approval notices consistent with the shared sensitive-only desktop-input policy.


The legacy desktop-input executor rechecks the exact current request against the active window title captured in the one-use proposal, closing the race where focus could change between the initial provenance check and proposal creation.


The routine-action regression matrix uses a consistent four-field shape so file operations can assert explicit source and destination while other safe actions carry no separate destination field.


Legacy action-plan regression assertions now verify the active-window authorization target and exact input action, matching the revised desktop-input policy.


The validation workflow uses cancel-in-progress for the same branch/ref: a newer commit supersedes older source state, cancels stale CI and validates the latest HEAD. This avoids a long-running package smoke test for an obsolete commit blocking current validation.


The read-only permission-policy report now describes the actual sensitive-only behavior: exact-target ordinary window actions, safe local desktop input, explicit bounded file operations and conditional browser navigation/search can proceed without an extra VICE prompt; sensitive or ambiguous actions remain gated. This was a display-text-only correction.


## P0 — Truthful Ollama model inventory (2026-12-18)

**Status: IMPLEMENTED; focused and exact-HEAD CI validation pending.**

### Confirmed defect
`OllamaManager.discover_models()` inserted the configured model into the installed-model list even when Ollama's `/api/tags` response contained no models. The UI also treated a falsey model list as equivalent to an unreachable server, so a reachable server with an empty inventory was not distinguishable from a connection failure.

### Bounded correction
- Added `OllamaClient.model_inventory()`, which reports server reachability separately from the server-reported installed model names.
- A valid empty `/api/tags` inventory is now represented as reachable with zero installed models.
- Transport failures and malformed inventory payloads are represented as unreachable/unavailable, not as a valid empty inventory.
- Preserved `available_models()` as a compatibility API returning the installed-name set.
- `OllamaManager.discover_models()` now uses the structured inventory and never inserts the configured model into the installed list.
- The supplied UI now distinguishes unreachable Ollama, reachable-but-empty inventory, and a configured model that is not installed. It retains the configured setting without falsely presenting it as installed.
- No model download, configuration change, database change, or model switch was performed.

### Regression coverage
Added `tests/test_ollama_model_inventory.py` covering reachable empty inventory, installed inventory, unreachable server, malformed response, configured-but-missing model, and unreachable inventory through the manager.

### Changed files
- `vice/ai.py`
- `vice/supplied_ui/vice_backend.py`
- `vice/supplied_ui/main_window.py`
- `tests/test_ollama_model_inventory.py`

### Validation gate
Focused tests and the complete branch CI/package workflow must pass on the exact implementation HEAD before this batch is marked CI-validated. Physical HP Victus verification of the installed and loaded model inventories remains pending.


### Model-state completeness addendum

The implementation was extended to cover all five requested distinctions without causing a model load or inference request during discovery:

- **Server reachability:** derived from the `/api/tags` inventory request.
- **Installed models:** only names actually returned by Ollama `/api/tags`.
- **Configured model:** reported separately and checked case-insensitively against the installed inventory.
- **Currently loaded models:** queried independently from `/api/ps`; failure is shown as unavailable rather than as an empty loaded list.
- **Inference readiness:** never inferred from installation or configuration. Discovery reports `not_probed` for an installed configured model, `not_installed` when it is missing, and `unavailable` when Ollama cannot be reached. A successful real inference is the evidence required to call it ready.

The supplied UI presents installed and loaded counts, configured-model mismatch, and the unverified inference-readiness state. The discovery path does not warm up, load, download, or switch a model.


## Exact-HEAD validation closeout — Run #1951 (2026-12-18)

**Validated commit:** `94f718bf76bebbdd7c3b1e9d1123b6a3856b9565`  
**Branch:** `feature/vice-complete-refinement`  
**GitHub Actions run:** [#1951](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50303495436)  
**Result:** 12/12 jobs successful.

### Regression evidence
- Linux Python 3.11, 3.12, 3.13 and 3.14: **1,370 tests passed in each matrix**.
- Windows Python 3.11, 3.12, 3.13 and 3.14 SQLCipher/DPAPI/ACL matrices: **1,370 tests passed in each matrix**.
- Windows Python 3.14 core compatibility: passed.
- Windows clean-install Phase 1 package smoke: passed, including installer execution, imports, neural-orb lifecycle test and packaged-source regression suite (**1,370 tests**).
- Linux and Windows dependency audits and CycloneDX SBOM generation: passed.

### Package evidence
- Phase 1 package artifact ID: `17230482510`.
- Size: `1,996,172` bytes.
- Uploaded artifact SHA-256: `05a33bb5efd5754d88643364c8ac74d9fa48315d798e1c78d8c3f579e32636fd`.
- [Download/view package artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50303495436/artifacts/17230482510).

### Work-item status updated by this exact-HEAD run
- Truthful Ollama model inventory and five-part model-state distinction: **CI-validated**.
- Sensitive-only approval policy refinement and aligned UI/workspace/legacy/voice paths: **CI-validated**.
- Quick/Auto/Think correction: separately exact-commit validated by run #1918; retained.
- Earlier privacy, encrypted restore, Data Protection, action-outcome, workflow recovery, unsupported-planner and initial approval batches retain their own exact-SHA evidence recorded above.

CI validates automated source behavior and disposable Windows packaging only. HP Victus physical acceptance and Poco X6 Pro/Android acceptance remain outstanding. No live user DB, configuration, key, model installation, Android device, branch merge or release was performed by this validation.


## VOICE-01 implementation — Faster-Whisper cache-only loading (2026-12-18)

The source audit identified that constructing Faster-Whisper directly from a model alias could cause upstream model resolution to download weights on first use. This was especially important because Auto ASR can reach Faster-Whisper when Qwen3-ASR or Parakeet is unavailable.

The existing Faster-Whisper loader now resolves aliases through Hugging Face Hub using `local_files_only=True`. It passes the resolved local snapshot directory to `WhisperModel`, and rejects a missing/incomplete cache or invalid local directory with an actionable error. A cache miss cannot initiate a network request. The existing in-memory recognizer cache, CUDA-to-CPU fallback, Qwen/Parakeet selection and shared voice capture path are preserved.

Regression tests cover:
- Cached alias resolution with local-only lookup.
- Cache miss refusing to construct Faster-Whisper.
- Explicit local model directory resolution without Hub lookup.
- Incomplete local model directory rejection.

Changed files: `vice/voice.py`, `tests/test_voice.py`.

Implementation commits: `ef683ea6`, `99133500`, `b500b184`, `107b73c5`, `1aefcaf8`, `d4f7fe8a`. Tracker synchronization commit: `3353d5ee`. Exact latest-HEAD CI is pending. No model download/install, model switch, runtime configuration change, live database operation, branch merge or release was performed. HP Victus microphone/ASR acceptance remains pending.


## Reference-project source comparison — 2026-12-18

Completed a targeted comparison of the two previously supplied public repositories against the actual current VICE refinement-branch source:

- Roamies: https://github.com/KenKaiii/Roamies
- OpenUltron: https://github.com/codeWithNitish01/OpenUltron

Detailed report: `docs/refinement/research/2026-12-18-reference-projects-current-vice-source-comparison.md`.

**Verified current VICE equivalents:** Sherpa-ONNX KWS wake detection; shared microphone ownership and Core Audio endpoint mapping/recovery; Silero VAD/adaptive RMS capture with dynamic noise-floor and 300 ms pre-roll; existing Qwen3-ASR/Parakeet/Faster-Whisper routing; basic local TTS text cleanup; shared EmergencyStopCoordinator and visible cancellation controls; per-action execution verification; local fast paths for curated websites and explicit single/compound app launches; inventory-driven app resolver and verified HWND/PID references.

**Genuine gaps/candidates:** no semantic Windows UI Automation tree was found in the inspected VICE executor path; existing screenshot-to-file and OCR-from-image actions do not establish live selected-region screen context; current TTS formatting is simpler than Roamies' streaming speakable-text parser. These are candidates for focused design, not implemented features.

**Do not duplicate/rebuild:** wake-word detector, microphone manager, ASR provider stack, cancellation manager, command router, application alias system, scheduler or assistant architecture. Retain Sherpa KWS and Core Audio; benchmark wake behavior rather than replacing it. Measure remaining deterministic fast-path gaps before adding routing.

**No external code was integrated.** No Roamies/OpenUltron source, Tauri/Rust/Node stack, Pilot agent, model, dependency, app code, tests, runtime configuration or database schema was added or changed by this comparison. No model download, microphone/screen capture, branch merge or main-branch change occurred.


## 15. P0 implementation status reconciliation (2026-12-18)

A fresh source inspection of the active refinement branch found that several P0 items still described as “planned” in earlier tracker text already have implementation in the current source. Avoid duplicating them:

- Quick/Auto/Think semantics: `vice/supplied_ui/main_window.py` initializes Think-off as Quick and maps the toggle through `response_mode_for_think_toggle`; `vice/model_router.py` distinguishes deterministic Quick, explicit Think and adaptive Auto. `tests/test_model_router.py` covers the core routing rules.
- Model readiness/discovery: `OllamaManager.discover_model_state()` in `vice/supplied_ui/vice_backend.py` separates server reachability, actual installed inventory, configured model, installed status, loaded models and unprobed inference readiness. A configured-but-missing model is not reported as installed.
- Gaming launch: `WindowsActionBroker.launch_game()` requires a structured execution result and treats accepted-but-unverified launches as failure; the UI's preparation path does not proceed to its success transition on that failure and attempts model recovery.

These findings are code-level status reconciliation only. The latest CI run for the approval correction and actual HP Victus acceptance must be checked before marking any of these P0 items fully complete. The tracker’s earlier “planned/not started” labels should be reconciled to “implemented in source; automated/device validation pending” after evidence is recorded.


## 16. Approval policy correction — restore the finalized risk-based decision (2026-12-18)

The previous working-session update incorrectly reinstated an older narrow rule requiring confirmation for every window close. That contradicted the user's later accepted policy. The finalized policy is risk-based: ordinary explicitly requested app open/switch/focus/minimize/maximize/restore/close actions do not require an extra confirmation. Confirm only genuinely high-risk actions, including sensitive/private data, destructive changes, privacy/security changes, privileged operations, external consequential actions (for example sending or submitting), and other materially risky operations. Missing/unknown verbs, ambiguous or inferred actions, and mismatched targets remain gated because authorization cannot safely be matched; this does not make ordinary close actions confirmation-required.

Restored `vice/permission_policy.py` and `tests/test_permission_policy.py` exactly to their contents at the finalized accepted baseline commit `244a8d83f489dd196263d9416b6e2e71f02b8ae5`. The safe direct window action set again includes `close`; tests again assert explicit close Chrome/Notepad/VICE skips the redundant approval, while mismatched action and target cases remain gated.

Restoration commits: `75d609348bcfeebbd7e6a4488a8f0edba7c00a0b` and `94a8fc101519e92e09eab6f81f941e233e343f6b`. Earlier commits that made every close require confirmation were incorrect and are superseded. Fresh focused tests and CI on the corrected HEAD remain pending.


## Durable approval boundary — ordinary controls vs harmful/consequential actions (2026-12-18)

**This section is a governing clarification. Read it together with the risk-based authorization policy above. It exists specifically to prevent future sessions from confusing normal computer use with dangerous actions. Do not replace it with a blanket “confirm all actions” rule.**

### A. Routine actions: execute directly when explicitly requested and target-verified

The following are ordinary operations and must not receive a redundant VICE approval prompt merely because they change application state:

- Open/launch, close, minimize, maximize, restore, focus, activate, or switch an ordinary application/window (including Chrome, Notepad and VICE).
- Normal window management and navigation; ordinary browser back/forward/reload and navigation to a verified destination.
- Save a file/document normally to the explicitly requested destination when this does not overwrite or destroy existing data.
- Create a folder; search, list, preview or read a user-selected/local file within configured boundaries.
- Bounded copy, move or rename when the source and destination are explicit, validated, and the operation does not overwrite or destroy existing data.
- Routine, reversible settings and media controls (volume, brightness, play/pause, etc.).
- Accept a clearly identified, routine, non-security, non-destructive prompt when acceptance is the explicit requested step and its consequence is understood.

For these actions, user intent must be explicit enough to identify the operation and exact target. The executor must still enforce allowlists, target identity, path/root restrictions, postcondition checks and cancellation. “No extra approval” never means “skip validation.”

### B. Approval required: harmful, destructive, sensitive or consequential actions

Require a clear, action-specific confirmation before proceeding with actions such as:

- Delete, permanently delete, empty Recycle Bin, bulk-delete, wipe, reset, format, uninstall, or remove data where recovery is unavailable, uncertain, or materially costly. A routine move to Recycle Bin may be treated as reversible only when the exact item is identified and the user explicitly requested it; permanent/bulk deletion remains gated.
- Overwrite or replace an existing file/document, discard unsaved work, replace a backup, or perform a save that destroys prior contents. A normal save to a new/known-safe destination is routine; destructive overwrite is not.
- Accept a prompt that grants permissions, elevates privileges, installs/runs software, disables protections, changes security/privacy settings, exposes data, shares screen/audio/video, or authorizes an external or financial consequence. Never infer that “click Accept/Allow/Yes” is harmless from the button label alone.
- Send messages/emails, publish, submit forms, make purchases/payments, book/commit transactions, upload/share files, or otherwise communicate/commit state outside the local device.
- Read, export, reveal, or transmit sensitive/private data; access credentials, password stores, financial/medical/private records, or protected account content.
- Change authentication, keys, firewall, encryption, permissions, device pairing, microphone/camera access, or other security/privacy controls.
- Run privileged commands, execute untrusted downloads/scripts/macros, install drivers/packages, or make broad system changes.
- Capture or transmit screen/audio/video or join a call/meeting when privacy or other participants may be affected.

The confirmation must describe the actual operation, target, and material consequence in plain language. Do not use a generic “Approve task?” prompt that hides destructive sub-actions. For multi-step plans, gate only the risky step(s), not the harmless steps.

### C. Ambiguity, inference and mismatched targets

- Missing/unknown action verbs, unclear targets, inferred destinations, conflicting instructions, or a mismatch between the requested and proposed action must be clarified or safely blocked.
- A user request to “save” does not authorize overwrite, deletion, upload or sharing. A request to “accept” does not authorize privilege elevation, permission grants, purchases or external commitments. A request to “clean up” does not authorize permanent/bulk deletion.
- Authorization is specific to the stated action and target. Approval for one operation must never authorize a different operation, a broader scope, or a later step.
- Conversation history, model inference, a button label, or a tool's proposed plan is not authorization for a consequential action.

### D. Required decision procedure and regression coverage

Before execution, classify each step by its actual effect (not merely its verb or UI label), reversibility, data sensitivity, external impact, privilege level and target certainty. Then:
1. If routine, explicitly requested, bounded and target-verified: execute without redundant approval.
2. If destructive, sensitive, privacy/security-impacting, privileged or externally consequential: request action-specific approval.
3. If ambiguous or target-mismatched: clarify or block; do not silently guess and do not treat a generic approval as a fix.
4. Verify the postcondition and report completed/failed/cancelled/unverified truthfully.

Every policy change must include paired positive and negative tests: ordinary open/close/minimize/maximize/restore/focus/switch and normal save should not prompt; permanent/bulk deletion, destructive overwrite, permission/security prompts, privilege elevation, sensitive disclosure and external submission must prompt. Also test that ambiguous verbs, inferred targets and mismatched action/target pairs cannot bypass approval. Run these tests across every execution surface that can trigger the action (shared broker, supplied UI, voice, legacy UI and Android companion where applicable). Do not update only one surface or only the documentation.

**Supersession rule:** This clarification expands the examples and test obligations of the accepted risk-based policy; it does not reverse the accepted rule that ordinary window close/minimize/restore/focus actions are direct and do not require redundant confirmation. The user must explicitly authorize any future change to this boundary. When uncertain, preserve the boundary and ask one focused clarification rather than broadening approval prompts.


## Approval-boundary validation closeout — Run #1979 (2026-12-18)

**Exact documentation HEAD validated:** `7e83535483ba4421906082370b900fe66f441cf2` (tracker commit; master document update immediately precedes it).  
**GitHub Actions:** [Run #1979](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50329448978) — **12/12 jobs succeeded**.

The run passed Linux Python 3.11–3.14, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL matrices, Windows Python 3.14 core compatibility, Linux/Windows dependency audit and SBOM, and Windows clean-install/Phase 1 package smoke.

### Source and regression cross-check
- `vice/permission_policy.py` still includes `close` in `SAFE_DIRECT_WINDOW_ACTIONS`; explicit close/minimize/maximize/restore/activate only bypasses the redundant prompt when the requested verb and verified target match.
- `tests/test_permission_policy.py` retains positive tests for direct ordinary window operations and negative tests for unknown verbs, mismatched targets and mismatched actions.
- `vice/policy.py` refuses destination overwrite by default; copy/rename/folder creation reject existing destinations.
- `recycle_file` is explicitly approval-required and moves only to the Windows Recycle Bin; permanent deletion is not exposed by the supported action planner.
- Browser clicks/form entry, uploads, downloads, external sends/submissions/payments, screenshot/OCR, installation and permission-sensitive actions remain approval-gated.
- The current task planner is a proposal parser only; it does not itself grant authority. The shared PolicyBroker remains mandatory.

### Evidence limits and remaining work
Run #1979 is exact-branch automated CI evidence, not physical HP Victus acceptance. It does not prove that every native Windows permission/installer dialog is safely classified at runtime. Keep unknown UI actions blocked and require a specific approval for consequential prompt acceptance. Normal application close remains a graceful close request; any unsaved-work dialog remains owned by the application and must not be auto-accepted or discarded.

**Disposition:** approval-boundary documentation and current source/test contract are CI-validated. Target-device acceptance and any additional runtime UI-dialog audit remain pending. No app source, live data, model, configuration, branch merge or main update was performed in this closeout.


## VOICE-01 — exact-HEAD CI validation closeout (2026-12-18)

The cache-only Faster-Whisper implementation through `d4f7fe8aef8a169a746815d5096b3383fd09a8f0` is an ancestor of the exact CI-validated commit `7e83535483ba4421906082370b900fe66f441cf2`; comparing those commits shows 18 descendant commits and no source-file changes between them. [Run #1979](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50329448978) passed all 12 jobs, including Linux and Windows Python matrices, SQLCipher/DPAPI/ACL tests, dependency audits/SBOM and clean-install package smoke. VOICE-01 is therefore source-implemented and CI-validated. This does not establish ASR quality or physical HP Victus microphone/cache/offline/headset acceptance. No model was downloaded or changed.

### Next bounded work item — DATA-11 logging privacy audit

Audit the actual logging module and all callsites before changing implementation. Classify logged values for credentials, personal content, paths, URLs, transcripts, exception payloads and action details; verify rotation, ACL and retention behavior; then propose the smallest redaction/retention correction with focused tests. Preserve useful diagnostics. Do not change log retention defaults or move log storage without explicit review.


## DATA-11 — runtime logging privacy correction (2026-12-18)

The active branch's logging implementation is `vice/runtime_logging.py`, not the previously guessed module names. The configured `vice` logger writes to `logs/vice-runtime.log` using a `RotatingFileHandler` with a 1,000,000-byte threshold and three backups. Those defaults and the storage location are preserved.

A callsite audit of the active entry point, voice module and PySide6 application found that the uncaught-exception hook already omitted exception messages and locals, but voice warning interpolation and `logger.exception` traceback formatting could expose exception payloads. The logger now applies a privacy formatter to a copied record: common credential assignments, bearer tokens, URL credentials/query strings, and user/local paths are redacted; exception output retains only the exception type and a redacted marker. Focused tests cover redaction, exception payload suppression, record immutability and unchanged rotation settings.

Commits: logger `6be748325a4886b2791f3dda8f1295a23c4d10e1`; tests `c4eddb4dbc577077ac49c8a15e28cbc1c8019198`. Exact-HEAD CI and focused test execution remain pending at the time of this note. The source configuration proves bounded rotation but does not prove effective Windows ACLs or inherited permissions on the HP Victus; device-level ACL verification remains an acceptance item. The user-facing diagnostics report is a distinct surface and was not modified by this logging patch.


### DATA-11 — CI failure analysis and correction (2026-12-18)

The first exact-HEAD run [#1987](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50336744904) failed on one newly added regression test: over-escaped regular-expression patterns and replacement backreferences did not redact the test credentials. This same single test failed across the Linux and Windows Python matrices; dependency audit/SBOM jobs passed. The implementation has been corrected to use proper regex/backreference escaping, and the Windows path fixture now models a real single-backslash Windows path. The regression test was retained and strengthened, not weakened. Correction commits: logger `c84d90bb098a50d92a1d0805e70442625e960214`; tests `2e898fbf4be3821628f5e681f96017e56e975ac8`. Exact-HEAD validation is pending; do not mark DATA-11 CI-validated until it passes.


## DATA-11 — diagnostics privacy hardening and CI test correction (2026-12-18)

The prior exact-HEAD run #1993 failed one logging regression assertion. The formatter's behavior was correct: the generic credential-assignment rule redacts the complete Authorization=Bearer ... field as Authorization=[REDACTED]. The test incorrectly expected the nested Bearer [REDACTED] marker to survive inside that already-redacted field. Corrected the test to assert full authorization-field redaction and added a separate standalone bearer-token case; no privacy assertion was relaxed.

The diagnostics report audit then found independent disclosure paths. vice/diagnostics.py now applies the shared runtime redactor to every detail, omits the local database path, avoids raw exception text in Ollama/configuration/database/voice failure details, and replaces voice device/model-path details with safe readiness guidance. The legacy /diagnostics command and supplied PySide6 diagnostics worker no longer display raw exception strings when report generation fails. Existing diagnostic check names/statuses, optional capability behavior, installer and SQLCipher guidance, local-only endpoint restriction, and user-initiated report copy remain intact.

Regression tests cover credentials and machine paths in report details, voice device/model-path suppression, and the logger's two distinct authorization/bearer cases. Windows path fixtures use realistic single-backslash paths. Implementation commits: 07d8ffc5 (logger assertion), 7413c676 (diagnostics), db9770c9 and 21be962d (diagnostics tests), afa72d7a (legacy fallback), 842f0de8 (supplied UI fallback). Exact validation is Run #1999 (https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50345766339), against 21be962db8065708e83dc518622b2cc341df14a5; it is pending. DATA-11 must not be marked CI-validated until this run passes. Effective Windows log-folder ACLs and inherited permissions still require physical HP Victus verification.


## DATA-11 — exact-HEAD CI validation closeout (2026-12-18)

GitHub Actions [Run #2004](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50346302359) completed successfully against exact refinement-branch commit `fa4628e35d6b416aef9dbf26b865412f86ec365c`: **12/12 jobs passed**. The matrix includes Linux Python 3.11–3.14 regression suites, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL regression suites, Windows Python 3.14 core compatibility, Linux and Windows dependency lock/audit/SBOM, and Windows clean-install/Phase 1 package smoke.

This successful run includes the logger redaction assertion correction, diagnostics report privacy hardening, safe exception fallbacks in both diagnostics entry points, and the corrected runtime-failure integration-test fixture. The earlier Run #2003 failure was caused by the test fixture not creating the local database file, so the intended database exception branch was not reached; the fixture was corrected to create that file before running diagnostics. The regression assertion was not weakened.

**Disposition:** DATA-11 is **source-implemented and CI-validated** on the exact commit above. This is automated CI evidence, not proof of effective ACLs on the user's HP Victus. Physical verification of the runtime log directory's effective/inherited Windows ACLs and permissions remains open. Preserve the existing log location and rotation settings (1,000,000-byte threshold; three backups); no retention or storage migration was made. No model download, live database/configuration change, branch merge or main-branch update was performed.


## 2026-12-18 — Windows storage lifecycle audit follow-up

The Windows data-flow audit has been extended through SQLCipher migration/key rotation/recovery, temporary-file producers, browser persistence, document and productivity exports, user-data import/export, companion transfers, DB deletion semantics, storage inventory and Windows ACL callsites. The detailed evidence and corrected prior findings are in `docs/refinement/audits/2026-12-18-windows-data-flow-storage-audit-phase2.md` §8.

The most concrete implementation candidates are: make user-data JSON export exclusive/atomic; make calendar/email export publication race-safe; make user-data import transactional; add crash-safe cleanup and inventory for browser/upload temp artifacts; inventory and retain/delete encrypted restore-recovery archives; expand the privacy inventory to cover transfer/export/temp/recovery areas; and design/test ACL coverage beyond DPAPI/TLS key material. SQLCipher migration backup authentication must be traced through callers, and key rotation backup freshness must be verified before classifying either as a defect. The existing action-state deletion and encrypted restore-stage issues are already superseded by prior fixes.

**Disposition:** Windows storage source mapping is sufficiently complete to proceed to the next ordered audit: companion server routes/tests end-to-end (rate limits, malformed input, TLS certificate rotation/revocation, device revocation, replay, shutdown and hostile-LAN behavior). This is not physical HP Victus ACL acceptance or power-loss durability evidence. No live data/defaults or application source/tests were changed.


## 2026-12-18 — Companion server audit follow-up

The companion server and Android pairing client were source-audited through route handlers, pairing primitives, TLS certificate lifecycle, transfer paths, revocation, and existing tests. Detailed evidence is recorded in `docs/refinement/audits/2026-12-18-windows-data-flow-storage-audit-phase2.md` §9.

Confirmed controls include loopback-only default, explicit LAN opt-in, TLS 1.2 minimum, exact Android certificate pinning, HMAC-signed requests, timestamp/nonce validation with persistent replay protection, bounded production request concurrency, pairing attempt limits, device-scoped one-use app-launch approval, transfer integrity checks and server-side revoked-device rejection. Main gaps: non-chat routes have no per-device rate/quota controls; production server overload/shutdown behavior is not tested; malformed HTTP body paths lack integration coverage; some endpoint errors expose raw exception details; cert rotation is not tested and does not revoke paired tokens; Android local unpair does not revoke server-side credentials; no end-to-end pin-mismatch/re-pair/revoke acceptance; and actual Windows Firewall/LAN behavior is unverified.

No source/tests were changed or executed in this review. No live LAN or Poco device test was performed. The next ordered audit is the complete Windows Chat/Voice request path (intent provenance, risk policy, approval, postconditions, cancellation, logs and recovery).


## Chat/Voice cancellation audit checkpoint — 2026-12-18

The latest shared Chat/Voice request-path review is recorded in `docs/refinement/audits/2026-12-18-windows-data-flow-storage-audit-phase2.md` §10. Three source-confirmed gaps remain: (1) normal Stop is not propagated into the synchronous structured task-planning `chat_json` request, and cancellation is not rechecked before a returned plan is prepared; (2) interruption after a possible side effect can fall into the generic failed state instead of uncertain; and (3) uncertain prior-step status is omitted from the planner's bounded prior-plan context. The existing safeguards remain: shared broker path, cancellation checks before task steps and action start, combined emergency-stop/request cancellation for execution, rejection of remaining proposals, and uncertain handling for explicit postcondition-verification failures.

**Next implementation order:** first make structured planning cancellable and enforce a cancellation check before proposal creation; then distinguish pre-side-effect cancellation from post-side-effect uncertainty; then preserve uncertain status in untrusted follow-up context and prevent automatic replay. Add focused race/interruption/retry tests. Preserve the accepted sensitive-only, risk-based approval policy and all existing architecture. These corrections are not yet implemented. After the cancellation batch, continue the planned voice-capture lifecycle audit (single capture ownership, Core Audio endpoint changes, wake-word recovery, truthful listener state, ASR/TTS interruption and shutdown). Exact branch CI Run #2012 passed 12/12 jobs on the preceding documentation HEAD; the new documentation commits require their own exact-HEAD validation.


## 2026-12-19 — Chat/Voice remediation and companion revocation reconciliation

The current branch was re-audited against the older Phase 2 report. Several storage and companion safeguards were already present in later source commits: exclusive user-data/productivity exports, transactional import, atomic browser-preference writes with stale-temp cleanup, stale upload cleanup, recovery/phone-transfer inventory, bounded companion request handling, malformed-body tests, sanitized endpoint errors, pending-action shutdown cleanup and expiring per-device chat sessions. Treat the Phase 2 report's corresponding open findings as superseded by its §11 reconciliation addendum. Do not repeat or duplicate those implementations.

Chat/Voice status is corrected: structured planner cancellation/active-response closure (CHATVOICE-01) and uncertain-context/no-auto-replay handling (CHATVOICE-03) were already present in current source. CHATVOICE-02 has been implemented: supported side-effect boundaries are marked before dispatch; generic exceptions after that point persist as uncertain, while pre-side-effect failures remain failed. Remaining plan steps are rejected and VICE requires inspection before a fresh request.

PC-side Android unpair/revocation is now implemented. Android asks for explicit confirmation, calls the authenticated `/v1/unpair` route, and retains local credentials if the PC cannot revoke. Only after server confirmation does Android clear the Keystore token. The PC revokes the device token and clears its pending actions and phone-only chat state. A race-safety follow-up serializes proposals/approvals against same-device revocation; in-flight chat responses are suppressed if the device is revoked while inference is running. Physical Poco/HP Victus acceptance remains pending.

The next source correction applies restrictive current-user/SYSTEM ACLs to the SQLCipher key-rotation staging database immediately after copying the live encrypted DB and before SQLCipher opens it. ACL failure aborts before recovery export/journal/live replacement. A focused test verifies the ACL call. This does not prove effective/inherited ACLs on the HP Victus and does not resolve the separate orphan recovery-file cleanup path. No live database/key rotation was run.

Preserve the accepted sensitive-only approval policy. Explicit routine open/close/minimize/maximize/restore/focus and other bounded local operations remain direct; approvals remain for genuinely sensitive, destructive, privacy/security-impacting, privileged, externally consequential or ambiguous actions. No model download, live data/config/key mutation, merge or main-branch update.


## 2026-12-19 — Companion request and upload storage hardening

The companion server now enforces authenticated per-device request limits (general, action, transfer-download and upload classes) while preserving the stricter chat-specific pacing. Unpair clears the device's rate-limit state. Phone uploads have a shared 512 MiB storage cap; the quota check and exclusive publication are serialized, and quota exhaustion returns HTTP 507 without deleting or overwriting existing files. Focused tests cover these boundaries.

The Android companion build is now included in CI, so Kotlin UI/client changes are compiled alongside Python regression tests. Remaining companion acceptance is certificate rotation/re-pair, overload and in-flight shutdown stress, plus physical Windows Firewall/LAN behavior. No user uploads are automatically deleted.


## 2026-12-19 — Companion TLS rotation hardening

The explicit certificate-rotation command previously deleted the active certificate/key before a replacement existed. It now generates and validates a staged pair, applies the existing private-key ACL, publishes with rollback backups, and restores the previous pair if normal publication or validation fails. Partial pairs are refused. The new fingerprint is printed with a warning that Android's strict exact-certificate pin will reject it until the user verifies and explicitly re-pairs. Tests cover rotation, partial-pair refusal and publication rollback. Exact-HEAD CI and physical Android pin mismatch/re-pair acceptance remain pending.


## 2026-12-19 — Companion overload and Android pin regression coverage

Added a bounded-worker saturation/recovery integration test for the companion HTTPS server. Android's live certificate trust manager now delegates fingerprint normalization and constant-time equality to a testable helper; unit tests cover exact pin acceptance, colon separators, pin mismatch after rotation, and malformed pin rejection. These automated tests do not substitute for physical Android-to-PC re-pair, slow-client/overload and Windows Firewall acceptance.


## 2026-12-19 — 118-item catalogue status reconciliation

The 11 category files contain 118 unique top-level problem IDs. Current explicit statuses: 110 RECORDED (not yet individually reconciled against later source commits; not proof of confirmed defects), 5 PARTIALLY IMPLEMENTED / CI-VALIDATED (ACT-001, ACT-006, ACT-007, ACT-008, MODE-003), and 3 IMPLEMENTED / CI-VALIDATED (ACT-003, CAP-001, DESK-006). CAP-001 model inventory and DESK-006 Gaming launch lifecycle are marked implemented based on current source, focused regressions and Run #2077. ACT-006/007 and MODE-003 remain partial because only app/game launch postconditions are verified; other action classes and the complete Gaming workflow remain open. Real Ollama/game-launch and physical HP Victus acceptance remain separate.

CHATVOICE-01/02/03 are supplemental sub-findings mapped to existing catalogue requirements, not additional top-level IDs. Do not inflate the 118 total or double-count overlapping storage/companion findings. Run #2077 passed 13/13 jobs on exact SHA `abf5704f1b97c0b7196bb208f789ed6e8088c0b6`; later TLS rotation/pin/overload changes still require exact-HEAD CI.


## 2026-12-19 — SQLCipher recovery-envelope lifecycle follow-up

The rotation journal now records the exact recovery envelope path and SHA-256 identity (v2, with v1 recovery compatibility). If recovery determines the database never switched to the new key, VICE removes only the unchanged envelope created by that rotation; a modified/replaced file is preserved. Normal pre-journal exceptions clean the same known file. When the new key is active, the recovery envelope remains. A narrow hard-crash window before the identity is journaled remains documented; unknown artifacts are never automatically deleted.


## 2026-12-19 — Voice-capture lifecycle audit checkpoint

The ordered next workstream is the voice-capture lifecycle audit. The complete master document and tracker were re-read, the current branch HEAD was resolved, and Run #2092 was verified at 13/13 successful jobs on exact SHA \`ac11fb76df88d2c6d71606981d3a6f767c424bcc\`.

### Source reconciliation

- One shared in-process microphone owner is used by wake-word and speech/dictation capture. Ownership, cancellation while waiting and owner-only release have focused tests.
- Windows Core Audio endpoint identity mapping, WASAPI matching and endpoint-change notifications are implemented and tested. Physical endpoint switching, headset unplug/replug and long-session acceptance on the HP Victus remain pending.
- The historical Sherpa bytes-like buffer failure is already corrected in current source: wake-word capture normalizes each result with \`bytes(data)\` before the NumPy and array conversions. A regression fixture deliberately returns a bytes-coercible object without the buffer protocol. Run #2092 includes this source/test and passed. Do not repeat this fix.
- Wake-word recovery is bounded and does not report listening until a valid audio frame reaches the detector. Speech capture shares the same ownership coordinator and uses bounded reads, cancellation and endpoint-change recovery.
- VOICE-008 is closed by Run #2113: 13/13 jobs passed on exact SHA f8d341c13770627755fc6af091f5e4156e19b0b7. The orb/chat indicators wait for the first accepted audio frame, reconnecting is distinct from live capture, errors are preserved, and wake-word ON reflects actual worker listening status. Physical endpoint switch/unplug/replug acceptance remains pending.

### VOICE-006 — TTS Stop Speech correction

A confirmed Piper-specific bug was found: Stop Speech while Piper is idle could leave a stale cancellation flag that caused the next fresh utterance to be discarded. The correction adds a queue barrier after pending utterances are flushed. Piper consumes it and clears the stop marker before later speech; the Windows engine safely ignores the same marker.

- Regression test: \`tests/test_voice.py::SpeechControllerStopTests.test_idle_stop_does_not_discard_the_next_piper_utterance\`.
- Test commit: \`ade7c3218685d4d0e019ed957f82f10f1e268471\`.
- Source commit: \`d5f8b74e7fa60b7e0113064440051461a347978b\`.
- Closed by Run #2099: 13/13 jobs passed on exact SHA `08857e1269ccb975a0e1baff92630cee15f775f9`, including the 1,434-test packaged-source suite and Windows clean-install/package smoke.

### Next steps

1. Complete exact-HEAD CI for the stale-audio cleanup and unsupported-Qwen-language fallback changes.
2. Continue ASR provider/language benchmarking, long-session worker recovery and TTS engine-error handling; distinguish source/CI validation from physical acceptance.
3. Run physical HP Victus microphone endpoint-switch, unplug/replug, sustained-capture and shutdown/recovery acceptance when the machine is available.

No model was downloaded, no live audio was captured, no user configuration or database was changed, and no hardware acceptance is claimed. The detailed initial findings are in the Phase 2 audit §15. The 118-item catalogue count is unchanged; supplemental voice findings must not be double-counted.


## 2026-12-19 — Voice UI lifecycle implementation checkpoint

VOICE-006 is closed: Run #2099 passed 13/13 jobs on exact SHA `08857e1269ccb975a0e1baff92630cee15f775f9`. The packaged-source regression suite passed 1,434 tests, and the Windows clean-install checks passed for configuration, supplied workspace imports, Sherpa-ONNX/Pycaw runtime imports and the isolated neural-orb lifecycle test. The run also completed dependency audit/SBOM, Android build and Phase 1 package/checksum generation.

VOICE-008 implementation is committed on the refinement branch. `listen_once()` reports confirmed endpoint recovery; the speech worker reports first-frame live state and recovery transitions; Voice orb/mic and chat dictation no longer claim live capture during startup; wake-word ON is driven by the worker's actual listener status. Regression tests cover no-first-frame startup, reconnect/live transitions, error preservation, chat dictation and wake-word states.

VOICE-008 validation: Run #2113 passed 13/13 jobs on exact SHA f8d341c13770627755fc6af091f5e4156e19b0b7. TTS interruption/queue-ordering and per-utterance completion corrections then passed Run #2123 (13/13) on exact SHA 9b27a73a8140b2547104b454253c80a09b4563d7, with 1,446 tests per Python matrix and successful Windows clean-install/package smoke. Latest source/test SHA is 89915d7f9888edc85b032e65f4264b506f7a8479; Run #2129 is pending for stale temp audio cleanup, ASR unsupported-language routing and fallback requeue serialization. Physical microphone switching/unplug/replug and long-session acceptance are not claimed. No live audio was captured, no model was downloaded, and no user configuration or database was changed.


## 2026-12-19 — VOICE-008 exact-HEAD validation closeout

Run #2113 passed 13/13 jobs on exact source/test SHA f8d341c13770627755fc6af091f5e4156e19b0b7. All eight Linux/Windows Python 3.11–3.14 matrices passed with 1,442 tests each; Android build, dependency audits/SBOM, Windows 3.14 core compatibility and clean-install/package smoke passed. VOICE-008 is closed for source/CI validation; physical endpoint switching and long-session acceptance remain pending.

## 2026-12-19 — TTS queue/interruption validation closeout

Run #2123 passed 13/13 jobs on exact source/test SHA 9b27a73a8140b2547104b454253c80a09b4563d7. The eight Python matrices passed with 1,446 tests each. New tests prove concurrent Stop Speech queue ordering, utterance-scoped completion callbacks, stale UI completion suppression and Piper temporary-WAV cleanup on synthesis failure. Windows clean-install/package smoke passed with 1,446 packaged-source tests and Phase 1 package/checksum upload.

## 2026-12-19 — Stale audio and ASR language routing implementation checkpoint

Run #2129 on SHA 89915d7f9888edc85b032e65f4264b506f7a8479 exposed one test-only mock assertion omission: the Faster-Whisper adapter's expected call omitted its leading transcriber argument (None). The implementation correctly passed the detected Marathi language hint. The assertion is fixed. Latest source/test SHA: fe6a88205ed650358955ef4335b48532bb3732d9; Run #2130 is queued for exact-HEAD CI. The change adds 24-hour cleanup for only VICE-prefixed regular ASR/Piper WAVs, serializes Piper fallback requeue with Stop Speech, and routes unsupported Qwen language output to Faster-Whisper.

---

## 2026-12-19 — Category-batched implementation and CI operating rule

The user approved a category-level implementation strategy for the 118-item / 11-category refinement catalogue. The default unit is one complete category per implementation commit: reconcile all IDs against current source first, inspect complete implementation files and dependencies, implement all compatible fixes together, add regression coverage, run focused/category tests, review the full diff, commit once, and update the category specification and trackers. Split a category only for a documented dependency, conflict, urgent high-severity fix, or safety/validation constraint. Do not combine unrelated categories. The 118 catalogue entries are not a count of confirmed remaining defects; previously recorded items must be reconciled before work.

CI is to use three tiers: fast push checks for quick feedback; preserved comprehensive matrix/security/Android/package validation on pull requests and manual dispatch; and exact-SHA release acceptance before declaring readiness. Fast checks must never be described as full validation. Keep dependency caching, safe cancellation of obsolete push/PR runs, and distinct groups for independent manual release runs. Documentation-only edits may skip code tests only where relevant docs/release/workflow validation is retained. Do not weaken tests or platform coverage permanently.

Non-negotiable invariants remain: preserve architecture and existing functionality; routine explicitly requested window controls must not require redundant approval; approvals are reserved for genuinely sensitive, destructive, privacy/security-impacting, privileged, externally consequential, or ambiguous actions; never replay uncertain side effects automatically; no model downloads, live audio capture, live user DB/config changes, branch merges, or main updates without explicit authorization.

The detailed authoritative procedure and session handoff are in [CATEGORY_BATCHED_WORK_AND_CI_PROTOCOL.md](CATEGORY_BATCHED_WORK_AND_CI_PROTOCOL.md). Current validated checkpoint: Run #2130 passed 13/13 jobs on exact source/test SHA fe6a88205ed650358955ef4335b48532bb3732d9; VOICE-010 is source/CI validated, while physical voice acceptance remains pending.

---

## 2026-12-19 — CI tier split and Category 04 capability-awareness batch

CI is now tiered on the refinement branch: fast push validation is handled by fast-validation.yml, while the existing comprehensive matrix/security/Android/package workflow is preserved for PR/release review and manual dispatch. Fast workflow Run #1 passed 135 targeted tests on exact workflow SHA b75da8023bed63810d71dbd73cad29312aaaa18f. The full workflow remains manually runnable and was not weakened.

Category 04 is undergoing one coherent implementation batch. The capability registry now defines concise product summaries, interface exposure and task-operation mappings; the same registry feeds runtime context and deterministic capability answers. Capability questions are scoped to relevant live facts rather than returning the entire diagnostics block. Runtime wording distinguishes support, interface exposure, readiness, policy permission and verified completion; it states current desktop external integrations are not connected unless a real authorized connection is confirmed. Voice mode model display uses configured model aliases rather than hard-coded Qwen names. The category spec and tracker record source changes as CI pending; do not mark complete until exact commit CI passes.

See docs/refinement/CATEGORY_BATCHED_WORK_AND_CI_PROTOCOL.md for the approved category-level commit and CI process, and docs/refinement/problems/04-capability-awareness.md for per-ID evidence/status.

---

## 2026-12-19 — Category 04 fast-CI validation closeout

Category 04 source implementation is committed as 6a36942fe1c1d2a5b93bc6ca4517fd729fe66f01. Fast validation Run #4 passed on workflow/source tree SHA 6e0d8bf1a1d4937dcbe12d22eaa80b0c9af4adf1 with 222 focused tests in 0.952 seconds: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50400793635. This closes Category 04 for source implementation and fast-CI validation only. Full multi-platform/release validation and physical HP Victus acceptance remain pending.

The next category to reconcile is Category 05 — Action Planning, Execution and Safety. Do not rewrite existing approval/provenance/feedback protections that are already present. Audit ACT-001…ACT-010 against current source/tests; likely work includes a structured outcome schema, explicit clarification outcome, alignment of the planner prompt with the accepted sensitive-only approval policy, and closing operation-verification/result-typing gaps.


## 2026-12-19 — Category 05 action-planning and safety batch

Category 05 source/test changes are being committed as one category-level batch. The planner's instructions now match the approved sensitive-only policy; `answer` and `clarification` are distinct structured outcomes; clarification is returned directly without creating proposals; and a deterministic verified-reference resolution is carried into per-step chat and voice approval checks. This prevents redundant approval for a routine explicit follow-up such as closing a uniquely verified prior window, while a mismatched model-suggested target still requires approval. Existing ordered execution, partial-failure persistence, cancellation and uncertain-outcome protections were reconciled rather than rewritten. Fast CI is pending; no full validation or physical HP Victus acceptance is claimed.


Category 05 verification audit extension (2026-12-19): all action families now either have a source-level postcondition check or return an explicit accepted-but-unverified result. In particular, desktop typing/hotkeys, browser click/type and default-browser open are no longer reported as completed merely because the adapter returned. They create an uncertain checkpoint and stop the remaining plan. Browser close verifies that runtime resources were cleared. New regression coverage is included in `tests/test_verified_action_results.py`; fast CI is pending on the consolidated Category 05 commit.


---

## 2026-12-19 — ACT-002 typed request outcomes

The existing planner already distinguished chat, answer, plan, clarification and unsupported proposals, and the backend already emitted explicit clarification/cancellation notes. The remaining gap was the untyped broker-to-UI boundary. Added a tuple-compatible `RequestOutcome` with stable kind/reason metadata for chat, answer, action_plan, clarification, unsupported_capability, policy_blocked, unavailable_service, cancelled and error. The shared broker wraps legacy results, Chat/Voice workers preserve the typed result through completion/failure callbacks, and the UI records it and displays deterministic status for non-chat outcomes. Existing two-value tuple consumers remain compatible. A planner unsupported result that falls through to ordinary conversation is not promoted to a confirmed capability limitation. Fast CI pending.


Release gate note: the new `vice/request_outcome.py` source module must be included in the next checked-in release-manifest regeneration and package hash verification. The current Category 05 fast-CI run does not validate manifest synchronization.


---

## 2026-12-19 — Capability answer Emergency Stop state

The expanded fast suite exposed that a broad capability answer could omit the live Emergency Stop state. The capability resolver now includes a concise user-facing action-state line for both broad and targeted capability questions, without dumping raw runtime diagnostics. An active stop explicitly says new approved actions are blocked until resumed. This is a narrow Category 04 follow-up; exact fast CI pending.


## 2026-12-19 — Category 05 source closeout

Category 05 is source-implementation complete and fast-CI validated. Run #15 passed 332 tests on exact HEAD `7ab322ffff5bc64fa2cf325d9011b652b71d3a64`. Coverage includes structured chat/answer/plan/clarification/unsupported and policy/service/cancel/error outcomes; sensitive-only approvals; verified-reference provenance in chat and voice; ordered partial-failure handling; per-operation postconditions and explicit accepted-unverified states; no automatic replay of uncertain side effects; safe actionable errors; constrained untrusted model output; and privacy-safe reason codes.

Category 04's Emergency Stop capability-answer follow-up is also validated: Run #14 passed 330 tests on `028777abab425d98c2adfad6a4f616e3314de9df`, with Run #15 passing on its descendant. Full 13-job release validation remains a later milestone. Physical HP Victus voice/device acceptance and local-model quality checks remain outstanding. Next category: **06 — Windows desktop control**. The new `vice/request_outcome.py` module must be added to the release manifest before final packaging.


## 2026-12-20 — Category 06 Windows/Desktop Control implementation

Category 06 is the active category and is being completed as one coherent implementation commit. The reconciled DESK-001…DESK-015 matrix is maintained in docs/refinement/problems/06-windows-desktop-control.md. The source batch now covers duplicate-preserving Windows application candidates, fresh launch inventory, Unicode-aware matching and aliases, redirected Windows known folders including Videos, exact Explorer folder verification, policy-routed Wi-Fi/Bluetooth operations, and bounded file search by name/type/modification time.

Approval boundaries remain unchanged: read-only Wi-Fi/Bluetooth inventory can be performed without redundant confirmation when explicitly requested; connecting/disconnecting Wi-Fi and enabling/disabling an exact Bluetooth device require approval; these mutations are reported unverified unless the resulting state is independently read. Routine explicit window controls remain low-risk. No force-close, arbitrary shell, Bluetooth pairing, system-radio toggling, or arbitrary-disk portable-app scan is introduced. The fast workflow includes the complete Category 06 regression group. Category status is source complete pending exact-SHA fast CI; physical Windows hardware and installed-inventory acceptance remain separate gates. Do not proceed to Category 07 before the category commit and fast validation closeout.



## 2026-12-20 — Category 06 validated closeout

Category 06 (Windows/Desktop Control, DESK-001…DESK-015) is source-implementation complete and fast-CI validated. The category-level source/test commit 1b40f67762e89eaae140965b8f69fba067109e11 passed GitHub Actions Run #50530358949 with 500 tests and successful Python compileall: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50530358949

The approved sensitive-only approval boundary is preserved. Explicit read-only Wi-Fi/Bluetooth inventory does not receive redundant confirmation; wireless state changes require approval; ordinary explicit window controls remain low-risk. Unverified wireless outcomes are never described as completed. Physical HP Victus/Windows hardware acceptance and full release validation remain separate open gates. Proceed to Category 07 only as a separate category batch and commit.



## 2026-12-20 — CI coverage and speed policy

The fast push workflow was strengthened because its previous manually enumerated unittest module list could omit newly added category tests. On the fast Linux/Python 3.12 runner, fast validation now discovers and executes the complete Python unittest suite after compilation, with periodic hang diagnostics. New tests under the tests directory are therefore included automatically without editing a workflow allowlist. This keeps per-commit feedback broad while avoiding the cost of running every platform and packaging job after each implementation commit.

The comprehensive workflow remains a distinct milestone/release gate and must be run explicitly on the active refinement branch when required. It covers Linux Python 3.11–3.14, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL tests, Windows Python 3.14 core compatibility, Linux and Windows dependency audits/SBOMs, Android assembleDebug/unit tests, and Windows clean-install/package smoke. A fast pass is not evidence that these platform/build jobs passed, and neither CI tier substitutes for physical HP Victus or Android device acceptance.

Operating rule: focused tests during implementation; complete fast suite on every category implementation commit; comprehensive validation at planned category/platform milestones; final comprehensive validation against the exact release-candidate SHA. Record exact commit SHA, workflow run, test count and outstanding hardware acceptance separately.


## 2026-12-20 — Category 07 Voice and Audio reconciliation

Category 07 was audited against the current refinement branch, including the full voice specification, Core Audio endpoint code, capture ownership, wake-word service, push-to-talk capture, ASR/TTS adapters, supplied-UI lifecycle and regression tests. The single microphone owner, exact Core Audio/WASAPI mapping, endpoint-change recovery, bounded wake-word retries, local ASR routing, serialized/interruption-safe TTS and shared Chat/Voice action route are already present in source. Do not rebuild these services or introduce a second capture/action pipeline.

Two acceptance-level gaps remain: ASR benchmark tooling exists (WER/CER, latency, RTF and environment snapshot), but there is no fixed reference corpus or HP Victus benchmark report; CPU/GPU/VRAM/latency acceptance therefore remains pending. Physical endpoint switching, microphone recovery and TTS interruption also require actual Windows device testing.

The Category 07 hardening batch makes stream state more explicit: wake-word status distinguishes an open stream from received audio frames; push-to-talk emits a stream-open state separately from the first valid frame; the supplied UI keeps the listening orb/icon inactive until the first frame arrives. Wake-word PCM conversion is centralized and validates a complete mono int16 frame before inference. Supported bytes/bytearray/memoryview/array/custom buffer types and malformed-frame rejection receive regression coverage. The batch remains one category-level commit. Exact fast-CI and hardware acceptance evidence will be added at closeout; no microphone was activated and no models/configuration were changed by this audit.


## 2026-12-20 — Category 07 source and Tier 1 closeout

Category 07 is source-implementation complete on exact category commit `e216787e51ec17023f7b655f7cd1ee0e4ae858ac`. Fast validation Run #30 passed 1,528 tests (13 skipped) and Python compilation on that exact SHA: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50532793858

The batch adds complete PCM16 frame normalization/rejection and truthful stream-open versus first-audio-frame state for wake-word and push-to-talk, with UI transitions that do not claim Listening before a valid frame. The category's existing Core Audio/WASAPI endpoint resolver, exclusive capture owner, recovery logic, local ASR routing, serialized TTS and shared Chat/Voice action/conversation path were preserved. VOICE-005 and VOICE-009 remain partial pending a fixed benchmark corpus and measured HP Victus resource/latency results. Physical Windows audio acceptance remains pending. Comprehensive 13-job validation is a separate milestone gate and is not represented by the fast run.


## 2026-12-20 — Windows path alias test portability

The first Category 07 comprehensive matrix attempt found two test-only Windows path comparisons in `tests/test_search_files.py` that assumed one canonical spelling for the runner's temporary user directory. Windows may return the same file via a long username path or its 8.3 alias. The tests now compare actual file identity with `os.path.samefile`; application search behavior is unchanged. Re-run the full matrix after this correction before recording Category 07's Tier 2 status.


## 2026-12-20 — Category 08 Modes and Workflow Orchestration

Category 08 is the next category-level batch after Category 07. The audit found that mode selection previously persisted a label but did not consistently execute or restore the documented environment workflow; the Study timer reset on every Study entry; Work tiling was disabled; Coding was primarily a Think toggle; and Relax media controls were disabled. The batch introduces the shared `ModeWorkflowCoordinator`, preserves one assistant/history/action broker, adds a persisted deadline-based Study timer, and makes Work/Coding/Relax actions real where the existing Windows services support them.

Work Mode opens ChatGPT and discovered VS Code, but automatic side-by-side tiling remains unavailable and is explicitly described as a manual fallback. Coding Mode enables reasoning, launches installed VS Code and lets the user select a project; it uses the VS Code executable only when a safe CLI executable is available and never installs tools. Relax Mode checkpoints the current power-plan GUID, applies the built-in Power saver plan only when available and read-back verified, opens the Videos known folder, and exposes allowlisted media keys without claiming playback verification. The previous power plan is restored on exit and startup recovery. Study timer remaining time is persisted; after restart it is recovered paused, not silently resumed.

Gaming Mode's existing verified-launch and scheduler checkpoint workflow is retained. The background scheduler remains opt-in and queue-only, with foreground approval required. Mode descriptions now avoid claims that notifications are muted or unsupported window/media actions are verified. Exact Tier 1 fast validation is pending for the category implementation commit; comprehensive CI and HP Victus acceptance remain separate gates. No model download, live microphone capture, privacy-setting mutation or broad system permission change was performed.

### Next category priority

After Category 08 closes its exact-SHA fast validation, select the next category by severity/dependency rather than number alone. The P0 Reliability, Privacy and Release category is a high-priority candidate because privacy/security are governing release requirements; inspect its complete spec and reconcile every ID before making changes.


## 2026-12-20 — Category 07 full validation and Category 08 fast closeout

Category 07 Voice and Audio received comprehensive Tier 2 validation on exact source SHA `766aa30b5bdf1dd23c743d1db8ab79a995a0db7e`: Run #2135 passed 13/13 jobs. The matrix covered Linux Python 3.11–3.14, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL, Windows Python 3.14 core compatibility, Linux and Windows dependency audits/SBOM, Android assembleDebug, and Windows clean-install/package smoke. Each full Python lane and the Windows package smoke reported 1,528 tests. Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50533582549. This is source/CI evidence only; microphone/headset and target-device audio acceptance remain pending.

Category 08 Modes and Workflow Orchestration is implemented in one category commit `9ce9ddde7dd74f3f52ae41c6728ea8c7bf687082`. Fast validation Run #35 passed on that exact SHA with 1,549 tests and compileall: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50534950932. The batch adds a shared mode-session coordinator, a persistent deadline-based Study timer, reversible Relax Mode power-plan selection/recovery, and supported Work/Coding/Relax actions with honest fallbacks. Work tiling remains a manual fallback; Coding Mode does not install tools and only opens a project automatically when the safe VS Code CLI is available; Relax Mode reports when the Power saver plan is unavailable and does not claim media playback verification. The background scheduler remains opt-in and queue-only. Tier 2 Category 08 milestone validation is being triggered separately; physical HP Victus mode, game, power-plan, project CLI, display and sleep/resume acceptance remain pending.

The next priority is the P0 Security, Privacy and Reliability category. Read its entire specification, compare each ID to current code/tests and existing evidence, and distinguish confirmed defects from existing controls and operational acceptance. Preserve local-first, zero mandatory cost, sensitive-only approvals, and no silent telemetry/cloud fallback.


## 2026-12-20 — Category 10 reliability, privacy and release checkpoint

The active Category 10 specification is `docs/refinement/problems/10-reliability-privacy-release.md`. The current source batch adds package provenance (source ref, full source SHA, unique build ID), AES-GCM encrypted Android notification history using an Android Keystore key, safe migration/removal of legacy plaintext notification preferences, and a narrowly filtered privacy inventory for `vice.db*` sidecars and VICE-prefixed temporary WAV files. These changes preserve the existing desktop architecture and do not forward phone notification content to the PC.

Fast validation Run #39 passed 1,551 Python tests plus compileall on exact source/test SHA `2333cc0c6b399de6e6d94d90dbd38e2e33084c19`: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50538495023. The comprehensive 13-job Run #50539847853 passed on exact branch HEAD `560021f2d16249f74e4b11406c8b4cd7ddf36084`, after the Category 10 source/test changes. It covers the Linux/Windows Python matrix, Windows SQLCipher/DPAPI/ACL, Android build, dependency audits/SBOM and Windows clean-install/package smoke. This does not replace physical Windows/Android acceptance or independent security review.

Important unresolved P0 gates:
- Active Windows database encryption remains OFF by default. Encrypted backups do not encrypt the live database. No automatic live migration or default change is permitted without a separately approved, recoverable migration.
- Step-up MFA/Windows Hello/Android biometric authorization is not implemented. The notification-history Android Keystore key is not configured as user-auth-bound.
- REL-012 (microphone/Neural Orb controls becoming unresponsive after prolonged sessions) has not been reproduced or proven fixed. Existing UI-thread signal dispatch, worker ownership, stale callback guards and orb visibility timer behavior are not sufficient proof; add sustained heartbeat/click stress and perform HP Victus acceptance.
- Windows sleep/resume, network recovery and actual HP Victus/Poco device acceptance remain outstanding.

Do not call Category 10 complete or certify security until these gates are addressed or explicitly accepted with residual risk documented. Preserve historical audit evidence; update the live CURRENT_STATE and tracker rather than rewriting old checkpoint records.


## 2026-12-20 — REL-012 GUI responsiveness source correction

A further source review found that the notification and reminder timers were calling the shared SQLite layer directly on the Qt GUI thread. Since database operations serialize through a shared lock, a backup/restore or other transaction could stall the GUI timer callback and make microphone/Neural Orb controls appear unresponsive. This is a credible root-cause path, not proof of the exact HP Victus incident.

The periodic notification/reminder work now runs in the existing `FunctionWorker` service. Notification unread counts are cached; notification history reads, mark-read and toast-dismiss persistence are also offloaded. Reminder notifications are persisted in the worker and the existing Windows OS toast behavior is preserved by dispatching the OS toast from the UI thread. UI widget changes remain on the GUI thread.

Fast validation Run #42 passed on exact source/test SHA `9c5af6aa88885d3ac508908476568039b47e9266`: 1,556 tests and compileall. Added regression coverage includes a Qt event-loop heartbeat while a worker is blocked and 25 repeated microphone start/stop cycles. Physical long-session HP Victus testing and GPU/OpenGL context recovery remain pending; do not claim REL-012 fully accepted.


## 2026-12-20 — REL-005 database-encryption state guard

The database-encryption setting helper has been hardened so the configuration flag cannot silently diverge from the on-disk database format. Enabling now requires an existing SQLCipher database that opens with the already-protected master key and passes `PRAGMA quick_check`; disabling refuses an encrypted database. The setting operation uses the database maintenance lock and shared config lock, re-reads configuration before writing, and preserves unrelated settings.

Implementation commit: `ea1a6884dc96f531c393c5454ec14ab746859459`. A malformed-config regression test was isolated in follow-up test commit `979bc12dd16af758283b8bacc64c4cc1e6cc7992`. Fast validation Run #46 passed on exact HEAD `979bc12dd16af758283b8bacc64c4cc1e6cc7992`: 1,560 tests passed, 13 skipped, compileall passed. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50542215075

This is a state-consistency guard, not a migration. The active Windows database remains unencrypted by default; no user database was migrated. Backup-authenticated migration, step-up MFA, sleep/resume/network recovery, REL-012 long-session target-device acceptance, physical Android/Windows acceptance and independent security review remain open. Category 10 remains active.


## 2026-12-20 — REL-006 authenticated SQLCipher migration recovery

The plaintext-to-SQLCipher migration path no longer trusts an encrypted-backup magic prefix as proof of recovery capability. It now requires the backup passphrase and authenticates the AES-256-GCM envelope, validates the VICE archive structure and metadata, verifies the SQLite database image with `PRAGMA quick_check`, and compares its table schema and row counts with the live database before opening the SQLCipher migration driver or creating a staging file. Migration is serialized against VICE's in-process database transactions. Tampered, forged, wrong-passphrase, malformed and mismatched backups are rejected before the live database is changed.

Implementation commit: `786d71d7ccae91cbbb68e9c20d86b91870f92143`. Fast validation Run #47 passed on exact HEAD `786d71d7ccae91cbbb68e9c20d86b91870f92143`: 1,563 tests passed, 13 skipped, compileall passed. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50542494224

This is source/CI evidence only. No production user database was migrated. The active Windows database remains unencrypted by default, and physical migration/restore acceptance remains separate. Step-up MFA, sleep/resume/network recovery, REL-012 long-session HP Victus reproduction, Android/Windows physical acceptance and independent security review remain open.


## 2026-12-20 — Category 10 Android companion step-up and comprehensive validation

The Category 10 source now includes the REL-005 database-encryption state guard, REL-006 authenticated backup-backed SQLCipher migration, and a new Android companion biometric step-up flow. Android pairing registers a P-256 public key; the private signing key is generated in Android Keystore and requires strong biometric authentication for every signature. For each proposed allowlisted PC app launch, the PC issues a short-lived random challenge bound to the paired device ID, action ID and action fingerprint. The phone signs the exact challenge after biometric approval; the PC verifies ECDSA/SHA-256 before execution. Invalid signatures are rejected and three failures cancel the proposal. Existing paired phones without the new public key must be re-paired. The biometric data and private key never leave the phone. Ordinary Windows desktop controls and their sensitive-only approval policy are unchanged.

Tier 1 fast validation Run #50544325642 passed on exact source/test SHA `9c540c6990ff51520d8500ec92e2bf398fef915e`: 1,570 tests, 13 skipped, compileall passed. Comprehensive Tier 2 Run #50544523798 passed **13/13 jobs** on exact milestone HEAD `8ccd9d7947330c3f26d3307360457444684d2c4e`. It covers Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Windows 3.14 core compatibility, Android assembleDebug/unit tests, Linux/Windows dependency audits and SBOM, and Windows clean-install/package smoke. The Windows package smoke ran 1,570 tests and uploaded the Phase 1 test package (2,171,349 bytes; SHA-256 `75bb40c7b6ec26c29ac30f09815335f28fe7d1ca4d28f3a2fe6559c23d7bfb3b`). Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50544523798.

This supersedes older Category 10 statements above that Android companion biometric step-up was not implemented. It does not mean Windows Hello step-up for sensitive local desktop actions is implemented. Android notification-history private-key use is now biometric-authenticated for viewing.

Category 10 remains OPEN. The active Windows database remains unencrypted by default and no production/live user database was migrated. Windows Hello local desktop step-up, REL-003 sleep/resume/network recovery, REL-012 long-session HP Victus reproduction, physical HP Victus/Poco acceptance, final release-candidate artifact inspection and independent security review remain outstanding. CI evidence must not be presented as hardware acceptance or an independent security certification.


## 2026-12-20 — Category 10 Windows resume-recovery milestone

Current refinement branch HEAD: `813fcc29b29bfe328b4e6e2180ac67509fbdef17`. Fast workflow Run #50546111086 passed on this exact SHA: 1,573 tests, 13 skipped, compileall passed. The source adds native Windows suspend/resume event handling: the Qt native filter debounces resume notifications and signals active Core Audio capture owners to reopen streams after Windows has restored endpoint availability. The callback remains a thread-safe signal and does not manipulate COM/PortAudio from the native-event thread. This is source/fast-CI evidence only; physical HP Victus sleep/resume remains pending.

Comprehensive Tier 2 Run #50546111016 is running on exact current milestone HEAD. The previous completed 13/13 run #50544523798 is on earlier milestone SHA `8ccd9d7947330c3f26d3307360457444684d2c4e`, before the resume-recovery code. Category 10 remains open: Windows Hello step-up for sensitive local desktop actions, network-change service recovery, REL-012 long-session target-device acceptance, active Windows database encryption posture (OFF by default; no live user DB migrated), physical HP Victus/Poco acceptance, final release artifact verification and independent security review.


## 2026-12-20 — Android notification-history biometric protection

The Android companion's optional local notification history has been hardened beyond the earlier AES-GCM-at-rest implementation. Each record now uses a fresh AES-GCM data key and nonce; that data key is wrapped with RSA-OAEP using a 3072-bit Android Keystore RSA key pair. The private key requires strong biometric authentication and is invalidated on biometric enrollment changes. The notification listener encrypts using the public key only and does not decrypt old records. The app uses `BiometricPrompt` with the Keystore decryption `Cipher` before showing history, then hides decrypted UI content after 60 seconds. Notification content remains on the phone and is never forwarded to the PC.

Legacy plaintext and old AES-GCM history are migrated only after the new encrypted representation is committed; the old AES key is deleted only after successful migration. Failed migration preserves the prior data. If biometric enrollment invalidates the private key, history remains encrypted and may become inaccessible; it is not silently removed.

Source/test checkpoint `b744c8b80a5d971bcb5f9b877c594a0aac1ba1a8` passed Tier 1 Run #50546875902: 1,573 tests, 13 skipped, compileall passed. Tier 1 does not compile the Android app; a current-source Tier 2 run is requested separately. Android build/unit tests and physical Poco acceptance remain pending. Category 10 remains open for Windows Hello local desktop step-up, network-change recovery, live Windows DB encryption posture, REL-012 target-device acceptance, physical HP Victus/Poco acceptance, release artifact inspection and independent security review.


## 2026-12-20 — Current Category 10 comprehensive validation

Current source/test checkpoint: `b744c8b80a5d971bcb5f9b877c594a0aac1ba1a8`; current documentation milestone HEAD: `d0595202bd7ee516de4634c182e6570134ea97bc`. Fast Run #50546875902 passed on the exact source/test SHA: 1,573 tests, 13 skipped, compileall passed. Comprehensive Tier 2 Run #50547122550 passed **13/13 jobs** on exact HEAD `d0595202bd7ee516de4634c182e6570134ea97bc`. The matrix includes Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Windows 3.14 core compatibility, Android assembleDebug/unit tests, Linux/Windows dependency audits/SBOM and Windows clean-install/package smoke.

The Windows package smoke ran 1,573 tests in 177.741 seconds and uploaded [Phase 1 test package artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50547122550/artifacts/17334230494), 2,186,577 bytes, SHA-256 `70b17a0b1655f32a29dd713af5afaca8ff89b8d110aef22f234d708eb5646a46`.

The current Android source includes biometric-protected local notification history: each record has a fresh AES-GCM data key/nonce; keys are wrapped with RSA-OAEP using a 3072-bit Android Keystore key pair. The private key requires strong biometric authentication and is invalidated on biometric re-enrollment. The notification listener uses only the public key; viewing uses BiometricPrompt with the Keystore Cipher; decrypted UI content is hidden after 60 seconds. The current Android build/unit-test job passed. The Windows native power-event filter also passed the current full matrix and resynchronizes active Core Audio capture streams after resume.

Category 10 remains OPEN. Active Windows database encryption remains OFF by default and no live user database was migrated. Windows Hello step-up for sensitive local desktop actions, network-change service resynchronization, REL-012 long-session HP Victus reproduction, physical HP Victus/Poco acceptance, final release-candidate artifact inspection and independent security review remain outstanding. CI evidence is not hardware acceptance or independent security certification.


## 2026-12-20 — Windows desktop step-up authentication implementation

The active refinement branch now contains a Windows desktop step-up implementation using the documented IUserConsentVerifierInterop::RequestVerificationForWindowAsync WinRT desktop API. The verification request is owned by VICE's active HWND and runs off the Qt GUI thread. Only the Verified result authorizes continuation; all other outcomes fail closed. The existing one-use PolicyBroker approval remains mandatory and occurs before the step-up prompt. The step-up is wired into sensitive task-plan and browser-panel approvals. Ordinary explicitly requested low-impact actions do not receive biometric/device-auth prompts.

The implementation is source-level until exact-HEAD CI completes and remains hardware-acceptance pending. Do not claim Windows Hello is configured or tested on the HP Victus until a real prompt is completed there. If Windows Hello is unavailable or unconfigured, VICE blocks the sensitive action instead of falling back to an unprotected execution path.


### Windows Hello Qt-thread contract correction — 2026-12-20

The first Tier 1/Tier 2 attempt exposed a regression-contract failure: the Windows Hello worker connected its completion signal through a lambda, while the existing UI threading contract forbids lambda-connected worker completion signals. The worker now stores its typed result and connects the completion signal directly to the bound QEventLoop.quit slot. The verification still runs off the GUI thread, and the UI reads the result after the nested event loop exits. No policy or security boundary changed. Exact-HEAD validation is being rerun.


### REL-003 network topology recovery follow-up — 2026-12-20

The desktop app now registers Windows IP Helper notifications for interface, unicast-address and route changes. Native callbacks only emit a thread-safe Qt signal; the GUI thread debounces bursts for 1.5 seconds, refreshes local Ollama model discovery and the VICE browser-session status, and reports the state change. VICE does not issue DNS/connectivity probes, send telemetry, reload a page, replay a form, retry an upload or repeat any interrupted external action. Chromium can establish fresh network connections on the next user-requested operation while preserving the existing browser context.

Regression tests cover all three registrations, signal delivery, teardown, partial-registration rollback, non-Windows no-op behavior and the UI resynchronization contract. Exact-HEAD Tier 1/Tier 2 validation is pending. This is source-level detection and safe local-state refresh, not proof of real network recovery on the HP Victus; adapter switching, DHCP/address renewal, default-route changes, browser continuity and companion reachability still require physical acceptance.


### Network-resynchronization test assertion correction — 2026-12-20

The first fast run after adding native network notifications exposed a brittle source-contract assertion: Python's adjacent string literals are split across source lines, so the test compared a phrase that exists at runtime against an unnormalized source file. The test now normalizes source whitespace before asserting the no-replay contract. The implementation was not changed; all 1,585 tests ran and only this source-format assertion failed. Exact-HEAD validation is being rerun.


### Network-resynchronization source assertion follow-up — 2026-12-20

The previous assertion still treated two adjacent Python string literals as one continuous source substring. The test now asserts the two adjacent literal fragments independently after whitespace normalization. This changes only the source-contract test; the network monitor implementation is unchanged. The previous run completed 1,585 tests with this single assertion failing; exact-HEAD Tier 1/Tier 2 validation is being rerun.


### Windows Hello desktop interop compatibility risk — 2026-12-20

The desktop API is documented for Windows Build 22000 and later, but successful activation is not guaranteed solely by the OS build. A Microsoft Q&A report for Windows build 26300.9711 observed E_NOINTERFACE when requesting IUserConsentVerifierInterop; a Microsoft external staff moderator independently obtained S_OK in another unpackaged desktop environment, so the cause remains unresolved and the report is not evidence that every 26300 installation is affected. See https://learn.microsoft.com/en-us/answers/questions/6059972/userconsentverifier-desktop-interop-returns-e-noin and the API contract at https://learn.microsoft.com/en-us/windows/win32/api/userconsentverifierinterop/nf-userconsentverifierinterop-iuserconsentverifierinterop-requestverificationforwindowasync.

VICE now reports the specific interface-unavailable condition and blocks the sensitive action without trying an insecure fallback. A Windows CI smoke test exercises actual IP Helper registration/cancellation on Windows runners. Neither that smoke test nor Python unit tests can prove that the Windows Hello interface is exposed or that a user-verification prompt succeeds on the HP Victus. Test the exact target Windows build in a normal interactive desktop session; do not infer support from CheckAvailabilityAsync alone.


### Category 10 source validation — 2026-12-20

Tier 1 Fast validation Run #68 passed on exact source/test commit 1241825488591aece887845189db962da4329cc4: 1,588 tests passed in 43.992 seconds and compileall passed. This includes the Windows Hello fail-closed policy tests, native network notification wrapper tests, Qt UI resynchronization contract tests and the Windows-only native IP Helper smoke test (the latter is executed in the comprehensive Windows matrix, not on the Linux fast runner). Comprehensive Tier 2 is now requested on the final source/test SHA. This CI result does not establish Windows Hello interface availability on the HP Victus or physical network-transition behavior.


### Category 10 comprehensive validation and package inspection — 2026-12-20

Comprehensive Tier 2 Run #50549792809 (workflow Run #2148) passed 13/13 jobs on exact milestone HEAD 50d9b76537bf77561d9cf7bb256ef052419bbd9d: Linux and Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Windows 3.14 core compatibility, Android assembleDebug/unit tests, Linux and Windows dependency audits/SBOM, and Windows clean-install/package smoke. [Run #50549792809](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50549792809).

The full Windows 3.11, 3.12, 3.13, 3.14 core and 3.14 SQLCipher jobs each passed 1,588 tests; Linux Python 3.11–3.14 and the packaged clean-install smoke also passed. The Windows 3.14 core job exercised the actual IP Helper interface/address/route notification registration and cancellation smoke test. The package job additionally passed clean-install import/config, supplied VICE workspace import, Sherpa-ONNX/Pycaw runtime import, an isolated PySide6 Neural Orb lifecycle test, and 1,588 packaged-source tests.

The uploaded Phase 1 test artifact is artifact ID 17335200860, size 2,209,168 bytes, outer artifact ZIP SHA-256 c86d57309e3ce1a607c015ce31167c5a09a7fb4be5744f163abe695353515b0d. Its contained VICE_AI-Phase1-Test.zip is 2,244,521 bytes with verified SHA-256 ed95a16280848f02acc0422c67adffca3a01bbd406176bc1241b978a38ae60c9. The embedded release manifest records source commit 50d9b76537bf77561d9cf7bb256ef052419bbd9d, build ID github-50549792809.1, version 0.85.0.dev0, package type phase1-test-source-and-security-evidence, and 474 manifest entries. The package contains vice/windows_hello.py, vice/windows_network.py, tests/test_windows_hello.py, tests/test_windows_network.py and the updated canonical UI. This is a Phase 1 test package, not a final release candidate.

**Category 10 is not closed.** Windows Hello's native desktop interface activation and actual user-consent prompt have not been exercised on the HP Victus. A public report on Windows 26300.9711 describes E_NOINTERFACE in one environment, while another independent unpackaged test succeeded; VICE now reports interface_unavailable and blocks the sensitive action without fallback. Physical HP Victus Windows Hello verification, real network-transition/browser/companion continuity, REL-012 long-session responsiveness, physical Poco acceptance, the Windows active-database encryption decision/migration under an approved recovery plan, and independent security review remain release gates. Active Windows database encryption stays OFF by default; no live user database was migrated. Do not mark CI as physical acceptance.


## Category 10 target-device acceptance

The detailed HP Victus/Poco hardware and independent security review checklist is now stored at docs/refinement/CATEGORY10_HARDWARE_ACCEPTANCE_CHECKLIST.md. Category 10 remains open until those physical gates and the separately approved active-database encryption decision are evidenced. Do not infer them from CI.


---

## Category 01 — Conversational Intelligence source batch (2026-12-20)

The 9-item category was reconciled against the current source rather than treating every RECORDED ID as a confirmed defect. Existing natural-conversation guidance, bounded conversation context, clarification/unsupported-planner fallthrough, capability-aware responses, typed action outcomes and the shared Chat/Voice request broker were already implemented in earlier work. They remain the single shared path; no second conversational or voice router was introduced.

A confirmed CONV-009 usability defect remained in the local clock fast path: simple time questions returned a verbose diagnostic timestamp. The local intent now returns concise natural answers for time/date/day questions by default. Seconds, timezone names and UTC offsets are included only when the user explicitly requests detailed time information. The AI conversation policy also explicitly covers optional follow-ups, concise factual answers, correction acknowledgement and consistent factual/safety semantics across Chat and Voice.

Regression tests cover the concise clock outputs, explicit detailed timestamp output, the UI broker route and the prompt contract. The exact source commit and Tier 1 CI result are recorded in the category tracker after the push validation completes.

**Acceptance boundary:** prompt-contract and deterministic routing tests do not prove the local model's real conversational quality, ASR interpretation quality, spoken naturalness or physical HP Victus behavior. Those remain model/device acceptance checks. No model download/change, user data/config/database mutation, branch merge or main update was performed.


### Category 01 Tier 1 validation closeout — 2026-12-20

The Category 01 source/test commit `ba062d7cfb70ba4cedd8bd8ae635bcd5d3a6d416` passed fast validation Run #70 (run ID `50552184809`): 1,590 tests run, 1,590 passed, 14 skipped, and compileall passed. The run is tied to the exact category source/test SHA: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50552184809.

Category 01 is closed for source implementation and Tier 1 validation. The live local-model quality, real ASR interpretation, spoken naturalness and HP Victus physical acceptance checks remain separate and pending. Do not treat prompt-contract tests as a model-quality benchmark.


---

## Category 02 — Language and Intent implementation batch (2026-12-20)

The category audit distinguished existing working behavior from gaps. Existing bounded action-verb typo correction, application-inventory fuzzy matching, English/Hinglish window synonyms, compound app ordering, typed answer/clarification outcomes and the shared Chat/Voice broker were retained. The implementation avoids adding product-specific launch branches.

The resolver now normalizes contiguous spoken letter names and spoken tens/units generically, so forms such as “F C twenty six” normalize to the same inventory query as “FC 26”. “This code” is added as a bounded alias for Visual Studio Code to cover the documented ASR substitution. The same inventory resolver and stable launch identity continue to decide the actual installed target.

Negation is handled in two layers. A leading negative clause is removed only when followed by a distinct explicit positive action; a request containing only a negative command is not classified as an executable action. For contrastive targets such as “open Chrome, not Edge”, the planner output is checked deterministically before proposals are created. A plan that includes the excluded app or prohibited window action is rejected as a whole.

Planner clarification now carries a typed missing slot. The broker persists the original request, question, slot and timestamp; a short user reply resumes the original task through the same planner and policy path. New requests supersede the pending clarification, cancellation clears it, and stale clarifications expire after five minutes. Installed-app ambiguity is similarly stateful: VICE presents concise numbered labels, stores only stable identity tokens, accepts ordinal or publisher descriptors, revalidates the candidate against the current inventory, and then prepares the normal user-approval plan for that exact command.

For exact content, planner validation no longer strips leading/trailing spaces from desktop text. Printable Unicode is preserved and sent using Win32 Unicode keyboard events, avoiding clipboard replacement. Control characters including Enter and Tab remain rejected. Hinglish relative volume requests use the existing allowlisted media-key path.

Automated tests are added in \`tests/test_language_intent_refinement.py\`. The source batch has not yet passed exact-HEAD Tier 1; the category tracker will record the actual CI result after the push. Physical recorded-audio ASR replay, live installed-app inventory, Unicode typing in the user's HP Victus and launch verification remain separate acceptance requirements.


### Category 02 Tier 1 validation closeout — 2026-12-20

The Category 02 source/test checkpoint `d20740c14e5e46c2adef8fd73673250c787200d4` passed fast validation Run #74 (run ID `50553797242`): 1,606 tests passed, 14 skipped, compileall passed. The run is tied to the exact source/test SHA: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50553797242.

Category 02 is closed for source implementation and Tier 1 validation. Windows Tier 2/package validation of native Unicode SendInput, recorded-audio ASR replay and physical HP Victus acceptance remain open. Do not infer native Windows behavior or live speech accuracy from Linux fast-CI tests.


---

## Category 03 — Conversation Context and Memory implementation batch (2026-12-20)

The source review confirmed that chronological history, bounded context summaries, digest invalidation, summary redaction, explicit-only memory operations, per-conversation action state and delete cascades were already present. Those controls were retained rather than replaced.

The context resolver now selects a numbered file from the last verified search results, supports exact result names/paths, and resolves “the other file” only when there are exactly two verified results and the current selected file is known. It does not guess between duplicate filenames, unverified search entries or stale candidates. The verified previous-app reference is stored separately from the current app; app launches shift the stack and explicit previous-app activation re-resolves the live window and swaps the references. Closing a tracked app clears only the matching reference.

Explicit retry language with both operation and target is normalized to a fresh request (e.g. “retry closing WhatsApp” becomes a new close request). It passes through normal target resolution, planning, approval and execution. The old action parameters are not replayed. Generic “retry the last action” and “do the same thing there” do not execute; the pre-existing repeat behavior remains restricted to completed app launches.

Summary guidance now explicitly preserves named entities, corrections, decisions, negation, exclusions, constraints and unresolved questions. The conversational prompt distinguishes saved user memory from live runtime facts and says to use memory only when relevant. Explicit-only memory storage and per-conversation state isolation remain intact.

Regression tests are in \`tests/test_context_memory_refinement.py\`; the conversation-action-state round-trip test now includes the previous-app record. Exact-HEAD Tier 1 validation is pending; live Windows switching, file result changes and long-session context quality remain separate acceptance gates.


### Category 03 Tier 1 validation closeout — 2026-12-20

The Category 03 source/test checkpoint `e651ac1da567cf2fd713a020d6180339b2423c54` passed fast validation Run #75 (run ID `50555085517`): 1,614 tests passed, 14 skipped, compileall passed. Exact run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50555085517.

Category 03 is closed for source implementation and Tier 1 validation. Windows Tier 2 and physical window/file acceptance remain separate; model summary quality and long-session continuity are not certified by this Linux fast run.


---

## Category 09 — UI and Notifications implementation batch (2026-12-20)

Notification history is now a first-class conversational query, distinct from the Windows toast preference. Natural requests such as “show my notifications”, “what are my latest notifications” and severity-filtered history queries read the same SQLite store used by the Notifications panel. \`/notifications\` lists history, \`/notifications errors\` and \`/notifications warnings\` filter it, and \`/toast-status\` separately reads the OS-toast opt-in setting. Results include severity, read/unread state and timestamp and are produced in the broker worker path.

The central dispatcher filters routine app-success, wake-word starting/listening and VICE-resume status changes. Important background completion events, warnings and errors remain. Equivalent unread warning/error events from the same source deduplicate within a 60-second window; read or dismissed records may be created again, and toast dismissal is preserved. Failure of the optional Windows toast provider cannot undo a saved local history record.

The canonical UI audit for UI-010 found one transient five-second top-right toast and one persistent Notification History dialog; there is no duplicate bottom renderer in the current supplied PySide6 UI. Routine app-launch success, Gaming Mode ready, wake-word starting/listening, VICE resume and spoken-alias success notifications were removed. Failure and reconnect notifications remain.

Regression tests are in \`tests/test_notification_history_policy.py\`, \`tests/test_command_router.py\`, and \`tests/test_ui_notification_contract.py\`. Exact-HEAD Tier 1 validation is pending; physical display scaling, multi-monitor and Orb transition acceptance remain separate.


### Category 09 Tier 1 validation closeout — 2026-12-20

The Category 09 source/test checkpoint `eb352bd76ebf3a1d48a2b82399b24d861808e4ac` passed fast validation Run #77 (run ID `50556122533`): 1,628 tests passed, 14 skipped, compileall passed. Exact run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50556122533.

Category 09 is closed for source implementation and Tier 1 validation. Windows Tier 2 and physical display/multi-monitor/Floating Orb acceptance remain separate.


### Category 11 Tier 1 validation closeout — 2026-12-20

The Category 11 source/test checkpoint `b7827fb54d6c89c42169dcc8553bd402d7876c7f` passed fast validation Run #82 (run ID `50593828257`): 1,651 tests passed, 14 skipped, compileall passed. Exact run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50593828257.

Category 11 is closed for source implementation and Tier 1 validation. Windows Tier 2/package validation and physical HP Victus UI, voice, display-scaling, multi-monitor and Floating Orb acceptance remain separate. Asynchronous voice lifecycle actions are not represented as completed until the owning service reports the postcondition.


---

## 2026-12-20 — Category evidence and status reconciliation

The Category 01, 02, 03 and 09 specifications had stale Tier 1 “pending” statements that contradicted their later successful closeout records. Their validation paragraphs now point to the exact passing run and tested source/test SHA. Category 11's per-item RECORDED labels and header have been updated to reflect the typed source implementation and Run #82 fast-CI closeout; its Windows Tier 2/package and physical UI/voice/display acceptance remain open.

Comprehensive validation Run #2149 is running on exact branch HEAD `90d90da8f84bf57bb861c915183d632bdfff9a11`. Twelve of thirteen jobs passed at the last check; Windows clean-install smoke/package is still in progress. Its result must be checked before documenting Tier 2 completion.


---

## 2026-12-20 — Current branch validation checkpoint

The latest source/test HEAD is `90d90da8f84bf57bb861c915183d632bdfff9a11`. Fast Run #83 passed on that exact SHA: 1,651 tests passed, 14 skipped, compileall passed. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50594024950

Comprehensive Tier 2 Run #2149 is in progress on the same exact source/test SHA. Twelve of thirteen jobs passed at the last check; Windows clean-install/package smoke remains in progress. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50594024962

Subsequent commits after the validated source/test SHA are documentation-only and do not alter the source/test tree validated by Run #83 and Run #2149. Categories 01–09 and 11 have source/Tier 1 closeouts. Category 10 remains open for target-device acceptance, independent security review and the separately approved Windows database-encryption decision/migration. Active Windows DB encryption remains OFF.


---

## 2026-12-20 — Comprehensive Tier 2 validation closeout on current source/test tree

Comprehensive Run #2149 passed **13/13 jobs** on exact source/test HEAD `90d90da8f84bf57bb861c915183d632bdfff9a11`: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50594024962. The run covered Linux and Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Windows core compatibility, Android assembleDebug/unit tests, Linux/Windows dependency audits/SBOM, and Windows clean-install/package smoke.

The Windows package smoke installed the Phase 1 package in a disposable runner directory, passed core import/config, canonical PySide6 workspace imports, Sherpa-ONNX/Pycaw voice-runtime imports, the isolated Neural Orb lifecycle test, and **1,651 packaged-source tests** (14 skipped). Artifact ID `17352688831`; inner package SHA-256 `53068d1e86ae4da000a39ca647367147400d69e9feb746dc1359af28aa7ecf35`; outer artifact ZIP SHA-256 `728724966431fda73062e67ed12d765e03aaffae44d662c0f0fbc56696065a6f`. This remains a Phase 1 test package, not a final release candidate.

This closes the current source tree's comprehensive CI gate. It does not close Category 10: HP Victus Windows Hello prompt, sleep/resume/network and long-session tests; physical Poco X6 Pro biometric/Keystore acceptance; independent security review; and the separately approved Windows live-database encryption/migration decision remain open. Active database encryption remains OFF and no live user database has been migrated.


---

## 2026-12-20 — REL-002 Emergency Stop approval-generation correction

The Category 10 audit found a cancellation race across both the Android companion and direct desktop approval paths: a proposal could be approved, Emergency Stop could be pressed and then resumed, and the execution path could read the new generation's cleared event. That allowed a pre-stop proposal to appear current.

The source/test implementation commit is `9c90d7e756b5b6ca6134a2c72d0ba0308d41c63c`. Execution now carries the original proposal generation through to the external side-effect boundary. The coordinator serializes that boundary with Emergency Stop using its existing lock. Desktop app/game/media actions, task-plan steps and companion app launches all use the generation-bound token. Stop+Resume does not revive stale approvals.

Regression tests include the companion approval race, direct desktop app-launch race, stale-token-after-resume behavior and side-effect boundary checks. Fast validation Run #91 passed (1,656 tests, 14 skipped; compileall passed), and comprehensive Tier 2 Run #2151 passed 13/13 jobs on validated branch HEAD `e6676219d710c37491137d790d4b46f9a0e5b875`. The Phase 1 test package contains 486 manifest entries; artifact ID `17355485690`; inner SHA-256 `bdf837f632ced346e239760617ff6862919293a9ad3834847559ce75bc48a129`; outer SHA-256 `a7b1a69356876ad730d9615202afffd0dcf41a6e170af4165f99b77181c01cc0`. This is CI evidence, not physical acceptance or a final release candidate.

Category 10 remains open for the remaining REL-001/REL-003/REL-004/REL-005/REL-009/REL-010/REL-012 acceptance gates, physical HP Victus/Poco checks, independent security review and the separately approved active Windows database-encryption decision. Active Windows database encryption remains OFF; no live database was migrated.


### REL-002 validation fixture correction — 2026-12-20

The first comprehensive attempt found that several focused unit tests construct a partial `WindowsActionBroker` with `__new__`, bypassing the normal initializer that creates the shared cancellation coordinator. Those fixtures were updated to provide a real coordinator and generation-bearing approved proposals. The source protection was not weakened. The direct-launch regression now asserts the safe, sanitized UI failure instead of exposing the internal cancellation exception. Test correction commit: `bb87f2c5d8c265bb59d6a9f5b3757913e45e1f70`. Exact-tree validation is being rerun.


### Category 10 REL-002 validation closeout — 2026-12-20

The generation-bound Emergency Stop correction and its test-fixture follow-up are now validated. Fast Run #91 passed 1,656 tests (14 skipped) and compileall. Comprehensive Tier 2 Run #2151 passed 13/13 jobs, including all Linux/Windows Python 3.11–3.14 lanes, Windows SQLCipher/DPAPI/ACL and core compatibility, Android build/unit tests, dependency audits/SBOM and the Windows clean-install/package smoke (1,656 packaged-source tests). The Phase 1 test package has 486 manifest entries, source commit `e6676219d710c37491137d790d4b46f9a0e5b875`, build ID `github-50598944196.1`, and artifact SHA-256 evidence recorded in `CURRENT_STATE.md`.

Category 10 remains active for physical HP Victus/Poco acceptance, independent security review, the separately approved live Windows database-encryption decision/migration and final release-candidate acceptance. No live database was migrated; active Windows DB encryption remains OFF.


---

## 2026-12-20 — Refinement branch live status and test readiness

The current working branch is `feature/vice-complete-refinement`, with source checkpoint `475e60b9cded869cf71df81359080159de06189c` before this documentation-only update. Three source commits have landed since the earlier baseline: Qwen3-ASR CUDA free-memory protection (`ad90e1ae`), serialized ASR model residency plus privacy-safe wake microphone diagnostics (`6a695bec`), and opt-in wake-listener resumption after capture/TTS (`475e60b9`).

Fast validation Run #103 (ID `50613065111`) passed on exact source HEAD `475e60b9cded869cf71df81359080159de06189c`: 1,664 tests ran, 14 were skipped, the suite ended OK, and compilation passed. The run has one fast validation job. Comprehensive Tier 2 has not yet been demonstrated on this exact source checkpoint; earlier 13/13 results are historical and apply to their recorded SHAs only.

The current test log also confirms the wake-word setup still generates both `VICE` and `HEY VICE`. The user has explicitly deferred changing this behavior for now. Do not claim standalone VICE removal; test and document the behavior as currently implemented.

This is a controlled hardware-test handoff, not final release approval. HP Victus and Poco X6 Pro acceptance, Windows Hello prompt availability, audio endpoint and acoustic wake behavior, sleep/resume and network transition behavior, long-session reliability, independent security review and the separately approved Windows live-database encryption decision remain open. Keep active database encryption OFF; do not migrate the live database. No PR was merged and `main` was not changed.

**Test start condition:** use the exact branch commit shown in the tracker, preserve the user's existing database/configuration, begin with non-destructive smoke checks, and use disposable files/accounts for sensitive-action tests. Record Windows build, endpoint identity, installed/loaded model inventory, exact commit and sanitized logs. Do not bypass a failed security control. Comprehensive Tier 2 must be run against the exact post-documentation HEAD before calling the release CI gate complete.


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



## 2026-12-20 — High-DPI mode/sidebar SVG regression validation

- Exact source/test HEAD: `2c88622d372c654d00767cd4ba5623d9f5b8cf6c` on `feature/vice-complete-refinement`.
- The supplied PySide6 UI retains the existing inline SVG renderer and six mode icons plus seven registered sidebar icon assets. Regression coverage now checks high-DPI QPixmap/devicePixelRatio rendering, transparent background and antialiasing, active/inactive mode colours, all six modes, and the seven sidebar navigation destinations/collapsed-state behaviour.
- Fast validation Run #160 (ID `50634278994`) passed on this exact SHA: **1,682 tests passed, 16 skipped**, compileall passed. The Sherpa real-model keyword/acoustic smoke job also completed successfully.
- The real-model smoke output confirms both `VICE` and `HEY VICE` keyword labels are still generated. Standalone VICE removal remains deferred by the user and is not marked complete. Synthetic acoustic results must be interpreted from the job log; a passing job alone is not proof of the user's microphone/pronunciation on the HP Victus.
- This fast result does not replace comprehensive Tier 2. Trigger and inspect the 13-job Windows/Linux/Android/security/package matrix against the exact source/test SHA before declaring the UI batch fully validated.
- Physical Windows display scaling, multi-monitor layout, sidebar interaction, wake-word recognition, Windows Hello, and Poco X6 Pro acceptance remain outside CI. Active Windows database encryption remains OFF; no live database migration or branch merge is authorized by this checkpoint.


## 2026-12-20 — UI icon validation handoff correction

- Documentation/milestone branch HEAD: `a2470f2513efb5f68516d9851306cefbeb57b384`; source/test SHA remains `2c88622d372c654d00767cd4ba5623d9f5b8cf6c`.
- Fast Run #160 passed on the exact source/test SHA with 1,682 tests passed, 16 skipped, compileall passed; Sherpa real-model smoke job passed.
- A comprehensive validation marker was committed at `validation-milestones/2026-12-20-high-dpi-ui-icons.md`. The validation workflow is enabled and configured for this path, but GitHub has not exposed a run for marker commit `a2470f2513efb5f68516d9851306cefbeb57b384` yet. Do not claim Tier 2 was triggered or passed. A manual workflow-dispatch action is not available in the connected GitHub actions for this session.
- Next automated gate: manually dispatch `.github/workflows/validation.yml` on `feature/vice-complete-refinement` or obtain the workflow run created by the milestone push; then verify all 13 jobs and artifacts against the exact checked-out SHA.
- The physical HP Victus/Poco tests and independent security review still require target-device/reviewer access. Active Windows DB encryption remains OFF.


## 2026-12-21 — Approval-bound Windows UI Automation inspection

- Feature branch: `feature/vice-complete-refinement`; no main-branch merge/rebase.
- Added `vice/ui_automation.py`: bounded Windows UI Automation control-tree metadata inspection through static PowerShell and the Windows UIAutomation assemblies. No ValuePattern/TextPattern reads, clicks, typing, clipboard access or screenshots are performed.
- Integrated `inspect_ui_controls` as a supported task operation. `PolicyBroker.propose_ui_inspection` resolves the visible target and binds its exact title/HWND/PID; the normal one-use approval lifecycle is required before `execute_approved` can inspect it.
- The adapter rechecks foreground HWND/PID before and after inspection; it bounds runtime, output bytes, element count and depth; password-control names are suppressed. Returned control names are untrusted data, not instructions.
- Added adapter and integration tests covering approval gating, target identity, focus changes, output bounds, timeout, password-name suppression, executor binding and task-operation registration.
- Fast validation Run #209 (ID `50676987930`) passed on source/test SHA `68843bb1742c3711258440ca1fd6932ee082f0b5`: **1,727 tests passed, 16 skipped; compileall passed**. Sherpa real-model keyword/acoustic smoke passed.
- Comprehensive validation Run #2170 (ID `50677002702`) is running against documentation-inclusive HEAD `7f56c5a7f7080253e4943fa435388f344343e1e8`. Do not call Tier 2 complete until all jobs and the clean-install/package gate pass on this exact SHA.
- Physical Windows UI Automation provider acceptance remains pending on the HP Victus; CI mocks validate policy/adapter contracts but cannot prove provider behavior against installed applications. HP Victus/Poco acceptance, independent security review and the separately approved live database-encryption decision remain open. Windows database encryption remains OFF.


## 2026-12-21 — Conversation clarification lifecycle continuation

This addendum supersedes the older conversational-pipeline checkpoint where they conflict. Current implementation/test checkpoint: `3c2e310f293b793eb77838a5910160c2715cf260` on `feature/vice-complete-refinement`. The tracker contains the detailed commit-by-commit record.

The acknowledgement correction now recognizes combined short acknowledgements without consuming them as missing slot values. Pending task clarification is persisted with an explicit success check; if persistence fails, VICE does not claim a question is pending and does not prepare or execute an action.

A second defect was corrected: pending clarification/application-selection/action-reference state is now inspected before special fast-path routing. A clearly new question, slash command, explicit action, local read-only report, notification request, reminder/timer request or self-interface request clears the old pending state before the new request is routed. Short slot answers retain the existing pending state and continue through the established planner/policy path. If the pending-state clear cannot be saved, VICE fails closed and does not route an action.

The local-intent module exposes a pure `is_local_query_request()` predicate to identify read-only report fast paths without executing a report during classification. Regression coverage was added for question/command supersession, notification/reminder/local-report fast paths, valid short answers, acknowledgement phrases, save/clear failures and pending-state isolation.

Fast validation Run #225 (ID `50682717144`) was observed in progress on the exact implementation/test HEAD above. Do not mark the batch validated until that run completes successfully and its logs confirm the complete regression suite and compilation. This session did not manually dispatch CI and has no local checkout for a local test run.

Next: complete exact-HEAD CI inspection, fix any failing tests before further changes, then extend end-to-end routing coverage for corrections, interrupted requests, multi-step follow-ups and independent completion verification. No changes to `main`, no branch merge/rebase, no PR merge, no live database migration and no runtime-default changes.


## 2026-12-21 — Validation failure and completion-verification follow-up

Run #225 (ID `50682717144`) completed with one test failure: 1,744 tests ran, 16 skipped, one failed; compilation passed and the Sherpa real-model smoke passed. The failure was an outdated test double that returned `None` for `_save_action_state`; the fixture was corrected to return `True` when simulating a successful save. Production persistence still fails closed when the storage function returns false or raises. This run does not validate later commits.

A separate audit of completion verification found that accepted-but-unverified `ActionExecutionResult` objects could reach the conversation-reference persistence helper before the verified flag was checked. Both direct application launch and planned-action execution now persist follow-up references only after a verified result. Tests now assert that unverified results do not update verified action context. In addition, the planner prompt's contradictory instruction was corrected: missing required parameters produce a first-class clarification; `unsupported` is reserved for operations outside the supported allowlist.

Latest implementation/test commits: `147a34426ad1c56c12aec9cfda0e36bd232141dc` (verified-reference guard), `d293af9320b0e57fee1c10fb5c7f8ca6a02f0970` (tests), `faa45a32b8d6d0ee02a72bc70365e4172d2ce464` (planner clarification prompt), and `ccd9dd7bda2ac377cd47639d95223acc5fb5c786` (planner regression test). The fixture correction is `11413e4a26695c816fb3cf9b310fdaf5fd6c3c26`.

No Fast Validation run was returned for the latest source/test commits when this addendum was written. Treat the current source/test tree as **unvalidated** until a fresh exact-HEAD run completes. No local checkout was available for local tests. Preserve the rule: an action is eligible to create verified conversational context only after its postcondition is verified; accepted-but-unverified, failed, cancelled or uncertain outcomes must not be promoted to a verified reference.


## 2026-12-21 — End-to-end pending-state and verified-reference tests

The conversation-routing batch now includes integration tests for a local question arriving while a task clarification is pending. The test asserts that the previous clarification is cleared before the local fast path returns its answer; if the clear cannot be saved, VICE blocks the fast path. Additional tests cover short slot-answer retention and supersession by local PC reports, notification history, reminders, timers, self-interface commands, slash commands and explicit actions.

The completion-verification audit also found and fixed a reference-persistence ordering issue. Accepted-but-unverified direct app launches and planned actions no longer call the helper that stores verified app/file/search references. A prior test expectation that contradicted this rule was updated to assert no persistence. The task planner prompt now consistently selects a first-class clarification when required parameters are missing; unsupported is reserved for operations outside the supported allowlist.

Latest source/test correction commit: `1035307dc8a2962121eb74a341b871e96f974745`. Relevant source/test commits are detailed in the tracker. The current code tree remains **unvalidated**: Run #225 failed on an outdated test double before later fixture, source and test corrections; no newer workflow run or commit status was returned for the latest commit. Do not mark this batch complete until fresh exact-HEAD Fast Validation passes. No local test execution was possible without a checkout. No changes to main or merges/rebases were made.


## 2026-12-21 — Conversation clarification Tier 1 validation closeout

Tier 1 Fast Validation Run #244 passed on exact source/test SHA `65764b52a7097fd0fb96c3ecb2a503c8552960c9`: **1,750 tests passed, 16 skipped**, compileall passed, and Sherpa real-model keyword/acoustic smoke passed. Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50683591219

This validates the current conversation clarification lifecycle, deterministic fast-path supersession, local/live-weather intent classification, explicit memory command classification, voice/media/wireless/system command classification, end-to-end stale clarification clearing, and the verified-reference persistence guard. The planner prompt now consistently asks a structured clarification when required parameters are missing.

The earlier Run #225 failure and Run #243's single incorrect memory-story test expectation were both investigated and corrected; Run #244 is the successful exact-SHA closeout. No source/test changes were made after the validated SHA; subsequent tracker/master updates are documentation-only.

Tier 1 does not establish local Ollama conversational quality, recorded-audio/ASR replay quality, Windows hardware behavior, physical HP Victus acceptance or comprehensive Tier 2 release validation. These remain distinct acceptance gates. The branch remains `feature/vice-complete-refinement`; main was not changed or merged.


## 2026-12-21 — Acknowledgement isolation across pending clarification types

Acknowledgements are now isolated across all three pending-question types. A short acknowledgement during an `action_reference` clarification is not converted into an app/window/file target. A short acknowledgement during `application_selection` repeats the selection prompt and preserves the displayed choices. Existing `task_clarification` handling continues to retain the original missing slot. Added regression tests cover the action-reference resolver and the application-selection broker flow.

Fast Validation Run #249 (ID `50683908980`) passed on exact test commit `775b13d2740d42b156e45067c1109969e8695e5d`: **1,752 tests passed, 16 skipped**, compileall passed, and the Sherpa real-model smoke job passed. The synthetic eSpeak keyword case was skipped because it did not pass the model's known-keyword control; the upstream English sample test passed.

## 2026-12-21 — Explicit correction handling for pending action references

The application-selection resolver already accepts correction phrases, but the pending action-reference resolver could treat “No, I meant Edge” as part of the target. Added bounded correction-prefix normalization only within an active action-reference clarification, with regression coverage for action-reference and application-selection corrections. The normalized target still follows the original request through the standard planner and approval path; no action is executed by normalization.

Fast Validation Run #253 (ID `50684920997`) found one test failure: application selection accepted “No, I meant Edge” but not “Actually, Edge”. The correction-prefix allowlist was expanded in source commit `863488b10aa95391317e5114aeb69ff40791600b`. Fast Validation Run #254 (ID `50685096536`) passed on exact source commit `863488b10aa95391317e5114aeb69ff40791600b`: **1,754 tests passed, 16 skipped**, compileall passed, and the Sherpa real-model smoke job passed. Run #249 also passed on its own exact SHA with 1,752 tests passed, 16 skipped, compileall and Sherpa smoke.

## 2026-12-21 — Work Mode automatic window arrangement

Work Mode no longer always asks the user to tile ChatGPT and VS Code manually. It now identifies one visible ChatGPT browser window and one Visual Studio Code window by their titles, arranges them left/right within a Windows monitor work area, and verifies the resulting geometry. Ambiguous/missing windows fail closed; a partial layout failure triggers a best-effort rollback. Existing window positions are captured before mode entry and restored by original HWND/PID identity where available (exact-title uniqueness is the fallback). Newly opened windows are left open rather than being closed on mode exit. The Qt interface uses bounded asynchronous retries and retains a manual fallback.

Tier 1 Run #260 (ID `50686601609`) passed on exact SHA `adb79662d70ef150ec397018b25f18e77cdfaf11`: **1,760 tests passed, 16 skipped**, compileall passed, Sherpa real-model keyword/acoustic smoke passed. A stale test that expected the old manual-only text was updated after Run #259 exposed it.

Tier 2 Run #2172 (ID `50686778569`) completed successfully with **13/13 jobs passed** on marker SHA `f770020d2536bdba894ca36fdd9384266c099eda`: Linux/Windows Python 3.11–3.14, Windows SQLCipher/DPAPI/ACL, Windows 3.14 core compatibility, Linux/Windows dependency audit and SBOM, Android `assembleDebug`, and Windows clean-install/package smoke. Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50686778569. Branch HEAD at the first Tier 2 reconciliation checkpoint was `8d725f0440ec68aa174b1b8fb32f7f86c760018a`; subsequent commits in this audit session are documentation-only. Physical HP Victus validation is still required for browser title matching, monitor selection, app-enforced minimum sizes, and restoration. No local hardware acceptance is inferred from CI. The active branch is still `feature/vice-complete-refinement`; main remains untouched.

## 2026-12-21 — Security and privacy audit continuation

Reconciled the 2026-12-18 storage audit against current source. The current branch already includes explicit opt-in for legacy plaintext ZIP backups, SQLCipher-encrypted restore staging when the live database is encrypted, chat deletion/inventory coverage for `conversation_action_state`, VICE-prefixed audio/database artifact inventory, and no-overwrite user-data exports. The corresponding tests are present in the branch. These findings are now classified as mitigated/resolved in the audit addendum rather than left as stale open defects.

The Android companion source review found app backup and cleartext traffic disabled, pinned HTTPS, HMAC/timestamp/nonce request authentication, Keystore-protected token storage, strong-biometric-bound P-256 action approval, biometric-protected encrypted local notification history, on-device speech recognition only, and offline-only TTS selection. Pin authenticity and physical Poco acceptance remain important boundaries.

**Still P0:** active Windows database encryption remains OFF by default. Do not flip the flag or migrate the live database without a separately approved, backup-backed migration/recovery procedure. **Still P1:** verify actual Windows ACLs for database/config/log/temp/export paths and complete the repository-wide logging callsite/retention audit. No live user database, private backup, logs, audio or device data was accessed or changed. This remains an in-progress source audit, not a security certification.


## 2026-12-21 — Semantic Windows UI Automation actions

The first semantic UI Automation action slice extends the existing read-only control inspection adapter. The new ui_control_action operation is integrated through the current local task planner, PolicyBroker, WindowsActionBroker and approved executor; it does not create a second automation agent or bypass the existing action broker.

Supported patterns are Invoke, Toggle, SelectionItem and Value. Each action is bound to the exact visible window title/HWND/PID and one exact control selector (ControlType plus Automation ID and/or exact name). The provider rejects ambiguous, stale, disabled, off-screen and password controls, uses static PowerShell with inputs passed through environment variables, and bounds execution/output. set_value accepts only exact user-supplied printable text, blocks identifiers/names that look sensitive, and verifies read-back internally without returning the field value. Toggle, Select and SetValue are reported verified only when the provider confirms the resulting state; Invoke is deliberately accepted-but-unverified until a separate application postcondition can be observed. No continuous screen capture or cloud vision was introduced.

This is not the completion of desktop UI automation. Follow-up work must add better provider interruption/cancellation, reliable Invoke postconditions, app compatibility and custom UI fallbacks, optional explicit screen/region visual grounding, the observe-decide-act-verify task loop, idempotent recovery and broad end-to-end tests. Physical HP Victus acceptance is still required; GitHub CI mocks cannot prove installed Windows UIA provider behavior. No local device was accessed, no model was replaced/downloaded, and no main-branch merge/rebase occurred.


### Semantic UIA hardening follow-up

The semantic action provider now bounds control-tree traversal to 500 visited nodes and rejects incomplete searches rather than acting on a potentially ambiguous partial result. Selector/action/value data is passed over subprocess stdin rather than environment variables. The action's side-effect cancellation marker is moved to the last safe point after foreground identity and provider checks. Standard Button controls may expose TogglePattern, so toggle support includes Button and CheckBox control types. These changes require a new exact-HEAD Fast Validation result; physical Windows acceptance remains separate.

### UIA selector provenance hardening

The task-plan validator requires each non-empty UIA control name/Automation ID to be grounded in the current user request. Text entered with ValuePattern must be an exact literal substring of the current request; VICE does not allow the model to invent or paraphrase the field content. A UIA search that reaches the 500-node traversal cap is rejected even if no queued nodes remain, avoiding partial-tree uniqueness claims. Fresh exact-HEAD Fast Validation is required.

## 2026-12-21 — Explicit local OCR visual-click fallback

A separate ui_visual_click operation now supports explicitly requested visual/OCR interaction when a semantic UIA control is unavailable or unsuitable. After explicit approval, VICE captures only the target foreground window client area in memory, runs local Tesseract OCR, and clicks the center of one unique exact high-confidence text match. It saves no screenshot, sends no screen/OCR data remotely, and does not accept model-generated coordinates. It rechecks the exact foreground title/HWND/PID and client geometry immediately before mouse input. Ambiguous, stale, low-confidence, oversized, unsupported or cancelled cases fail closed. The result remains accepted-but-unverified because a click does not prove the requested application outcome.

The visual fallback is text-only and explicit; it does not solve icon-only custom canvases. Remaining desktop automation work includes observation/postcondition orchestration, provider interruption and recovery/idempotency, application compatibility, optional configured local VLM support without auto-download, and target-PC acceptance.

## 2026-12-21 — Explicit local OCR visual-click fallback

A separate ui_visual_click operation now supports explicitly requested visual/OCR interaction when a semantic UIA control is unavailable or unsuitable. After explicit approval, VICE captures only the target foreground window client area in memory, runs local Tesseract OCR, and clicks the center of one unique exact high-confidence text match. It saves no screenshot, sends no screen/OCR data remotely, and does not accept model-generated coordinates. It rechecks the exact foreground title/HWND/PID and client geometry immediately before mouse input. Ambiguous, stale, low-confidence, oversized, unsupported or cancelled cases fail closed. The result remains accepted-but-unverified because a click does not prove the requested application outcome.

The visual fallback is text-only and explicit; it does not solve icon-only custom canvases. Remaining desktop automation work includes observation/postcondition orchestration, provider interruption and recovery/idempotency, application compatibility, optional configured local VLM support without auto-download, and target-PC acceptance.


### Visual OCR dependency and recovery safeguards

The visual-click provider checks for the Tesseract executable before OCR and fails closed if it is missing. The optional desktop installer reports the missing engine but does not silently install external software. Both semantic UIA actions and OCR visual clicks are classified as non-idempotent; recovery never automatically replays them and instead requires manual state inspection followed by a fresh request.


### Explicit UIA Invoke postcondition verification

Invoke actions can now optionally include an expected visible-text postcondition, but only when the user explicitly states the expected phrase. The provider confirms the phrase was not already visible before the action, then polls the same approved foreground window's bounded UIA tree and reports verified only if exactly one visible matching control name appears afterward. No field values or screenshots are read. Without a grounded expected phrase, Invoke remains accepted-but-unverified.


### Visual OCR postcondition verification

Visual clicks can optionally verify a distinct expected visible phrase. The phrase must be grounded in the current user request and absent from the pre-click OCR snapshot. After the click, VICE captures only the same approved client area again in memory and reports verified only when one exact high-confidence match appears while the foreground identity and geometry remain unchanged. Otherwise the click remains unverified and recovery does not replay it. Windows CI also parses the static PowerShell UIA scripts; this does not replace a real desktop test.



## 2026-12-21 — Desktop UI automation hardening and acceptance boundary

The desktop UI automation work now has three local interaction paths behind the existing PolicyBroker/WindowsActionBroker: read-only UIA inspection; exact, approval-bound UIA Invoke/Toggle/Select/SetValue; and an explicitly requested OCR-assisted exact-text click fallback. The UIA provider traverses at most 500 controls, revalidates foreground HWND/PID, rejects ambiguous/disabled/off-screen/password controls, accepts action payloads through standard input to a static PowerShell script, and uses bounded cancellable execution. Toggle/Select/SetValue require provider read-back. Invoke and visual click support a user-grounded expected visible-text postcondition; absent-before/unique-after is required to claim verification. Otherwise results remain unverified and the plan stops.

All UIA and visual actions require per-step approval. Generic SetValue also rejects credential/personal-data-like values and sensitive field identifiers. Screenshots/OCR transcripts are not persisted or transmitted by the visual-click path. UIA and visual clicks are non-idempotent and are never automatically replayed after interruption or uncertain outcomes. Release packaging explicitly requires the new modules and their regression tests/dependencies.

Fast validation Run #50730638158 passed on exact source/test HEAD f1ea3e11c8ec7f81ad4150453cec432ff538323a (1,806 tests passed, 17 skipped, compileall passed, and real-model Sherpa smoke passed). Tier 2 full platform/package validation must pass on the final code/docs checkpoint before CI closeout.

Known limits are explicit: icon-only/custom-canvas controls without accessible UIA metadata or readable text, elevated apps across integrity boundaries, and unaccepted multi-monitor/DPI/application-specific provider combinations. Continuous screen capture and silent vision-model downloads remain out of scope. Physical HP Victus acceptance is still required; see docs/refinement/problems/11-desktop-ui-automation.md.



## 2026-12-21 — Desktop UI automation Tier 2 closeout

Tier 2 validation Run #50730866410 passed **13/13 jobs** on validation marker commit 5d34b58a128422664a1f533b03c64a81c379ece2. Linux Python 3.11–3.14, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL, Windows Python 3.14 core/PySide6, Linux/Windows dependency audits and SBOMs, Android companion assembleDebug, and Windows clean-install/package smoke all passed. The clean-install job built the Phase 1 package, ran the installer in a disposable Windows directory, verified app/config and PySide6 workspace imports, installed voice/desktop test dependencies, ran the packaged-source regression suite, and uploaded the package/checksum.

Tier 1 Run #50730638158 passed on implementation source/test SHA f1ea3e11c8ec7f81ad4150453cec432ff538323a with 1,806 tests passed, 17 skipped, compileall and real-model Sherpa smoke passed. Code integration, regression coverage and package inclusion are validated for supported UIA, OCR-text, existing Win32 and browser interaction paths.

Physical HP Victus acceptance is still pending and must follow the checklist in docs/refinement/problems/11-desktop-ui-automation.md. Icon-only/custom-canvas controls without UIA metadata or readable text, elevated-app integrity boundaries, and multi-monitor/DPI cases remain explicit limits. No merge to main was performed.
