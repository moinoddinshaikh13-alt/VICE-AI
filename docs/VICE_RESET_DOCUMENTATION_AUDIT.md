# VICE RESET — Documentation Inventory and Governance Audit

**Audit status:** Initial inventory and conflict analysis; technical/document reconciliation is still in progress.  
**Audit date:** 22 December 2026  
**Repository:** `moinoddinshaikh13-alt/VICE-AI`  
**Audited branch:** `vice-reset`  
**Branch HEAD at inventory:** `7130f6e9af2b79b11dad95ee52db2fd324ac5558`  
**Parent code commit:** `804abebed7ddb362f9392565a7ecd2acd352818d`  
**Scope:** Documentation inventory, competing project plans, cross-chat continuity and the relationship between documentation and the actual source tree. This is not a source-code change or a claim that Phase 1 is complete.

## 1. Verified repository snapshot

The recursive Git tree for `vice-reset` reports:

- 518 tracked file blobs.
- 114 Python modules under `vice/`.
- 172 Python test files under `tests/`.
- 136 tracked Markdown/YAML files (including historical records, CI workflows and test reports).
- Canonical desktop launch path: `launch_vice.py → vice.supplied_ui.main.main() → ViceMainWindow`.
- `main.py` defaults to the supplied UI; `--pyside6-legacy` selects the previous PySide6 workspace and `--legacy-tk` selects the retired Tk interface for troubleshooting.
- PR #28 is open and draft, with `vice-reset` as its head and `feature/vice-complete-refinement` as its base. No merge is authorized by this audit.

The latest branch workflow surfaced in the GitHub branch-run listing is Fast Validation #492. It passed both jobs on code commit `804abebed7ddb362f9392565a7ecd2acd352818d`. Current HEAD `7130f6e9af2b79b11dad95ee52db2fd324ac5558` is one documentation-only commit ahead of that code commit; the only changed path is this master plan file, not application source. This is evidence for the tested code commit, not a new comprehensive Tier 2 result or physical-device acceptance.

## 2. Recommended authority model for VICE RESET

The following is the proposed authority order for the isolated `vice-reset` workstream. It does not retroactively change the source branch's historical records.

1. **`docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md` — VICE RESET master control.** Product direction, non-negotiable engineering rules, phase order, current phase status, durable decisions and the latest continuation checkpoint. It is the only master plan future VICE RESET chats should follow.
2. **`docs/VICE_RESET_PHASE0_PHASE1_ARCHITECTURE_AUDIT.md` — technical audit record.** Detailed source-path findings, evidence, limitations, test mapping and Phase 1 exit criteria. It does not independently set project priorities.
3. **`docs/VICE_RESET_TASK_TRACKER.md` — current reset task-status authority, created 22 December 2026.** It contains task IDs, status, dependencies, evidence and next actions. Do not treat the inherited refinement tracker as the current reset-branch status.
4. **`docs/VICE_RESET_DECISION_REGISTER.md` — current durable product/architecture/security decision register.** Record decision, date, rationale, consequences and which earlier proposal it supersedes.
5. **Source code, tests, workflow definitions and exact branch/commit evidence.** These determine what is actually implemented and validated. Documentation never overrides the executable source.
6. **Reference and historical documents.** Preserve their requirements and evidence, but they must not compete with the master control or reset tracker.

A separate handoff document is not required if the master control document has one clearly marked, frequently updated current-session checkpoint. This avoids creating another competing source of truth.

## 3. Initial document classification

### 3.1 VICE RESET control documents

| File | Proposed role | Required treatment |
|---|---|---|
| `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md` | Canonical reset master | Retain; reconcile stale checkpoints and add the approved hybrid/BYOK decision after audit review |
| `docs/VICE_RESET_PHASE0_PHASE1_ARCHITECTURE_AUDIT.md` | Phase 0/1 audit evidence | Retain; update all status references to the verified current HEAD and continue open exit criteria |
| This document | Documentation inventory and governance audit | Retain until reconciliation and classification are complete |

### 3.2 Inherited refinement workstream records

