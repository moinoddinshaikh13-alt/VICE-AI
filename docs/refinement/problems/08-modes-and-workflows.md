# Category 08 — Modes and Workflow Orchestration

**Status:** SOURCE IMPLEMENTATION + TIER 1 VALIDATED — Tier 2 milestone validation pending; target-device acceptance pending  
**Priority range:** P0–P2  
**Problem IDs:** MODE-001…MODE-011

## Desired experience

Modes should configure the environment and coordinate real capabilities, not merely change a label, prompt or model selector. There remains one VICE assistant and one conversation history.

## MODE-001 — Shared workflow coordinator
**Priority:** P1 · **Status:** RECORDED

**Expected:** A single coordinator defines preconditions, ordered steps, rollback, completion checks and recovery for modes. Do not create six independent assistants.

**Acceptance:** Mode definitions use shared services and state machine; no duplicated schedulers or action engines.

## MODE-002 — Standard Mode
**Priority:** P1 · **Status:** RECORDED

**Expected:** General assistant behaviour, conversation, supported local actions and current capability awareness. It should be the safe default environment.

**Acceptance:** Mode entry/exit preserves context and background service state.

## MODE-003 — Gaming Mode
**Priority:** P0 · **Status:** PARTIALLY IMPLEMENTED / CI-VALIDATED; full workflow and physical acceptance pending

**Expected sequence:** Identify selected game; validate target; save recoverable state; pause eligible background work; unload model/release resources as designed; launch game; verify game window; only then perform configured VICE minimization/exit transition. Recovery must restore scheduler state if anything fails.

**Acceptance:** Every step, failure path and rollback tested. Do not close VICE on unverified launch.

**Implementation update (2026-12-18):** Gaming Mode now proceeds to its existing close/minimize transition only after a verified window-level launch result. An unverified handoff returns a non-success outcome, so the UI keeps VICE open and follows its existing recovery path. Automated tests cover this contract; full mode workflow and physical HP Victus acceptance remain pending. Commit: 40ec5843e1c32ca5b5973fe61f8013f1810f1c04.

## MODE-004 — Work Mode
**Priority:** P1 · **Status:** RECORDED

**Current finding:** Split-screen Work Mode is disabled in current UI/backend.

**Expected:** Prepare ChatGPT and VS Code workspace and arrange a configurable approximately 50/50 layout where supported. If app/window layout is unavailable, explain and offer a safe alternative; do not claim it happened.

**Acceptance:** Windows layout tests at different display sizes/scaling; unavailable app handling.

## MODE-005 — Study Mode
**Priority:** P2 · **Status:** RECORDED

**Expected:** Preserve the existing focus timer; provide consistent study session controls and truthful timer state. Avoid resetting an active session unexpectedly.

**Acceptance:** Start/pause/resume/reset and persistence tests.

## MODE-006 — Coding Mode
**Priority:** P1 · **Status:** RECORDED

**Current finding:** Mode is largely a Think selection rather than a complete development environment workflow.

**Expected:** Offer/prepare selected development tools, project context and relevant workspace. Ask which project if ambiguous; do not install tools without approval.

**Acceptance:** Existing tools detected, missing tool reported, project selection and safe setup tests.

## MODE-007 — Relax Mode
**Priority:** P2 · **Status:** RECORDED

**Current finding:** Controls are disabled/incomplete.

**Expected:** Configurable power-saving profile, Videos/media folder access and natural media search/playback using only installed/observable players. Do not pretend to stream or play unsupported services.

**Acceptance:** Power settings and player state verified; restore previous settings on exit.

## MODE-008 — Mode transitions and restoration
**Priority:** P1 · **Status:** RECORDED

**Expected:** Switching modes handles active tasks, pending approvals, model state, scheduler and windows safely. Restore prior settings after exit or failure.

**Acceptance:** Transition matrix, interrupted transition and crash-recovery tests.

## MODE-009 — Mode descriptions match actual behaviour
**Priority:** P0 · **Status:** RECORDED

**Expected:** UI labels, assistant answers, documentation and actual workflow must agree. Do not advertise a feature as working when disabled or absent.

**Acceptance:** Automated mode registry consistency tests.

## MODE-010 — Background tasks and scheduler lifecycle
**Priority:** P1 · **Status:** RECORDED

**Expected:** Clearly state whether tasks run only while VICE is open, require foreground approval, or support background execution. Preserve conservative recovery and do not run unapproved tasks after restart.

**Acceptance:** Sleep/resume, restart, missed schedule, duplicate prevention and approval tests.

