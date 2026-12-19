# Category 10 — Reliability, Privacy, Security and Release

**Status:** ACTIVE — SOURCE RECONCILIATION UPDATED 2026-12-20; P0 SECURITY AND HARDWARE ACCEPTANCE GATES REMAIN OPEN  
**Priority range:** P0–P2  
**Problem IDs:** REL-001…REL-012

## Desired experience

VICE must remain stable during long sessions, interruptions, device changes, sleep/resume and shutdown. User data and privacy must be protected. A release must be traceable and genuinely launchable, not merely pass a source-level test.

## REL-001 — Worker/thread lifecycle and Qt safety
**Priority:** P0 · **Status:** RECORDED

**Expected:** No unsafe UI updates from worker threads, leaked workers, duplicate callbacks, stale completion or deadlocks. All Qt UI changes occur on the correct thread.

**Acceptance:** Thread/race stress tests, repeated open/close and shutdown checks.

## REL-002 — Cancellation and shutdown
**Priority:** P0 · **Status:** RECORDED

**Expected:** Cancel streaming, audio, browser, task and scheduler work in a defined order. Late callbacks cannot mutate closed UI or execute cancelled actions.

**Acceptance:** Shutdown during each worker state, repeated shutdown and cancellation race tests.

## REL-003 — Sleep, resume and device recovery
**Priority:** P1 · **Status:** RECORDED

**Expected:** Detect/resynchronize affected services after Windows sleep, network change, audio device change and display changes. Show truthful degraded/recovered status.

**Acceptance:** Windows laptop sleep/resume and hardware acceptance.

## REL-004 — Security boundaries and prompt injection
**Priority:** P0 · **Status:** RECORDED

**Expected:** External webpage/document content is untrusted data, not instructions. Maintain isolated browser, public URL validation, DNS pinning, file roots, allowlists, approval provenance and one-use proposals.

**Acceptance:** Adversarial documents/pages and malicious model output cannot trigger unapproved actions or leak data.

## REL-005 — Privacy and local data handling
**Priority:** P0 · **Status:** RECORDED

**Expected:** Keep local-first defaults, explicit memory writes, bounded logs, safe backups and no hidden audio retention. Document encryption status and data locations accurately.

**Acceptance:** Storage inventory, deletion, backup/restore and retention tests.

## REL-006 — Database and schema integrity
**Priority:** P0 · **Status:** RECORDED

**Expected:** No schema migration without a documented need, backup/recovery plan and compatibility tests. Preserve user data across upgrades.

**Acceptance:** Existing DB upgrade, rollback, integrity and backup restore tests.

## REL-007 — Dependency and environment reproducibility
**Priority:** P1 · **Status:** RECORDED

**Expected:** Supported Python versions, shared environment, dependencies and native DLL/Tcl/audio requirements are declared and reproducible. No hidden dependency on a developer machine.

**Acceptance:** Clean Windows 11 install and import/runtime smoke tests.

## REL-008 — Release manifest and provenance
**Priority:** P0 · **Status:** RECORDED

**Expected:** Release manifest hashes exactly match payload; release records branch, commit, build ID, version and package type. Runtime data, secrets and model caches are excluded unless explicitly approved.

**Acceptance:** Reproducible package and SHA-256 verification.

## REL-009 — Clean install and launcher correctness
**Priority:** P0 · **Status:** RECORDED

**Expected:** Correct package launches through installer and `launch_vice.py`, includes all required source/dependencies, uses supplied UI and preserves existing config/database.

**Acceptance:** Clean install, upgrade-over-existing-data and launch tests on Windows.

## REL-010 — CI and hardware acceptance evidence
**Priority:** P1 · **Status:** RECORDED

**Expected:** Distinguish unit tests, integration tests, CI, package smoke tests and physical HP Victus acceptance. Never present old CI success as proof of a newer commit.

**Acceptance:** Every release record includes exact commit/run/artifact hash and separate hardware checklist.

## REL-011 — Documentation and state reconciliation
**Priority:** P1 · **Status:** RECORDED

**Problem:** Existing project documents contain conflicting checkpoint SHAs, workflow run references and capability descriptions.

**Expected:** Preserve historical evidence but establish one current source of truth; reconcile current branch, package and test status without rewriting history.

**Acceptance:** Documentation cross-check and tracker/source/manifest consistency tests.

