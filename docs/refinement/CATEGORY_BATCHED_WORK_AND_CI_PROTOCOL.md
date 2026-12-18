# VICE AI — Category-Batched Implementation & CI Operating Protocol

**Effective from:** 2026-12-19
**Applies to:** feature/vice-complete-refinement only. Do not merge, rebase, cherry-pick, or modify main unless separately authorized.

## 1. Core working rule

Work through the 118-item refinement catalogue category by category. It contains 11 implementation categories and 118 unique top-level IDs. Recorded status is not proof that every item remains an open defect: reconcile each ID against current source, tests, prior commits, and acceptance evidence before changing it.

**Default commit unit: one complete category per commit.** Inspect and implement all compatible corrections in that category together, add/update the category's regression tests, update its status/evidence, and commit once. Do not create one commit per small correction merely to make progress visible.

Split a category only when a correction is a prerequisite for another category; two changes cannot safely share a commit; an urgent high-severity defect needs an isolated fix; or the category is too large to validate safely as one coherent change. Document the reason. Do not combine unrelated categories just to reduce CI time.

## 2. Required category workflow

1. Read the complete category specification, relevant master-document decisions, latest audit, and current tracker entries.
2. Reconcile every category ID against the current branch. Classify it as already implemented, partially implemented, confirmed defect, not implemented, superseded/duplicate, or awaiting hardware/operational acceptance. Record source/test/commit evidence.
3. Read each complete target implementation file, its callers/dependencies, and existing tests before editing.
4. Group related fixes and identify cross-category dependencies before changing code.
5. Implement all compatible corrections for the category without rewriting working architecture or weakening existing behavior.
6. Add/update regression tests for every changed behavior. Preserve sensitive-only, risk-based approvals.
7. Run focused tests for changed modules, then the relevant category/subsystem suite. Use fast static/syntax checks as appropriate.
8. Review the complete diff for scope, security, privacy, compatibility, and accidental unrelated edits.
9. Commit the category once with a descriptive category-level commit message.
10. Update the category file, complete refinement tracker, and master working document with exact commit/test evidence and remaining acceptance work.
11. Run comprehensive CI at planned milestones, not after each tiny edit. Never label a targeted check as full validation.

## 3. CI tiers

### Tier 1 — Fast push validation
Run on pushes to feature/vice-complete-refinement and relevant pull requests. Provide quick feedback using Python syntax/compile checks, focused tests selected for changed source areas where reliable, critical safety/approval-policy and cancellation regressions, and a small stable smoke set. Keep dependency caching. Avoid reinstalling heavyweight optional voice/desktop/model dependencies unless changed tests require them. Do not download models or access live user data/audio.

### Tier 2 — Full validation
Preserve the existing comprehensive validation: Linux and Windows Python matrix, Windows security/native compatibility tests, dependency audits/SBOM, Android build/unit tests, clean-install/package smoke and artifact generation. Trigger on pull requests to protected/release targets and manually via workflow_dispatch; it must remain runnable on the active refinement branch. A newer PR commit may cancel an obsolete PR run, but independent manual release runs must not cancel one another.

### Tier 3 — Release acceptance
Before declaring a release candidate complete, run Tier 2 against the exact final source SHA and verify every job, test count, package artifact, checksum, and manifest identity. Physical HP Victus/Android acceptance must be separately recorded and must never be inferred from CI.

## 4. Trigger and documentation rules

- Documentation-only edits may skip code tests, but workflow files, dependency manifests, release manifests, generated inventories, and executable documentation tooling must still trigger appropriate checks.
- Do not use a blanket Markdown ignore rule if it hides executable docs, machine-checked CI instructions, release checklists, or generated manifests. Keep documentation validation separate where practical.
- Keep concurrency cancellation for superseded push/PR validation. Use distinct concurrency groups for independent manual release runs.
- Preserve read-only repository permissions for validation jobs unless a narrowly scoped publishing job demonstrably requires more.
- Keep the full suite; do not remove tests, reduce platform coverage permanently, or equate fast checks with full validation.

## 5. Safety and project invariants

- Preserve existing architecture and working functionality; no rebuild/rewrite.
- Ordinary explicitly requested window controls and routine local operations do not require redundant approval.
- Approval is required for genuinely sensitive, destructive, privacy/security-impacting, privileged, externally consequential, or ambiguous actions. Do not turn approval into confirmation for every ordinary action.
- No automatic replay of uncertain side effects.
- No model downloads/replacements, live audio capture, user DB/config mutation, or privacy-setting changes without explicit authorization.
- Do not merge branches or update main as part of this workflow.
- Report hardware acceptance separately from source/CI validation.

## 6. Status vocabulary

Use explicit labels: Recorded/unreconciled; Already implemented (evidence); Confirmed defect; Partially implemented; Implemented — targeted tests passed; Implemented — full CI passed; Hardware acceptance pending; Blocked/dependency; or Superseded/duplicate.

The 118 count is the catalogue size, not a remaining-defect count. Never claim that 110 recorded items are 110 confirmed defects.

## 7. Current handoff checkpoint (2026-12-19)

- Active branch: feature/vice-complete-refinement.
- Run #2130 passed 13/13 jobs on exact source/test SHA fe6a88205ed650358955ef4335b48532bb3732d9. This includes Linux/Windows Python 3.11–3.14 matrices, Windows 3.14 core compatibility, dependency audits/SBOM, Android build, and Windows clean-install/package smoke.
- VOICE-010 stale temporary-audio cleanup and unsupported-Qwen-language fallback are validated by Run #2130. Hardware voice acceptance remains pending.
- Current Category 05 batch candidate is based on 7a2fd617c2674bf61733f2d21324e61676fea70c; check the live branch HEAD and exact commit before every new change.
- CI tier split is implemented. Fast workflow Run #1 passed 135 targeted tests on SHA b75da8023bed63810d71dbd73cad29312aaaa18f. Category 04 source commit 6a36942fe1c1d2a5b93bc6ca4517fd729fe66f01 passed fast workflow Run #4 with 222 tests on workflow/source tree SHA 6e0d8bf1a1d4937dcbe12d22eaa80b0c9af4adf1. Comprehensive baseline Run #2130 passed 13/13 jobs on SHA fe6a88205ed650358955ef4335b48532bb3732d9; the full workflow remains available via PR/manual dispatch. Category 04 is fast-CI validated. Category 05 source/test batch is now committed as one category unit; its fast workflow is pending. The batch adds typed answer/clarification outcomes, aligns the planner with sensitive-only approvals, preserves verified-reference provenance through UI/voice checks, and distinguishes verified postconditions from accepted-but-unverified keyboard/browser side effects. Do not claim Category 05 validated until the exact-HEAD fast run passes. The 118-item catalogue remains 11 categories; use the category files under docs/refinement/problems/.
- Select the next category from the documented priority/dependency order after reconciling current source and existing commits. Do not assume the first numbered category is automatically the next open work.
Category 05 is now in a single implementation batch. The new ACT-002 work adds tuple-compatible typed RequestOutcome metadata at the broker/UI boundary and deterministic Chat/Voice status handling; fast validation is pending.

Release-manifest synchronization remains a release gate; category-level source commits do not claim the checked-in manifest is current. Regenerate/verify the manifest at the package/release milestone after the full source set is settled.

Category 04 received a narrow follow-up after the expanded Category 05 fast suite found a capability-answer omission: the current Emergency Stop state is now surfaced concisely without raw runtime diagnostics. This follow-up is included in the next exact fast-CI run; keep Category 04's final closeout pending until it passes.