## MODE-011 — Modes are executable PC environment workflows, not separate assistants
**Priority:** P1 · **Status:** RECORDED

**Problem / clarification:** The user clarified that modes are intended as task-specific desktop environment configurations. They are not six separate assistants or separate chat products, and selecting a mode must do more than change a label or display a decorative panel.

**Expected design:**
- Keep one VICE assistant and one shared general interaction surface; voice remains available while any mode is active. Do not duplicate the Standard chat history under every mode-specific panel.
- Standard: general conversation and everyday supported PC control.
- Gaming: prepare the gaming environment, manage the configured performance/resource workflow, expose the game launcher and launch the selected game with verified outcome.
- Work: open ChatGPT and VS Code and arrange them side by side where supported; restore the prior layout on exit.
- Study: activate the study environment and focus workflow while preserving the timer's existing state correctly.
- Coding: prepare the development environment and selected tools/project context; do not install missing tools without approval.
- Relax: apply the configured power-saving profile, open the Videos/media folder and support natural-language media selection/playback only through installed and observable players.
- Mode activation, active-mode commands, exit and restoration are distinct workflow stages. Each stage needs preconditions, ordered actions, verification, rollback and truthful status.

**Acceptance:** Mode transition/workflow tests prove selecting a mode executes its configured real tasks, shared voice/chat interaction remains available, history is not duplicated or lost, and exiting restores applicable prior settings/windows. Missing apps, unsupported layout/power controls and unobservable media state must be reported honestly.


## Source reconciliation and Category 08 implementation batch — 2026-12-20

All eleven IDs were checked against the active branch, the supplied UI, the action broker, the scheduler and existing tests. The confirmed defects were the label-only mode selector, the Study timer resetting to 25 minutes on every entry, missing mode-session restoration, and disabled/incomplete Work/Coding/Relax panels. The implementation uses one shared `ModeWorkflowCoordinator`; it does not create per-mode assistants, histories, schedulers or action brokers.

| ID | Reconciled source status | Implementation/evidence | Remaining acceptance |
|---|---|---|---|
| MODE-001 | Implemented in source | `vice/mode_workflows.py` owns validated mode IDs, one original environment snapshot, idempotent transitions, rollback and Standard restoration. | Exercise all transitions on Windows. |
| MODE-002 | Implemented in source | Standard is the safe startup/default mode; it retains the shared assistant, context, capability facts and supported action broker. | Verify startup/exit on target desktop. |
| MODE-003 | Implemented in source; device acceptance pending | Existing Gaming workflow checkpoints scheduler state, unloads models, launches the selected game, requires verified window outcome before closing, and recovers scheduler preference. | Installed-game launch and rollback on HP Victus. |
| MODE-004 | Implemented with verified side-by-side layout and safe fallback | Work Mode opens ChatGPT through the default browser and launches discovered VS Code. When exactly one visible ChatGPT and one VS Code window are present, VICE arranges them left/right on the selected primary work area, verifies geometry, and restores prior positions for existing windows when leaving Work Mode. Missing/ambiguous windows or layout failures fall back to manual arrangement without claiming success. | Verify browser title matching, multi-monitor layout, geometry and restoration on Windows. |
| MODE-005 | Implemented in source | Study timer uses an absolute UTC deadline, persists remaining time, supports start/pause/resume/reset, preserves time across mode switches, and recovers paused after restart rather than silently resuming. | Sleep/resume and timer-completion acceptance on Windows. |
| MODE-006 | Implemented with explicit CLI fallback | Coding Mode enables the existing Think/reasoning toggle, opens installed VS Code, and offers project-folder selection through the VS Code executable when available. If the CLI is unavailable, it explains the manual File > Open Folder fallback; it never installs tools. | Test VS Code variants and project CLI on target PC. |
| MODE-007 | Implemented with OS capability fallback | Relax Mode checkpoints the current power-plan GUID, activates the built-in Power saver plan only when present and read-back verified, opens the Videos known folder, and exposes allowlisted media keys without claiming playback state. Exit and startup recovery restore the saved power plan. | Verify power-plan availability/restoration and installed media players on Windows. |
| MODE-008 | Implemented in source | Coordinator retains the original snapshot across non-standard mode switches; Standard/normal exit restores Think state, pauses and preserves Study timer, restores Relax power plan, and startup recovery retries a saved power checkpoint. | Interruptions, app crash and Windows sleep/resume acceptance. |
| MODE-009 | Implemented in source | Mode descriptions no longer claim notifications are muted, automatic tiling works, or unavailable media state is verified. | UI review on actual display sizes. |
| MODE-010 | Already implemented; retained | Background scheduler remains opt-in and queue-only: it creates foreground approval work and never executes scheduled actions in the background. Existing scheduler lifecycle, missed-run, single-instance, duplicate-claim and restart tests remain in the full suite. | Windows sign-out/sleep/resume and installed startup-worker acceptance. |
| MODE-011 | Already implemented; retained | All modes remain panels/workflows of one VICE instance; chat history, context, voice capture and shared request/action broker are not duplicated. | Cross-mode multi-turn hardware acceptance. |

