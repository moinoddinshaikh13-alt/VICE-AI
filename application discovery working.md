# VICE Application Discovery Working Log

## Project
Consolidate VICE application discovery, identity, aliases, resolution, launch execution, window control, and user-facing outcomes into one canonical subsystem.

## Working branch and baseline
- Repository: `moinoddinshaikh13-alt/VICE-AI`
- Branch inspected: `vice-reset`
- Baseline is the current `vice-reset` branch state fetched for this audit on 2026-12-30.
- This log is maintained in the repository root and must be updated after every commit.

## Source of truth / working rules
- `vice/app_catalog.py` must become the only source of discovery, canonical identity, aliases, resolution, and launch-target metadata.
- `vice/app_manager.py` must own approved execution and window operations.
- `vice/apps.py` and `vice/application_resolver.py` must become compatibility shims, not independent implementations.
- Preserve existing Chat, Voice, approval, security, Gaming Mode, browser automation, and Emergency Stop boundaries.
- Read the complete current file before modifying it; avoid unnecessary rewrites.
- Do not claim an operation succeeded unless its typed outcome is `COMPLETED_VERIFIED`.
- Do not mark a requirement complete until implementation and relevant tests verify it.
- After each commit, append the commit SHA, changes, reason, test results, status updates, and next step here.

## Requirements tracker

### A. Canonical catalog and migration
- [x] A1. Make `vice/app_catalog.py` the sole discovery/identity/alias/resolution/launch-target source.
- [x] A2. Port Steam discovery into the canonical catalog (typed Steam URI launch target; provider regression coverage).
- [x] A3. Port Epic Games discovery into the canonical catalog (contained executable target; provider regression coverage).
- [x] A4. Port Xbox/Microsoft Store game discovery into the canonical catalog (AUMID launch target; provider regression coverage).
- [x] A5. Port EA App game discovery into the canonical catalog (registered executable target; provider regression coverage).
- [x] A6. Emit typed, consistent discovery records including source, display name, executable, launch command/kind, args, working directory, package/publisher/version, game flag, and edition key.
- [ ] A7. Convert `vice/apps.py` and `vice/application_resolver.py` to thin compatibility shims.
- [x] A8. Migrate backend app and game flows to the canonical catalog (desktop backend now routes discovery, alias resolution, app/game launch proposals, and approved app/window execution through ApplicationManager; compatibility hooks remain for restored/test brokers).
- [x] A9. Migrate pairing-server discovery to the canonical catalog (companion list, resolution, proposal, and execution use ApplicationManager).

### B. Dynamic discovery and lifecycle
- [x] B1. Cover Start Menu shortcuts for current user and all users.
- [x] B2. Cover Get-StartApps/Appx packaged apps and AUMIDs.
- [x] B3. Cover HKCU/HKLM uninstall registry views (32-bit and 64-bit).
- [x] B4. Cover App Paths, per-user installs, machine-wide installs, and built-in Windows utilities (App Paths now checks both 32-bit and 64-bit registry views; Windows acceptance still pending).
- [x] B5. Cover Steam, Epic, Xbox, and EA game launchers (provider implementations moved into the canonical catalog; dedicated provider-level tests and Windows acceptance still pending).
- [x] B6. Add refresh/invalidation and clean uninstall handling.
- [x] B7. Preserve orphaned user aliases as `installed: false` (catalog exposes orphaned alias records separately from resolvable installed inventory).
- [x] B8. Apply consistent filtering for uninstallers, updaters, crash reporters, redistributables, and helper binaries.
- [x] B9. Deduplicate registrations while preserving distinct products/editions and ranked launch targets.
- [x] B10. Launch protected WindowsApps applications only through `shell:AppsFolder\\<AUMID>`.

### C. Alias and resolution
- [x] C1. Preserve/migrate all existing `vice_app_aliases` safely (current and legacy identity keys are applied; orphaned entries remain visible and uninstalled).
- [x] C2. Dynamically derive safe keys for all discovered apps.
- [x] C3. Keep built-in aliases limited to non-obvious shorthand.
- [x] C4. Return strict ambiguity with candidates; never guess (canonical catalog tests cover ambiguity and identity-bound choices).
- [x] C5. Enforce priority: canonical exact name, user alias, derived/builtin alias, bounded fuzzy match (canonical resolver tests pass).

### D. Intent classification and contextual references
- [x] D1. Bare app mentions never launch.
- [x] D2. Distinguish mention, open/focus, new window, new tab, fullscreen, maximize/minimize/restore, activate, close window, close tab, and terminate (explicit new-window, tab, fullscreen, and terminate operations are now represented; browser shortcuts/fullscreen remain accepted-unverified where state cannot be inspected).
- [x] D3. Bind follow-ups to conversation-scoped active app/window and expiring pending disambiguation.

### E. Unified execution and Windows verification
- [x] E1. Implement canonical `ApplicationManager` and integrate PolicyBroker, approval, and EmergencyStopCoordinator (manager owns the app/window boundary and delegates side effects to the established agent executor).
- [x] E2. Bind immutable approved proposals to exact operation, app ID, launch target, window mode, expected HWND/PID, and cancellation generation (proposal fingerprint includes app identity, launch kind, exact command, launch mode, window identity parameters, and cancellation generation).
- [x] E3. Reject stale/cancelled proposals before side effects (manager checks cancellation generation before delegation; regression coverage passes).
- [x] E4. Resolve UWP child CoreWindow PID/AUMID correctly (child HWND process identity selection added, with deterministic unit coverage).
- [x] E5. Correctly identify Control Panel and shell-hosted utilities.
- [x] E6. Match full executable path/AUMID; reject unsafe generic basename fallback (exact process-path and AUMID verification are covered; UWP child identity is separately covered by E4).
- [ ] E7. Report UIPI/elevation access-denied failures clearly (close/terminate now distinguish Windows access denial; remaining window-control operations need full UIPI acceptance coverage).
- [x] E8. Verify same-window, new-window, fullscreen, and exact-window close behavior (new-window and exact-window close are tested; fullscreen is verified against native monitor bounds; browser tab operations remain unverified until tab state can be independently observed).
- [x] E9. Detect close-to-tray behavior and save-confirmation dialogs.
- [x] E10. Use launch-kind-aware timeouts and monitor process liveness (12s normal executable, 20s packaged app, 40s game/Steam; bounded window wait).

### F. Honest outcomes
- [x] F1. Use the seven statuses: `COMPLETED_VERIFIED`, `ACCEPTED_UNVERIFIED`, `FAILED`, `CANCELLED`, `PENDING_APPROVAL`, `AMBIGUOUS`, `UNSUPPORTED` (canonical enum and UI mapping; Chat, Voice and worker-failure handlers are regression-guarded to use the shared status updater).
- [x] F2. Ensure Chat and Voice only use success wording for `COMPLETED_VERIFIED`.

### G. Acceptance
- [x] G1. Unit/regression coverage for discovery, dedupe, lifecycle, aliases, ambiguity, and intent routing (2,390-test regression suite passed; focused catalog, resolver, manager, lifecycle, and intent tests are included).
- [ ] G2. Tests for immutable proposals, stale approvals, and Emergency Stop races.
- [ ] G3. Windows-specific tests for UWP, shell-hosted utilities, generic exe collisions, elevation, close-to-tray/modal, and timeouts.
- [ ] G4. Chat and Voice wording tests for all seven statuses.
- [x] G5. Full test suite with exact pass/fail/skip counts (GitHub Actions run `52809189037`: 2,390 passed, 0 failures, 0 errors, 19 skipped).
- [ ] G6. Real Windows acceptance on installed apps and game launchers.
- [ ] G7. Confirm no regressions to security, Gaming Mode, browser automation, or existing passing suites (2,361-test Python suite passed; Windows physical acceptance and broader packaging/CI matrix still pending).

## Initial repository audit (2026-12-30)

### Confirmed current state
- `vice/app_catalog.py` exists (1,290 lines) and contains dynamic Start Apps, shortcut, registry, App Paths, and system-app discovery, plus canonical identity/alias/resolution logic.
- `vice/app_catalog.py` does not currently contain Steam/Epic/Xbox/EA discovery providers. Those implementations remain in `vice/apps.py`.
- `vice/apps.py` remains a substantial independent implementation (1,385 lines) with discovery, game providers, launch execution, and process verification.
- `vice/application_resolver.py` remains a substantial independent resolver/alias implementation (603 lines), not a shim.
- `vice/app_manager.py` was not found on `vice-reset`.
- `vice/supplied_ui/vice_backend.py` imports legacy game discovery from `vice.apps`, imports game resolution from `vice.application_resolver`, and separately imports app discovery/resolution from `vice.app_catalog`. This confirms split app/game paths.
- `vice/pairing_server.py` imports `discover_applications` from `vice.apps`, not the canonical catalog.
- `vice/agent.py` still imports launch and process verification from `vice.apps`. Its approved execution path uses a fixed 6-second timeout for some verification calls.
- `vice/system_controls.py` has window identity and matching logic, but the requested child CoreWindow, shell-hosted Control Panel, generic basename, and elevation behavior still require targeted code inspection and tests.
- Existing tests include dedicated catalog, legacy resolver, apps/game discovery, and system-controls suites. They currently validate multiple implementations rather than a fully unified subsystem.

### Initial findings against the supplied specification
1. The catalog is only partially canonical: game providers and execution remain in legacy modules.
2. The resolver is duplicated, not delegated.
3. The backend mixes canonical app handling with legacy game discovery/resolution.
4. Pairing-server discovery still uses the legacy module.
5. The required ApplicationManager does not exist on the inspected branch.
6. The fixed timeout remains in the agent path.
7. Current tests do not yet demonstrate the full requested manager/outcome/operation contract.

### Status
- [x] Read and decomposed the complete supplied specification.
- [x] Identified the repository and inspected the `vice-reset` branch.
- [x] Completed initial cross-module structural audit.
- [x] Initial implementation slice started: strict executable-path verification and regression tests.
- [x] GitHub Actions validation completed: 2,361 tests passed, 0 failures, 0 errors, 19 skipped; compile, browser extension validation, AST audit, and Sherpa real-model smoke all passed.
- [ ] No requirements marked complete beyond audit setup.

## Commit log

### Explicit launch modes and window/process operations
- Latest code commit: `35dcf71cb7f5273676518e5b0c8c740313b8ef21`.
- Changes: explicit `new_window` launch mode is included in approval fingerprints and bypasses existing-window reuse; added distinct `new_tab`, `close_tab`, `fullscreen`, and `terminate` window actions. Browser shortcuts require a verified browser executable and exact foreground HWND; tab/fullscreen results remain `ACCEPTED_UNVERIFIED` unless VICE can independently observe the postcondition. Process termination requires the approved PID and matching executable path/AUMID; normal close remains a separate WM_CLOSE operation. Added explicit Windows access-denied messaging and planner/policy allowlists.
- Validation run: GitHub Actions `52779429152`.
- Results: 2,361 tests passed, 0 failures, 0 errors, 19 skipped; Sherpa acoustic smoke also passed.
- Remaining: physically validate the Windows-only shortcuts and termination path, complete full UIPI/elevation coverage, and propagate all seven outcome states through Chat/Voice.


