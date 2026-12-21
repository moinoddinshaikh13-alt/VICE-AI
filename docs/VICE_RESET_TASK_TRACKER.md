# VICE RESET — Phase and Task Tracker

**Authority:** `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md`  
**Branch:** `vice-reset`  
**Last repository checkpoint audited:** `b9836840cb6d1a2d714a016ef0f5f7d40a87462d` (latest recorded decision-register update; source/CI evidence remains tied to each exact run SHA)  
**Updated:** 22 December 2026

> This tracker is reset-specific. Historical trackers remain preserved as evidence and are not current status authority. A task is not complete without a commit plus the applicable test/CI/hardware evidence.

## Status definitions
- **OPEN:** not yet completed.
- **IN PROGRESS:** work has started; acceptance evidence incomplete.
- **BLOCKED:** cannot proceed until a named dependency or user/device action is resolved.
- **IMPLEMENTED — UNVERIFIED:** source exists but required validation is missing.
- **CI VALIDATED:** required CI passed for the exact relevant commit; hardware acceptance may remain.
- **ACCEPTED:** all stated acceptance criteria and required hardware/security checks passed.

## Phase summary

| Phase | Scope | Status | Exit condition |
|---|---|---|---|
| 0 | Baseline and branch isolation | CLOSED | Verified branch and baseline; no unapproved integration |
| 1 | Architecture, configuration, dependency, packaging, documentation and CI audit | IN PROGRESS | Complete dependency/config/runtime map, document governance, test/CI matrix, unresolved-risk register and reviewed acceptance checkpoint |
| 2 | Conversational intelligence and natural response | IN PROGRESS — acceptance open | Human-reviewed local model baseline, multilingual/hinglish accuracy and context/follow-up evaluation |
| 3 | Agent orchestration and tools | OPEN | Typed tool loop, policy enforcement, provenance, cancellation, verification and regression acceptance |
| 4 | Browser, research and PC automation | OPEN / partial inherited implementation | Integrated safe research and UI automation, end-to-end evidence and target-device acceptance |
| 5 | UI and interaction | OPEN / partial inherited implementation | UI regression and hardware acceptance |
| 6 | Security and privacy | OPEN — high priority | Threat model, data-flow/egress, key lifecycle, ACLs, deletion, recovery and security tests accepted |
| 7 | Hybrid intelligence and BYOK | ARCHITECTURE APPROVED; IMPLEMENTATION NOT STARTED | Provider-neutral adapters, local default, explicit BYOK, no silent spend/egress, secret vault and policy tests |
| 8–11 | Integration, validation, packaging and release | OPEN | Full regression, Windows/Android integration, reproducible release and user acceptance |

## Phase 1 task register