| File/group | Proposed role | Required treatment |
|---|---|---|
| `docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md` | Historical source-branch charter and requirements | Preserve; mark as source-branch reference for reset work after its useful decisions are mapped |
| `VICE_COMPLETE_REFINEMENT_TRACKER.md` | Inherited 118-item refinement tracker | Preserve its IDs, requirements and evidence; do not use its old branch/HEAD status as reset-branch status |
| `docs/refinement/problems/00-PROBLEM-CATALOGUE.md` and category files | Detailed requirements/problem specifications | Preserve as reference inputs; reconcile each applicable ID against reset source and tests before creating reset tasks |
| `docs/refinement/audits/*` | Historical security, data-flow and architecture evidence | Preserve; carry forward findings only after checking current reset source |
| `docs/refinement/research/*` | Research and reference-project comparisons | Preserve as research references; not execution plans |
| `docs/refinement/CATEGORY_BATCHED_WORK_AND_CI_PROTOCOL.md` | Old refinement-branch CI operating protocol | Preserve as historical; it explicitly applies to `feature/vice-complete-refinement`, not automatically to `vice-reset` |

### 3.3 Older roadmap and checklist documents

The following contain older branch names, phase numbering, release snapshots or implementation checkpoints. Preserve them as historical/reference material; do not use them to decide current reset work:

- `docs/VICE_MASTER.md`
- `docs/VICE_MASTER_ROADMAP.md`
- `docs/VICE_PHASE1_8_MASTER_EXECUTION.md`
- `docs/VICE_TASKS.md`
- `docs/PHASE_ROADMAP.md`
- `docs/PHASE_ROADMAP_0.56.0.md`
- `docs/PHASE1_8_DETAILED_IMPLEMENTATION_PLAN_2026-12-06.md`
- `docs/PHASE1_TEST_READINESS.md`
- `docs/PHASE2_3_STATUS.md`
- `docs/PHASE2_3_ACCEPTANCE.md`
- `docs/PHASE4_3_SCHEDULING.md`
- `docs/PHASE4_6_COMPLETION_PLAN.md`
- `docs/PHASE4_STATUS.md`
- `docs/VICE_COMPLETE_RELIABILITY_CHECKLIST.md`
- `VICE_10_TASK_IMPLEMENTATION_TRACKER.md`

The 10-task tracker already explicitly calls itself a historical requirements reference. The other documents need clear superseded/reference labels and links only after their relevant information has been reconciled. Do not bulk-move or bulk-edit them.

### 3.4 User-facing, technical reference and evidence records

- `README.md` and `CURRENT_STATE.md`: user-facing/project overview snapshots. Their current branch and validation claims are stale for VICE RESET and must eventually be updated or clearly labelled as the inherited refinement snapshot.
- Voice, ASR, security, threat-model, packaging, troubleshooting and architecture documents: retain as technical references; check their scope and date before treating their claims as current.
- `docs/VICE_CONVERSATION_EVALUATION_PROTOCOL.md`, `docs/VICE_TTS_TECHNOLOGY_RESEARCH_2026-12-21.md` and `docs/CONVERSATION_STREAM_REVERSE_ENGINEERING.md`: retain as focused evaluation/research records, not master roadmaps.
- `docs/archive/*` and `docs/TEST_RESULTS_*.md`: historical evidence; never use their old results as current validation.
- `validation-milestones/*`: immutable milestone/evidence records. Do not rewrite historical run outcomes to make them look current.
- `.github/workflows/*`: executable CI policy, not project roadmaps. Their triggers and branch filters must be checked directly.

## 4. Confirmed documentation conflicts and defects

