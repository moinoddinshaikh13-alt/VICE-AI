# VICE RESET — Complete Documentation Catalogue

**Branch snapshot:** `vice-reset` at `044a9877ecaff1c8667c8b694b0c1f293e697757` (later commits may supersede this snapshot).  
**Inventory:** 121 tracked files under `docs/`.  
**Purpose:** file-by-file authority and preservation classification; this catalogue does not rewrite historical evidence.

## Authority rules

- Current reset control files are the only sources of current phase/task/decision status.
- Historical plans, reports and audits remain preserved. Their old branch names, issue statuses and CI claims are not current reset status.
- Technical references remain useful within their subject, but executable source, tests and exact-SHA CI determine implementation and validation.
- Classification is by path/title and the existing documentation inventory. It is not a claim that every sentence in every historical file has been re-audited against current source. Do not delete or retire a file until unique requirements and evidence are reconciled.

## File-by-file classification

### Android build reference

Narrow technical instructions; current Gradle workflow is executable validation authority.

- `docs/ANDROID_BUILD.md`

### Voice/ASR technical reference

Narrow technical documentation; verify settings and runtime against current source.

- `docs/ASR_ARCHITECTURE.md`
- `docs/VOICE_RECOGNITION.md`
- `docs/VOICE_SETTINGS.md`

### Conversation technical research

Reference-only analysis; not current implementation status.

- `docs/CONVERSATION_STREAM_REVERSE_ENGINEERING.md`

### Historical/narrow audit reference

Revalidate findings against current code, dependencies and exact CI before asserting current status.

- `docs/DEPENDENCY_SECURITY_0.72.0.md`
- `docs/PROJECT_RELIABILITY_AUDIT.md`
- `docs/SECURITY_AUDIT.md`

### Desktop UI technical/reference

Implementation history or feature inventory; current source and tests are authoritative.

- `docs/NEURAL_ORB_INTEGRATION.md`
- `docs/NEW_UI_REPLACEMENT_FEATURE_INVENTORY.md`
- `docs/PYSIDE6_UI_MIGRATION.md`

### Superseded roadmap/reference

Preserve unique requirements; reset master controls current phase order and status.

- `docs/PHASE1_8_DETAILED_IMPLEMENTATION_PLAN_2026-12-06.md`
- `docs/PHASE1_TEST_READINESS.md`
- `docs/PHASE2_3_ACCEPTANCE.md`
- `docs/PHASE2_3_STATUS.md`
- `docs/PHASE4_3_SCHEDULING.md`
- `docs/PHASE4_6_COMPLETION_PLAN.md`
- `docs/PHASE4_STATUS.md`
- `docs/PHASE_ROADMAP.md`
- `docs/PHASE_ROADMAP_0.56.0.md`
- `docs/THREAT_MODEL_PHASE6.md`
- `docs/VICE_MASTER_ROADMAP.md`
- `docs/VICE_PHASE1_8_MASTER_EXECUTION.md`
- `docs/VICE_TASKS.md`

### Packaging technical reference

Use package_release.py and current CI artifacts as executable evidence.

- `docs/RELEASE_PACKAGING.md`

### Testing guidance

Technical reference; workflow definitions and current CI runs take precedence.

- `docs/TESTING.md`

### Historical test evidence

Version-specific historical result; not current validation.

- `docs/TEST_RESULTS_0.55.0.md`
- `docs/TEST_RESULTS_0.56.0.md`
- `docs/TEST_RESULTS_0.57.0.md`
- `docs/TEST_RESULTS_0.58.0.md`
- `docs/TEST_RESULTS_0.59.0.md`
- `docs/TEST_RESULTS_0.60.0.md`
- `docs/TEST_RESULTS_0.61.0.md`
- `docs/TEST_RESULTS_0.62.0.md`
- `docs/TEST_RESULTS_0.63.0.md`
- `docs/TEST_RESULTS_0.64.0.md`
- `docs/TEST_RESULTS_0.65.0.md`
- `docs/TEST_RESULTS_0.66.0.md`
- `docs/TEST_RESULTS_0.67.0.md`
- `docs/TEST_RESULTS_0.68.0.md`
- `docs/TEST_RESULTS_0.69.0.md`
- `docs/TEST_RESULTS_0.70.0.md`
- `docs/TEST_RESULTS_0.71.0.md`
- `docs/TEST_RESULTS_0.72.0.md`
- `docs/TEST_RESULTS_0.73.0.md`
- `docs/TEST_RESULTS_0.74.0.md`
- `docs/TEST_RESULTS_0.75.0.md`
- `docs/TEST_RESULTS_0.76.0.md`
- `docs/TEST_RESULTS_0.77.0.md`
- `docs/TEST_RESULTS_0.78.0.md`
- `docs/TEST_RESULTS_0.78.1.md`
- `docs/TEST_RESULTS_0.85.0.dev0.md`
- `docs/refinement/test-reports/2026-12-17-previous-test-findings.md`

