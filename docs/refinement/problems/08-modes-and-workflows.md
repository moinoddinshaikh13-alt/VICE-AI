# Category 08 — Modes and Workflow Orchestration

**Status:** RECORDED / AUDIT REQUIRED  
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