**Implementation update (2026-12-18):** The user-facing workflow recovery command now consumes the actual recovery assessment fields: disposition, workflow status, completed/failed/uncertain/unknown steps and automatic-retry policy. It no longer reads nonexistent recoverable/reason fields. It explains whether inspection or a fresh request is required and explicitly states that no retry was executed. Source/test commit: e3c6ec292c3b4320f29e5fa6c6520805c237289a; exact-HEAD CI validation was pending at this documentation checkpoint.

## REL-012 — Preserve UI and voice-control responsiveness during prolonged sessions
**Priority:** P0 · **Status:** RECORDED

**Problem:** After VICE had been running for some time, the microphone control stopped responding, and clicking either the microphone button or Neural Orb did nothing. This is broader than an audio-recognition failure: the visible controls themselves appeared unresponsive.

**Expected:** Determine whether the Qt event loop, voice worker, signal/slot delivery, locks or shared audio ownership become blocked or disconnected. Keep all UI mutations on the GUI thread; ensure worker failures cannot leave controls permanently disabled or handlers disconnected. Add bounded cancellation/recovery and truthful degraded-state feedback. Do not mask a deadlocked UI by merely changing button labels.

**Acceptance:** Long-duration and stress tests with repeated mic/orb clicks, device disconnect/reconnect, wake-word recovery failures, TTS interruption, worker exceptions and shutdown. Assert GUI event-loop heartbeat and control callbacks remain responsive; follow with target-Windows HP Victus acceptance.


## 2026-12-20 — Live source reconciliation

The following classifications supersede the earlier RECORDED labels above. They distinguish source implementation from platform and device acceptance.

| ID | Current classification | Evidence in current source/tests | Remaining acceptance or gap |
|---|---|---|---|
| REL-001 | Partially implemented | Qt signal/slot UI dispatch, tracked background/inference workers, worker-thread affinity and stale-callback contract tests. | Long-duration/race stress and repeated real-window lifecycle tests remain incomplete. |
| REL-002 | Partially implemented | Shared cancellation coordinator, Emergency Stop, worker cancellation, guarded late callbacks, shutdown handling and recovery tests. | Repeated shutdown/cancellation races under sustained workload and device acceptance remain. |
| REL-003 | Partially implemented | Core Audio endpoint notifications, capture reopen logic and display-topology change handling exist. | Explicit Windows sleep/resume and network-change service resynchronization are not fully demonstrated; HP Victus acceptance pending. |
| REL-004 | Source protections present; adversarial acceptance pending | Isolated browser context, public URL validation, DNS-pinned proxy, bounded file roots, one-use action proposals and approval provenance have regression coverage. | Independent adversarial review and target-device security acceptance remain. |
| REL-005 | P0 partially implemented; state guard fast-validated | Explicit memory writes, redacted/bounded logging, encrypted backups, explicit plaintext-backup opt-in, safe data deletion, database-sidecar/temp-audio inventory, AES-GCM Android notification history with Android Keystore, and a guarded encryption-setting helper that verifies SQLCipher key access plus quick_check before enabling and refuses disabling an encrypted DB. Fast Run #46 passed 1,560 tests (13 skipped) on exact SHA `979bc12dd16af758283b8bacc64c4cc1e6cc7992`. | Active Windows database encryption is still OFF by default; the setting helper does not perform migration. Authenticated backup-backed migration, step-up MFA/biometric authorization and user-auth-bound Android Keystore key remain outstanding. |
| REL-006 | Source implementation and regression coverage present; authenticated migration recovery fast-validated | Additive schema migrations, SQLCipher/key-rotation/recovery paths, integrity checks, encrypted/legacy backup restore tests, and a plaintext-to-SQLCipher migration guard that authenticates AES-GCM VICE backups, validates archive/SQLite integrity and checks schema/row counts before staging. Fast Run #47 passed 1,563 tests (13 skipped) on exact SHA `786d71d7ccae91cbbb68e9c20d86b91870f92143`. | No production user database has been migrated or restored as part of CI; physical hardware/data-preservation acceptance remains separate. Backup creation and migration still require a user-controlled, immediately preceding recovery procedure. |
| REL-007 | CI coverage present | Linux and Windows Python 3.11–3.14 matrix, Windows 3.14 core compatibility, dependency audits/SBOM and clean-install package smoke. | Native audio/device/runtime acceptance on the target HP Victus remains. |
| REL-008 | Implemented in source; Tier 2 passed | Embedded package manifest records source ref, full commit SHA, unique build ID, version, package type and payload SHA-256 hashes. CI passes GitHub ref/SHA/run ID/attempt to the packager; package tests assert provenance. | Independent inspection of the final release-candidate artifact/checksum and target-device installation remain. |
| REL-009 | CI package smoke present | Clean source package and Windows disposable-install smoke are part of comprehensive validation; launcher and supplied UI files are required package contents. | Upgrade-over-existing-user-data and actual launch on HP Victus remain manual acceptance. |
| REL-010 | Category 10 Tier 2 passed | Fast validation discovers the complete Python suite; comprehensive validation retains all 13 platform/build/security jobs; exact-SHA reporting is required. Run #50539847853 passed 13/13 on exact HEAD `560021f2d16249f74e4b11406c8b4cd7ddf36084`. | Final release-candidate Tier 3 validation must still run on the final source SHA; physical Windows/Android acceptance remains separate. |
| REL-011 | Documentation reconciliation in progress | This update, tracker, master continuity document and CURRENT_STATE are being aligned to the live refinement branch and exact run evidence. | Checked-in source manifest synchronization remains a release-milestone task; historical records remain preserved. |
| REL-012 | Partially implemented source correction; target acceptance pending | Periodic notification/reminder SQLite reads and writes are now dispatched through FunctionWorker; notification unread count is cached; notification history reads and toast-dismiss writes are offloaded. Regression coverage asserts timer callbacks do not query SQLite on the GUI thread, a Qt event-loop heartbeat continues while a worker waits, and 25 microphone start/stop cycles remain reusable. | The SQLite-lock/GUI-thread stall is a credible source-level cause, not yet proven to be the exact HP Victus failure. Long-session reproduction, GPU/context recovery and physical HP Victus acceptance remain open. |