### User troubleshooting reference

Retain; verify individual steps against current release before publishing.

- `docs/TROUBLESHOOTING.md`

### Historical user issue register

Reconcile open unique issues into reset tracker; do not rely on historical status.

- `docs/USER_REPORTED_BUG_REGISTER_2026-12-06.md`

### Release history

Historical release/change record; preserve.

- `docs/VICE_CHANGELOG.md`

### Inherited reliability checklist

Requirements reference; reconcile unique items into reset tracker.

- `docs/VICE_COMPLETE_RELIABILITY_CHECKLIST.md`

### Evaluation protocol

Use for Phase 2 local model evaluation; exact device results still required.

- `docs/VICE_CONVERSATION_EVALUATION_PROTOCOL.md`

### User-provided behaviour reference

Preserve as conversation behaviour input; not a source of implementation truth.

- `docs/VICE_CONVERSATION_LAYER_PROMPT_REFERENCE.md`

### Technical/project reference

Retain as a narrow reference; reset master/tracker govern current work.

- `docs/VICE_MASTER.md`
- `docs/refinement/CATEGORY10_HARDWARE_ACCEPTANCE_CHECKLIST.md`

### Reset control/evidence

Current VICE RESET authority or technical audit; update with exact branch/commit evidence.

- `docs/VICE_RESET_CONFIGURATION_AND_DEPENDENCY_AUDIT.md`
- `docs/VICE_RESET_DECISION_REGISTER.md`
- `docs/VICE_RESET_DOCUMENTATION_AUDIT.md`
- `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md`
- `docs/VICE_RESET_PHASE0_PHASE1_ARCHITECTURE_AUDIT.md`
- `docs/VICE_RESET_SOURCE_DEPENDENCY_GRAPH.md`
- `docs/VICE_RESET_TASK_TRACKER.md`

### Technology research

Candidate evaluation only; no production implementation implied.

- `docs/VICE_TTS_TECHNOLOGY_RESEARCH_2026-12-21.md`

### Archived historical evidence

Preserve as immutable historical material; not current implementation or security evidence.

- `docs/archive/SECURITY_AUDIT_0.55.0.md`
- `docs/archive/SECURITY_AUDIT_0.56.0.md`
- `docs/archive/SECURITY_AUDIT_0.57.0.md`
- `docs/archive/SECURITY_AUDIT_0.58.0.md`
- `docs/archive/SECURITY_AUDIT_0.59.0.md`
- `docs/archive/SECURITY_AUDIT_0.60.0.md`
- `docs/archive/SECURITY_AUDIT_0.61.0.md`
- `docs/archive/SECURITY_AUDIT_0.62.0.md`
- `docs/archive/SECURITY_AUDIT_0.63.0.md`
- `docs/archive/SECURITY_AUDIT_0.64.0.md`
- `docs/archive/SECURITY_AUDIT_0.65.0.md`
- `docs/archive/SECURITY_AUDIT_0.66.0.md`
- `docs/archive/SECURITY_AUDIT_0.67.0.md`
- `docs/archive/SECURITY_AUDIT_0.68.0.md`
- `docs/archive/SECURITY_AUDIT_0.69.0.md`
- `docs/archive/SECURITY_AUDIT_0.70.0.md`
- `docs/archive/SECURITY_AUDIT_0.71.0.md`
- `docs/archive/SECURITY_AUDIT_0.72.0.md`
- `docs/archive/SECURITY_AUDIT_0.73.0.md`
- `docs/archive/SECURITY_AUDIT_0.74.0.md`
- `docs/archive/SECURITY_AUDIT_0.75.0.md`
- `docs/archive/SECURITY_AUDIT_0.76.0.md`
- `docs/archive/SECURITY_AUDIT_0.77.0.md`
- `docs/archive/SECURITY_AUDIT_0.78.0.md`
- `docs/archive/SECURITY_AUDIT_0.78.1.md`
- `docs/archive/VICE_CURRENT_STATE_2026-12-16_SUPERSEDED.md`