1. **Competing session-start instructions.** The reset master says it is mandatory for VICE RESET, while the inherited refinement master and refinement tracker also say they are mandatory and direct readers to the old refinement branch.
2. **Branch/HEAD drift.** `README.md`, `CURRENT_STATE.md`, `docs/VICE_MASTER_ROADMAP.md`, `docs/PHASE1_TEST_READINESS.md` and multiple inherited trackers describe `feature/vice-complete-refinement`, `vice-v1-latest-ui-upload` or still older branches. They do not describe the active reset branch.
3. **Conflicting phase structures.** The repository contains the reset roadmap (Phases 0–11), the older Phase 1–8 map, a 10-phase roadmap, and an older Phase 1–6 roadmap. Future reset chats must follow only the reset master phase order; the other maps are requirement/history references until reconciled.
4. **Conflicting cloud policy.** The inherited product blueprint explicitly rejects paid AI APIs and cloud-first workers. The user's 22 December 2026 decision now authorizes a **hybrid intelligence architecture with user-supplied API keys**. That explicit decision supersedes the older blanket rejection, but does not authorize silent cloud disclosure, mandatory payment, or bypassing local privacy controls.
5. **Model-setting drift.** The README's requirements section still mentions `qwen3:4b` as the configured default, while the reset branch's `config.example.json` and config migration select `qwen3:4b-instruct-2507-q4_K_M`. The older Phase 2 status also predates the reset model decision.
6. **Broken path reference.** `docs/VICE_MASTER.md` links to `docs/VICE_CURRENT_STATE.md`, but the tracked current-state file is root-level `CURRENT_STATE.md`.
7. **Status/evidence drift.** Some documents call a branch or phase current using older commits and CI runs. A green run must always be tied to its exact tested SHA; documentation-only commits must be distinguished from code-bearing commits.
8. **Tracker authority was initially unresolved.** This was superseded on 22 December 2026 when `docs/VICE_RESET_TASK_TRACKER.md` and `docs/VICE_RESET_DECISION_REGISTER.md` were created. The inherited refinement tracker remains reference-only; it is not the reset branch's live tracker.

## 5. Model/provider audit implications discovered in source

The current active model implementation is local-only:

- `vice/ai.py::OllamaClient` validates an exact loopback HTTP endpoint and implements Ollama chat, streaming, JSON and local vision requests.
- `vice/supplied_ui/vice_backend.py::OllamaManager` wraps that client and `vice/model_router.py` selects among installed local models for Quick/Auto/Think. This is not a provider-independent router.
- The normal supplied desktop UI uses the manager through the shared `WindowsActionBroker` conversation route.
- Structured task planning calls the injected client's JSON interface. Conversation summarization and optional semantic memory ranking also call that interface.
- The document workspace creates an `OllamaManager` and sends approved document text to the configured local model.
- The authenticated Android companion `/v1/chat` route creates its own local `OllamaClient`, maintains per-device chat history and uses the local model; it is chat-only and does not invoke desktop actions.
- The older diagnostic PySide6 workspace creates its own direct `OllamaClient`; the explicit legacy Tk path in `main.py` also has a direct local client.
- `BrowserWorkflowPlanner` is a separate planner using an injected client; no active callsite from the supplied UI/backend was demonstrated in this pass. Do not assume it is part of normal chat or delete it without a full caller check.
- The browser workspace itself can access public websites through a separate Playwright path guarded by a loopback pinned proxy, public-IP validation and a domain allowlist. That does not make web search available to normal Chat/Voice turns.

The existing `vice/key_store.py` protects VICE's local 32-byte master key with Windows DPAPI. It is not an API-key vault and must not be described or reused as one without a separate credential-storage design. No cloud provider adapter or API-key setting was found in the inspected active model/config path.

The provider abstraction audit must include chat, streaming, structured JSON/tool proposals, cancellation, usage/latency metadata, model capability discovery, document input, summary generation, memory ranking, Android chat and explicitly retained legacy UI paths. Sensitive data must not be sent to cloud models merely because a cloud provider is configured.

## 6. Governance rules proposed for future VICE RESET chats

1. Start with `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md`, then this documentation audit, then the current Phase 1 audit and the exact source files for the next task.
2. Verify `vice-reset` HEAD and latest CI on every session. Never rely on the SHAs or run numbers in historical docs without rechecking.
3. The reset master is the only roadmap/phase authority. `docs/VICE_RESET_TASK_TRACKER.md` is the only live task-status authority.
4. Every other plan must be classified as authoritative for a narrow technical topic, reference-only, superseded or archived. It must not independently change phase order.
5. Preserve historical evidence. Do not delete or move documents until their unique requirements, findings and evidence have been mapped.
6. A superseded document should carry a short notice naming its replacement and the date/commit of the classification. Do not rewrite historical implementation notes as if they were written for the reset branch.
7. Record material product/security/architecture decisions once in the reset decision register and link them from the master. New user decisions supersede earlier proposals only within the exact scope of the new decision.
8. A new chat must read the master and current handoff/checkpoint before resuming. A handoff must state branch, HEAD, phase, completed work, exact CI evidence, unresolved blockers and one next action.
9. Do not mark source implementation, CI validation, hardware acceptance or security review as interchangeable states.
10. Keep documentation updates coherent and bounded; do not create another parallel master plan or another redundant tracker.

