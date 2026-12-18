# Category 10 — Reliability, Privacy, Security and Release

**Status:** RECORDED / AUDIT REQUIRED  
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