### Safety and recovery boundaries

- Work Mode's browser handoff and VS Code launch are explicit consequences of selecting Work Mode; VS Code still passes through the existing action broker. Automatic window tiling remains unavailable and is not advertised as completed.
- Coding Mode never installs or downloads tools. Project selection is user initiated; if a safe VS Code CLI executable is not available on PATH, the user receives a manual fallback.
- Relax Mode changes only the existing built-in Power saver plan, and only after reading the prior GUID and confirming the new active GUID. The prior GUID is checkpointed before mutation and restored on exit/startup. If the plan is missing or read-back fails, VICE reports the limitation and retains recovery evidence.
- Media keys are allowlisted, but playback state is not independently verifiable. VICE reports the handoff rather than claiming media playback.
- Study timer is persisted in VICE config; after application restart, remaining time is recovered paused so no background countdown is silently resumed.
- Mode changes do not change notification preferences, database encryption, microphone privacy settings, scheduler enablement, model downloads or user project files.

The Category 08 implementation batch includes `vice/mode_workflows.py`, `vice/power_profiles.py`, the supplied UI/backend startup recovery, and regression tests in `tests/test_mode_workflows.py`, `tests/test_power_profiles.py`, and `tests/test_supplied_ui_modes.py`. Tier 1 complete-suite validation must pass on the exact category commit before closeout. Full cross-platform/package CI and physical Windows acceptance remain separate gates.


### Exact Tier 1 closeout — 2026-12-20

- Category implementation commit: `9ce9ddde7dd74f3f52ae41c6728ea8c7bf687082`.
- Fast validation Run #35: passed on that exact SHA; `1549 tests` passed; compileall passed.
- Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50534950932
- The first attempt exposed three test-fixture wiring errors and two superseded placeholder tests. The fixture was corrected and the two placeholder tests were replaced with assertions for the newly connected Work/Relax controls. The final exact-SHA run is green.
- Tier 2 13-job matrix is requested by the separate Category 08 milestone marker; physical HP Victus mode/power-plan/app acceptance remains pending.


### Work Mode window arrangement follow-up — 2026-12-21

Work Mode now uses the existing bounded Windows window-layout service instead of always requiring manual arrangement. It only moves one uniquely visible window whose title contains ChatGPT and one whose title contains Visual Studio Code; missing or duplicate targets fail closed. The two windows are placed left/right within the selected monitor work area, and geometry is read back before VICE reports success. If the second move fails, VICE attempts to restore both original geometries. Existing matching windows are snapshotted before Work Mode and restored by the original HWND/PID identity when available (with exact-title uniqueness as a fallback); new windows are not forcibly closed.

The UI retries visibility checks asynchronously for a bounded interval so the Qt event loop remains responsive. If VICE cannot identify or verify both windows, it gives a manual-arrangement fallback. Automated tests cover exact matching, missing/duplicate windows, rollback after a partial layout failure, and restoration. Physical multi-monitor/Windows acceptance remains required.


### Exact Work Mode follow-up validation — 2026-12-21

- Work Mode implementation and tests: `addeb052fb6ae65fd49daffb01e8b4c9338acca1`, `c3b5f7b73e01e8f100e8eaf592295ec23a3947d8`, `18cc59dda359321088e9f8169117fe939da551b1`, `6d25b5fb0e785fb7fed28e6fe01af23e370b8643`, `adb79662d70ef150ec397018b25f18e77cdfaf11`.
- Fast Validation Run #260 (ID `50686601609`) passed on exact SHA `adb79662d70ef150ec397018b25f18e77cdfaf11`: **1,760 tests passed, 16 skipped**, compileall and Sherpa real-model smoke passed.
- Comprehensive Tier 2 Run #2172 (ID `50686778569`) requested by marker commit `f770020d2536bdba894ca36fdd9384266c099eda`; outcome pending/in progress at this update.
- Physical HP Victus acceptance remains open. No main-branch changes.