## 7. Remaining audit work

This inventory is not the final Phase 1 closeout. The following work remains:

- Complete the repository-wide source/reference graph, including dynamic imports, plugin/worker registrations and alternate launch/packaging paths. Remote targeted source inspection is useful but is not equivalent to a local static call graph.
- Complete the configuration-key-to-runtime-consumer and dependency-to-feature matrices.
- Map all active text, voice, task-planning, browser, document, memory, Android and legacy paths to their tests and failure/cancellation behavior.
- Reconcile all reset phase status claims against current source, tests and exact CI evidence.
- Finish the document-by-document classification of the remaining technical references and historical records.
- Continue reconciling inherited task IDs and evidence into the existing reset tracker and decision register; do not create parallel trackers.
- Update the reset master and user-facing README/current-state references after the inventory and phase audit have been reviewed.
- Keep Phase 1 OPEN until its own source-level exit criteria are satisfied.

## 8. Explicit non-actions

At this audit checkpoint:

- No application source code was changed.
- No model was downloaded or switched.
- No API key was collected or stored.
- No dependencies were installed.
- No database, credential, permission or user data was changed.
- No branch was merged, rebased or force-pushed.
- No physical HP Victus or Poco acceptance is claimed.


## 2026-12-22 — Reset governance artifacts created

The following reset-specific documents are now the current working controls and are linked from `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md`:

- `docs/VICE_RESET_SOURCE_DEPENDENCY_GRAPH.md` — runtime paths, module/import scan, selected test mapping and package-manifest evidence.
- `docs/VICE_RESET_CONFIGURATION_AND_DEPENDENCY_AUDIT.md` — configuration architecture, 48 example keys, dependency parity and release manifest.
- `docs/VICE_RESET_TASK_TRACKER.md` — phase and task statuses with exit criteria.
- `docs/VICE_RESET_DECISION_REGISTER.md` — accepted, approved-not-implemented and open architecture decisions.

Historical trackers and prior branch plans remain preserved. They are not current reset status authorities. Unique requirements and evidence must be reconciled into the existing reset tracker before any historical file is retired or marked superseded.

## Current unresolved governance / audit gaps

- The full AST-level dependency graph is not complete. Relative imports, dynamic import targets, process worker protocols and Qt signal/call edges remain open.
- The configuration example is not an exhaustive runtime-key registry; dynamically created and UI-written keys still need a complete map.
- At the initial inventory snapshot, 128 tracked paths were not represented in the 391 listed entries. The later 526-path AST snapshot found 134 unlisted paths; adding the committed `uv.lock` increased the current difference to 135. The manifest remains an older release snapshot and the package builder generates a fresh archive manifest. Regenerate through the package builder, not by hand.
- Test modules have been mapped for representative execution paths, but the complete workflow-to-test matrix and current CI results are not established by this documentation-only batch.
- Windows package smoke, ACL checks and user-device acceptance remain external validation requirements.

No historical document was deleted or bulk-moved.


## 2026-12-22 — Governance reconciliation

A file-by-file catalogue of the 121 documentation files present at the inventory snapshot is now available at `docs/VICE_RESET_DOCUMENTATION_CATALOGUE.md`. It classifies reset controls, narrow technical references, inherited requirements/research/audits and historical test evidence. The catalogue is linked from the reset master. Root-level `README.md` and `CURRENT_STATE.md` now explicitly state that their status snapshots describe the inherited refinement branch, not `vice-reset`. The inherited `VICE_COMPLETE_REFINEMENT_TRACKER.md` and `docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md` also now carry explicit scope notices identifying them as refinement-branch references, so their old mandatory-start instructions do not compete with the reset master.

The earlier inventory text above is preserved as a record of what was proposed at that checkpoint. The reset-specific tracker and decision register have since been created and are now authoritative for current task and decision status. Phase 1 remains open in the tracker; the existence of the governance files does not close the technical audit. The master plan and tracker are the current continuation references. The 48-key configuration example is still only a sample/default registry, not a complete runtime-key inventory.