### Historical workstream protocol

Applies to inherited refinement branch; not governing reset workflow.

- `docs/refinement/CATEGORY_BATCHED_WORK_AND_CI_PROTOCOL.md`

### Inherited product charter/reference

Preserve requirements; reset decisions supersede only explicitly conflicting scope.

- `docs/refinement/VICE_AI_FINAL_PRODUCT_AND_IMPLEMENTATION_BLUEPRINT.md`
- `docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md`

### Narrow feature design reference

Design history for live conversation; verify current implementation in source/tests.

- `docs/refinement/VICE_BALANCED_LIVE_MODE_DESIGN.md`

### Inherited audit evidence

Historical audit findings; revalidate against current reset source before treating as current.

- `docs/refinement/audits/2026-12-18-sqlcipher-key-lifecycle-audit-phase3.md`
- `docs/refinement/audits/2026-12-18-vice-complete-refinement-comprehensive-final-audit.md`
- `docs/refinement/audits/2026-12-18-windows-android-baseline-security-audit-phase1.md`
- `docs/refinement/audits/2026-12-18-windows-data-flow-storage-audit-phase2.md`
- `docs/refinement/audits/2026-12-20-android-notification-history-biometric-encryption.md`

### Inherited requirements catalogue

Requirement specifications from the previous refinement workstream; reconcile IDs into the reset tracker, do not use old status.

- `docs/refinement/problems/00-PROBLEM-CATALOGUE.md`
- `docs/refinement/problems/01-conversational-intelligence.md`
- `docs/refinement/problems/02-language-and-intent.md`
- `docs/refinement/problems/03-context-and-memory.md`
- `docs/refinement/problems/04-capability-awareness.md`
- `docs/refinement/problems/05-action-planning-and-safety.md`
- `docs/refinement/problems/06-windows-desktop-control.md`
- `docs/refinement/problems/07-voice-and-audio.md`
- `docs/refinement/problems/08-modes-and-workflows.md`
- `docs/refinement/problems/09-ui-and-notifications.md`
- `docs/refinement/problems/10-reliability-privacy-release.md`
- `docs/refinement/problems/11-desktop-ui-automation.md`
- `docs/refinement/problems/11-self-interface-control.md`

### Research reference

Comparative/design research; not an implementation status authority.

- `docs/refinement/research/2026-12-18-openultron-selective-review.md`
- `docs/refinement/research/2026-12-18-personal-agent-architecture-review.md`
- `docs/refinement/research/2026-12-18-reference-projects-current-vice-source-comparison.md`
- `docs/refinement/research/2026-12-18-roamies-selective-review.md`

- `docs/VICE_RESET_DOCUMENTATION_CATALOGUE.md` — this file; the catalogue itself is a current reset governance artifact.

## Reconciliation outcome

- All 121 tracked documentation files have an explicit category and treatment.
- Current status authority: `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md` and `docs/VICE_RESET_TASK_TRACKER.md`; durable decisions: `docs/VICE_RESET_DECISION_REGISTER.md`.
- Technical audit records: `docs/VICE_RESET_PHASE0_PHASE1_ARCHITECTURE_AUDIT.md`, `docs/VICE_RESET_SOURCE_DEPENDENCY_GRAPH.md`, and `docs/VICE_RESET_CONFIGURATION_AND_DEPENDENCY_AUDIT.md`.
- No historical file is deleted or bulk-moved by this catalogue.
- Stale README/current-state references outside `docs/` must be reconciled separately; they are not part of the 121-file documentation count.


**Catalogue self-entry:** This catalogue is intentionally listed in the reset control/evidence category even though the initial inventory snapshot contained 121 files before the catalogue was created. The current docs tree therefore contains one additional catalogue file.
