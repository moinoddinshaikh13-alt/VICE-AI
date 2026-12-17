# Category 10 — Reliability, Privacy, Security and Release

**Status:** RECORDED / AUDIT REQUIRED  
**Priority range:** P0–P2  
**Problem IDs:** REL-001…REL-011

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
