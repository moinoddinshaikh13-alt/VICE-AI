# VICE RESET — Phase and Task Tracker

**Authority:** `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md`  
**Branch:** `vice-reset`  
**Last repository checkpoint audited:** `c57b21fcec83b018d98e5e636dd0368f18618f6c` (documentation-only reconciliation; source validation remains tied to the earlier exact code commits)  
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
| P1-01 | Verify branch and baseline | CI VALIDATED / baseline recorded | Continue to re-check live head before writes |
| P1-02 | Trace default desktop launch and shared Chat/Voice path | IMPLEMENTED — UNVERIFIED | First-pass graph in `docs/VICE_RESET_SOURCE_DEPENDENCY_GRAPH.md`; expand dynamic/relative edges |
| P1-03 | Inventory all 114 `vice/` modules | IMPLEMENTED — UNVERIFIED | All modules fetched/scanned; AST and relative import resolution outstanding |
| P1-04 | Trace Android, documents, browser and voice paths | IMPLEMENTED — UNVERIFIED | First-pass graph; complete call-site and network edge map outstanding |
| P1-05 | Build exact config key consumer/writer map | IN PROGRESS | `docs/VICE_RESET_CONFIGURATION_AND_DEPENDENCY_AUDIT.md`; 48 example keys grouped, exact consumers and dynamic keys outstanding |
| P1-06 | Audit dependency manifests and Python support | IN PROGRESS | Core parity observed; test-extra mismatch needs resolution; audit remaining manifests/lock |
| P1-07 | Audit package/release manifest | IN PROGRESS | 128 tracked files absent from checked-in manifest; regenerate only via controlled package build |
| P1-08 | Map runtime paths to tests and CI jobs | IN PROGRESS | Representative suites mapped; workflow definitions inspected; exact run-to-test evidence still outstanding |
| P1-09 | Resolve relative imports, dynamic imports and worker/process edges | OPEN | Use AST-level audit and worker target map |
| P1-10 | Classify docs and reconcile authority/stale references | IN PROGRESS | Existing documentation audit; preserve historical records; complete file-by-file classification |
| P1-11 | Create reset tracker and decision register | CI VALIDATED | This tracker and `docs/VICE_RESET_DECISION_REGISTER.md` |
| P1-12 | Final Phase 1 review and exit decision | OPEN | Cannot close until P1-02 through P1-10 have evidence and blockers are dispositioned |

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