| ID | Task | Status | Evidence / next action |
|---|---|---|---|
| P1-01 | Verify branch and baseline | CI VALIDATED / baseline recorded | Branch isolation and PR #28 state rechecked; continue live head checks before writes |
| P1-02 | Trace default desktop launch and shared Chat/Voice path | CI VALIDATED | Default supplied UI, shared broker, output surfaces, local inference and action boundaries documented; fast full-suite validation passed |
| P1-03 | Inventory all 114 `vice/` modules | CI VALIDATED | AST parsed 300 Python files including all 114 VICE modules; 859 internal import edges; zero syntax errors and zero unresolved relative imports; Run #513 artifact |
| P1-04 | Trace Android, documents, browser and voice paths | CI VALIDATED | Separate Android, document, browser, ASR, wake-word, TTS and legacy paths mapped to tests; Android and Python path suites passed in Run #2187 |
| P1-05 | Build exact config key consumer/writer map | CI VALIDATED | 48 example keys mapped to static reads/writes and test references; 75 config-like keys observed including runtime-only state; 2 template keys have no active read (app_name unused; live_show_listening_indicator inert) |
| P1-06 | Audit dependency manifests and Python support | IN PROGRESS | Core manifests identical; optional extras/test specs reconciled and regression-tested; Pillow range fixed; uv updated to 0.13.4 after three advisories. Commit/check universal uv.lock and pass Linux/Windows dependency audit/SBOM in next comprehensive run |
| P1-07 | Audit package/release manifest | IN PROGRESS | 110 required package paths present; 134 tracked paths are absent from the older checked-in manifest snapshot. Package builder regenerates archive manifest; Windows package/installer smoke was skipped in Run #2187 and must pass in the next comprehensive run |
| P1-08 | Map runtime paths to tests and CI jobs | CI VALIDATED | 172 test modules / 1,900 AST test methods mapped to full unittest discovery; Fast Run #513 passed 1,901 tests plus Sherpa real-model smoke. Comprehensive Run #2187 platform suites passed; final package/dependency gate pending |
| P1-09 | Resolve relative imports, dynamic imports and worker/process edges | CI VALIDATED | AST: 859 internal edges, 0 unresolved relative imports, 56 dynamic/discovery sites and 32 process sites; Qwen JSONL worker, scheduler, UIA, app launch/discovery, setup, power, ACL and wireless boundaries classified |
| P1-10 | Classify docs and reconcile authority/stale references | CI VALIDATED | File-by-file catalogue for 121 docs; README, CURRENT_STATE, inherited tracker and charter scope notices added; no historical files deleted or bulk-moved |
| P1-11 | Create reset tracker and decision register | CI VALIDATED | This tracker and `docs/VICE_RESET_DECISION_REGISTER.md`; ADR-012 dependency parity accepted, ADR-013 lockfile workflow recorded |
| P1-12 | Final Phase 1 review and exit decision | IN PROGRESS | Await successful comprehensive dependency audit, committed universal uv.lock, Windows package/installer smoke and final exact-HEAD recheck |

## Cross-phase priority register

| ID | Priority | Work item | Status |
|---|---|---|---|
| SEC-01 | P0 | Complete security/privacy data-flow and egress audit | OPEN |
| SEC-02 | P0 | Establish API credential vault and BYOK threat model before cloud adapters | OPEN |
| SEC-03 | P0 | Verify deletion, backup, encryption, ACL and recovery behavior | OPEN |
| CONV-01 | P1 | Evaluate local model quality with target-device conversational baseline | IN PROGRESS |
| CONV-02 | P1 | Hinglish, ASR language routing and conversational context acceptance | OPEN |
| AGENT-01 | P1 | Preserve deterministic action broker, provenance and approval boundaries | OPEN |
| APP-01 | P1 | Application discovery and alias/ambiguity resolution regression | OPEN |
| VOICE-01 | P1 | Windows Core Audio endpoint recovery, wake-word and ASR acceptance | OPEN |
| UI-01 | P2 | Resolve known Qt worker shutdown warning and UI lifecycle issues | OPEN |
| AND-01 | P2 | Android companion compatibility and security integration audit | OPEN |

## Change log
- 2026-12-22: Created reset-specific task register; recorded Phase 1 audit evidence and explicit open gaps. No source code or runtime state changed.

- 2026-12-22: Reconciled master/documentation audit contradictions; corrected config example count to 48; confirmed reset tracker and decision register are current authorities. Phase 1 remains IN PROGRESS; no source validation or hardware acceptance was claimed.
- 2026-12-22: Completed the 300-file Python AST scan, configuration key read/write/test map, process/worker boundary map and 121-file documentation catalogue. Fast Validation #513 passed 1,901 tests and Sherpa real-model smoke. Comprehensive #2187 exposed three vulnerabilities in uv 0.10.0; the project/workflow pin is now 0.13.4. Phase 1 remains open pending universal lock commit, clean Linux/Windows dependency audit and package/installer smoke.

- 2026-12-22: Updated the reset master with the complete AST/config/process/test/documentation evidence. Phase 1 remains IN PROGRESS only for the universal lockfile commit, clean comprehensive dependency audit/SBOM and Windows package/installer smoke.