### Category 10 implementation evidence

- Release provenance and package test update: `87bbb1b03c841a29d56b743caac37784d60997c4`.
- Android notification history encryption and package inclusion tests: `751755a9d8431522deed4f94aa9f3e47d177236c`.
- Database-sidecar and VICE temporary-audio inventory: `2333cc0c6b399de6e6d94d90dbd38e2e33084c19`.
- Fast validation Run #39 passed on exact source/test SHA `2333cc0c6b399de6e6d94d90dbd38e2e33084c19`: 1,551 tests, compileall passed. [Run #39](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50538495023).
- Database-encryption state guard implementation: `ea1a6884dc96f531c393c5454ec14ab746859459`; exact test checkpoint `979bc12dd16af758283b8bacc64c4cc1e6cc7992`. Fast Run #46 passed 1,560 tests (13 skipped) and compileall: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50542215075.
- Authenticated SQLCipher migration recovery implementation: `786d71d7ccae91cbbb68e9c20d86b91870f92143`. Fast Run #47 passed 1,563 tests (13 skipped) and compileall: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50542494224.
- Category 10 Tier 2 validation: Run #50539847853 passed 13/13 jobs on exact branch HEAD `560021f2d16249f74e4b11406c8b4cd7ddf36084`. The run includes the complete Linux/Windows Python matrix, Windows SQLCipher/DPAPI/ACL, Android assembleDebug, dependency audits/SBOM and Windows clean-install/package smoke. Run URL: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50539847853.

**Do not close Category 10 yet.** P0 database encryption posture, step-up authentication, REL-012 responsiveness, sleep/resume and target-device acceptance remain explicit gates. Do not change an existing user's database encryption setting or migrate the live database without a separately approved, tested recovery plan.


### REL-012 responsiveness follow-up — 2026-12-20

The periodic notification and reminder timers previously accessed the shared SQLite database synchronously from Qt's GUI thread. Because database transactions are serialized by a shared lock, a backup/restore or other DB operation could make those timer callbacks wait while the GUI event loop was blocked. The mic and Neural Orb therefore could stop responding even though their click handlers remained connected.

The timer-driven reads, reminder claiming/notification persistence, notification-history reads, unread-count refresh and toast-dismiss persistence now run through the existing `FunctionWorker` service. UI widgets are updated only by the worker completion signals on the GUI thread. Windows OS toast delivery remains enabled and is dispatched from the UI thread after the local notification has been persisted.

Regression tests cover background dispatch, no database access from the periodic GUI timer callbacks, a sustained Qt heartbeat while a worker is blocked, and 25 repeated microphone start/stop cycles. This is a concrete source correction for a credible stall path, but it does not replace the requested long-duration HP Victus reproduction and acceptance.