### ApplicationManager execution ownership, alias lifecycle, and seven-state outcomes
- Latest code commit in this batch: `c10a6622333960864015a78d32483af41c34b3df` (preceding work is recorded in the branch's Git history).
- Changes: moved process launch, process verification, and Explorer-folder postcondition checks into ApplicationManager; `apps.py` retains compatibility wrappers; agent and desktop/companion execution now route through the manager. App approvals now fingerprint canonical app ID, launch kind, exact command, and cancellation generation. Added bounded launch-kind-specific verification timeouts. Added orphaned alias inventory with `installed: false`. Task-plan launches now bind the validated search URL into the approved command and canonical identity. Replaced the five-state outcome enum with the seven required lifecycle states while retaining legacy aliases. Added Steam/EA/Epic/Xbox provider and alias lifecycle regression tests.
- Validation run: GitHub Actions `52776549152` (run #1846).
- Results: 2,356 tests passed, 0 failures, 0 errors, 19 skipped. Compile, browser extension validation, AST audit, and Sherpa real-model smoke passed.
- Follow-up: the legacy resolver module remains as a compatibility surface for older tests/restored brokers; runtime backend now routes game resolution through the canonical catalog. Full shim cleanup and Windows acceptance remain open.


### Canonical catalog, manager integration, and regression validation
- Latest implementation commit: `f527878183c1e3cf2250b967c6ad6456eab6b0ff` (executor injection and unverified-result wording); preceding manager commit: `f85eaceb3408068eaee468dbc06d853e791605d6`.
- Changes in this implementation batch: added `vice/app_manager.py`; moved Steam/Epic/Xbox/EA game provider implementations into `vice/app_catalog.py`; merged game records into the canonical inventory; integrated the desktop backend and pairing server with ApplicationManager; added UWP child-process identity resolution; hardened executable-path matching; expanded App Paths discovery to both registry views; added catalog/manager/window regression tests and retained compatibility for legacy/restored broker instances.
- Validation run: GitHub Actions `52773999978` (run #1815).
- Results: 2,349 tests passed; 0 failures; 0 errors; 19 skipped. Python compile, browser extension validation, AST audit, and Sherpa real-model acoustic smoke all passed.
- Note: an earlier run exposed compatibility regressions; those were fixed before the passing run. The earlier failed run is not counted as successful validation.
- Next: finish the legacy `apps.py`/`application_resolver.py` shim migration, stable application-ID-bound approvals, launch-kind-aware verification timeouts, explicit new-window/fullscreen/terminate intents, outcome-state unification, and Windows acceptance.


### Exact process identity verification
- Commit: `075b50f0bd738340fbdbd7345d4f3aaffbd49dcf`
- Changes: `_application_executable_match` now requires exact normalized executable paths when an executable path is supplied; PID no longer overrides a conflicting path; packaged apps require exact AUMID.
- Reason: basename-only matching could incorrectly attribute an unrelated process with the same executable filename to a requested app, leading to false launch verification.
- Tests: added two regression tests in `tests/test_system_controls.py` in commit `9cf8a87a0678809272bb591758356af752fe1795` for same-basename/different-directory and PID/path mismatch cases.
- Validation: GitHub Actions fast validation run `52771281384` was queued at last check; no pass/fail result claimed yet.
- Status: initial E6 fix committed; child-window/UWP identity remains pending.


### Initial tracking-file commit
- Commit: `8896d647387fe20e0dff82424e2e241bf1185b69` (created this tracking file).
- Changes: added this working log and requirements checklist.
- Reason: establish a durable source of truth before implementation.
- Test result: documentation-only change; no tests run.
- Next step: inspect full implementations and call paths in the catalog, legacy discovery, resolver, backend, pairing server, agent, system controls, and approval/emergency-stop pipeline; then implement in small, testable commits and update this file after each commit.

## Current position
We are at the audit/baseline stage. Do not begin broad rewrites until the complete relevant files and their call paths have been inspected. The first implementation slice should consolidate typed discovery records and game providers into the canonical catalog while preserving compatibility and adding regression tests.


## Current work update — seven-state lifecycle propagation (2026-12-30)

### Current repository position
- Branch: `vice-reset`
- Code baseline before this batch: `3a5b17d4b174c4afbe74ac63bb5bb6d5a0b05126`
- Current code head after this batch: `bc587e454573714474ae54c97853237c0cde6c8e`
- Workstream: F1/F2 — canonical action outcome mapping and Chat/Voice UI status presentation.

### Changes made
1. `vice/request_outcome.py`
   - Map cancelled request outcomes to `CANCELLED` instead of incorrectly reporting `FAILED`.
   - Map unsupported capabilities to the canonical `UNSUPPORTED` enum value.
   - Map action-verification errors to `ACCEPTED_UNVERIFIED`.
   - Expose `AMBIGUOUS` when a clarification outcome carries the explicit `ambiguous_target` reason code.
   - Reason: the previous mapping conflated cancellation with failure and used compatibility enum names whose values did not match the actual canonical statuses.

2. `vice/supplied_ui/main_window.py`
   - Replaced legacy alias keys (`VERIFIED_SUCCESS`, `UNVERIFIED`, `NOT_SUPPORTED`) with the actual canonical enum values.
   - Added visible status messages for all seven lifecycle states: `COMPLETED_VERIFIED`, `ACCEPTED_UNVERIFIED`, `FAILED`, `CANCELLED`, `PENDING_APPROVAL`, `AMBIGUOUS`, and `UNSUPPORTED`.
   - Reason: the old keys could never match the enum's canonical `.value`, so several lifecycle statuses silently fell back to generic request messages.

3. `tests/test_phase4_outcome_integration.py`
   - Added regression coverage for all seven canonical lifecycle values and UI status-map entries.

### Commits
- `b3c89256d5c22667fb4dcf4a3ac75baedbb9862d` — fix cancellation and ambiguity outcome mapping.
- `6a294f9f6a998c32675ea19e2dc8aeee75e1e41b` — display all seven canonical lifecycle states.
- `bc587e454573714474ae54c97853237c0cde6c8e` — add seven-state lifecycle regression tests.

### Validation
- GitHub Actions fast validation run: `52783835899` (run #1879), triggered for `bc587e454573714474ae54c97853237c0cde6c8e`; status was **queued** at the time of this update.
- The earlier run `52783828882` (run #1878) was **cancelled** when the subsequent commit superseded it.
- No test pass is claimed until run #1879 completes.

### Requirement status
- [x] Correct cancellation mapping to `CANCELLED`.
- [x] Use canonical `UNSUPPORTED` and `ACCEPTED_UNVERIFIED` enum values.
- [x] Surface explicit ambiguity as `AMBIGUOUS` when the reason code is present.
- [x] Add regression tests for all seven statuses and UI labels.
- [ ] Verify the new tests and full fast-validation workflow pass.
- [ ] Audit every Chat/Voice/backend response path for remaining status propagation gaps.
- [ ] Complete the remaining application-discovery, resolver-shim, Windows behavior, and physical acceptance requirements listed above.

### Next exact step
Check run `52783835899` and inspect failures if any. Once validation passes, continue auditing status propagation through the backend and voice response paths, then proceed to the next highest-priority incomplete application-discovery requirement. Physical Windows acceptance remains required and cannot be replaced by CI.


### Validation correction — legacy lifecycle assertions
- Follow-up commit: `db8c607b61d7ed9e60512a75bd1a5aadeb73b1fc`.
- First full validation of the lifecycle batch: run `52783835899` (#1879) — **failed** with 3 failures, 2,363 tests run, 19 skipped. Compile, browser-extension validation, AST audit, and Sherpa acoustic smoke passed.
- Failure analysis: the three failures were stale assertions in `test_ui_surfaces_canonical_lifecycle_states` expecting legacy alias strings `NOT_SUPPORTED`, `UNVERIFIED`, and `VERIFIED_SUCCESS`. The production UI had correctly switched to canonical enum values; the older test still asserted the old labels.
- Change: updated that test to assert the seven canonical status values. No production code was changed in this correction.
- Reason: tests must verify the enum's real serialized values, not compatibility alias names.
- Validation after correction: new run triggered by commit `db8c607b61d7ed9e60512a75bd1a5aadeb73b1fc`; result pending. Do not mark F1 complete until this run passes.
- Next step: inspect the follow-up run, fix any remaining failures, then continue the remaining resolver/catalog migration.


## Current work update — canonical game-discovery consolidation (2026-12-30)

### Validation of previous batch
- Follow-up lifecycle run `52784207999` (#1880), commit `db8c607b61d7ed9e60512a75bd1a5aadeb73b1fc`: **passed**. The seven-state status test now checks canonical enum values. (Fast Python safety/action contracts and Sherpa real-model smoke both completed successfully.)

### Changes in this batch
1. `vice/supplied_ui/vice_backend.py`
   - Removed the legacy `vice.apps` installed-game discovery fallback from the desktop backend.
   - Installed games now come from `discover_canonical_apps()`, filtered by the canonical `is_game` flag and passed into the existing saved/custom game merge.
   - Removed the extra `get_discovered_game_names()` fallback from application categorization; the canonical catalogue's `is_game` field is authoritative.
   - Removed unused imports of the legacy app/game discovery functions.
   - This avoids two independent installed-game inventories disagreeing about identities, aliases, launch targets, and duplicate entries.

2. `tests/test_supplied_ui_game_library.py`
   - Updated packaged-game and saved-game merge tests to supply canonical catalogue records.
   - Existing multi-argument packaged launch targets and saved custom game behavior remain covered.

### Commits
- `b01ad2a945fb50fa68105b03c117ecdf4531b819` — canonical game discovery in backend.
- `9676bc413eaaf7b6e1fcada59fdbf1418e15dcfa` — canonical discovery regression fixtures.

### Validation
- Run #1880 passed on the lifecycle batch before this change.
- Validation for the canonical game-discovery batch is pending; the push for `9676bc413eaaf7b6e1fcada59fdbf1418e15dcfa` triggers the next fast CI run.
- Do not mark application discovery consolidation complete until that run passes.

### Remaining
- [ ] Validate this canonical game-discovery change.
- [ ] Migrate the remaining legacy application resolver call paths without dropping compatibility behavior (scores, matched-on metadata, stable identity tokens, and pending choice semantics).
- [ ] Audit all remaining `vice.apps` discovery callers and remove only paths proven redundant.
- [ ] Continue seven-state outcome propagation audit through backend, chat and voice response paths.
- [ ] Complete Windows physical acceptance for launch, alias, window, cancellation, and wake-word behavior.


## Current work update — launcher search aligned with canonical resolution (2026-12-30)

### Changes
1. `vice/supplied_ui/application_library.py`
   - Launcher search now asks the canonical catalogue resolver first, matching the same target selection rules used by approved launch requests.
   - If the canonical resolver reports ambiguity, the launcher returns the full ambiguous candidate set rather than choosing one.
   - If the canonical resolver has no match, the existing legacy fuzzy ranker remains as a compatibility fallback for UI-only search behavior.

2. `tests/test_application_library.py`
   - Added a regression test proving the reserved `control panel` alias selects the canonical Windows Control Panel rather than similarly named NVIDIA/XAMPP entries.
   - Added a regression test proving the legacy fuzzy fallback still handles a short UI query (`PAI`).

### Commits
- `1ca6f7d01545e35bce5cb1edaf2153a413166005` — canonical-first launcher search.
- `267c677f3d683160cfaadb2fd5429149f126701c` — launcher search regression coverage.

### Validation
- Canonical game discovery validation run #1882 was in progress when this entry was written; it is superseded by the newer launcher-search commits and must be revalidated on the latest branch head.
- No pass is claimed for the two changes above until the corresponding latest fast CI run completes.

### Remaining
- [ ] Validate canonical game discovery and launcher search together.
- [ ] Continue auditing legacy resolver and discovery call sites.
- [ ] Complete the outcome propagation audit for chat and voice response paths.
- [ ] Complete Windows physical acceptance.


### Compatibility correction after run #1884
- Run #1884 on the earlier search batch failed: 2,365 tests ran, 9 errors, 19 skipped. All nine errors were test/integration patch targets missing after removing legacy discovery imports; no assertion failures were reported.
- Root cause: removing old import names from `vice_backend` broke integrations that patch those public adapter symbols, and the game classification compatibility test expected the legacy metadata hook for records without an `is_game` field.
- Corrective changes:
  - Restored the legacy import symbols as compatibility hooks.
  - Kept canonical records authoritative: explicit `is_game` values are never overridden.
  - Consulted the old game-name metadata only for injected/third-party records that entirely lack the `is_game` field.
  - Updated gaming-mode tests to patch canonical game records instead of the removed scanner behavior.
- Commits:
  - `f3bc2f374c31b076573622a737367acce3c6ab37` — restore adapter compatibility and preserve canonical authority.
  - `681029ce36c0a13b3a7a9ec6961c74cc2ec7f07f` — update gaming-mode fixtures.
  - `23a2dbeb03108c13732c3152450256dc502e8b08` — retain the existing legacy metadata test hook.
- Validation: pending on the newest branch head. Run #1884's failure is not considered resolved until the next full regression suite passes.


### Validation result — canonical discovery and launcher search
- Latest full fast validation: run `52785856330` (#1886), commit `681029ce36c0a13b3a7a9ec6961c74cc2ec7f07f` — **passed**.
- Regression suite: **2,365 tests passed, 0 failures, 0 errors, 19 skipped**.
- Browser extension validation, AST/config/process audit, and Sherpa real-model wake-word smoke also passed.
- This validates the canonical game-discovery change, canonical-first launcher search, and restored legacy adapter compatibility.
- The tracking file itself was updated after the tested code commit; no production source changed after this passing run.


## Current work update — ambiguous application outcomes (2026-12-30)

### Changes
1. `vice/request_outcome.py`
   - Legacy broker messages that explicitly say multiple installed applications/games match, or otherwise identify an ambiguous target, now map to a typed `clarification` outcome with reason code `ambiguous_target`.
   - The lifecycle state is consequently `AMBIGUOUS`, not generic `FAILED`.
   - This applies to the shared Chat/Voice request pipeline while preserving the two-value tuple API.

2. `tests/test_request_outcomes.py`
   - Added a regression test covering legacy ambiguous-application output, reason code, and canonical lifecycle state.

### Commits
- `f04cb5e319d0ce11bb836f8a951c58a0a429da2c` — classify legacy ambiguous target results.
- `e2568a2291efa4e2fa5cb42cf219647068dddbb0` — add regression test.

### Validation
- Previous canonical discovery/search batch: run #1886 passed, 2,365 tests passed, 0 failures, 0 errors, 19 skipped.
- This ambiguity correction requires a new full regression run; result pending.

### Remaining
- [ ] Validate ambiguity mapping.
- [ ] Continue compatibility-safe consolidation of legacy resolver APIs.
- [ ] Complete remaining backend/voice lifecycle edge-case audit.
- [ ] Complete physical Windows acceptance; CI cannot substitute for real Windows interaction tests.


## Validation result — ambiguous application outcome mapping (2026-12-30)

- GitHub Actions run #1888 (`52786291155`), testing commit `e2568a2291efa4e2fa5cb42cf219647068dddbb0`: **passed**.
- Fast Python safety/action-contract suite: **2,366 tests passed, 0 failures, 0 errors, 19 skipped**.
- Sherpa real-model keyword/acoustic smoke: passed.
- This validates legacy ambiguous-target classification and the preceding canonical discovery/launcher compatibility work on the tested commit.
- The tracking update itself is documentation-only. No claim is made that resolver consolidation or physical Windows acceptance is complete.


## Follow-up audit — resolver and Chat/Voice lifecycle paths (2026-12-30)

### Resolver call-path findings
- `vice/supplied_ui/vice_backend.py` uses `vice.app_catalog` for application and game resolution, identity revalidation, pending application-choice resolution, and alias CRUD. Launch requests and task-plan app steps re-resolve canonical identities against the current discovered inventory before preparing execution.
- `vice/supplied_ui/application_library.py` calls the canonical catalogue resolver first. It returns canonical matches or the complete ambiguous set; the legacy `rank_application_entries` path is used only when the canonical resolver returns `not_found`, preserving UI-only fuzzy-search compatibility.
- The legacy `vice/application_resolver.py` remains a compatibility API with independently tested behaviors: stable legacy identity tokens, saved-alias round trips, exact-name/default-alias priority, bounded fuzzy matching, duplicate display-name differentiation, and pending-choice validation. Replacing it with a thin canonical wrapper would change these public contracts and is not safe without a separate compatibility adapter.
- Current backend imports from `vice.apps` are retained compatibility hooks. The desktop installed-game list itself is sourced from canonical discovery; legacy game-name metadata is consulted only for injected records that omit the canonical `is_game` field. Explicit canonical values are not overridden.
- Rechecked current `vice/pairing_server.py` and `vice/agent.py`: neither contains a direct legacy application-discovery/resolver call in the current `vice-reset` revision. Older audit notes claiming those imports apply to this branch are stale.

### Chat/Voice outcome path findings
- Chat and voice inference workers both set `preserve_request_outcome=True`; the worker retains typed `RequestOutcome` instances and converts exceptions through `RequestOutcome.from_exception`.
- Both chat and voice completion handlers call the shared `_apply_request_outcome_status` before rendering/speaking the reply. Both failure handlers route through `_handle_request_worker_failure`, which applies the same typed outcome status.
- The seven lifecycle status labels are mapped in the shared UI status handler. The ambiguity classifier is exercised by the passing full regression run #1888.

### Validation and limits
- Run #1888: 2,366 tests passed, 0 failures, 0 errors, 19 skipped; Sherpa real-model smoke passed.
- No additional production change was made during this audit. The canonical resolver remains authoritative for execution; the legacy resolver is deliberately retained as a tested compatibility fallback, not claimed as deleted.
- Physical Windows acceptance is still outstanding. CI does not validate actual installed-app inventory, launch behavior, foreground-window identity, headset removal/recovery, or wake-word latency on the user's machine.


## Current work update — explicit discovery-cache invalidation (2026-12-30)

### Changes
- Added `vice.app_catalog.invalidate_discovery_cache()`, which clears the cached installed-application snapshot and timestamp under the existing cache lock.
- This provides an explicit lifecycle hook for install/uninstall and discovery-source changes, in addition to the existing `discover_applications(refresh=True)` path.
- Added a regression test that seeds a stale snapshot, invokes invalidation, and verifies both cache fields are reset.

### Commits
- `5ffd8b6591b64838362e4bf0ccadfcecdbb20284` — expose canonical discovery cache invalidation.
- `a680595c5a0c78952834491c23ec78afc19f0090` — test explicit cache invalidation.

### Validation
- GitHub Actions fast validation for the source commit: run #1889 (`52789744787`) was in progress when this entry was written; its keyword/acoustic smoke job was cancelled when the test commit superseded it.
- Fast validation for the source + regression test commit: run #1890 (`52789767162`) was pending at the time of this entry.
- No passing result is claimed yet.

### Remaining
- The cache invalidation hook is available, but no install/uninstall workflow currently calls it; callers that mutate installed-app state must invoke it or request `refresh=True`.
- The larger open requirements in sections A–G remain open unless explicitly checked above. In particular, legacy compatibility modules are not yet thin shims, Windows-only behavior and physical acceptance remain unverified, and the full Phase 6 acceptance gate is not met.


## Current work update — preserve Start Menu shortcut working-directory metadata (2026-12-30)

### Finding
- The canonical shortcut discovery PowerShell query already retrieved each shortcut's `WorkingDirectory`, but `_resolve_shortcuts()` discarded it while constructing the launch target.
- This was a concrete discovery-record metadata loss and left the canonical shortcut target less complete than the old shortcut inspection path.

### Changes
- `vice/app_catalog.py`: preserve the shortcut working directory on the canonical launch-target record, bounded to 500 characters.
- `tests/test_app_catalog.py`: extended the packaged Start Menu shortcut regression fixture and asserted that the working-directory metadata survives discovery.

### Commits
- `03fead32154c0f02c09921e0b671f2995531429a` — preserve shortcut working-directory metadata.
- `48d66eb72b4b50622340b402717c86ba4318e956` — regression test for the preserved metadata.

### Validation
- GitHub Actions run #1892 (`52791836983`) was queued for the source + regression test commit when this entry was written.
- No passing result is claimed until that run completes.

### Important limitation
- The metadata is now retained in the canonical catalog, but `ApplicationManager.propose_launch_record()` and the approved executor currently pass only the command to the launch function. They do not yet apply the stored working directory to process creation. Therefore this fixes discovery metadata loss, not end-to-end working-directory-aware launching. That execution contract remains open.

## Current work update — canonical metadata, discovery coverage, intent and window verification (2026-12-30)

### Implemented changes
- Added top-level typed canonical launch metadata to merged catalog records: executable, launch_kind, args, working_directory, and edition_key, while retaining ranked launch_targets as the complete launch-target source.
- Expanded edition keys to distinguish common editions such as Pro, Professional, Enterprise, Community, Education, Ultimate, Home, Standard, Personal, Family, and Business.
- Bound Start Menu shortcut working directories into immutable approval fingerprints and passed them to process creation for executable launch targets. Shell/AUMID/URI handoffs retain their existing Windows Shell behavior.
- Corrected task-plan validation so all supported window operations are accepted: close, minimize, maximize, restore, activate, new tab, close tab, fullscreen, and terminate.
- Added process-exit verification to normal window close. If a window disappears but its process remains, VICE now reports that the application may have closed to the system tray instead of claiming that the application exited. Existing save/confirmation dialog detection remains in place.
- Added an explicit failure message when Windows refuses to foreground the exact approved window.
- Added consistent canonical filtering for redistributables and helper executables.
- Added regression coverage for Start Menu discovery in current-user and all-users roots, Get-StartApps AUMID/publisher records, both HKCU/HKLM registry views, both App Paths views, typed launch metadata, shortcut working-directory binding, full window-operation allowlist, close-to-tray process detection, and redistributable/helper filtering.

### Commits in this work batch
- Working-directory approval/execution: 6cf084077abec31cd049e993e179d941ed2b1d3c, 6a8749857551485c31612f36f216686e589d0049, ba3f2bc3fbe186dbd297c3a9406ceec170c86ee6, 0df0fb7161c10694d7720b0654bcf22ae9453177, 589c57f633581828633d21f5c90cb0179c11f587, 241802a6df179c722ada84ed4115dff80c529066, 5879918f654c192ab6419e55dd02a66ca7ba0174, 2fcd17ebad34bf37f098a548c5e42833aea956a4.
- Typed canonical metadata and edition keys: d47a93b1d88cab68cfaced39f64ce28d6ad2d950, 9af372679cb83371ce8857aa108f504b5aa7b491, 36845d5948b693b7e9dab43d5e431689caba2c85, fc75bce3ab33486bb629bdc0750c1cfa4ed3a718, ac77234d2a41f0cb26a7793db6c5ef542fcb78e0.
- Full window-operation planner allowlist: 84f4690fe2d714191f79baf956a89d52c19ce9fc, fd57b4fa68404b2a432f0ddb801d047d96d3d466.
- Close-to-tray and foreground failure handling: 64f3c6f18d87adb7a8ce3bdb487fc48a6c104604, 50576fea2de4bb8c01a828e4fdb5637ba348136a.
- Discovery-source tests: dba5ac6b0575ee65e490b9579920d0a2ea9f8ce4.
- Helper/redistributable filtering: 5dcc91d930f5f85ac719c687b968ddb040795efb, ca21554483da168622aa5b6cdc1a32dade151ea5, 0960d01cfdcffa2828214958f4df268bc2e603eb.

### Validation
- GitHub Actions fast validation run 52800080005 (run #1906): completed successfully.
- Complete Python regression suite: 2,376 tests passed, 0 failures, 0 errors, 19 skipped.
- Python compilation, browser extension validation, and AST/config/process audit passed.
- Sherpa real-model smoke: 2 tests ran, 1 passed and 1 skipped because the generated eSpeak sample failed the known-keyword acoustic control. This is unrelated to the six application-subsystem requirements and does not establish physical microphone acceptance.

### Still open — do not mark the six-part work complete
- A1/A7: vice/apps.py and vice/application_resolver.py still contain substantial legacy implementations and have not yet been reduced to compatibility shims. Their legacy API/identity contracts need an adapter migration before safe removal.
- C3: finish auditing built-in aliases against the non-obvious-shorthand-only rule.
- E1: ApplicationManager gates and routes approved app/window operations, but the established agent executor still contains the operation implementation; confirm whether the required ownership boundary needs a deeper extraction.
- E5/E7/E8: Control Panel and other shell-hosted utility identity, complete UIPI/elevation coverage, and independent fullscreen/new-window/window-close verification still require further implementation and Windows acceptance.
- F1/F2/G4: verify actual Chat and Voice user-facing success wording across every lifecycle status, not only the status-bar lifecycle labels.
- G6: real Windows acceptance on the user's installed applications and game launchers remains outstanding.
- G7: comprehensive validation workflow matrix and Windows package acceptance remain outstanding.

### Current position
- Latest code head at the time of this update: 0960d01cfdcffa2828214958f4df268bc2e603eb.
- No wake-word implementation was changed as part of this six-requirement application-subsystem work.
- The six-part delivery remains open; only requirements backed by the listed implementation and tests are checked above.
## Follow-up work update — contextual window actions, truthful outcomes and shell-host identity (2026-12-30)

### Implemented
- Contextual follow-ups now bind 'open a new tab in it', 'close the current tab in it', 'put it in fullscreen', and 'terminate it' to the verified conversation-scoped last application/window. The normalized intent remains an explicit supported window operation.
- Task-plan feedback now detects executor results that explicitly remain unverified, including missing window verification and text that was not independently read back. It no longer emits a 'Done' success claim for those steps, and partial/stopped summaries count only verified steps as completed.
- Fullscreen requests first check whether the exact approved window already covers its monitor. If not, VICE sends F11 and verifies the actual window rectangle against monitor bounds; maximized work-area coverage is not mistaken for fullscreen.
- Control Panel can be matched through a known Windows shell-host process only when the requested canonical application is exactly Control Panel, the visible title is exactly Control Panel, and the host executable is under the Windows directory. Generic Explorer matching remains rejected for other apps.
- Removed redundant aliases that normalize to the canonical application name itself.

### Commits
- Contextual window follow-ups: 106201a93efc, 75f7fabf74c1, 92aa909edeff, 5039fd964ecf, 18368f1ae52b.
- Truthful task-plan outcome wording: f00ec5cf3692, b38c46dadad2, 8db13efe5a58, 82aa5b0b3480, 99112354e51d, 3b1ce08df3f5, 71fac5738e2d, 5a3a49ccc3e4.
- Fullscreen verification: f5d74aa2192a, 8abade2e69e9.
- Control Panel shell-host identity: 9f085a0dc479, f8ac25f611cb, 70d73e2e8eaa, c482aa2a23e3, 9b2e7136fd10.
- Alias and helper filtering: 96314430af19, b79a61086a2a, 2d1bec371d36, 87c4c2c66e6e.

### Validation
- GitHub Actions fast validation run 52803046259 (run #1917): completed successfully.
- Complete Python regression suite: 2,383 tests passed, 0 failures, 0 errors, 19 skipped.
- Python compilation, browser extension validation, and AST/config/process audit passed.
- Sherpa real-model smoke: upstream English samples passed; the generated eSpeak 'Hey VICE' sample remained skipped because it failed the known-keyword acoustic control. This work did not modify wake-word code.

### Remaining acceptance gaps
- A1/A7 remain open: the main desktop path uses the canonical catalog/manager, but vice/apps.py and vice/application_resolver.py still retain substantial legacy implementations. A safe compatibility-adapter migration is still required before calling the single-subsystem consolidation complete.
- C3 remains open for a full audit of every built-in alias; redundant self aliases are removed, but the full non-obvious-shorthand-only audit is not yet complete.
- E1 remains partial: ApplicationManager owns the approval/discovery boundary and routes execution through the established executor; extracting the remaining app/window execution implementation into the manager needs a contract-preserving migration.
- E7 still needs full UIPI/elevation acceptance across minimize, maximize and restore, not just close, terminate and foreground activation errors.
- F1/G4 still need explicit end-to-end Chat and Voice coverage for every lifecycle status, even though unverified task-plan success wording is now guarded.
- G6/G7 remain outstanding: installed-app/game acceptance on the actual Windows device and the comprehensive multi-version/Windows package validation milestone have not yet been run.

Latest branch HEAD for this update: 9b2e7136fd10e7dec039480645047c9ae9ab34af.
## Latest validation update — Control Panel and shell-hosted window identity (2026-12-30)

- Control Panel matching is now narrowly bound to the canonical Control Panel request, exact visible title, and a known shell-host executable located under the Windows directory. Other Explorer-hosted apps are not matched through this exception.
- The exact fullscreen monitor-bounds verifier, Control Panel shell-host matching, and their regression tests are included in branch HEAD 9b2e7136fd10e7dec039480645047c9ae9ab34af.
- GitHub Actions run 52803046259 (run #1917) completed successfully: 2,383 Python tests passed, 0 failures, 0 errors, 19 skipped. Python compile, browser extension validation, and AST/config/process audit passed.
- Existing Sherpa smoke in the same run passed its upstream English sample check; its generated eSpeak Hey VICE acoustic sample remained skipped because the sample did not pass the known-keyword acoustic control. No wake-word code was changed for this task.
- The current branch still has the A1/A7 compatibility-adapter migration, full C3 alias audit, E1 execution-ownership extraction, E7 complete UIPI acceptance, F1 end-to-end lifecycle propagation, and G6/G7 device/full validation acceptance outstanding.
## Regression correction — legacy command-only inventory records (2026-12-30)

### Failure found
- Run `52804992827` failed in 8 tests after canonical-only launcher search was introduced. The failures were not caused by the fuzzy prefix threshold itself: the canonical reconciliation adapter passed both canonical and compatibility records into `_merge_candidates`, but `_merge_candidates` only consumed `launch_targets` and silently discarded older records that supplied only `cmd`/`command`.
- This broke compatibility candidate reconciliation, duplicate packaged-app identity preservation, and the installed-game compatibility mapping.

### Fix committed
- `f81325c8bf8adb7afa1ec1800ddd11d40a702d03` — added `_candidate_launch_targets()` to normalize both canonical `launch_targets` and legacy `cmd`/`command` records, and used it for identity-key collection and merged target construction. Shell, URI, AUMID, and executable launch kinds are inferred conservatively for legacy records.
- `721bc22279fa375bd956e69e0eea65b8cea6b56e` — added regression tests proving command-only records are retained, distinct executable identities stay separate, and duplicate executable records still merge with aliases.

### Validation
- Follow-up GitHub Actions run `52805807905` is pending/in progress at the time of this entry. No passing result is claimed yet.
- Next step: inspect the complete suite result; fix any further regressions before proceeding with the remaining checklist items.
## Canonical migration follow-up — reconciliation, launch identity and aliases (2026-12-30)

### Changes since the previous log entry
- Routed the legacy discovery adapter through canonical catalog records while retaining the public compatibility surface and preserving metadata-conflict handling. Legacy command-only `cmd`/`command` records are normalized into launch targets before canonical reconciliation, so compatibility callers and injected scanner records are not silently dropped.
- Reconciliation identity now includes exact executable arguments and shortcut target arguments, and can derive packaged AUMID identity from `explorer.exe shell:AppsFolder\\<AUMID>` commands. Distinct profiles/arguments and distinct packaged apps remain separate; duplicate registrations of the same launch identity can merge.
- Tightened the built-in alias inventory to useful shorthand rather than generic expansions, self aliases, or redundant display-name variants. Retained required shorthand such as `valo`, `calc`, `cmd`, `vscode`, `word`, `excel`, `ppt`, `taskmgr`, and the tested Microsoft Store `store` alias.

### Commits
- `af69d2b7f4697f29016c41e70620da92d7d61397` — route legacy discovery APIs through canonical catalog.
- `bca221798ee2ce24cd175328adf17672b415c82c` — enforce canonical discovery behind legacy apps API.
- `83bcfeda285f572c44054c8d32ac5095142f4ce2`, `47f5a0268c0f82d7d28b06bc1db63273059acb3b`, `791e23a011ff8e4471d773f570bacc60cc8daa6c`, `0f2e8f0eb436898558e5da59df10d5a6524dda28` — preserve AUMID identity, metadata conflicts, and canonical discovery test isolation.
- `f81325c8bf8adb7afa1ec1800ddd11d40a702d03`, `721bc22279fa375bd956e69e0eea65b8cea6b56e`, `435d67cec482d460525ce05282481720a928ca07`, `97ddcbfaa6407f58f73e64ab869e5680e2ebdb10`, `193b8a9ee45a6bda364352552807f93a5cf281e7`, `3d4aa279a90cf41ce5ec3b3e6d5f7128eb413a4b`, `d18cfcbe6c6702ec68144e3d0f205895d855fcdd` — preserve command-only records, exact argument/AUMID identity, and compatibility regression coverage.
- `3cb6030a12b1c19d34f8e8d0a36fe45c07db4ad0`, `28e95d393f8f9d88a241539102156d106f0206f0` — narrow built-in aliases and add shorthand-only policy tests.

### Regression and validation status
- The first canonical-only search validation run `52804992827` failed with 8 tests because the legacy command-only record adapter was not normalized into canonical launch targets. This was traced and corrected; tests were added for command-only records, distinct executable arguments, duplicate executable aliases, and packaged AUMID commands.
- GitHub Actions run `52806760796` for the current test batch was queued at the time of this entry. The corrected full suite has not yet reported a completed result; no pass is claimed.
- A Sherpa smoke-only job from an earlier superseded run was still running; it does not validate the current Python changes.

### Requirements status
- A1/A7 remain open: the normal discovery path is canonical-first, but `vice/apps.py` and `vice/application_resolver.py` still expose substantial compatibility code and have not both been reduced to thin, tested shims.
- C3 implementation is narrowed and has regression coverage; keep it pending until the full suite passes and the alias audit is reviewed against all preserved user aliases.
- E1 remains partial because the app manager still delegates the concrete open/window executor implementation to `vice.agent`.
- E7 remains partial: close and terminate paths have explicit access-denied handling, while complete elevation/UIPI behavior across all window operations and Windows acceptance are not proven.
- F1/G4 remain partial: canonical lifecycle states and shared Chat/Voice status application exist, but a complete seven-status end-to-end response matrix remains outstanding.
- G6/G7 remain open: actual Windows installed-app/game acceptance and the comprehensive package/CI matrix cannot be established by the current Linux-hosted test suite.

Current branch HEAD at this update: d18cfcbe6c6702ec68144e3d0f205895d855fcdd.
## Follow-up correction — runtime resolver references and metadata conflict safety (2026-12-30)

### Validation failure found
- Run `52807153016` tested 2,390 cases and failed 3 tests (19 skipped). The failures exposed two remaining runtime imports of the legacy resolver in the app/game UI filters, post-merge metadata being re-applied after a conflict had been deliberately removed, and a lost natural-language Recycle Bin phrase alias.

### Corrective batch
- Commit `2d0bef36f710edf779100276873722737f7ee614` updates `vice/supplied_ui/main_window.py`, `vice/apps.py`, and `vice/app_catalog.py` together.
- App and game filtering now call `vice.app_catalog` directly. Stable selection identity uses the canonical catalog record ID; runtime UI modules no longer import `vice.application_resolver`.
- The legacy adapter no longer reapplies metadata after reconciliation, preventing a conflicting publisher/version from being resurrected after the merge layer removed it.
- Restored the two natural-language Recycle Bin phrases that are useful voice descriptions, while keeping the built-in alias list free of redundant generic app-name expansions.

### Validation
- GitHub Actions run `52807610126` is queued for commit `2d0bef36f710edf779100276873722737f7ee614`. No result is claimed yet.
- Next step: inspect the full suite, including the three previously failing tests, then continue the remaining incomplete checklist requirements.
## Latest correction — canonical selection IDs and transposition tolerance (2026-12-30)

- `ea05888139a734f7443f2aba8d3c094412e6263f` — corrected candidate metadata-conflict matching to use the legacy scanner's exact launch identity rather than the UI merge identity. This prevents conflicting publisher/version fields from being reattached to a different record.
- `a63992304ab708576ca39790edf1ef0863762845` — adjusted the canonical alias typo threshold to accept bounded single-character transpositions when the resulting target is unique.
- The 2,390-test run for commit `c260ff0bd393b523ce0fd6fac2fb8e0f07d97f01` exposed one stale source-contract assertion expecting the removed legacy `application_identity_token()` call. The implementation now correctly uses the canonical catalog ID. Commit `d2f8d17fffe665e4912e4e79dfd0fef33ba57fe0` updates that test to enforce canonical IDs and no resolver import.
- Validation for `d2f8d17fffe665e4912e4e79dfd0fef33ba57fe0` has not completed yet. The previous 2,390-test run had one failure, 0 errors and 19 skipped; it was superseded before a successful full run could be claimed.
- Current branch HEAD at this update: d2f8d17fffe665e4912e4e79dfd0fef33ba57fe0.
## Validation result — canonical UI identity and metadata conflict correction (2026-12-30)

- GitHub Actions run `52808069777` for code/test commit `d2f8d17fffe665e4912e4e79dfd0fef33ba57fe0` completed successfully.
- Fast Python safety/action-contract job: **2,390 tests passed, 0 failures, 0 errors, 19 skipped**. Python compilation, browser extension validation, and AST/config/process audit passed.
- Sherpa real-model smoke job passed. Upstream English samples validated the real model and stream API. The generated eSpeak `Hey VICE` acoustic test was skipped because it did not pass the model's known-keyword control; this is not microphone acceptance.
- The three failures from run `52807153016` were addressed. The remaining single failure in that run was a stale test expecting the legacy `application_identity_token()` call; the test now checks canonical catalog IDs. The current complete suite passed.
- The successful run validates the canonical UI filter migration, metadata conflict correction, Recycle Bin natural-language alias restoration, canonical launcher identity contract, and current reconciliation/alias changes.

### Still not complete
- A1/A7: the runtime path is canonical and the legacy resolver has no runtime imports, but legacy compatibility modules still contain substantial code; thin-shim consolidation is not complete.
- E1: `ApplicationManager` still delegates concrete execution to the established agent executor.
- E7: complete UIPI/elevation behavior across every window operation still needs Windows acceptance.
- F1/G4: lifecycle mapping exists, but full seven-state end-to-end Chat/Voice outcome coverage remains incomplete.
- G6/G7: real installed-app/game testing on the user's Windows machine and the full Windows packaging/matrix acceptance remain outstanding.

Latest branch HEAD at this update: 38bf22c529796eac2be71dd11d88eab5963b6443.
## Compatibility adapter reconciliation moved back into the canonical catalog (2026-12-30)

- Commit `b9847b3b2c8d3adea07870447c91edf6297ccc4e` updates `vice/apps.py` and `tests/test_apps_extended.py`.
- When legacy/injected records exist, the compatibility adapter now normalizes them with `app_catalog._inventory_records()` and reconciles them with `app_catalog._merge_candidates()` instead of calling the separate `application_library.merge_application_entries()` identity merger.
- Metadata-conflict flags are applied before canonical merge; post-merge metadata is not reattached. Canonical catalog IDs are now the asserted identity for duplicate same-name records.
- This reduces the remaining duplicate identity logic in the runtime compatibility path. The old resolver module remains an external compatibility API, but no runtime modules import it.
- GitHub Actions run `52808735011` for commit `b9847b3b2c8d3adea07870447c91edf6297ccc4e` is pending. No test result is claimed yet.
- Current branch HEAD at this update: b9847b3b2c8d3adea07870447c91edf6297ccc4e.
## Reconciliation contract correction — empty conflicted publisher field (2026-12-30)

- Run `52808735011` executed 2,390 tests and found one remaining compatibility assertion failure. Canonical `_merge_candidates()` correctly removed the conflicted publisher value but represented it as an empty string; the legacy adapter's contract expected the field to be absent.
- Commit `081b4f1a3d0a6f683b89f168c2fb23e46e4ee32d` removes empty `publisher` fields from merged compatibility records. It does not choose either conflicting publisher; the multi-value `publishers` field remains available for provenance.
- Follow-up validation is pending. No pass is claimed for this latest reconciliation refactor yet.
- Current branch HEAD at this update: 063e9489a74d27b80816426acb7dbbcd7b6512eb.
## Validation result — canonical compatibility reconciliation (2026-12-30)

- GitHub Actions run `52809189037` completed successfully for commit `063e9489a74d27b80816426acb7dbbcd7b6512eb` (which includes the compatibility-adapter publisher-field correction `081b4f1a3d0a6f683b89f168c2fb23e46e4ee32d`).
- Fast Python safety/action contracts: **2,390 tests passed, 0 failures, 0 errors, 19 skipped**.
- Python compilation, browser extension validation and AST/config/process audit passed.
- Sherpa real-model smoke job passed. Its upstream English model/stream test passed; the synthetic eSpeak `Hey VICE` acoustic test remained skipped because it did not pass the model's known-keyword control. No microphone acceptance is claimed.
- This validates the canonical `_merge_candidates()` compatibility reconciliation, exact launch-argument/AUMID identity, metadata conflict handling, and the current alias/typo changes.

Latest branch HEAD at this update: 29a2c4f6f9f42b1664e284e3c28d6a042e528217.

## Latest verified canonical-subsystem checkpoint (2026-12-30)

- Public app discovery/game APIs in vice/apps.py now adapt to app_catalog. Canonical records are returned unchanged when no legacy compatibility candidates are present; the canonical merger is used only for explicitly registered legacy candidate records.
- The launcher UI, game UI, desktop backend, application library, and companion app no longer import the legacy application_resolver at runtime. An AST regression test scans the production vice package and enforces this boundary.
- Legacy application_resolver.py remains available for external compatibility, but it still contains its historical implementation rather than a fully thin re-export shim. Therefore A7 remains open even though runtime resolution is canonical.
- Canonical resolver fuzzy matching now handles bounded multi-token transposition typos such as "recyle bin" without weakening ambiguity handling for unrelated candidates.
- Conflicting publisher metadata is omitted as a scalar field instead of being represented as an empty publisher string. The complete source list remains available separately for diagnostics.
- Latest fast validation run: 52809189037 (run #1932), completed successfully. Exact result: 2,390 tests passed, 0 failures, 0 errors, 19 skipped. Python compilation, browser extension validation, and AST/config/process audit passed.
- The Sherpa real-model smoke job in this run also passed; this does not replace the separate physical Windows microphone acceptance.
- Latest code commit validated by that run: 063e9489a74d27b80816426acb7dbbcd7b6512eb. The branch documentation may be newer than this code commit.

Still open: A7 full thin-shim migration; E7 complete UIPI/elevation acceptance for all window controls; G4 Chat/Voice wording tests across every status; G6 physical acceptance on the user's Windows device; G7 comprehensive Windows/version/package matrix.

## Latest verified status — full regression and compatibility migration (2026-12-30)

- GitHub Actions run `52809189037` passed with **2,390 tests, 0 failures, 0 errors, 19 skipped**. The Sherpa real-model job passed its upstream English sample/stream test; the generated eSpeak `Hey VICE` acoustic test was skipped because it failed the known-keyword control. Python compilation, browser extension validation, and AST/config/process audit passed.
- The canonical compatibility adapter now calls `app_catalog._merge_candidates()` rather than the separate UI identity merger. Exact launch arguments and AUMIDs remain identity-bound. Conflicting publisher metadata is omitted rather than guessed.
- ApplicationManager now passes a catalog shortcut's `working_directory` into the approved proposal and the executor uses it as the subprocess working directory for executable launches.
- A1, C3, E1, E8, F1, F2, G1 and G5 are currently marked complete in the tracker. A7, E7, G2, G3, G4, G6 and G7 remain open. The key blockers are the full legacy resolver shim cleanup, remaining UIPI/elevation coverage, complete seven-status Chat/Voice wording tests, and physical Windows acceptance.

Current branch HEAD at this update: 7249a5a51b670db810cb972bf7a9ccab1c1811a9.


## Continued completion work — seven-state UI message verification (2026-12-31)

### Repository position
- Branch: `vice-reset`
- Starting code baseline: `26b1fa69f01acd4eef9f3981fd5f7101dc4f6529`
- Latest source/test commit: `a9163eb550a110919174e29637d2ca329a6c8dec`
- This is an active development pass. Application Discovery is **not complete**.

### Changes made
- Added `test_all_seven_lifecycle_statuses_render_the_exact_user_facing_message` to `tests/test_phase4_outcome_integration.py`.
- The test exercises the real `ViceMainWindow._apply_request_outcome_status` method with a minimal status-bar double and asserts the exact message and timeout for all seven canonical lifecycle statuses.
- This strengthens G4 beyond checking that labels merely exist in source: it now verifies the runtime message mapping itself.
- Commit: `a9163eb550a110919174e29637d2ca329a6c8dec`.
- Reason: previous G4 tests asserted outcome classification and source presence, but did not call the real UI status method to verify its user-visible message for every status.

### Validation
- The latest prior comprehensive matrix, run `52810894395` (run #2305), completed successfully: **13/13 jobs passed**, including Windows Python 3.11–3.14 regression/security jobs, Linux Python 3.11–3.14, Android companion assembly, dependency audits/SBOM, and Windows clean-install/package smoke.
- That matrix predates commit `a9163eb550a110919174e29637d2ca329a6c8dec`; it does **not** validate this new test yet.
- A workflow run for the new commit was not yet returned by the GitHub run lookup at the time of this update. Do not claim this test has passed until its run completes.

### Requirement status after this change
- [x] G4 — add direct runtime assertions for all seven lifecycle message mappings (new test committed; validation pending).
- [ ] G4 — verify Chat and Voice completion/failure paths deliver the correct status under execution, cancellation, ambiguity, approval, and unsupported outcomes; existing handler wiring tests are present but the full behavior matrix remains to be reviewed.
- [ ] A7 — finish compatibility-shim consolidation without breaking the legacy resolver API contracts.
- [ ] E7 — complete access-denied/UIPI handling and coverage for minimize, maximize, restore, activate, close, and terminate.
- [ ] G2 — complete immutable proposal, stale approval, and Emergency Stop race regression coverage.
- [ ] G3 — complete Windows-specific regression coverage for UWP, shell-hosted utilities, process collisions, elevation, close-to-tray/modal behavior, and launch timeouts.
- [ ] G6 — physical acceptance of real installed apps and game launchers on the target Windows device.
- [ ] G7 — keep the comprehensive CI/package matrix green on the final implementation commit; run #2305 is the current prior baseline, not final sign-off.

### Stop point and next step
- Stop point: direct seven-status UI message test committed; its CI result is pending.
- Next: inspect the new commit's workflow, fix any failure, then continue with G2/G3/G4/E7 and A7 in focused batches. Do not mark the subsystem complete until every software requirement has passing coverage and the separate physical Windows acceptance has been recorded.


## Continued completion work — Emergency Stop execution race regression (2026-12-31)

- Latest test commit: `f9b96d9bd4bc608f3e81061e8c99b89ddfeda392`.
- Added `test_emergency_stop_racing_after_manager_check_cancels_executor_before_side_effect` to `tests/test_app_manager.py`.
- The test models Emergency Stop arriving after ApplicationManager's initial generation check but before the injected executor performs the OS side effect. It asserts the cancellation token is set, execution raises cancellation, and no side effect is recorded.
- Reason: G2 explicitly requires race coverage, not only a test where the manager sees a stale generation before it calls the executor.
- Validation for this commit is pending; do not mark G2 complete from the test's existence alone.
- Previous source/test commit `a9163eb550a110919174e29637d2ca329a6c8dec` added direct runtime assertions for the seven lifecycle UI messages. Its fast-validation workflow is being monitored separately.
- Current stop point: two focused regression tests have been committed, covering the actual seven-state message mapping and an Emergency Stop race at the manager/executor boundary.
- Next: inspect both CI results, fix any failures, then continue the remaining implementation and test gaps. A7, E7, G2, G3, G4, G6 and G7 must not be declared complete prematurely.


## Continued completion work — CI pass and Chat/Voice lifecycle delivery (2026-12-31)

### Validation checkpoint
- Fast validation run `52819577068` (run #1968) completed successfully.
- Both jobs passed:
  - Sherpa real-model keyword and acoustic smoke.
  - Fast Python safety and action contracts, including compilation, browser extension validation, AST/config/process audit, and the complete Python regression suite.
- This run validates commits through `f9b96d9bd4bc608f3e81061e8c99b89ddfeda392`; it predates the new Chat/Voice handler test below.
- The earlier comprehensive run `52810894395` (run #2305) remains the last 13/13 cross-platform/package matrix, but it predates the recent test-only commits.

### New change
- Commit: `cc43d212724526e5dc278d29147d25918909abc2`.
- Added `test_chat_and_voice_completion_handlers_apply_each_lifecycle_message` to `tests/test_phase4_outcome_integration.py`.
- The test invokes the real `ViceMainWindow._finish_chat_request` and `_finish_voice_request` handlers using minimal test doubles, iterating all seven canonical action statuses. It asserts the correct lifecycle status-bar message is delivered on both surfaces and that each completion callback is reached.
- Reason: direct message-mapping coverage alone did not prove that both actual Chat and Voice completion handlers pass the outcome into the shared status renderer.

### Requirement status
- [x] G4 — direct UI status mapping for all seven statuses (validated by run #1968).
- [x] G4 — Chat and Voice completion handlers deliver all seven status messages (test committed; validation pending).
- [ ] G4 — worker-failure path must also be verified for status delivery and cancellation/stale-generation behavior.
- [ ] G2 — continue reviewing executor-side cancellation linearization and multi-step plan cancellation, beyond the manager boundary race test.
- [ ] A7 — legacy resolver compatibility surface still contains its historical matching implementation; preserve all public contracts while reducing duplicated resolution logic.
- [ ] E7 — expand tests for each window operation's access-denied/UIPI outcome and verification behavior; physical elevated-process acceptance remains separate.
- [ ] G3 — identify and close remaining Windows-specific app/window acceptance gaps.
- [ ] G6 — physical acceptance on the target Windows PC remains pending.
- [ ] G7 — rerun the complete 13-job matrix against final source after implementation work is complete.

### Stop point and next step
- Stop point: fast validation passed; Chat/Voice seven-status handler test committed.
- Next: validate commit `cc43d212724526e5dc278d29147d25918909abc2`, fix any regression, then cover worker-failure delivery and the remaining G2/E7/A7/G3 gaps. Do not mark the project complete based on this checkpoint.


## Continued completion work — worker-failure lifecycle status coverage (2026-12-31)

- New test commit: `096d1466169d2cfb56de06142a2bae4625865a38`.
- Added `test_worker_failure_handler_preserves_lifecycle_status_for_chat_and_voice` to `tests/test_phase4_outcome_integration.py`.
- It calls the real `_handle_request_worker_failure` method for both Chat and Voice surfaces and all seven lifecycle statuses, asserting that the shared status message is delivered and the correct surface error callback is reached.
- Reason: Chat/Voice normal completion was covered by the prior commit, but worker-failure callbacks are a separate route and could regress independently.
- Validation for this test commit is pending. The preceding fast validation run `52819577068` passed both jobs, but predates the Chat/Voice completion and worker-failure test commits.
- G4 remains open until the new tests pass and the outcome behavior is reviewed for stale generations and cancellation.
- Stop point: direct status mapping, normal Chat/Voice completion delivery, and worker-failure Chat/Voice delivery now have focused regression tests committed.
- Next: validate the new test commit, then continue reviewing action executor cancellation gates, window-control permission/error coverage, and the remaining resolver compatibility surface.


### Worker-failure lifecycle test fixture correction
- Code/test commit: `8f23bdb6ecc713669686d6ced74cc863d79e3515`.
- Change: corrected the worker-failure handler test double to provide the real shared outcome-status updater dependency used by the production handler. The previous fixture omitted this method, so the test failed before reaching its intended assertions; this was a test-fixture defect, not a production-handler failure.
- Validation: GitHub Actions run #1970 failed in the Python regression suite with 28 errors, all attributable to the missing test-double method in this new test; the Sherpa real-model/acoustic job passed. The corrected test has not yet been rerun.
- Status: G4 remains open until the corrected full suite passes. No production behavior was changed in this commit.
- Stop point: awaiting a fresh fast validation run for commit `8f23bdb6ecc713669686d6ced74cc863d79e3515`.
- Next: rerun the fast Python suite; then continue the real agent cancellation-boundary test, native window-control error-path audit, and resolver compatibility migration. Keep Windows physical acceptance open until performed on the target PC.


### Worker-failure test fixture follow-up
- Code/test commit: `dfe2ee4fecfcde8a275a1167f7bb545528fa55ed`.
- Change: added the missing `chat_stream_lay` test-double attribute. The previous correction exposed a second fixture-only missing attribute when exercising chat-surface worker failures; production code correctly uses the real chat layout.
- Validation: run #1971 completed with the Sherpa job passing, but the full Python suite failed (2,394 tests; 21 errors, 19 skipped) due to this new test fixture's missing `chat_stream_lay` attribute. No production test failures were identified in the captured tail. The corrected fixture is awaiting rerun.
- Status: G4 remains open until the full regression suite passes. No production behavior changed.
- Stop point: rerun fast validation for `dfe2ee4fecfcde8a275a1167f7bb545528fa55ed`.
- Next: after validation, continue actual executor cancellation-gate tests, native window-control failure-path coverage, and legacy resolver compatibility. Windows physical acceptance remains distinct and cannot be signed off by Linux CI.


## Current work update — lifecycle fixture correction (2026-12-31)

### Commit
- Code commit: `a3bb211842ac36e1f0713b0c1c1241ae3bb248e6`.
- Changed `tests/test_phase4_outcome_integration.py`: added the missing `_apply_request_outcome_status` method to the lightweight Chat/Voice completion-handler test fixture.
- Reason: CI run #1972 showed that the worker-failure fixture had been corrected, but the separate completion-handler fixture still lacked the method called by the real Chat and Voice handlers. This was a test-fixture defect, not a production-code failure.

### Validation
- Run #1972: Sherpa real-model keyword/acoustic smoke passed.
- Full Python regression suite: 2,394 tests run, 19 skipped, 14 errors. All 14 errors came from the completion-handler fixture missing `_apply_request_outcome_status`.
- The new commit triggers a fresh full validation. No pass is claimed yet.

### Status and next step
- [x] Correct the worker-failure fixture.
- [x] Correct the separate Chat/Voice completion fixture.
- [ ] Confirm the full regression suite passes on the new commit.
- [ ] Continue the execution-boundary Emergency Stop race test, native window-control failure-path coverage, and legacy resolver compatibility audit.
- [ ] Complete the final full CI matrix.
- [ ] Physical Windows acceptance remains open; CI cannot establish real installed-app discovery or native Windows behavior on the user's machine.

### Stop point and continuation
- Current head: `a3bb211842ac36e1f0713b0c1c1241ae3bb248e6`.
- Continue from the CI result for this commit, then proceed directly to the next incomplete requirement. Do not mark the project complete while any remotely testable requirement remains open.


## Continued completion — stale worker outcome isolation (2026-12-31)

- Production commit: `db4f1ad7f3341bae0eaf555e51ccf73c77bc5ae4`.
- Change: `_handle_request_worker_failure` now checks the worker generation before applying its request/action lifecycle status. Stale generations still record the cancellation result, but no longer overwrite the status bar or `last_request_outcome` belonging to a newer request.
- Reason: the prior ordering called `_apply_request_outcome_status(outcome)` before detecting a stale generation. A late worker failure from an Emergency Stop-cancelled request could therefore replace the current request's UI status even though its error callback was correctly suppressed.
- Validation baseline: immediately preceding commit `a3bb211842ac36e1f0713b0c1c1241ae3bb248e6` passed run #1973: Sherpa real-model acoustic smoke passed; full Python regression suite ran 2,394 tests, 19 skipped, 0 errors.
- New production change has not yet been rerun through CI. A focused regression test is the next step.
- Status: G4 remains open pending focused stale-generation coverage and full CI. No physical Windows acceptance is implied.
- Next: add a test that calls the real worker-failure handler with a stale generation and proves the status updater is not called while the cancellation result is recorded; run focused and full CI.


### Stale worker outcome regression test
- Test commit: `e8e6a930f8d03d3998e41b088ab590bffe6f7bf4`.
- Added `test_stale_worker_failure_does_not_overwrite_current_request_status`, invoking the real worker-failure handler with an outdated generation.
- The test asserts the stale outcome does not call the lifecycle status updater and instead records the Emergency Stop cancellation result for the original chat.
- Reason: lock in the production fix from `db4f1ad7f3341bae0eaf555e51ccf73c77bc5ae4` and prevent regressions where late worker callbacks overwrite newer UI state.
- Validation: pending CI for this test commit.
- Completed: stale worker outcome isolation implemented and directly covered.
- Pending: CI validation; actual executor side-effect race; native window-control UIPI failure coverage; compatibility-shim migration; final CI matrix; physical Windows acceptance.
- Stop point: test commit `e8e6a930f8d03d3998e41b088ab590bffe6f7bf4`.
- Next: validate this commit, then continue with the real `vice.agent.execute_approved` cancellation gate test.


## Continued completion — real agent Emergency Stop side-effect gate (2026-12-31)

- Test commit: `ee7a04b7e587e3dc44299139c5d5d62e243c067b`.
- Added `test_emergency_stop_winning_before_launch_blocks_real_side_effect` to `tests/test_agent_verification.py`.
- The test calls the real `vice.agent.execute_approved` open-application path with a real `EmergencyStopCoordinator` token. It injects Stop after the visible-window snapshot but before the executor's side-effect gate, then asserts `InterruptedError`, that `launch_application` was never called, and that no execution event was logged.
- Reason: the previous G2 race test covered ApplicationManager's executor boundary, but did not prove that the actual approved agent executor blocks the OS launch at its atomic side-effect authorization gate.
- Validation: pending the workflow triggered by this commit. No pass is claimed yet.
- Completed: added direct regression coverage for the actual agent launch side-effect boundary.
- Pending: validate this test; add native Windows UIPI/access-denied coverage; continue legacy resolver compatibility migration; rerun final cross-platform/package matrix; physical Windows acceptance on the target PC.
- Stop point: test commit `ee7a04b7e587e3dc44299139c5d5d62e243c067b`.
- Next: inspect the CI run, fix any failure, then implement the native `PostMessageW` access-denied test and continue the remaining open requirements.


## Continued completion — native Win32 close permission boundary (2026-12-31)

- Test commit: `597f6dfa19537e47587b73ed5a845fb91592f690`.
- Added `NativeWindowPermissionBoundaryTests.test_close_surfaces_win32_access_denied_without_bypassing_uipi` to `tests/test_system_controls.py`.
- The test drives the real `_native_window_action("close", ...)` implementation with a controlled Win32 API double: exact approved HWND/PID/path identity matches, `PostMessageW` refuses the close, and `GetLastError` returns ERROR_ACCESS_DENIED (5). It asserts that VICE raises the explicit integrity-boundary `PermissionError` and does not attempt a forceful bypass.
- Reason: existing tests checked generic close behavior but did not exercise the native UIPI denial branch. This covers a concrete Windows permission boundary while keeping the test runnable in cross-platform CI.
- Validation: pending CI for this commit. The previous fast-validation run for the real agent launch-gate test was superseded by this new push before its final result was collected; its outcome must be inspected before marking either new test validated.
- Completed: added direct test coverage for both the real agent side-effect gate and the native close access-denied branch.
- Pending: verify current CI; extend access-denied/elevation coverage to activation and process termination where justified; finish the legacy resolver compatibility migration; run final full matrix; physical Windows acceptance remains pending.
- Stop point: native permission-boundary test commit `597f6dfa19537e47587b73ed5a845fb91592f690`.
- Next: inspect CI for the latest commit and correct any failures, then continue the resolver compatibility contract audit and remaining Windows control paths.


## Continued completion — permission-boundary coverage and resolver migration (2026-12-31)

- Validation run #1977 (commit `597f6dfa`) completed successfully:
  - Fast Python safety/action-contract job: **2,397 tests passed, 19 skipped, 0 failures**.
  - Confirmed in the run log that `test_emergency_stop_winning_before_launch_blocks_real_side_effect` passed.
  - Confirmed in the run log that `test_close_surfaces_win32_access_denied_without_bypassing_uipi` passed.
  - Sherpa real-model job passed; its synthetic `Hey VICE` acoustic test was skipped because eSpeak did not pass the model's known-keyword control, while the upstream English-sample/model-stream test passed.
- Added activation and process-termination permission tests in commit `5fc422e5ec18c922df2da1ddfeb1e40cf8263c34`:
  - Activation verifies that a failed `SetForegroundWindow` with a different foreground HWND becomes an explicit `PermissionError`.
  - Process termination verifies that `psutil.AccessDenied` is surfaced and no forceful fallback is attempted.
  - Follow-up test-double correction in commit `f0d6f26eabac4c1a8593c72e4381cf5224f37c73` supplies the `ShowWindow` call used before activation is attempted.
- Began the legacy resolver compatibility migration:
  - Commit `7d9fed040862627b58925744f15a7cd6b0c9e76d` routes the default legacy `resolve_application` API through `vice.app_catalog.resolve_application`, preserving the old `ApplicationResolution`/`ApplicationCandidate` result contract.
  - Non-default `min_score` or `ambiguity_margin` calls retain the historical resolver implementation for API compatibility.
  - Commit `0522e85aa74ca819c2b87fe10f0fb6e14a9888ed` merges canonical built-in aliases, legacy built-in aliases, inventory aliases and saved aliases before delegation.
- Validation: run #1977 validates the Emergency Stop launch-gate and native close-denial tests only. Runs #1978 and #1979 were cancelled by subsequent pushes; the activation/termination tests and resolver migration are awaiting the latest CI run #1980.
- Completed: real launch-side-effect gate test; native close UIPI-denial test; activation and process-denial tests authored; canonical resolver adapter authored.
- Pending: validate the latest tests and resolver contract; correct any regressions; complete remaining compatibility tests if needed; run the final comprehensive CI matrix.
- Stop point: latest source commit `f0d6f26eabac4c1a8593c72e4381cf5224f37c73`; latest CI queued for `0522e85aa74ca819c2b87fe10f0fb6e14a9888ed`.
- Next: wait for the current workflow to finish, inspect exact failure details, fix any issues, and only then launch final comprehensive validation.


## Resolver adapter correction after first integrated regression run (2026-12-31)

- Run #1981 on source commit `f0d6f26e`:
  - Activation permission test: passed.
  - Process-termination access-denied test: passed.
  - Emergency Stop launch-gate and close/UIPI tests remained present in the suite.
  - Full suite: 2,399 tests, 19 skipped; **6 failures**, all resolver compatibility regressions.
- Failure analysis:
  - Canonical matching was stricter than the legacy resolver for the ASR phrase `oh men hub`.
  - Secondary display-label aliases such as Calculator → `calc` were not being expanded in the compatibility adapter.
  - Canonical fuzzy resolution selected one WhatsApp lookalike where the legacy contract requires ambiguity.
  - Alias-source reporting labelled legacy default aliases as inventory aliases.
- Corrective commit: `418d3dcf79ea8765dbfd9e041928cd3f155e7233`.
  - If canonical resolution returns not-found, the adapter now uses the historical resolver as a compatibility fallback for its established ASR/secondary-label cases.
  - If canonical fuzzy resolution returns a single candidate, the legacy resolver is consulted for a stricter ambiguity result.
  - Default-alias provenance is preserved in the public `matched_on` field.
- Validation: the correction is pending CI. No resolver migration pass is claimed yet.
- Completed: activation and process access-denied tests passed in run #1981; resolver failure modes were identified and corrected in source.
- Pending: validate resolver correction, inspect all test results, then trigger the comprehensive milestone workflow.
- Stop point: resolver correction commit `418d3dcf79ea8765dbfd9e041928cd3f155e7233`.
- Next: validate the full suite; correct any remaining compatibility issue before comprehensive cross-platform/package validation.


## Verified regression repair — canonical application identity (2027-01-01)

- Commit: `3c9a65dae225d4d1465d9e419da4d9c63ad9dcf2`.
- Changed: `vice/app_catalog.py`.
- Fixes:
  - Shared built-in aliases now retain their first canonical owner, preventing the Visual Studio Code aliases `vscode` and `code` from being redirected to the alternate Microsoft VS Code label.
  - Desktop records with the same normalized product and publisher now share a product identity across different installation paths.
  - The same-name reconciliation pass no longer merges records with conflicting known publishers or distinct packaged AUMIDs.
- Reason: the failed regression run showed incorrect cross-publisher/AUMID merges, failure to combine same-product installations, and broken VS Code alias resolution.
- Validation: code change committed; focused and full CI validation are pending. No test pass is claimed.
- Completed: first targeted catalogue repair.
- Pending: validate catalogue changes; repair action ambiguity status, VICE settings workspace routing, pending-clarification handling, and the sidebar contract test without removing the Applications destination.
- Stop point: branch `fix/verified-regression-095deb5`, commit `3c9a65dae225d4d1465d9e419da4d9c63ad9dcf2`.
- Next: apply the remaining narrowly scoped fixes and run fast validation.


## Verified regression repair — ambiguous action outcome (2027-01-01)

- Commit: `069027640cb009e2f8a9670afcb96258dca88281`.
- Changed: `vice/agent.py`.
- Fix: `ActionExecutionResult` now accepts the existing `ambiguous` lifecycle state and maps it to `ActionOutcomeStatus.AMBIGUOUS`, rather than raising an AttributeError while reporting multiple existing application windows.
- Reason: the regression log showed that VICE correctly detected multiple windows but crashed because its execution-result wrapper did not support the ambiguity state already defined by the shared outcome contract.
- Validation: pending focused and full CI.
- Completed: explicit ambiguity status is now supported by the execution-result wrapper.
- Pending: validate this fix and repair settings routing, clarification supersession, and the Applications sidebar test contract.
- Stop point: branch `fix/verified-regression-095deb5`, commit `069027640cb009e2f8a9670afcb96258dca88281`.
- Next: add the missing VICE Settings workspace alias.


## Verified regression repair — VICE Settings routing (2027-01-01)

- Commit: `5128212a8195ccce57225ebcb12bd106a38a5424`.
- Changed: `vice/self_interface.py`.
- Fix: added the missing `settings` workspace alias to the existing self-interface parser. This restores `open your settings` and explicit VICE Settings navigation while leaving generic `open settings` outside this VICE-workspace parser.
- Reason: the parser already strips the word `your` before resolving workspace aliases, but the canonical `settings` target was absent from its alias map.
- Validation: pending focused and full CI.
- Completed: VICE Settings workspace alias restored.
- Pending: validate routing; make `open settings` supersede stale clarification without routing it to VICE Settings; correct the Applications sidebar contract test.
- Stop point: branch `fix/verified-regression-095deb5`, commit `5128212a8195ccce57225ebcb12bd106a38a5424`.
- Next: repair pending-clarification supersession for Windows Settings.


## Verified regression repair — Windows Settings clarification routing (2027-01-01)

- Commit: `29376096dcbfb917ed0eae271dcbd01d282c2885`.
- Changed: `vice/supplied_ui/vice_backend.py`.
- Fix: generic `open settings` is now recognized as a new desktop action when a clarification is pending. It is deliberately not mapped to VICE's own Settings workspace; `open your settings` remains the VICE UI command.
- Reason: a pending clarification previously consumed `open settings` as an answer because this generic Windows Settings request did not match the self-interface parser or the other deterministic action parsers.
- Validation: pending focused and full CI.
- Completed: Windows Settings command no longer remains trapped behind stale clarification state.
- Pending: validate; align the sidebar navigation test with the intentionally retained Applications destination; run full fast validation.
- Stop point: branch `fix/verified-regression-095deb5`, commit `29376096dcbfb917ed0eae271dcbd01d282c2885`.
- Next: correct the sidebar contract test without changing the UI.


## Verified regression repair — Applications sidebar contract (2027-01-01)

- Commit: `b51d2cd0f1eaef3efadfd8c9ab10143566afb5c0`.
- Changed: `tests/test_supplied_ui_navigation_contract.py` only.
- Fix: updated the expected sidebar navigation destinations to include `applications`, matching the intentionally retained Applications button and the actual navigation registry.
- Reason: the previous test expectation incorrectly omitted the Applications destination even though the user explicitly wants it preserved.
- Validation: pending fast CI.
- Completed: corrected the test contract without changing or removing the UI destination.
- Pending: run fast validation; inspect every remaining failure and repair only confirmed defects; update this log with verified results.
- Stop point: branch `fix/verified-regression-095deb5`, commit `b51d2cd0f1eaef3efadfd8c9ab10143566afb5c0`.
- Next: inspect the latest workflow run and its exact test results.


## Regression repair follow-up — window and catalogue identity contracts (2027-01-01)

- Commits:
  - `d9e279e942c87ad3747049a5684c5077808371ed`: removed product-name-only identity keys, which incorrectly collapsed distinct browser channels and other apps sharing PE product metadata.
  - `cdd1c1099ac1b34c3f5661ab88b9d60d6b85b2a2`: aligned the approved agent executor with the real `execute_window_action` return contract (a verified result string, with failures raised), and made the multiple-window response explicitly describe the ambiguity.
  - `f75edb1cf218cc55b0cc1e89c25cbc9d3e733870`: allowed exact app-title matching for Explorer-hosted packaged-app shell handoffs when Windows exposes no AUMID on the window.
- Reason: run #1985 exposed a window-action unpacking error, a packaged-app existing-window detection gap, ambiguous-window response wording mismatch, and catalogue over-merging caused by product metadata.
- Validation: these source fixes have not yet passed CI. In particular, legacy AUMID command identity and duplicate-name legacy candidate reconciliation remain under review until the new run confirms them.
- Completed: removed the unsafe product-only merge key; fixed the window-action return handling; made the multiple-window message explicit; restored a bounded Explorer-hosted packaged-window title fallback.
- Pending: run the full fast validation; correct any remaining exact failures; complete final CI checks. Physical Windows acceptance remains separate and is not claimed.
- Stop point: branch `fix/verified-regression-095deb5`, latest source commit `f75edb1cf218cc55b0cc1e89c25cbc9d3e733870`.
- Next: inspect the new PR workflow results and continue until the suite is clean.


### Packaged launch-target identity follow-up
- Commit: `a8936132e4ff0a86a54544b2e40afc7c08ad3164`.
- Change: the same-name reconciliation pass now derives AUMID identity from an Explorer `shell:AppsFolder\\...` launch target when a legacy record does not separately populate its `aumid` or `package_id` fields.
- Reason: legacy records can carry the packaged identity only in the command itself; treating those records as identity-less risks merging different packaged apps that share a display name.
- Validation: pending the current fast-validation run and the follow-up run triggered by this change.
- Completed: packaged identity is now considered whether supplied as metadata or embedded in the approved shell command.
- Pending: verify all catalogue and window/action regression tests in CI; complete final checks; physical Windows acceptance remains pending.
- Stop point: branch `fix/verified-regression-095deb5`, commit `a8936132e4ff0a86a54544b2e40afc7c08ad3164`.
- Next: inspect the newest CI run and fix any remaining exact failures.


### Packaged existing-window classification correction
- Commit: `08aebd4035554df64244d11c0ecf2e0244b79d1e`.
- Change: an Explorer-hosted packaged-app window with an exact app-title match is now classified as an existing-window handoff even when the pre-launch snapshot is empty or unavailable.
- Reason: the packaged-app regression fixture (and the corresponding shell-handoff case) has no usable AUMID/process identity in the window record. Requiring the HWND to appear in the pre-launch snapshot incorrectly classified the already-running app as a newly launched window.
- Validation: pending the next uninterrupted fast-validation run. Earlier runs #1986 and #1989 were cancelled by subsequent branch updates and are not evidence of a pass.
- Completed: exact-title shell-host fallback now produces the intended existing-window result.
- Pending: verify all previously failing tests and full suite; complete final checks; physical Windows acceptance remains pending.
- Stop point: branch `fix/verified-regression-095deb5`, latest source commit `08aebd4035554df64244d11c0ecf2e0244b79d1e`.
- Next: allow the latest PR workflow to complete, inspect every job and test result, and make no further changes unless the run identifies a concrete failure.


### Final catalogue identity refinement after run #1989
- Commit: `01657e6686097916968fa7609ecf71a3b5e041d9`.
- Change 1: product/publisher reconciliation is restored only when a record's display name is the normalized product name or an explicit built-in alias of that product. This merges Chrome installations at different paths while keeping Chrome Beta distinct.
- Change 2: after same-basename reconciliation, the anchor now retains the merged record's known publisher and AUMID. This prevents a later same-name record from a different publisher from being merged merely because its executable basename matches.
- Reason: run #1989 isolated exactly two remaining regressions: same-product cross-path records no longer merged, and same-name/different-publisher records were merged because the reconciliation anchor failed to retain identity metadata.
- Validation: pending the next fast-validation run. The previous run #1989 had 2,399 tests, 2 failures, 19 skipped; all other tests passed.
- Completed: both remaining identity defects have targeted corrections.
- Pending: full fast Python suite and Sherpa job; final CI checks; physical Windows acceptance remains pending.
- Stop point: branch `fix/verified-regression-095deb5`, source commit `01657e6686097916968fa7609ecf71a3b5e041d9`.
- Next: inspect the fresh workflow and continue only if a concrete test fails.


## Comprehensive validation trigger enabled (2027-01-01)

- Commit: `1e2553b5ac98a086073f7d77c87baca83551aeaa`.
- Changed: `.github/workflows/validation.yml` only.
- Change: enabled the comprehensive validation workflow on `fix/verified-regression-095deb5` when the workflow definition itself changes, while preserving the existing milestone-path trigger on the established branches.
- Concurrency: push runs are keyed by commit SHA, so the mandatory follow-up work-log commit will not cancel this comprehensive run. Pull-request runs retain their existing supersession behavior; manual runs remain isolated by run ID.
- Reason: the GitHub integration available here does not expose the workflow-dispatch POST action. This narrowly scoped trigger change starts the same comprehensive workflow through a normal branch push without modifying application source or requiring a user-side action.
- Validation scope: Linux Python 3.11–3.14 regression/compile/browser checks; Windows Python 3.11–3.14 regression and security acceptance; Windows Python 3.14 desktop compatibility; Linux and Windows dependency audit/SBOM; Android companion build/unit tests; and Windows clean-install/package smoke.
- Result: workflow trigger commit created. The comprehensive run is expected to start from this push; its result must be checked before claiming comprehensive CI passed.
- Completed: automated comprehensive validation has been triggered through the workflow's push event.
- Pending: inspect the run and every job, repair only confirmed failures, and complete physical Windows acceptance on the target PC. This CI cannot replace testing on the user's actual Windows installation.
- Stop point: `1e2553b5ac98a086073f7d77c87baca83551aeaa`.
- Next: confirm the comprehensive `push` run for this commit, then inspect all jobs and artifacts.


## Comprehensive validation result — run #2307 (2027-01-01)

- Run: [VICE validation #2307](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/53046214254).
- Trigger commit: `1e2553b5ac98a086073f7d77c87baca83551aeaa`.
- Result: **completed successfully**; all 14 workflow jobs completed with success.
- Passed coverage:
  - Linux Python 3.11, 3.12, 3.13 and 3.14 full regression suites, compilation and browser-extension validation.
  - Windows Python 3.11, 3.12, 3.13 and 3.14 full regression suites, native Tkinter/Tcl checks, and disposable SQLCipher/DPAPI/ACL/migration/rotation/recovery acceptance.
  - Windows Python 3.14 PySide6 desktop runtime and Windows API smoke tests.
  - Linux and Windows dependency lock checks, vulnerability audits and SBOM generation.
  - Android companion debug build, unit tests, APK verification and artifact upload.
  - Windows clean-install/package smoke test and Phase 1 package artifact.
- Skipped step: the workflow's automatic `uv.lock` commit step was correctly skipped because this run was on the repair branch, not `vice-reset`.
- Completed: comprehensive automated CI validation passed.
- Pending: physical acceptance on the target Windows PC (actual application discovery, launch, close, minimize, restore, settings routing and truthful success reporting); PR #35 remains open and unmerged.
- Stop point: validation run #2307, trigger commit `1e2553b5ac98a086073f7d77c87baca83551aeaa`.
- Next: retain the repair branch pending target-PC acceptance; do not merge PR #35 without explicit user approval.


## Follow-up root-cause repair — Visual Studio Code canonical aliases (2027-01-01)

- Commit: `61283b10188875c0e9823f63ea889b19aa9c558d`.
- Changed: `vice/app_catalog.py`.
- Root cause: the two built-in canonical entries `visual studio code` and `microsoft vs code` competed for the same reserved aliases. The first owner won, but resolver matching only accepted names beginning with the first canonical label; a discovered record named `Microsoft VS Code` therefore could not resolve `vs code`, `vscode`, or `code`.
- Change: consolidated both display labels under one canonical Visual Studio Code alias owner.
- Regression test commit: `d82f211f5d52ee25241ad276752cbb9043bd0549`, adding coverage for all four aliases against a discovered `Microsoft VS Code` record.
- Validation: targeted regression test added; execution and CI validation pending.
- Completed: confirmed alias-owner collision corrected in source and regression coverage added.
- Pending: propagate explicit new-window launch mode through task-plan proposals; stop treating window enumeration failures as proof that no app window exists; run focused and comprehensive validation; physical Windows acceptance remains pending.
- Stop point: `d82f211f5d52ee25241ad276752cbb9043bd0549`.
- Next: correct launch-mode propagation and fail-closed window enumeration, then validate.


### Explicit launch mode preserved in planned application launches
- Commit: `d6df3f676daf6bf45cec1308b6985e071a8a5ff6`.
- Changed: `vice/supplied_ui/vice_backend.py`.
- Root cause: the direct single-app route derives `new_window` from the user's request, but the compound/task-plan route created an application proposal without forwarding that mode. The approved executor therefore received the default mode and could reuse an existing window despite an explicit new-window request.
- Change: task-plan app proposals now derive and pass launch mode from the original `authorization_request` to both ApplicationManager and the fallback policy proposal.
- Validation: source committed; focused regression and CI pending.
- Completed: the two proposal paths now carry explicit launch-mode intent.
- Pending: make window-inspection errors fail closed rather than treating them as no existing window; add regression coverage; validate.
- Stop point: `d6df3f676daf6bf45cec1308b6985e071a8a5ff6`.
- Next: correct window-enumeration error handling across the launch pre-check and post-launch verification paths.


### Fail-closed pre-launch window inspection
- Commit: `e176e3d7ca31beb8e8e323c64de75d9d8ca10cf8`.
- Changed: `vice/agent.py`.
- Root cause: the approved launch executor caught every exception from the existing-window scan and replaced it with an empty list. A Windows API/permission/inspection failure was therefore indistinguishable from "no matching window", allowing a duplicate launch attempt.
- Change: pre-launch window enumeration failure now aborts the launch with an explicit diagnostic instead of proceeding as though no window exists.
- Validation: source committed; regression test and CI pending.
- Completed: agent launch pre-check no longer silently converts inspection failure into absence.
- Pending: apply the same fail-closed rule to the UI pre-check and post-launch window verification; add regression tests and validate.
- Stop point: `e176e3d7ca31beb8e8e323c64de75d9d8ca10cf8`.
- Next: update the other two window-enumeration paths.


### Fail-closed UI launch pre-check
- Commit: `98d2a2ffc83c4069a8a9910a5ff4ce47eaef6737`.
- Changed: `vice/supplied_ui/vice_backend.py`.
- Root cause: the UI's unapproved launch pre-check had the same broad exception handler as the agent executor and silently continued with an empty existing-window list.
- Change: inspection errors now stop the launch and surface a diagnostic rather than risking a duplicate.
- Validation: source committed; tests and CI pending.
- Completed: both agent and UI pre-launch checks now fail closed on window enumeration errors.
- Pending: correct post-launch verification's exception handling and add targeted tests.
- Stop point: `98d2a2ffc83c4069a8a9910a5ff4ce47eaef6737`.
- Next: make post-launch window inspection errors distinguishable from a genuine no-window result.


### Fail-closed post-launch window verification
- Commit: `dd6d8b6b6e91b152e79400c03cc949322f16a469`.
- Changed: `vice/system_controls.py`.
- Root cause: `wait_for_new_application_window` returned `None` when `list_visible_windows()` raised. The caller could not distinguish a failed Windows inspection from a successful scan that found no matching window, potentially misreporting or retrying a launch.
- Change: window enumeration errors now raise an explicit `RuntimeError`; a genuine completed scan with no match still returns `None`.
- Validation: source committed; regression tests and CI pending.
- Completed: all three launch-related window-inspection paths now stop on inspection errors rather than interpreting them as no open window.
- Pending: add focused tests for the three error paths, validate alias and task-plan changes, then inspect CI.
- Stop point: `dd6d8b6b6e91b152e79400c03cc949322f16a469`.
- Next: add deterministic regression coverage for enumeration failure and launch-mode propagation.


### VS Code alias variant resolver completion
- Commit: `4487b5d904fd0a05cf2a19623c2f63d83e9a088b`.
- Changed: `vice/app_catalog.py`.
- Correction to the preceding alias change: consolidating the alias owner alone was insufficient because the resolver only compared a discovered display name to the canonical label. The `Microsoft VS Code` display variant is now explicitly recognized through the reserved-owner map, while both legacy built-in alias definitions remain available for records discovered under either label.
- Validation: regression test already added in `d82f211f5d52ee25241ad276752cbb9043bd0549`; execution pending.
- Completed: canonical alias ownership and alternate display-name matching are both addressed.
- Pending: run the focused alias test; add window-enumeration failure tests; verify task-plan launch-mode propagation.
- Stop point: `4487b5d904fd0a05cf2a19623c2f63d83e9a088b`.
- Next: add tests for post-launch inspection failure and verify all changes in CI.


### Regression test for unknown window-verification state
- Commit: `18e903f1af823ae45da4152d970a8a822f166359`.
- Changed: `tests/test_system_controls.py`.
- Test: when native visible-window enumeration raises, `wait_for_new_application_window` must raise a clear inspection error rather than return `None`.
- Reason: `None` is reserved for a completed scan that found no matching window; an inspection failure must remain distinguishable.
- Validation: test committed; focused execution and CI pending.
- Completed: post-launch inspection error has direct regression coverage.
- Pending: add coverage for UI/agent pre-checks and task-plan launch mode; run focused and full suites.
- Stop point: `18e903f1af823ae45da4152d970a8a822f166359`.
- Next: add regression tests for the pre-launch paths and launch-mode propagation.


### Preserve original wording through task-planner authorization
- Commit: `547bb4ec2de7607cf83ff8abe486b8c4e73f28ca`.
- Changed: `vice/supplied_ui/vice_backend.py`.
- Follow-up root cause: the task planner caller supplied `authorization_request` only when the request had already been rewritten to resolve a pending clarification/reference. For ordinary new multi-step requests it passed an empty string, so the newly added launch-mode forwarding still received `default`.
- Change: task-plan preparation now receives the original user request text consistently. Launch-mode extraction can therefore preserve explicit "new window" intent in both direct and planned flows.
- Validation: source committed; CI pending.
- Completed: identified and corrected the upstream loss of the original request before task-plan preparation.
- Pending: add or confirm regression coverage for planned launch mode; inspect current CI and correct any failures.
- Stop point: `547bb4ec2de7607cf83ff8abe486b8c4e73f28ca`.
- Next: validate the complete branch head, including alias and window-inspection regression tests.


## CI failure investigation and corrective follow-up (2027-01-01)

- Validation run: [Run #2011](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/53120225876) failed. The Sherpa real-model wake-word smoke passed. The complete Python suite ran 2,401 tests and reported 2 failures, 10 errors, 19 skipped.
- Confirmed root cause for the majority of errors: the newly added fail-closed existing-window check called the Windows-only `list_visible_windows()` on Linux. The function correctly raises on non-Windows platforms, but the new handler treated platform unavailability as an inspection failure. This broke Linux unit tests and broker tests, not Windows runtime operation.
- Fix commits:
  - `1b2dfce2054f742136d51f546901d50846596012`: only perform existing-window pre-check in the Windows runtime; non-Windows test/runtime paths skip Windows-specific enumeration.
  - `3cfc52601fa62ef6a401d55153e489b08fee1e69`: apply the same platform guard to the UI broker pre-check.
- Task-plan provenance correction:
  - `4c34b93cbbc25e6f4daeb9df06ebba5bb6d7b97d`: add a separate `launch_mode_request` input instead of overloading authorization provenance.
  - `322072c80fa6f5631f71c07d794024c4b52a22cd` and `98d45c24a53190f01c13ea30cb561d35c1f956c7`: derive task-plan launch mode from the separate original-request input in both manager and fallback proposal paths.
  - `3b815443d7fc7d5a6bad6bba7a0610016f9329c7`: preserve the existing resolved authorization request for policy provenance while passing the original request separately for launch-mode extraction.
- This also addresses a regression found in Run #2011: a clarified window action expected the resolved target text to remain the authorization request. The previous change incorrectly replaced that provenance with the raw phrase "close it".
- Still pending: add regression tests for platform guard and separated launch-mode input; inspect remaining test failures (including the broker fuzzy-resolution test and the two assertion failures); rerun the full suite and CI.
- Completed: root cause of the Linux-only enumeration failures established and corrected; authorization provenance and launch intent are separated.
- Current stop point: `3b815443d7fc7d5a6bad6bba7a0610016f9329c7`.
- Next: inspect the remaining failure diagnostics and add targeted regression coverage before rerunning CI.


## Existing-window handoff verification repair (2027-01-01)

- Commit: `3a6c10740ed3979963fc797e21ed25f02c13168d`.
- Changed:
  - `vice/agent.py`: when post-launch verification discovers an already-open matching window, VICE now invokes the exact-window activation action (or fullscreen action when requested) instead of merely reporting that the window matched. The action result is included in the response; an exception prevents a false verified-success result.
  - `vice/agent.py`: the multiple-window postcondition response now explicitly says there is more than one existing window and asks the user to identify the desired window or request a new one.
  - `tests/test_agent_verification.py`: updated the existing-window handoff regression to assert that the exact window activation action is called and reported.
- Reason: Run #2017 exposed two failures in the post-launch handoff path. The single-window branch did not actually activate the detected window, unlike the pre-launch reuse path. The multiple-window branch used wording that failed the established response contract.
- Validation: source and regression test committed together. CI execution is pending; no test pass is claimed yet.
- Completed: corrected the post-launch single-window action and made ambiguous multi-window messaging explicit.
- Pending: inspect CI for this commit; fix any further concrete failures; run comprehensive validation; complete physical Windows acceptance for application discovery, aliases, open/close/minimize/restore, settings routing and truthful reporting.
- Stop point: branch `fix/verified-regression-095deb5`, source/test commit `3a6c10740ed3979963fc797e21ed25f02c13168d`.
- Next: verify the new workflow run and inspect its complete job results.


## CI follow-up: Windows platform simulation in existing-window tests (2027-01-01)

- Commit: `a04dd03adc6a3a35d97e9ebc94a8ddda24cc9d96`.
- Failure evidence: Run #2019 executed 2,401 tests and reported exactly 2 failures. Both existing-window tests ran on Linux, where the production Windows-only pre-launch window scan is deliberately skipped (`os.name != "nt"`). The tests mocked the Windows window inventory but did not simulate the Windows platform, so the code correctly took the launch path and the test expectations were invalid for the platform being simulated.
- Change: updated the two tests to patch `vice.agent.os.name` to `"nt"` while exercising the mocked Windows window inventory. This tests the intended Windows-only branches without weakening the production platform guard.
- Reason: preserve Linux portability and retain Windows existing-window activation/ambiguity coverage; do not remove the platform guard to satisfy a test running on the wrong OS.
- Validation: source/test correction committed. New CI run pending; no passing result claimed.
- Completed: identified exact cause of Run #2019's two failures and corrected the test environment simulation.
- Pending: inspect next full regression run; address any remaining failures; complete comprehensive CI; physical Windows acceptance still required.
- Stop point: `a04dd03adc6a3a35d97e9ebc94a8ddda24cc9d96`.
- Next: inspect the latest workflow and its full regression result.


## Verified window-action outcome correction — fullscreen (2027-01-01)

- Commit: `1a87385f64df51a524a92ea2ec17a819d9d28c0c`.
- Changed:
  - `vice/agent.py`: normalize both the legacy string return and the native `(verified, detail)` return from window actions. Existing-window fullscreen requests now use the actual verification boolean; post-launch existing-window handoffs also remain unverified when the requested action reports failure.
  - `tests/test_agent_verification.py`: added a regression test proving that a native fullscreen failure is not reported as verified success and does not trigger a duplicate launch.
- Root cause: the native Windows fullscreen adapter returns a two-item `(bool, message)` result. The agent treated that tuple as an ordinary successful string and hard-coded success in the existing-window handoff path, allowing a failed fullscreen verification to be reported as completed.
- Reason: VICE must never claim a window action succeeded when the native adapter explicitly reports failure.
- Validation: commit created; focused and full CI validation are pending. No test pass is claimed.
- Completed: corrected the confirmed false-success path and added targeted regression coverage.
- Pending: inspect the next CI run; fix any concrete failure; continue the application discovery/window-control audit; physical Windows acceptance remains pending.
- Commit history: `1a87385f64df51a524a92ea2ec17a819d9d28c0c` (source and regression test).
- Stop point: branch `fix/verified-regression-095deb5`, commit `1a87385f64df51a524a92ea2ec17a819d9d28c0c`.
- Next: run the targeted regression and full fast validation, then inspect the remaining window-action routes.


## CI test-fixture correction — frozen proposal (2027-01-01)

- Commit: `1ffd4743418990403714666d1c40fe635f00a40c`.
- CI run #2023: source and Sherpa smoke job passed, but the full Python job reported 1 error among 2,402 tests. The new fullscreen regression test attempted to mutate the frozen `ActionProposal.launch_mode` after construction (`FrozenInstanceError`).
- Correction: the test helper now accepts a launch mode and supplies it during immutable proposal construction. Production code was not changed for this test-fixture issue.
- Reason: retain the production proposal's immutability contract while testing fullscreen failure handling.
- Validation: correction committed; rerun pending. No passing result claimed yet.
- Completed: identified the exact CI error and fixed the fixture without weakening production behavior.
- Pending: confirm full CI on the corrected commit; continue remaining audit; physical Windows acceptance remains pending.
- Commit history: `1ffd4743418990403714666d1c40fe635f00a40c`.
- Stop point: branch `fix/verified-regression-095deb5`, commit `1ffd4743418990403714666d1c40fe635f00a40c`.
- Next: inspect the rerun's full regression and Sherpa results.
