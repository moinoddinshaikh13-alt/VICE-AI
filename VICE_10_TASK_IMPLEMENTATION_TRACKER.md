# VICE — 10-Task Implementation Tracker

> **Historical requirements reference — not the active execution tracker.** This file preserves the original ten user-approved UI/product task requirements and historical implementation notes. It is not the source of truth for current branch, current task status, the 118-item catalogue, or current CI evidence. The active branch is `feature/vice-complete-refinement`. For current work, first read `docs/refinement/VICE_AI_MASTER_WORKING_DOCUMENT.md`, `CURRENT_STATE.md`, and `VICE_COMPLETE_REFINEMENT_TRACKER.md`; use the relevant current category specification and acceptance checklist. Historical branch names and status claims below must not be treated as current verification.

> **Purpose:** Preserve the original ten user-approved UI/product requirements and historical notes. Consult this only for the original task intent; current execution order and status are governed by `VICE_COMPLETE_REFINEMENT_TRACKER.md` and the current category specifications.

## Historical active-branch migration notice — 2026-12-17 (superseded; retained for audit history)

- Canonical active branch for all future work: `vice-v1-latest-ui-upload`.
- This tracker was copied from `feature/vice-v10-ui-rebuild` as the authoritative detailed task specification. Its historical implementation notes describe work performed on that source branch; they are not proof that those changes exist on the active branch.
- Canonical desktop UI is the standalone supplied UI (`vice/supplied_ui/main_window.py`, launched by `launch_vice.py`). Do not route normal startup through `vice/pyside6_app.py`, `vice/pyside6_v10.py`, or `main.py --pyside6`; do not add rollback/fallback UI modes or a second main-window implementation.
- GFG functionality is retired and must remain absent. Preserve unrelated Study Mode and Study Focus Timer functionality. Do not reintroduce GFG-specific pages, automation, integrations, or settings.
- For Tasks 1, 9 and 10, selectively port compatible service/policy/test changes and reimplement UI-specific behavior in `ViceMainWindow`. Do not merge the source branch wholesale. Verify every target-branch file before editing.
- The ten-task ordering and requirements below preserve historical product intent only; they do not override the current 118-item category execution tracker or current category specifications. Record current status and evidence only in `VICE_COMPLETE_REFINEMENT_TRACKER.md` and `CURRENT_STATE.md`.
>
> **Implementation order is fixed:** **1 → 9 → 10 → 3 → 7 → 8 → 4 → 5 → 2 → 6**.
>
> **Status rule:** A task may be marked `Completed` only after its implementation, focused tests, relevant regression tests, and required acceptance checks have passed. Code being present or a partial test pass is not completion. Record unverified physical-device checks separately.
>
> **Safety / preservation rules:** Do not break existing functionality. Read complete current files before editing. Treat the checked-out/current branch file as authoritative; do not copy old versions. Avoid unnecessary rewrites. Do not remove existing capabilities. Do not change database tables/columns unless necessary and explicitly justified. Preserve `main`; do not merge any PR or modify `main` without the user's explicit authorization. Do not claim success before verification.

## Project and execution baseline

- Repository: https://github.com/moinoddinshaikh13-alt/VICE-AI
- Default branch: `main` (must remain untouched by this work unless separately authorized).
- Historical implementation source: `feature/vice-v10-ui-rebuild` (PR #24, open/draft). Active implementation target: `vice-v1-latest-ui-upload`.
- Baseline observed at tracker creation: PR #24 head `64c43d5c6dca9a28ef0f405e19e8c2ab49183f86`; PR #24 is based on `feature/pyside6-desktop-ui`. This is a snapshot, not a promise that the branch head will remain unchanged.
- Existing related work includes a risk/permission-policy module and an extensive reliability/UI migration. Reuse and audit it; do not assume it fully satisfies the requirements.
- The v10 UI PR documents that the PySide6 UI is a presentation layer over existing VICE services. Preserve existing backend authorities, SQLite persistence, PolicyBroker, model routing, audio ownership and rollback/legacy path. Do not introduce a competing microphone/TTS engine or demo backend.
- Existing draft PRs and branches may contain overlapping or incomplete work. Inspect current live branch contents and commit history before making decisions.
- This tracker is now maintained on `vice-v1-latest-ui-upload`; `main` remains untouched.


## Active-branch compatibility audit — 2026-12-17

Target branch: `vice-v1-latest-ui-upload`. The task implementation source branch is `feature/vice-v10-ui-rebuild`. GitHub compare reports the branches diverged (78 commits ahead on the source branch and 1,016 commits behind relative to the selected comparison base); do not merge or cherry-pick the branch wholesale.

| Task | Source-branch evidence | Active-branch disposition |
|---|---|---|
| 1 — Risk-based approvals | Run #964 passed 996 tests, 9 skipped. Implementation includes PolicyBroker risk tiers and graceful exact-title WM_CLOSE path. | Target already has distinct, larger versions of `permission_policy.py`, `policy.py`, `system_controls.py`, `task_planner.py` and `agent.py`. Audit and selectively port missing behavior; do not replace these modules. Physical acceptance remains pending. |
| 9 — Sidebar/search | Run #974 passed 1,000 tests, 9 skipped; tests and implementation target `ViceV10Window` and inherited `ViceWindow`. | Not directly portable as UI code. Reimplement required sidebar/search behavior in `vice/supplied_ui/main_window.py` only after checking whether equivalent functionality already exists. Keep the target branch's existing conversation persistence and lifecycle. Visual acceptance remains pending. |
| 10 — Floating orb | Run #983 passed 1,007 tests, 9 skipped; code targets `vice/pyside6_v10.py` and `vice/floating_orb.py`. | Not directly portable as window code. Assess a single overlay adapted to the supplied `ViceMainWindow` and its existing orb/audio ownership. Do not add a second main window, alternate launcher, parallel audio engine, or duplicate orb ownership. Physical acceptance remains pending. |

Initial target/source file comparison found different blob contents and sizes for the shared backend modules. The target branch contains the standalone UI files `vice/supplied_ui/main_window.py`, `vice/supplied_ui/vice_backend.py`, `vice/supplied_ui/main.py`, and `launch_vice.py`; the source branch does not contain the supplied UI directory. This confirms that the source branch's v10 UI changes cannot be copied wholesale.

**No implementation code from the source branch has been merged or copied yet.** The next step is a call-path and behavior diff for Task 1, followed by target-UI-specific implementation for Tasks 9 and 10. Re-run focused and full CI on the active branch after each coherent integration batch. Keep `main` untouched and keep GFG removed.

### Active-branch Task 1 work started — 2026-12-17

- Selected working branch: `vice-v1-latest-ui-upload`. This is the single active implementation branch for all ten tasks; do not split implementation across branches.
- Task 1 remains first in the fixed order. The active branch's existing larger policy, executor and Windows-control modules are authoritative and must be extended in place.
- Added `window_action` to the direct-action set, but the bypass still requires `is_explicitly_requested` to match a supported window verb and target against the current user request. The PolicyBroker proposal, exact HWND/PID/title binding, one-use fingerprint approval, Emergency Stop and native WM_CLOSE behavior remain mandatory.
- Added regression cases: explicitly requested exact-target close/minimize/maximize/restore/focus may skip only the redundant second dialog; explanatory, negative, mismatched-target and cross-clause requests still require confirmation.
- Commits: policy change `e7a7f33913069e52e596a9b788973c93de86c83c`; regression test `2072a39817bec251f63c688923b2b0aa00214b44`.
- Windows CI runs #984 / 49930625564 and #985 / 49930631305 were created for these commits. At this update #984 was installing dependencies and #985 was pending. No test pass is claimed yet.
- Remaining Task 1 work: audit all active-branch UI/chat/voice/automation call sites; verify workflow-scoped routine authorization and high-risk pause boundaries; ensure unsaved-work close prompts remain safe; add route-level regression tests; run focused and full regression CI. Keep Task 1 In progress until evidence and physical Windows acceptance are recorded.

## Global definition of done

For every task:
1. Inspect the complete relevant implementation, callers, UI wiring, persistence/configuration, and existing tests before changing anything.
2. Write down the actual root cause(s), including every call path that creates the observed behaviour.
3. Implement the generalized solution in the correct shared layer rather than adding narrow special cases.
4. Preserve current functionality and backward compatibility unless the requirement explicitly changes it.
5. Add focused regression tests for the original failure and adjacent edge cases.
6. Run focused tests, then the relevant wider test groups and full available suite when practical.
7. Inspect test failures rather than dismissing, skipping, or weakening tests.
8. Record exact commands, pass/fail/skip counts, commit SHA, and any environment limitations below.
9. Separate automated test evidence from physical Windows/HP Victus acceptance. Never claim physical acceptance based on mocks.
10. Only then mark the task `Completed`. If any acceptance gate remains, use `Implemented — acceptance pending` or `In progress`, not Completed.

## Status dashboard

| Execution position | Task ID | Name | Status |
|---:|---:|---|---|
| 1 | 1 | Centralized risk-based approval system | **Implemented — Windows CI passed; physical acceptance pending** |
| 2 | 9 | Sidebar layout and recent-chat search | **Implemented on supplied UI — Windows CI passed; visual acceptance pending** |
| 3 | 10 | Floating VICE Orb and app-launch transition | **Implemented — latest CI validation passed; physical acceptance pending** |
| 4 | 3 | Notification system redesign | **Implemented — CI passed; Windows visual acceptance pending** |
| 5 | 7 | Gaming Mode redesign and game management | **In progress — automated validation passed; Windows GPU/resource acceptance pending** |
| 6 | 8 | Application launcher visual grid | **Implemented — Windows CI passed; physical visual acceptance pending** |
| 7 | 4 | Intelligent, concise chat communication | **Implemented — Windows CI passed; HP Victus acceptance pending** |
| 8 | 5 | Intelligent, concise voice communication | **Implemented — automated Windows CI passed; physical voice/TTS acceptance pending** |
| 9 | 2 | Wake Word and microphone reliability | **Implemented — automated Windows CI passed; physical Windows microphone acceptance pending** |
| 10 | 6 | Intelligent system-wide application recognition | **Implemented — Windows CI passed; release-manifest integrity verified; physical acceptance pending** |

---

# Task 1 — Centralized risk-based approval system

**Execution position:** 1  
**Status:** Implemented — Windows CI passed; physical acceptance pending  
**User's intent:** Routine, reversible actions should not repeatedly interrupt the user for approval. Approval should be reserved for genuinely critical, destructive, irreversible, privacy-sensitive, security-sensitive, or high-impact actions. The policy must be consistent regardless of whether the action was initiated from a UI button, voice, chat, or an automated/long-running workflow.

## Observed problems

- Clicking applications in the VICE UI asks for approval before opening them.
- Closing applications through the UI asks for approval.
- Direct voice/chat commands such as “Open Notepad” do not ask for approval, creating inconsistent behaviour between entry points.
- Minimizing and restoring VICE also ask for approval.
- Long-running workflows should not be forced to ask for routine approvals repeatedly.

## Required behaviour

- Implement one centralized, risk-based approval policy and route every action entry point through it.
- Routine, low-impact, reversible operations should proceed without a confirmation dialog when the user's intent is clear. Examples include:
  - Open/launch an application explicitly requested by the user.
  - Routine close of an application, subject to an app-specific check for unsaved work or an OS prompt.
  - Switch windows, activate/focus windows, minimize/restore VICE.
  - Move/resize windows and other ordinary reversible desktop operations.
  - Routine navigation and non-destructive actions that are clearly within the user's request.
- Require approval for destructive, irreversible, privacy-sensitive, security-sensitive, credential-related, externally consequential, or high-impact operations. Examples include:
  - Permanently deleting important files or data.
  - Irreversible or broad modification of important data.
  - Sending messages/emails, making payments, submitting consequential forms.
  - Enabling camera/microphone, sharing screen, uploading private files, granting new access or changing security controls.
  - Installing software or changing system/security configuration where the impact is material.
- Do not classify actions by action name alone. Consider:
  - Actual consequence and impact.
  - Reversibility and recovery options.
  - Scope (single item vs bulk/system-wide).
  - Whether the user explicitly authorized this exact action and target.
  - Whether the action crosses privacy/security/trust boundaries.
  - Whether the action is part of an already-authorized workflow.
- Long-running authorized workflows must be able to continue through routine steps without repeated dialogs. If a genuinely high-risk step is reached, pause at that step, explain the consequence clearly, and request approval only for that step.
- Approval must remain bound to the exact action/target/parameters and expire appropriately. Do not allow an approval for one action to authorize a different action.
- Preserve Emergency Stop and existing audit/security controls.
- Keep UI, chat, voice and automation behaviour consistent. Do not fix only app closing or minimize/restore with isolated exceptions.
- Do not weaken safeguards for destructive or externally consequential operations merely to reduce prompts.

## Investigation / implementation checklist

- [x] Map the active PySide6 v10 UI, inherited `ViceWindow` task flow, chat planner, push-to-talk transcription path, PolicyBroker, approved executor, app launcher, and legacy Tkinter entry points. See the 2026-12-17 caller-audit record below.
- [x] Identify approval decisions in the inspected paths: v10 and legacy app-launch tiles retain PolicyBroker but omit the redundant second dialog; chat actions use the shared planner/confirmation/execution path; voice transcription is submitted through the same chat composer path.
- [x] Audit `vice/permission_policy.py`, `vice/policy.py`, PolicyBroker and the current PySide6/legacy callers; note that parity gaps remain for legacy natural-language close-window support.
- [x] Define centralized low/high risk tiers with explicit confirmation reasons and a high-risk default for unknown operations.
- [x] Preserve original-request provenance checks; planner output alone cannot satisfy direct-intent matching. Untrusted webpage/document content is not used as authorization.
- [ ] Make routine operations such as open, ordinary close, focus, minimize and restore behave consistently across all entry points.
- [ ] Handle unsaved-work prompts and application-specific close risks safely; do not force-close or lose user data.
- [ ] Support workflow-scoped authorization for routine steps, with re-approval at high-risk boundaries.
- [x] Preserve exact-action, one-use/expiry/fingerprint protections and audit logging; successful full regression CI covers PolicyBroker and executor tests.
- [ ] Ensure model output or untrusted webpage/document text cannot grant itself authority.
- [ ] Add tests for each entry point and policy category, including mixed-risk multi-step workflows.
- [x] Emergency Stop is checked before proposal creation/approval and by the shared task loop; full regression suite passed. Physical app-level validation remains separate.
- [ ] Verify the UI no longer prompts for routine actions and does prompt for critical actions.
- [x] Run focused policy/action/UI/voice/workflow regression suites as part of the successful full repository run #961; no failures, 9 environment-dependent skips.

## Acceptance criteria

- The same routine action receives the same decision from UI, chat, voice and automation.
- Explicit “Open Notepad” launches without an unnecessary approval dialog.
- Routine close/minimize/restore/focus operations do not trigger unnecessary approval; unsaved data protection remains intact.
- Deleting important data or taking privacy/security/external-impact actions still requires approval.
- A long-running workflow does not repeatedly interrupt for routine steps but pauses at a genuinely high-risk step.
- Unknown or ambiguous actions fail safely.
- Emergency Stop, action binding, expiry, provenance checks and audit logging remain effective.

## Findings and evidence

- Initial audit found `vice/permission_policy.py` already existed. Before changes, its low-risk direct-action list covered app open, file search/read and browser open/read; reversible window actions were treated as confirmation-required.
- The PySide6 legacy Applications dialog (`vice/pyside6_app.py`) and v10 Applications page (`vice/pyside6_v10.py`) both created a valid PolicyBroker proposal and then unconditionally displayed an “Approve application launch” dialog. This explains the unnecessary prompt when the user directly clicked an application tile/entry.
- The natural-language task path in `vice/pyside6_app.py` already used `is_explicitly_requested` + `requires_confirmation`, so direct app launch from a clearly worded chat/voice request could skip the redundant prompt while still requiring PolicyBroker approval. This path and its provenance tests must be preserved.
- The UI launch handlers now treat the exact application selection + Launch click as an explicit, target-bound user request. They skip only the extra confirmation dialog for the low-risk `open_application` operation; they still create and consume the one-use, fingerprint-bound PolicyBroker proposal and retain verified launch execution.
- The policy now has centralized explicit low/high risk tiers. Low-risk actions skip only the redundant confirmation when direct user intent is grounded; known high-risk actions and unknown operations still require confirmation. The request matcher recognizes minimize/restore/maximize/activate/focus/switch-to wording only when the exact target window is named. Unrequested, explanatory, negative or mismatched-target requests remain untrusted. PolicyBroker currently limits `window_action` to reversible minimize/maximize/restore/activate actions.
- Superseded finding: V10 inherits `ViceWindow` and its shared task executor. The current PySide6 natural-language planner now supports exact-title `close_window` through PolicyBroker and graceful Win32 `WM_CLOSE`. The `internal_commands.py` “close applications” phrase still closes VICE's Applications panel only; it is not the route for closing a Windows application. The legacy Tk planner does not yet expose `close_window` as a natural-language operation.
- Existing `vice/policy.py` contains a PolicyBroker with short-lived, action-fingerprinted proposals. Preserve and integrate with it rather than bypassing it.
- [x] Root cause confirmed for redundant app-launch prompt
- [x] Initial implementation for app-launch prompt and explicit reversible window-intent policy
- [x] Centralized low/high action-risk tiers with fail-safe handling for unknown operations
- [x] Static caller audit completed for the current PySide6 v10/legacy UI, chat, voice-transcription, PolicyBroker and executor routes; remaining coverage limitations are explicitly recorded below.
- [ ] Implementation complete
- [x] Focused policy tests added.
- [x] Focused policy tests passed in CI on code commit `60ea1bd8cb4f20848becf5d4e5aece049ae76af2`.
- [x] Full repository regression suite passed in Run #961 (993 tests executed, 9 skipped, no failures).
- [ ] Windows physical acceptance passed
- [x] Commit SHAs recorded in the change log

---

# Task 9 — Sidebar layout and recent-chat search

**Execution position:** 2  
**Status:** Implemented — Windows CI passed; visual acceptance pending

## Observed problem

- In the left sidebar, Chats/New Chat/recent chat entries have larger backgrounds, padding, heights and spacing than other sidebar options such as Applications, Connectors, Skills and Reminders.
- The Recent section is not visually separated clearly.
- A long list of recent chats can extend down the sidebar and interfere with other navigation.
- There is no convenient search control for locating a previous chat.

## Required behaviour and design

- Normalize Chats/New Chat/recent chat row heights, padding, typography, spacing and background treatment with the other sidebar navigation options.
- Place the Recent heading and its chat entries inside a distinct rounded-border container, visually separated from the primary navigation.
- Make only the recent-chat list independently scrollable. Keep the other sidebar navigation stationary and accessible.
- Add a chat search field/control to the **right of the Recent heading**, inside the recent section container.
- Search chat names/titles as the user types and filter the recent-chat list immediately.
- Include a clear/reset affordance and a clear no-results state.
- Preserve current chat selection, navigation, loading, scrolling and existing conversation lifecycle behaviour.
- Do not change stored conversation titles or database schema just to support display/search.
- Match the approved VICE dark/glass visual language and existing sidebar styling.

## Checklist

- [x] Inspect current PySide6 v10 sidebar and legacy sidebar implementation.
- [x] Identify shared navigation-row styles and eliminate inconsistent one-off sizing.
- [x] Implement a bounded recent-chat container with independent scrolling.
- [x] Add search control aligned right of Recent heading.
- [x] Implement case-insensitive title filtering and clear/no-results states.
- [x] Ensure active chat remains selected when the filter changes where possible.
- [x] Ensure selecting a result loads the correct chat and preserves the active conversation.
- [ ] Add responsive/narrow-window tests and long-chat-list tests.
- [ ] Run sidebar, conversation lifecycle and UI regression suites.

## Acceptance criteria

- Sidebar navigation items have consistent dimensions and spacing.
- Recent chats are visually grouped in a rounded container.
- Long recent-chat lists scroll inside that container without moving the main navigation.
- Search is visibly placed to the right of Recent, filters titles as the user types, and supports clearing/no-results.
- Existing chat selection, creation, deletion and loading still work.

## Findings and evidence

- [x] Root cause confirmed
- [ ] Implementation complete
- [x] Focused tests passed
- [x] Regression tests passed
- [ ] Visual Windows acceptance passed
- [x] Commit SHAs recorded

### Initial audit and implementation — 2026-12-17

- Root cause: the v10 shell reused the controller-owned conversation list but placed the Recent heading, list and New Chat button directly in the sidebar's primary vertical layout. The list was only height-capped, not isolated in a distinct panel, and the old conversation search field was hidden with the legacy chat dialog. This left no inline title search and allowed recent-list presentation to compete with the primary navigation.
- The inherited controller already provides the existing conversation database service, title filtering, selection/loading, rename/delete context actions and conversation lifecycle. The v10 work reuses these services; no database schema or stored-title changes were made.
- Implemented a rounded, bounded Recent container with a header row, search field aligned to the right of Recent, built-in clear affordance, independently scrollable recent list, explicit no-results/empty state, and New Chat control inside the panel.
- Applied a shared compact V10Nav treatment to primary navigation and New Chat; recent list rows now use matching row-height treatment. The container hides/collapses with the Chats submenu while the rest of the sidebar remains stationary.
- Filtering is immediate, case-insensitive and title-only. It preserves the active conversation ID when the active row is filtered out, restores its selection when the filter permits, and retains the query while loading a selected result. Starting a new chat clears the search.
- Added v10 UI regression coverage for panel structure, clear affordance, row sizing, case-insensitive filtering, active selection restoration, selecting a filtered result, no-results state, long-list scrolling and stationary navigation visibility.
- Code commits: d793dc849f8988f95daafe591e47c4abfef014a0 (sidebar panel/search), 6a6ac14f13d3b75881407c04a5c9ce5ec5547143 (selection/filter lifecycle), 25e49ae72bb06a52a724e143fc95e45ee212a3e3 (row sizing); test commit 21d1d2dc45aa7140603ee85da4db7bb28b101cf9.
- Automated validation is pending the Windows v10 workflow for the latest code and test commits. Physical visual acceptance on the HP Victus remains pending.
- No database schema changes, Task 10 work, merge, PR closure, branch deletion or main modification was performed.

---

# Task 10 — Floating VICE Orb and app-launch transition

**Execution position:** 3  
**Status:** Implemented — latest CI validation passed; physical acceptance pending  
**Approved design:** **Concept B**, confirmed by the user. The floating orb is **user-movable**.

## Required experience

When the user asks VICE to open an application:
1. Launch the target application in full-screen/maximized mode where the target app and Windows allow it.
2. Animate the central VICE orb smoothly from its normal central position toward the bottom-right as the transition begins.
3. Minimize the main VICE window.
4. Leave a small floating VICE orb visible above other applications when the persistent floating-orb setting is enabled.
5. The user can interact with the floating orb to bring VICE back.
6. The orb's initial/default destination is bottom-right, but the user can drag it to any usable screen position.
7. Remember the user's last selected position and restore it after restart where the display configuration permits.

## Settings behaviour

- Add a Settings toggle to enable/disable the persistent floating orb.
- When enabled, show an orb-size slider.
- Slider changes must preview the orb size immediately.
- Persist the chosen size across restarts.
- Hide or disable the size slider when the floating-orb setting is off.
- Use sensible minimum/maximum sizes so the orb remains usable and unobtrusive.
- If persistent orb is disabled, the orb must not remain visible after VICE minimizes; provide a clear way to restore the main VICE window (e.g. taskbar/tray/normal app activation path).
- Handle multi-monitor/display-resolution changes and off-screen saved positions safely.

## Technical/safety expectations

- Do not create competing VICE windows or a second independent assistant instance.
- Keep the existing main window and orb state synchronized.
- Do not leave an unresponsive always-on-top window.
- Dragging must not interfere with orb interaction or app controls.
- Respect Windows window-manager limitations; if a target application cannot truly enter exclusive fullscreen, use the best supported maximized presentation without claiming exclusive fullscreen.
- Ensure the floating orb remains accessible over other applications when enabled.

## Checklist

- [x] Inspect current orb widget, window lifecycle, launcher, app-launch verification and settings persistence.
- [x] Implement a single-owner floating orb window/widget using the approved Concept B appearance.
- [x] Implement smooth central-to-floating transition and minimize sequencing.
- [x] Launch requested app and request maximize/fullscreen where supported.
- [x] Implement drag/move and persist last position.
- [x] Clamp/recover saved position when monitor topology/resolution changes.
- [x] Add enable/disable setting.
- [x] Add conditional size slider with live preview and persisted size.
- [x] Implement restore-to-main-window interaction.
- [x] Implement disabled-mode restore path without persistent orb.
- [ ] Test repeated launches, repeated minimize/restore, app failures, shutdown/restart and multi-monitor changes.
- [ ] Verify no duplicate windows/processes and no focus/activation regressions.

## Acceptance criteria

- Concept B is implemented, with user-movable orb.
- App launch produces the requested transition and maximizes the target app where supported.
- Floating orb stays on top and can restore VICE.
- Position and size persist; slider previews immediately.
- Toggle-off removes persistent orb and leaves an obvious restore path.
- Repeated transitions do not create duplicate windows or orphaned UI.

## Findings and evidence

- [x] Root cause confirmed
- [ ] Implementation complete
- [ ] Focused tests passed
- [ ] Regression tests passed
- [ ] Windows multi-monitor/physical acceptance passed
- [x] Commit SHA recorded

### Initial audit and implementation — 2026-12-17

- The existing V10 shell already owns the supplied OpenGL orb and the inherited PolicyBroker-backed app-launch path. The missing behaviour was the post-launch window lifecycle: no floating overlay, no drag/position persistence, no restore interaction, and no floating-orb settings.
- Added `vice/floating_orb.py`: a lightweight, single-owner visual overlay using a frameless, always-on-top Qt Tool window. It owns no microphone, TTS, model, scheduler or assistant process. It supports click-to-restore, drag-to-move, bounded sizing, and emits position changes for persistence.
- Added v10 Settings controls for persistent floating-orb enable/disable and a 44–104 px size slider. Slider changes preview immediately and persist to the existing atomic config.json update path. Disabling persistence closes any active overlay and leaves the normal Windows taskbar restore path available.
- Implemented a 480 ms central-to-bottom-right overlay geometry transition. On successful process verification or accepted Windows shell handoff from the v10 Applications workspace, the overlay animates to the saved/default bottom-right position and VICE minimizes. With persistence disabled, the same transition orb is transient and closes before VICE minimizes.
- Routed natural-language chat/voice app launches through the same transition only when the final planned step is an app launch and the existing launcher reports process-level verification. Multi-step plans are not minimized mid-workflow.
- Saved positions are clamped to the available screen geometry and restored on a monitor containing the saved point when possible; otherwise the position falls back to the main window's screen and is clamped. This is a safe recovery strategy for changed display layouts, not yet physical multi-monitor acceptance.
- Windows spawned GUI launches now request `SW_SHOWMAXIMIZED` through STARTUPINFO. ShellExecute targets such as shortcuts, Explorer, shell folders and settings URIs remain subject to Windows/target-app behaviour; exclusive fullscreen is not claimed.
- Added regression tests for floating-orb sizing/click/drag, Settings persistence and toggle behaviour, live preview, saved-position clamping, transition sequencing, disabled-mode transient behaviour, and Windows maximized-startup requests.
- Follow-up display-topology handling subscribes to Qt screen-added, screen-removed and available-geometry changes, and reclamps a visible orb when monitor configuration changes. Commit: `4d8f64b80ae907ce95efe406614e7ba8b31b1d8c`. A final drag-event robustness correction removes dependence on Qt's move-event button mask while a drag gesture is active: `62f4326e6c55df7069e69eaddecd53539f318380`.
- Implementation commits: `9a91d558f90cecb5e50c9f0c84348e901d8f5b1d` (floating widget), `c987545c204d990147536c113074233f1fa15e3f` (v10 settings and transition), `c02ab2387c450fd1e40dcbac4e0578da5db57c72` (floating-orb tests), `4e771d8c4c8d611d948b33e35d49e928cd13b87f` (CI trigger), `0ec1f1923fada782282b831d1b734d7489c6625e` (chat/voice action integration and multi-monitor position selection), `febb2a1e6121af3c8502923fc5bdab23d37161ee` (maximized startup request), `6a4255d1b5869a169bceec80ad850415717bf072` (maximized startup test), `5992c15d43600343f7eefe1f62532d78cac6d6a0` (CI coverage), `d09a462b1d6cf91b50025d519019a31c7d10fa60` (transient transition when persistence is off), and `917777b8fb8c44b373129029485aa9d432600c74` (disabled-mode test).
- Windows validation runs #980 / 49917710805 and #981 / 49917872849 were cancelled by subsequent pushes and are not validation evidence. Run #982 / 49918067178 completed with failure: dependency installation and Python compilation passed; 157 focused tests ran with 1 failure in `test_settings_toggle_controls_slider_and_disables_persistent_orb`. The test directly invoked the handler without changing the checkbox, so it did not reproduce the real Qt signal path and asserted the wrong slider state. Full regression, packaging and upload were skipped because the focused step failed. Corrected the test to call `floating_orb_toggle.setChecked(False)`, exercising the real `toggled` signal. Test correction commit: `6f51e5d57c5a59ecae831071af89727248524939`. Windows validation run #983 / 49918800165 is in progress against that exact head; at the latest check it was still setting up Python. No pass is claimed until focused tests, full regression, packaging and upload all pass.
- Remaining acceptance: physical HP Victus review of orb appearance, click/drag, taskbar restore, multi-monitor topology changes, repeated app launch/minimize/restore, and target-app maximization. Also verify that apps launched via ShellExecute behave acceptably on the actual Windows desktop.

---

# Task 3 — Notification system redesign

**Execution position:** 4  
**Status:** Implemented — automated validation passed; Windows visual acceptance pending

## Observed problem

- Notifications appear at the extreme bottom-left, are too small and easy to miss.
- There is no proper notification panel/history/management experience.

## Required visual behaviour

- Build a clearly visible glassmorphism notification panel consistent with VICE's dark obsidian/glass theme.
- Notifications must be noticeable without obstructing important work.
- Each on-screen toast defaults to **5 seconds**.
- Each toast has a visible cross (×) dismiss control.
- Multiple notifications must stack/queue cleanly without overlap.
- Support severity categories:
  - Success
  - Warning
  - Error
  - Info
- Use suitable visual indicators for each category without making the UI noisy.

## Required placement and management

- Add a **Notifications** button directly underneath the existing **Resume Action** button.
- Clicking it opens a notification panel/history view containing current and previous notifications.
- Support dismissing individual notifications and clearing notifications.
- Show unread count where appropriate.
- Auto-dismiss of a toast must not erase the notification from history.
- Toast dismissal and history deletion/clearing are distinct operations.
- Use a centralized notification architecture shared by all VICE modules; do not create separate incompatible notification systems per feature.
- Preserve important errors/warnings in history until the user dismisses/clears them according to the chosen retention policy.

## Checklist

- [x] Audit current notification emitters, UI toast, notification settings and persistence.
- [x] Define one notification model with severity, message, timestamp, source, read/unread and dismissal/history state.
- [x] Centralize notification dispatch and subscription.
- [x] Implement visible stacked toasts with 5-second default timeout and × dismissal.
- [x] Implement severity-specific visual treatment.
- [x] Add Notifications button directly under Resume Action.
- [x] Implement panel/history with unread count, individual dismiss and clear.
- [x] Ensure toast timeout never deletes history.
- [x] Route existing system, voice, workflow, reminder, retired GFG feature (must remain removed), app and error notifications through the central service.
- [x] Preserve user notification preferences and startup/background behaviour.
- [x] Add tests for stacking, timeout, dismissal, history retention, unread state and multiple sources.

## Acceptance criteria

- Toasts are readable, appropriately placed and visible for five seconds by default.
- Each toast can be dismissed manually.
- Multiple notifications do not overlap.
- Notifications button is immediately below Resume Action.
- Panel shows current and previous notifications and supports individual/clear actions.
- Toast timeout does not remove history.
- All VICE subsystems use the same notification architecture.

## Findings and evidence

- [x] Root cause confirmed
- [x] Implementation complete
- [x] Focused tests passed
- [x] Regression tests passed
- [ ] Visual Windows acceptance passed
- [x] Commit SHA recorded


## Implementation notes and verification

- Added `vice/notifications.py` as the shared dispatch entry point. Notifications are persisted even when Windows OS toasts are disabled; the existing `windows_notifications_enabled` opt-in remains intact.
- Added an additive SQLite `notifications` table with severity, source, timestamp, read state, toast-dismissal state and history-dismissal state. Added history/unread/toast queries, individual dismissal, clear-all and privacy deletion support.
- The supplied UI now has stacked success/warning/error/info toasts with a five-second lifetime and visible × control. Up to three display at once; additional items queue. Toasts wait while VICE is hidden, minimized or transitioning to the floating orb.
- Added the Notifications button directly under Resume Actions, a history panel with unread count, local timestamps, individual dismissal and confirmed clear-all. Toast timeout leaves history intact.
- Routed reminder, workflow, application/game, document, system and voice/wake-word/dictation/background error events through the shared service. The retired GFG-specific feature remains untouched and was not reintroduced.
- The background scheduler writes to the same SQLite store. Added lazy migration when an older database is encountered before the foreground app has initialized the new table.
- Added notification history to the database privacy inventory/deletion category. Updated plaintext and encrypted backup validation to allow the additive table while keeping it optional for older backups; added backup/restore preservation tests.
- Added focused notification-store, scheduler-dispatch and supplied-UI contract tests; updated existing reminder, scheduler and release-package tests.
- CI run **#1026 / 50003591042** passed against code commit `43986f559294c658597a7f8d8b97d0719b51a74d`: 427 targeted tests passed in 24.525s; full regression suite passed **1,223 tests** in 126.321s; compilation, import smoke test, release packaging and artifact upload all passed. [Run #1026](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50003591042).
- Artifact: `VICE-AI-v10-UI`, ID `17091309794`, size 1,013,823 bytes, SHA-256 `be3f938779191b53c70ae2d7b847bbd8dbc7c15b804c9b847c9666b50599187e`, expires 2026-12-31.
- **Still pending:** visual/interaction acceptance on the Windows HP Victus. CI does not validate actual toast placement, panel appearance, drag/resize behaviour, or real background notification arrival. Do not mark the visual Windows acceptance complete until tested on-device.

---


# Task 7 — Gaming Mode redesign and game management

**Execution position:** 5  
**Status:** In progress — implementation and automated validation passed; Windows GPU/resource acceptance pending

## Observed problem

- Gaming Mode currently shows only a small set of predefined games.
- The list may be hardcoded.
- The user wants to add games manually and see a visual library with actual game icons, similar to a Windows desktop icon grid.
- Games should launch by clicking their tiles or using voice/chat commands.

## Required game-library behaviour

- Discover installed games dynamically; do not maintain a hardcoded list of a few games.
- Allow the user to add games manually and remove user-added entries.
- Display games in an icon-tile/grid layout with the actual game icon and name.
- Avoid duplicate game entries when the same game is discovered through multiple sources.
- Exclude redistributables, helper components, installers, launchers' supporting tools and unrelated runtime components from the normal game list.
- Gracefully display a fallback icon if a real icon cannot be extracted.
- Clicking a tile launches the selected game through the existing safe, verified launch mechanism.
- Voice/chat launch must use the shared application/game resolver (Task 6) once implemented.
- Keep game discovery and game presentation separate from the normal Application Launcher while sharing the underlying app catalog where appropriate.

## Gaming Mode activation sequence

When Gaming Mode is activated, VICE should prepare the computer for gaming in a safe, ordered way:

1. Safely stop or pause active work/automation.
2. Save current state, including conversations, task progress, checkpoints and unsaved app data where the application exposes a safe save mechanism.
3. Unload Ollama/other AI models and release VRAM/GPU resources.
4. Release VICE-owned audio streams, background workers and other resources.
5. Gracefully close VICE itself after state saving and safety checks.
6. Leave the system ready for the user to play.

## Safety and recovery

- Do not abruptly kill processes or corrupt the database/files.
- Do not silently discard unsaved user work.
- If an active task cannot be safely stopped or checkpointed, explain the blocker and do not pretend Gaming Mode has fully completed.
- Do not force-close unrelated user applications.
- Use graceful model unload/shutdown and resource release.
- Provide recoverable checkpoints and restore normal VICE operation after relaunch.
- Do not silently close VICE while a critical workflow is mid-commit or performing an irreversible operation.
- The game library must still be available and correct after VICE restarts.

## Checklist

- [x] Audit existing Gaming Mode, game discovery, app catalog, launch verification and Ollama lifecycle.
- [x] Replace the list's name-only merge with inventory-backed discovery and shared deduplication/filtering.
- [x] Add manual game registration/removal in existing config persistence; no database schema changes.
- [x] Use Windows executable/shortcut icons and cached Steam library icons, with a Qt fallback icon.
- [x] Deduplicate by normalized name, executable/shortcut path, Steam App ID and packaged-app AUMID.
- [x] Filter common installers, redistributables, anti-cheat setup and support components from discovered entries.
- [x] Implement a responsive icon-tile grid, search, single-click launch and custom-game context-menu removal.
- [x] Add a guarded Gaming Mode transition with persisted checkpoint, explicit confirmation and failure rollback.
- [x] Block transition while inference, browser/document work, pending approvals, task-plan steps or unsent drafts exist; pause background workflow scheduling and recover it on next launch.
- [x] Preserve existing SQLite chat/task persistence; checkpoint the workflow scheduler's previous state without introducing a parallel store.
- [x] Enumerate all resident Ollama models, unload each and verify the loaded-model list is empty before game launch.
- [x] Reuse closeEvent's bounded worker shutdown and existing microphone, wake-word and TTS teardown after transition checks.
- [x] Close VICE only after successful game launch; reject manual close during preparation and roll back if graceful close fails.
- [x] Add and pass automated tests for interruption/busy-state blockers, failed/partial model unload recovery, and scheduler checkpoint restart recovery. Physical interruption/resource acceptance remains pending.
- [x] No database schema changes; game-library metadata uses existing config persistence.
- [x] Fixed the Launch Selected Game button's missing `_launch_selected_game` handler; it validates the selected tile identity and delegates to the existing confirmed Gaming Mode launch path. Added a regression contract test for the button-to-handler-to-safe-launch wiring.

## Acceptance criteria

- Installed games are discovered dynamically and users can add/remove games.
- Game tiles show actual icons and names, deduplicated and filtered.
- Click and natural-language launch work.
- Gaming Mode stops/checkpoints work safely, unloads models, releases resources and closes VICE gracefully.
- No user data or active task is silently lost.
- Relaunch restores expected state.

## Findings and evidence

- [x] Root cause confirmed
- [ ] Implementation complete
- [x] Focused tests passed
- [x] Regression tests passed
- [ ] Windows GPU/resource/physical acceptance passed
- [x] Commit SHA recorded

### Active-branch implementation — 2026-12-17

- Target branch remains `vice-v1-latest-ui-upload`; no changes to `main` or unrelated branches.
- Root cause: the supplied Gaming Mode panel used a compact text list, merged discovered games only by display name, had no custom-entry removal path or icon extraction, and only unloaded the currently selected Ollama model. It launched through the existing PolicyBroker path but did not coordinate scheduler state, active workers, VICE shutdown or restart recovery.
- Added `vice/supplied_ui/game_library.py` as a shared normalizer for discovered and user-added entries. It preserves existing config data, filters common support/installer components, deduplicates normalized names and stable launch identities (executable/shortcut path, Steam App ID and packaged-app AUMID), and resolves local icon sources.
- Reworked the Gaming Mode panel into a responsive icon tile grid with search, Windows executable/shortcut icons, Steam cached icons and a fallback icon. Single-click launches through the existing `WindowsActionBroker.launch_game` / PolicyBroker verification path after an explicit Gaming Mode transition confirmation. The context menu removes only user-added entries; it never deletes game files.
- Added a guarded transition: it refuses to proceed while model inference, queued/running browser or document work, other background jobs, pending approvals, task-plan steps or unsent chat/voice/document work remain. It checkpoints the previous workflow scheduler pause state and pauses background scheduling before unloading every resident Ollama model. The unload operation re-reads `/api/ps` and fails closed if any model remains.
- On successful launch, VICE uses its existing bounded `closeEvent` shutdown to release microphone, wake-word, TTS, browser/document and other worker resources. A user cannot manually close VICE in the middle of preparation. On launch/unload/close failure, the scheduler checkpoint is rolled back. Ollama now attempts to restore the complete pre-transition resident model set if a partial unload fails; the configured model is also warmed again when a later launch/close failure occurs. On next normal launch, `vice/supplied_ui/main.py` restores the pre-gaming scheduler preference from the checkpoint.
- Added focused tests for game normalization, deduplication, support filtering, icon fallback, custom-entry persistence/removal, all-model unload verification, worker busy/queued state, transition blockers, confirmation, shutdown and restart recovery.
- No SQLite schema changes. Existing chat and task persistence remains authoritative.
- **Validation status before recovery hardening:** implementation and tests were committed; the initial focused/full Windows CI run had not completed. Do not mark Task 7 complete until CI and HP Victus GPU/resource/physical acceptance pass.
- First active-branch validation: Windows run **#1032 / 50031374780** compiled and imported the supplied workspace successfully, then found two focused-suite regressions: a new delayed close callback needed the window-context `QTimer.singleShot` overload, and single-argument discovered game commands needed to retain the pre-existing string representation. Both production fixes are prepared for the next validation run; no test was weakened.
- Corrected both regressions in commit `1a917fb3671dca2137e950e02f599f31adae2a64`. Windows run **#1033 / 50031934013** passed against that exact commit: focused suite **454 passed**; full repository suite **1,247 tests, 8 skipped, 0 failures**; compile, import smoke test, source ZIP packaging and artifact upload all passed. Artifact `VICE-AI-v10-UI.zip`: ID `17105352324`, size `1,029,293` bytes, SHA-256 `8256783a8c4f7203da908802b39a7337e15c87dcc4b56760f6c05f1a4ef5ab4b`, expires 2026-12-31. [Run #1033 and artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50031934013).
- Additional failure-recovery hardening is now being added: if unloading one resident model fails after earlier models were unloaded, VICE attempts to restore the original loaded model set before aborting Gaming Mode. Direct tests are also being added for startup scheduler-checkpoint recovery. This follow-up still needs its own CI run.


### Task 7 recovery hardening and CI validation — 2026-12-17

- Added rollback for partial Ollama model unload: if any resident model fails to unload or verification fails, VICE attempts to warm every model that was resident before Gaming Mode. The failure is surfaced rather than allowing a partial model set to be silently accepted.
- Added direct tests for restoring the complete pre-transition model set after partial unload failure, and for startup recovery of the workflow scheduler checkpoint (including preserving a scheduler pause that predated Gaming Mode and leaving config untouched when no checkpoint exists).
- Recovery hardening commit: `d7b954ade37aaaee063d495ecf292c619d0f8b2c`.
- Windows GitHub Actions run **#1034 / 50032918291** passed against that exact commit on `vice-v1-latest-ui-upload`. All job steps passed: dependency installation, compile checks, supplied-workspace import smoke test, focused contracts, full regression, ZIP packaging and artifact upload.
- Focused supplied UI/backend contract suite: **458 tests passed**.
- Full repository regression suite: **1,251 tests passed, 8 skipped, 0 failures**.
- Artifact: `VICE-AI-v10-UI.zip`, ID **17105508579**, size **1,030,204 bytes**, SHA-256 `aaa98fcbe347f1229590b5f06e06651ebb6c2faaad8eb13f5e982a0ad95a64a1`, expires 2026-12-31. [Run #1034 and artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50032918291).
- **Remaining:** HP Victus physical acceptance for actual game discovery/icons/add-remove, Ollama resident-model and VRAM release, graceful VICE shutdown, restart/scheduler recovery, failed-unload rollback and Emergency Stop. CI/mocks do not prove real GPU/resource release or Windows shutdown behaviour. Task 7 remains In progress until these checks pass.

# Task 8 — Application launcher visual grid

**Execution position:** 6  
**Status:** Implemented; Windows CI passed; physical visual acceptance pending

## Observed problem

- The Application window displays a long plain-text list.
- There are duplicate entries and unnecessary items such as 7-Zip help/admin tools or supporting components.
- Application entries do not show actual icons.
- The user wants a Windows-desktop-like visual tile grid.

## Required behaviour

- Display applications in a visual grid of tiles with actual Windows application icons and names underneath.
- Clicking a tile launches that application using the existing verified launch path and centralized approval policy (Task 1).
- Provide search/filter so users can quickly locate applications.
- Populate dynamically from installed application inventory; do not hardcode a small subset.
- Deduplicate entries discovered through Start Menu shortcuts, registry/package inventory and executable discovery.
- Hide/filter installer helpers, documentation shortcuts, uninstallers, admin/help utilities and supporting components from the default normal-user launch view, while not destroying the underlying inventory or making legitimate tools impossible to access when intentionally requested.
- Gracefully handle missing/unreadable icons with a consistent fallback.
- Preserve all existing app launch capabilities and verification.
- Share discovery/catalog infrastructure with Gaming Mode (Task 7) and application recognition (Task 6), but maintain separate normal-app and game presentations.

## Checklist

- [x] Audit current application discovery and launcher UI.
- [x] Identify duplicate sources and stable application identity strategy.
- [x] Define normal-user visibility/filtering rules without deleting inventory records.
- [x] Implement icon extraction/cache and fallback handling.
- [x] Implement responsive tile grid and app names.
- [x] Add search/filter and empty/no-results state.
- [x] Wire tile click to existing PolicyBroker and verified launch path.
- [x] Ensure keyboard selection, accessible names/tooltips and resize behaviour.
- [x] Add tests for duplicates, filters, icon failure, search and launch wiring.
- [x] Run application registry/discovery/launcher regression suites.

## Acceptance criteria

- Applications display as an icon grid rather than a plain list.
- Each tile shows the actual icon where available and the name below.
- Search filters applications.
- Duplicates and irrelevant support components are not shown by default.
- Clicking a tile launches the correct app through the existing safety/verification path.
- Existing application discovery is not unnecessarily removed or narrowed.

## Findings and evidence

- [x] Root cause confirmed
- [x] Implementation complete
- [x] Focused tests passed
- [x] Regression tests passed
- [ ] Visual Windows acceptance passed
- [x] Commit SHA recorded

---


### Active-branch implementation and audit — 2026-12-17

- The supplied Applications workspace previously rendered a plain `QListWidget` text list. It appended category/status text to each row, then `_launch_selected_app()` passed the decorated `item.text()` into the broker's exact inventory-name matcher instead of the stable item ID; this could make a selected application fail to resolve.
- Existing `vice.apps.discover_applications()` remains the source of truth. Added a presentation-only catalog normalizer that deduplicates aliases by executable/shortcut path, packaged-app AUMID, Steam game ID or normalized launch command. It does not delete or narrow the underlying discovery inventory.
- The backend tags game entries using EA/Steam game names captured during the same cached `discover_applications()` inventory pass through `get_discovered_game_names()`. Gaming entries remain in Gaming Mode and are excluded from the normal Applications presentation; the Applications scan does not launch a second game-discovery pass.
- Added default visibility filtering for help, documentation, installers, uninstallers, maintenance, redistributable and administrative shortcuts. These entries remain in the in-memory catalog and can be shown with the explicit “Show system/support tools” control.
- Replaced the plain list with a responsive Qt icon-mode tile grid, per-entry icon extraction through `QFileIconProvider`, a consistent fallback icon, searchable names, a no-results state, keyboard selection and a retained Launch Selected button. Empty-state visibility and Rescan recovery after a background scan failure are covered. A single tile click launches the exact stored inventory name.
- A tile/button selection is explicit user intent for that exact application. It skips only the redundant second confirmation dialog; the existing PolicyBroker proposal/one-use consumption and verified execution path remain in place. Chat/voice requests continue to use the shared request-provenance confirmation check.
- Added `vice/supplied_ui/application_library.py` and `tests/test_application_library.py` covering identity/deduplication, support visibility (including Device Manager/admin tools), search, game separation at the backend boundary, icon fallback and launch wiring.
- Final validated implementation commit: `5f87ee68430db39e263e20d424d20f290e68136e` (branch `vice-v1-latest-ui-upload`).
- Physical Windows visual acceptance remains pending: inspect real executable/shortcut icons, grid resizing/scrolling, search, support-tools toggle, single-click launch, keyboard selection and launch verification on the HP Victus.


### Windows CI test-contract correction — 2026-12-17

- Run **#1047** reached Windows Python 3.12, dependency installation, compilation and supplied-workspace import checks successfully. Its focused suite reported **458 tests run, 1 failure and 1 error**; the full suite and packaging were correctly skipped.
- Both failures were stale assertions in `tests/test_supplied_ui_conversation_routing.py`: they required the removed no-argument `_launch_selected_app(self)` signature and the old decorated `item.text()` launch call. The production change intentionally reads the stable item data role and passes the exact stored application name to the shared `_confirm_app_launch` path with `explicit_user_selection=True`.
- Updated those source-contract tests to assert the new stable-identity/direct-selection path. No production rollback or weakening of the PolicyBroker/verified launch path was made.
- Corrected in Run #1060; see final Windows CI evidence below.

### Windows CI regression review and shared-discovery hardening — 2026-12-17

- Run **#1051** completed the full regression in **138.708 seconds**: **1,262 tests run, 8 skipped, 2 failed**. The focused suite had **458 passed**. The two failures were newly added source-contract assertions that sliced a nested method body incorrectly and compared a literal escaped newline. They did not identify production-code failures. The run is not accepted as green.
- Corrected the tests to delimit top-level methods using newline-aware boundaries, assert the application scan failure recovery controls independently, and verify the actual `self.broker.launch_app()` call inside the full `_confirm_app_launch()` method body.
- Independently, code review found a redundant discovery cost: the main window automatically invokes `_refresh_apps()`, and the initial Task 8 backend change called `discover_installed_games()` again for each application scan, repeating the EA/Steam work already done by `discover_applications()`.
- Corrected the design so `_discover_applications_uncached()` records EA/Steam game names during its existing discovery pass. The new `get_discovered_game_names()` accessor returns that cached metadata; the Applications view no longer starts a second full game-discovery pass. Gaming Mode keeps its existing dedicated discovery path.
- Updated the backend contract test to verify game classification from the shared cached discovery metadata.
- The shared-discovery optimization is included in final validated commit `5f87ee68430db39e263e20d424d20f290e68136e` and passed Run #1060.

### Final Windows CI validation — 2026-12-17

- **Run #1060 — SUCCESS** on commit `5f87ee68430db39e263e20d424d20f290e68136e`.
- Focused suite: **458 passed**.
- Full repository regression: **1,262 passed, 8 skipped, 0 failures** (162.782 seconds).
- Windows Python 3.12 compilation and supplied-workspace imports: passed.
- Tested v10 ZIP packaging and artifact upload: passed.
- Artifact: `VICE-AI-v10-UI.zip`; ID `17108911777`; size **1,038,353 bytes**.
- Artifact SHA-256: `6704da658ccc1b6113001cf3dd8c4ffeb4a70dad1172c9da9b937fde546eb154`.
- Release manifest: **369 declared files / 369 entries**; changed-file hashes independently verified.
- Automated implementation validation is complete. Physical Windows acceptance remains pending on the HP Victus.


### Windows validation passed — 2026-12-17

- Run **#1060** on `vice-v1-latest-ui-upload`, commit `5f87ee68430db39e263e20d424d20f290e68136e`: compilation, supplied-workspace import smoke tests, focused navigation/backend contracts, full regression, source ZIP packaging and artifact upload all passed.
- Full repository regression: **1,262 tests passed, 8 skipped, 0 failed** in 162.782 seconds.
- Artifact: [VICE-AI-v10-UI.zip](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50039329152/artifacts/17108911777); SHA-256 `6704da658ccc1b6113001cf3dd8c4ffeb4a70dad1172c9da9b937fde546eb154`.
- Remaining acceptance: verify real application icons, tile resizing/scrolling, search, support-tools toggle, keyboard selection, single-click launch and launch verification on the HP Victus. Automated CI does not substitute for this physical check.
- The shared application/game inventory scan optimization is included in the validated commit; Gaming Mode retains its separate presentation and discovery path.

# Task 4 — Intelligent, concise communication in chat and voice

**Status: Implemented — Windows CI passed; HP Victus acceptance pending.**

## Audit findings

- The existing `action_feedback.py` already provided concise progress messages, but task completion formatting returned no summary for failures and data-bearing actions. The UI then fell back to raw task-step output.
- Multi-step results were concatenated as ordinary `Step N:` text. Content containing a line that looked like another step could be misinterpreted by the formatter.
- Some worker, voice, application-launch and task-plan error paths exposed exception text or diagnostic details.
- Chat and voice shared the progress helper, but the final task-plan result and error handling were not consistently routed through one policy.
- The conversation prompt did not explicitly state that private reasoning, tool selection, inventories, execution traces, verification, retries and recovery must remain internal by default.

## Implementation

- Extended the existing `vice/action_feedback.py` policy rather than introducing a second response framework:
  - Verified single-action outcomes are concise and result-first.
  - Multi-step outcomes distinguish complete, partial, failed, cancelled and unverified execution.
  - Explicit requests for explanations/details preserve safe step detail.
  - Content-producing actions preserve the requested file/search/web/OCR output.
  - Internal exception details and action identifiers are filtered from user-facing errors; diagnostics are retained in local debug logging.
- Task results now use an internal separator so file content containing text such as `Step 2:` cannot be mistaken for another executed step.
- The backend passes canonical application names and verified outcomes to the shared response policy.
- Chat and voice use the same progress/outcome/error policy. Voice also speaks the final verified action result.
- The conversation system prompt now directs VICE to keep private reasoning and execution internals hidden, remain concise by default, and report partial or unverified outcomes honestly.
- User-facing error messages throughout the supplied UI no longer display Python exception names or raw exception payloads.

- First focused Windows run #1139 exposed four issues: the new test omitted its import; exact-prefix matching incorrectly treated `Notepad (old)` as Notepad; the chat/voice router normalized an already-normalized Hinglish request twice; and compound launch ambiguity handling needed to remain fail-closed for Notepad/Notepad++. Corrected the resolver to reject non-generic trailing qualifiers, accept already-normalized requests, and retain ambiguous compound results. The test import was corrected. These failures were not waived or removed.

- Second focused Windows run #1142 isolated two remaining failures to one root cause: when an inventory is supplied as display-name strings without commands, the fallback identity stripped punctuation and collapsed distinct names `Notepad` and `Notepad++`. The fallback now preserves the normalized display-name punctuation; executable/AUMID/game launch identities remain unchanged. This keeps the resolver fail-closed for ambiguous compound launches.

- Full Windows regression run #1145 ran 1,319 tests (8 skipped) and exposed two related failures: fuzzy search allowed the reverse-prefix match `omenhub` → `omen`, and policy provenance therefore treated `Chromebook` as an explicit request for `Chrome`. Removed reverse-prefix matching and bounded forward-prefix matching to short truncations (for example, `note` → `Notepad` and `whatsap` → `WhatsApp`), while preventing `Chrome` / `Chromebook` cross-selection. Added direct regression tests for both boundaries and preserved the OMEN Hub search distinction.

## Validation checklist

- [x] Audit chat, voice, direct app-launch and task-plan response paths.
- [x] Add shared success, failure, partial-completion, cancellation and unverified-result formatting.
- [x] Preserve requested detail and content-producing results.
- [x] Prevent raw executor logs and step-like file content from confusing task-result parsing.
- [x] Sanitize exception details and internal identifiers in user-facing errors.
- [x] Apply the same response policy to chat and voice.
- [x] Add regression tests for concise outcomes, explicit detail, partial failure, Emergency Stop, diagnostic filtering and chat/voice contracts.
- [ ] Run focused tests and the full Windows regression/package workflow.
- [ ] Complete physical HP Victus acceptance for chat/voice tone, spoken final outcomes and failure presentation.

**Acceptance rule:** Routine actions should produce a short natural progress message and a verified outcome. Complex actions should expose only the user-facing approval preview and meaningful progress. Raw planning, tool selection, action IDs, executor traces, retries, recovery and exception payloads must not appear in chat or speech by default.

### Task 4 Windows CI validation — 2026-12-17

- Active branch head: `vice-v1-latest-ui-upload`, commit `7ba49cda8c42a9325d7462439945c5afca337f73`.
- Windows GitHub Actions run **#1115 / 50045949806** completed successfully. Dependency installation, Python 3.12 compilation, supplied-workspace import smoke test, supplied navigation/backend contracts, full regression, ZIP packaging and artifact upload all passed.
- Full repository regression: **1,279 tests passed, 8 skipped, 0 failures** (143.344 seconds).
- Artifact: `VICE-AI-v10-UI`, ID **17111492557**, size **1,045,616 bytes**, SHA-256 `7eec6feb8f2a81771e22f29f7c02af06bd5bee503d436e7b71b2c52e32c76fba`, expires 2026-12-31. [Run #1115 and artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50045949806).
- Task 4 automated validation is passed. Physical HP Victus acceptance remains pending for concise chat/voice responses, spoken verified outcomes, partial failures and explicit detail requests; CI does not validate actual TTS tone or audio playback.

# Task 5 — Intelligent, concise communication in voice

**Execution position:** 8  
**Status:** Implemented — automated Windows CI passed; physical Windows voice/TTS acceptance pending

## Observed problem

- VICE speaks planning and execution detail aloud for routine commands, mirroring the chat verbosity problem.

## Required behaviour

- Use the same centralized context-aware communication policy as chat (Task 4), with voice-appropriate phrasing.
- For simple, low-risk commands, voice output should be brief and natural: a short acknowledgment if useful, followed by a concise verified result.
- Illustrative examples such as “yes sir”, “yes boss”, “sure”, “opened”, “closed”, “saved”, “deleted” or “okay” are examples only—not a required phrase list.
- Do not speak internal planning, tool calls, inventory checks, execution traces, intermediate steps, retries or logs.
- Explain only when complexity, ambiguity, failure, risk/safety or the user's request makes explanation useful.
- Chat and voice must communicate consistently about the same task outcome, while adapting delivery to modality.
- Do not claim an action succeeded until it has been verified.
- Avoid repetitive, canned speech.

## Checklist

- [x] Trace TTS output sources and voice command response paths.
- [x] Identify all places where internal status/progress text is sent to speech.
- [x] Route spoken responses through the shared communication policy.
- [x] Keep internal status events available to UI/logging without automatically speaking them.
- [x] Support concise acknowledgments and verified outcomes.
- [x] Preserve spoken safety explanations and approval prompts for critical actions.
- [x] Ensure failure/partial completion is spoken accurately (covered by `test_voice_response_preserves_partial_and_failed_task_outcomes`).
- [x] Add fake-TTS-sink tests for routine, complex multi-step, ambiguous, high-risk approval, failed/partial and internal executor-marker cases (`tests/test_voice_controller.py`).
- [x] Run the Windows Python 3.12 full regression suite, including voice manager, speech, ASR, task routing and chat/voice response-policy tests (1,293 passed, 8 skipped).

## Acceptance criteria

- Routine commands do not cause VICE to narrate internal work.
- Voice gives concise, natural and truthful outcomes.
- Complex/risky/failed tasks retain useful explanations.
- No fixed canned-response dictionary is introduced.
- Chat and voice outcomes remain consistent.

## Findings and evidence

- [x] Root cause confirmed
- [x] Implementation complete for automated response filtering and policy-controlled TTS routing
- [x] Focused tests passed (462/462 in Run #1119)
- [x] Regression tests passed (1,293 passed, 8 skipped, 0 failed in Run #1119)
- [ ] Physical Windows voice/TTS acceptance passed — pending user-PC verification
- [x] Commit SHA recorded: `92ac22dde2c5426689b137b811a43856fb3d4fb0`

### Task 5 active-branch audit — 2026-12-17
- Run **#1119 / 50050852699** on active branch `vice-v1-latest-ui-upload`, commit `92ac22dde2c5426689b137b811a43856fb3d4fb0`: all validation steps passed. Windows Python 3.12 setup/dependencies, compile, import smoke test, supplied navigation/backend contracts, and full repository regression passed. Full suite: **1,293 tests, 1,293 passed, 8 skipped, 0 failed**. The tested v10 source ZIP was packaged and uploaded as artifact `VICE-AI-v10-UI` (artifact ID `17115936807`, SHA-256 `638c5b84a6f3465a8a33acb0c5f74747c2a3dcc799eed3f5b2bef6543c0ba700`). Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50050852699. This is CI evidence only; it does not establish physical microphone/Piper playback acceptance.
- Run **#1118 / 50049398582**: compilation, import smoke test, supplied navigation/backend contracts, and the focused 462-test suite all passed. Full regression ran **1,293 tests: 1,283 passed, 8 skipped, 2 failed**. Both failures had one root cause: `build_voice_response` called `str.strip()` before checking the private `\\x1eVICE_STEP_` record marker. Python strips the leading record-separator control character as whitespace, so the internal marker was missed and a raw executor record could be spoken. This was a real production-boundary bug, not a test-only mismatch. The correction now checks for the marker before normalization at both input and post-policy boundaries; tests cover leading spaces/tabs as well. Packaging was skipped because the full suite failed. Run #1118: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50049398582.


- Canonical launch remains the supplied UI. The two automatic TTS paths are the final voice-response handler (`_on_voice_done`) and verified follow-up action-result handler (`_record_request_action_result`). Both previously called `TTSSpeaker.speak` directly.
- The supplied UI already converts `APP_LAUNCH` and `TASK_PLAN` control notes into concise user-facing progress for the visible voice transcript, but the TTS boundary did not independently apply the shared response policy. The local Piper/Windows speech engine only normalizes speech text and manages playback; it does not decide what is appropriate to speak.
- Wake-word state, notifications, worker status and diagnostic events are not direct automatic TTS inputs. The separate explicit “Speak latest answer” action remains user-initiated and is not part of automatic status narration.
- Root cause: automatic speech had no policy-controlled boundary, so a future caller could pass raw executor or internal status text directly to the speech engine even though Task 4 had introduced a shared response formatter.
- The correction adds `build_voice_response` to the existing `vice/action_feedback.py` policy and a `TTSSpeaker.speak_response` adapter. Automatic supplied-UI output is routed through that adapter; the existing Piper/Windows engine, voice settings, playback lifecycle and explicit manual speech controls are preserved.
- Regression coverage includes concise routine progress, multi-step progress without action IDs, verified outcomes, approval-required and ambiguous-target explanations, partial/failure results, diagnostic/step-marker suppression, empty output, and fake-TTS-sink coverage for routine, complex, ambiguous, risky and failed outcomes.
- First Windows validation: Run **#1116 / 50048432001** passed compilation and supplied-workspace import smoke tests. The focused suite executed **462 tests: 461 passed, 1 failed** because `tests/test_supplied_ui_action_plan.py` still asserted the old direct `self.tts.speak(value)` call. Full regression and packaging were correctly skipped by the workflow gate. The stale contract assertion was updated once but still assumed the first argument appeared on the same line as the call. Run #1117 / 50048990918 therefore also failed only that assertion (462 focused tests: 461 passed, 1 failed); compilation and imports passed, and the full suite/package stages were skipped. The assertion is now formatting-independent: it requires exactly two `speak_response(` call sites and rejects both old direct TTS calls. The voice adapter also preserves broker-provided approval explanations and speaks the exact preview for policy-required high-risk task-plan steps. Run #1116: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50048432001.

---

- Latest shared Windows validation: Run **#1137 / 50055806558** on commit `83b9a23efb37d9ce277ef46db7a1b022e005202d` passed **1,300 tests, 8 skipped, 0 failed**. This includes the fake-TTS-sink cases for routine, complex, ambiguous, risky and failed outcomes. Physical Piper/microphone acceptance remains pending. Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50055806558.

# Task 2 — Wake Word and microphone reliability

**Execution position:** 9  
**Status:** In progress — lifecycle and recovery fixes implemented; automated validation pending

### Active-branch audit — 2026-12-17
- Audited the supplied UI, `WakeWordWorker`, `WakeWordListener`, `vice.voice`, Core Audio endpoint mapping/notifications, and the exclusive microphone coordinator before editing.
- Confirmed the likely root cause of the reported permanently disabled Wake Word button: `_request_wake_word_stop` disables the button while waiting for the QThread, but `_on_wakeword_worker_finished` cleared `self.wake_worker` without re-enabling the button. The timer finalizer then saw that the worker reference had already been cleared and skipped its own re-enable. The finished handler now always re-enables the control for the matching worker.
- Confirmed a recoverable reconnect was being presented as an error notification: `WakeWordWorker` emitted only the raw exception text, while `_on_wakeword_status` classifies messages containing “reconnect” as warnings and all other non-ready messages as errors. The callback now prefixes “Wake-word listener reconnecting”.
- Recovery status is now deduplicated per incident: retries produce one reconnect warning, and a successful stream reopen resets the notification guard. This avoids repeated warning toasts/status flicker during exponential backoff.
- Confirmed ordinary stream-open/read failures could retry forever. Added a bounded budget of three ordinary retries with exponential backoff; a real Core Audio device-change notification resets the retry budget and triggers a prompt re-resolution/reopen.
- Added a start-transition reservation to prevent rapid/concurrent calls to `WakeWordListener.start` from creating duplicate microphone workers.
- The first focused Windows rerun exposed a cleanup race: a stop arriving just after an error callback could overwrite the terminal `ERROR` state with `STOPPED`. Cleanup now preserves terminal errors, with a dedicated regression test.
- Existing architecture already provides stable Core Audio endpoint identity, exact IMMDevice-to-WASAPI matching when PortAudio exposes it, a guarded unique-name compatibility fallback, Core Audio device notifications, a single `MicrophoneCaptureCoordinator`, and UI handoff between wake, Voice and Chat capture. These were preserved.
- New automated coverage: idempotent concurrent start, bounded retry policy, simulated default-endpoint change/reopen, retry exhaustion, wake-button re-enable contract, and reconnect-warning classification. Files: `tests/test_wakeword.py`, `tests/test_microphone_handoff_contract.py`.
- Code changes are committed on `vice-v1-latest-ui-upload`; Windows CI for the latest commit is still pending. Physical headset unplug/replug and real laptop-microphone/Voice/Chat acceptance remain required.



## Observed failure

- The Wake Word button initially worked once.
- A status/message indicator flickered under the orb.
- Afterwards the Wake Word button became disabled or unclickable.
- The microphone stopped working in both Chats and Voice pages.
- The microphone only recovered after restarting VICE.

## Required behaviour

- Wake Word can be started and stopped repeatedly and reliably.
- Wake Word UI controls remain responsive; status messages do not flicker.
- Wake Word must not interfere with microphone input in Chat or Voice.
- Chat and Voice microphones continue working independently of Wake Word state.
- Shared audio resources must not remain locked or be owned by competing streams.
- Recover automatically from audio stream/device failures without requiring a VICE restart.
- Recover gracefully when the default Windows audio device changes or a headset is removed.

## Required technical investigation

- Audit Wake Word service lifecycle, UI state machine and threading.
- Audit audio ownership and sharing between wake-word listening, push-to-talk, voice capture and any other audio features.
- Ensure streams are closed/released on stop, error, page changes, shutdown and restart.
- Ensure stream/device reopen logic is deterministic and does not leak handles.
- Investigate deadlocks, worker-thread failures, callback races, stale button state and status-event flooding.
- Use Windows Core Audio default capture endpoint identity rather than trusting unstable numeric device indices.
- Resolve the Windows default capture endpoint via IMMDeviceEnumerator/GetDefaultAudioEndpoint; obtain the endpoint ID and match it to the PortAudio/WASAPI capture device.
- Monitor endpoint identity changes, not only device index/name. Close/reopen the wake-word stream when Windows changes the default endpoint.
- Use the same endpoint resolver for push-to-talk and other microphone capture paths.
- Handle headset removal and fallback to the laptop microphone automatically and safely.
- Do not assume the root cause is Vosk, Faster-Whisper or a headset display name; the previously identified critical area is Windows Core Audio endpoint resolution and stream ownership.

## Checklist

- [x] Map microphone/audio stream owners and lifecycle across wake, Voice, Chat and shared analyzer/TTS.
- [x] Audit Wake Word start/stop and state transitions; fix the finished-signal button re-enable race.
- [x] Audit shared audio resource locks and stream close/reopen paths.
- [x] Audit supplied UI signal/slot updates and reconnect status classification.
- [x] Verify existing Core Audio endpoint identity resolution and PortAudio/WASAPI mapping.
- [x] Verify endpoint-change notification and simulated wake-listener reconnection.
- [x] Ensure Wake Word and push-to-talk coordinate through the exclusive microphone coordinator and UI handoff.
- [x] Add deterministic exponential backoff with a three-retry limit for ordinary stream failures; endpoint changes reset the budget.
- [x] Add automated tests for concurrent start, idempotent stop, simulated default-device change, retry exhaustion, worker completion and shutdown coordination. Physical unplug/replug remains pending.
- [ ] Physically verify microphone continues working in Chat and Voice with Wake Word on/off.
- [x] Run the full Windows Python 3.12 regression suite, including voice, wake-word, Core Audio, routing and UI contract coverage (Run #1137: 1,300 passed, 8 skipped, 0 failed).
- [ ] Complete physical Windows tests with laptop mic and headset.

## Acceptance criteria

- Repeated Wake Word start/stop works without restart.
- Wake Word button never becomes stuck due to stale UI state.
- Chat and Voice microphones remain functional.
- Device changes recover automatically.
- No persistent stream locks, duplicate microphone owners or leaked workers.
- Physical Windows tests confirm the behaviour; mocked tests alone are insufficient.

## Findings and evidence

- [x] Root cause confirmed: worker-finished handler failed to re-enable the button after stop finalization; reconnect messages were misclassified; stream recovery was unbounded.
- [x] Implementation complete for automated lifecycle/recovery paths.
- [x] Focused Windows contracts passed (468 tests in Run #1137).
- [x] Full regression passed (1,300 passed, 8 skipped, 0 failed in Run #1137).
- [ ] Physical Windows headset unplug/replug and laptop-microphone/Chat/Voice acceptance passed.
- [x] Commit SHA recorded: `83b9a23efb37d9ce277ef46db7a1b022e005202d`.

---

# Task 6 — Intelligent system-wide application recognition

**Execution position:** 10  
**Status:** In progress — audit complete; shared resolver implementation next

### Active-branch audit — 2026-12-17
- Audited the installed-app discovery, supplied Applications page, chat/voice request router, task-plan preparation, broker launch methods, Gaming Mode catalog, and current resolver tests.
- Confirmed app matching is inconsistent across entry points: chat/voice and task plans call `resolve_explicit_app_launch`; `WindowsActionBroker.launch_app` accepts exact inventory names only; the Applications search uses substring filtering; Gaming Mode uses a separate exact matcher and low-threshold close-match suggestions.
- Confirmed app-specific hardcoding exists in two places: `resolve_explicit_app_launch` maps `fc`/`fc26` and has a dedicated FC26 scoring branch, while `WindowsActionBroker.launch_game` separately maps those aliases. These must be replaced by one inventory-driven resolver; do not add an OMEN-specific branch.
- Existing discovery sources include Start Menu shortcuts, Windows packaged-app AppIDs, uninstall registry DisplayIcon entries, App Paths, EA game registrations, and Steam manifests. The current returned inventory is mostly display-name-to-command pairs; publisher/version/package/shortcut metadata is not consistently exposed to the resolver.
- `application_launch_identity` already provides stable executable, AUMID and Steam launch identities. Config updates preserve unknown keys atomically, so a user-maintained alias map can be added without a database schema change.
- Next implementation: one shared resolver using normalized names, executable/package/publisher metadata, stable identity, configurable aliases, confidence/margin thresholds, and explicit ambiguous results. Wire it into chat/voice, task plans, broker launches, Gaming Mode and Applications search. Inventory refresh must force a rescan. Keep PolicyBroker approval and exact verified launch commands authoritative.



## Observed problem and examples

- VICE does not consistently understand informal/shorthand application names.
- Examples supplied by the user:
  - “fc26”, “fc 26” and “fc” should resolve to EA SPORTS FC 26 when that is the installed/intended version.
  - “omen hub” should resolve to HP OMEN Gaming Hub.
- These are examples of the desired general capability, not a request to hardcode only these two applications.

## Required behaviour

- Build a dynamic, inventory-driven application/entity resolution system for all relevant installed applications.
- Discover installed applications and use available metadata such as:
  - Display/product name.
  - Executable and package identity.
  - Publisher/vendor.
  - Start Menu shortcuts and install metadata.
  - Application icon and known aliases.
- Understand informal names, shorthand, abbreviations, missing/extra spaces, punctuation variations, spelling variations, voice-transcription variants and common spoken forms.
- Use current conversational context and confidence to disambiguate.
- Ask a clarification question only when multiple candidates are genuinely plausible or confidence is too low.
- Learn or maintain aliases in a general mechanism, not per-app hardcoded if/else branches.
- Newly installed applications should become recognizable through inventory refresh without requiring code changes.
- Apply the same resolver consistently to:
  - Voice commands.
  - Chat commands.
  - Application launcher search.
  - Gaming Mode.
  - Computer-control and automation workflows.
- “FC” may be a valid informal alias for EA SPORTS FC; resolve the installed version using inventory/context, and ask only if genuinely ambiguous.
- Do not launch an unrelated application based on a weak fuzzy match.
- Keep the final launch subject to Task 1's centralized approval policy and existing process verification.

## Checklist

- [ ] Audit installed-app discovery sources and existing alias/name normalization.
- [ ] Define stable application identity and metadata model.
- [ ] Build normalized matching for token, spacing, punctuation, abbreviation and transcription variants.
- [ ] Add general alias storage/learning without app-specific hardcoded branches.
- [ ] Add confidence scoring and contextual disambiguation.
- [ ] Ask only when confidence is insufficient or candidates conflict.
- [ ] Refresh catalog to detect newly installed apps.
- [ ] Integrate with voice, chat, application launcher and Gaming Mode.
- [ ] Ensure resolver returns an identity/launch target, not permission to launch.
- [ ] Keep process-verified launch and risk-based approval as separate mandatory controls.
- [ ] Add broad tests with synthetic installed-app inventories, aliases, ambiguous matches, misspellings and transcription noise.
- [ ] Add regression tests for FC 26, OMEN Gaming Hub and unrelated apps without special-casing those examples.
- [ ] Run app registry, voice/chat routing, launcher and game discovery suites.

## Acceptance criteria

- Informal app names are resolved dynamically from inventory and metadata.
- The mechanism works for all relevant installed apps, not a hardcoded list.
- Ambiguous requests ask for clarification instead of guessing.
- Newly installed apps are recognized after inventory refresh.
- Voice, chat, launcher and Gaming Mode share the same resolver.
- Launches remain subject to centralized policy and verified execution.

## Findings and evidence

- [ ] Root cause confirmed
- [ ] Implementation complete
- [ ] Focused tests passed
- [ ] Regression tests passed
- [ ] Windows inventory/voice physical acceptance passed
- [ ] Commit SHA recorded

---

## Change log

| Date (UTC) | Task | Change | Evidence / commit |
|---|---|---|---|
| 2026-12-17 | Tracker | Created this detailed source-of-truth tracker on `feature/vice-v10-ui-rebuild`. All ten task scopes and the exact user-approved order recorded. | `e318620c79b3b454b54ddf0b09a175f070ab86fe` |
| 2026-12-17 | Task 1 | Removed unconditional duplicate app-launch confirmation from both PySide6 Applications launch entry points while retaining PolicyBroker authorization and verified execution. Added explicit reversible window-action intent matching, centralized low/high risk tiers, a fail-safe unknown-action default, and regression coverage including the v10 app-tile launch path. | Commits `147cc6d677309a08de6a1e88ac4a44066336d864`, `9e5a9649a3ca913ca19cddffa34ea80f7c43d7bd`, `1b8e5173d9fecc01b8c5c16a8484bfb60a25a708`, `8c31cc27570273bcc7d11b23783766f42c5f0731`, `fd24f95d50da2c24eda2530647789986f821be49`, `41144d7f49f3fbd17ec633c7b087a193807d19a5`, `ced257708fb8795029b8cd6234415fd84fe1563a`, `b9f01a85a7d0955aa6395f1fb1b3d5c4e3eae0a1`, `2bde6b5911e1ce323c36adfc542405a27cd5e615`, `88050993419741a61d487f748133b18299dc457f`. Windows run #941 passed the pre-change focused UI contract and full repository regression suite, but it predates the later Task 1 changes and is not proof for the current code. Windows run #948 failed before executing tests because the newly added test had an invalid Python line continuation in its multi-context-manager statement. Corrected that syntax in commit `195d9f17f3121affd0d3f1397562fb31680839e3`. A fresh CI run for that latest commit has not yet appeared; latest commit remains unverified. |


### Task 1 implementation update — 2026-12-17 (graceful close path)

- Implemented a supported close_window planner operation for an exact application-window title and routed it through the shared PySide6 task executor, PolicyBroker, one-use approval/fingerprint check, and execute_approved path. This shared executor is used by chat and voice action requests.
- Added a low-risk classification for close_window only when the exact target and close verb are grounded in the user's direct request. Missing, inferred, mismatched, explanatory, or unknown requests still require confirmation / fail safe.
- The Windows adapter sends WM_CLOSE to exactly one visible window with an exact title match. It does not use TerminateProcess, taskkill, or forced termination. If the window remains after the bounded wait (including when an app may be waiting for an unsaved-work decision), the operation reports that it is not verified and does not claim success.
- Proposal parameters bind the operation mode (wm_close) and exact window title into the PolicyBroker fingerprint. Emergency Stop remains enforced by PolicyBroker before approval/execution.
- Added tests covering direct-intent gating, exact-target mismatch, risk tier, proposal target/fingerprint binding, planner support, approved execution adapter routing, and rejection of tampered close parameters.
- Implementation commits: 5c8afb142218ad950060a504aae28852d5a39082 (Win32 WM_CLOSE adapter), 646590859f6d3520563449c4452c2d59076d2f53 (PolicyBroker proposal), 5fb9a63c0181935fab16f6c0162cb117a642e7a8 (approved execution), 24aa17c7d43d80fb11a59bcc623f620dc05d42e5 (planner), 4713006e9c14d714340be28a56113531df445558 (risk policy), 29980d603b4c601f5e1b382a5de61ba457230e26 (shared PySide6 task route), 2fd02c838e0bb4150a652d312413b30ba3a5bc95, 1d23a29666ed47052945f3ddfb8217c24095a5f9, 4fc452979aebbeb1834d979eebbdd87b684736f3, and 178f4eb6c686cb961f7006f640a58d2a2d007a28 (regression tests).
- CI: Windows workflow run 49902085943 was created for exact head 178f4eb6c686cb961f7006f640a58d2a2d007a28 and was pending at the time of this update. No pass is claimed until its result is inspected.
- Follow-up review caught and corrected a test-fixture mistake: the approved-close execution test now calls the PolicyBroker directly rather than relying on a helper from a different test class. Correction commit: 7181f5034860d479e321c7c1f67ab090c069c1f7. A new Windows workflow run (49902271974) was pending for this exact test-fix head when checked; the previous queued run remains non-evidence.
- CI follow-up: run 49902271974 completed with the v10 UI contract tests passing, but the full 993-test suite failed on one test-fixture error: test_close_window_execution_rejects_tampered_parameters called a nonexistent self.approve helper. The log showed 992 tests passed and 9 skipped, with this single error. Corrected the remaining call to PolicyBroker.approve in commit 60ea1bd8cb4f20848becf5d4e5aece049ae76af2. No workflow run was yet visible for this correction head at the time of the check.
- Still open: complete UI/voice/chat/automation caller audit; focused and full regression results from this exact head; Windows physical acceptance including duplicate-title rejection and app-level unsaved-work prompts. Task 1 remains In progress; do not start Task 9 yet.


### Task 9 — supplied UI implementation update — 2026-12-17

- Re-audited the canonical active branch `vice-v1-latest-ui-upload`; the supplied `ViceMainWindow` did not contain the Task 9 implementation previously validated on the separate PySide6 v10 source branch. The active branch remains authoritative and no source-branch code was copied.
- Implemented the Task 9 behavior directly in `vice/supplied_ui/main_window.py`: distinct rounded Recent panel; search field aligned to the right of the Recent heading with native clear affordance; immediate case-insensitive title filtering; separate empty-history and no-search-results states; bounded recent-list viewport with its own vertical scrolling; 42px New Chat and recent rows aligned with primary navigation; and filter reapplication after list rebuilds.
- Search filters displayed rows only. It does not rewrite stored titles, alter SQLite schema, or change the active conversation ID when the active row is hidden by a filter. Clearing the search restores the active row selection. Creating a new chat clears the search so the new conversation is visible.
- Added `tests/test_supplied_ui_sidebar_search_contract.py` with nine source-contract regression checks for panel structure, search placement/clear, filtering, active-chat preservation, empty states, independent scrolling, row sizing and chat lifecycle preservation.
- Implementation commit: `b499b4abd1866a70640653942709db658e6c26b5`. Test commit: `3ddf9f1b579d5224883c90f301d5ce524dce8c6d`.
- Windows CI run #987 / 49933255611 was in progress against the implementation commit; run #988 / 49933288708 was pending against the test commit at the time of this update. No CI pass is claimed until the exact test commit's focused and full suite results are inspected.
- HP Victus visual acceptance remains pending. No DB schema change, GFG reintroduction, merge, PR closure, branch deletion or main modification was performed.

## Handover instructions for future sessions

1. Read this complete file before starting work.
2. Check the current branch, commit SHA, working tree and open PR state live; do not assume the values in this file are still current.
3. Continue in the fixed order shown above. Do not skip ahead or mark a later task complete early.
4. Read the complete current source files and tests before editing.
5. Update this file whenever findings, implementation, test evidence, blockers or status change.
6. When a task is finished, record exact test commands/results and commit SHA before marking it Completed.
7. Do not merge into `main`, close PRs, delete branches or change database schema without explicit user authorization.


### Additional Task 1 audit — 2026-12-17

- Rechecked the live branch and PR. PR #24 remains open/draft and targets `feature/pyside6-desktop-ui`; `main` remains untouched.
- Found that the current risk map incorrectly classified Windows master-volume and display-brightness adjustments as high risk even though they are reversible local controls. Moved `system_volume` and `system_brightness` into the low-risk tier. They still require explicit direct user intent because `requires_confirmation` only bypasses the prompt when the request is explicitly grounded; unknown operations still default to high risk.
- Added regression assertions for the two risk tiers and for the direct-intent/no-intent distinction.
- Commits: `cd411dc1b5b453debfc38c6ef0d3a3e783c84c55` (policy), `c4a2f85e51d2bf3e5c488276152d2162670f4513` (tests).
- Validation: no new GitHub Actions run is currently associated with the latest commit. No test pass is claimed.
- Superseded finding: the `close_window` operation is now present in `vice/task_planner.py`, `vice/policy.py`, `vice/agent.py`, and the shared `ViceWindow` task executor in `vice/pyside6_app.py`; the earlier statement that no user-facing close operation existed is stale. The v10 shell subclasses `ViceWindow` and inherits this shared path. `main.py` legacy UI has its own PolicyBroker-based `_approve_and_execute` path and `/windowaction` command, but the inspected legacy planner does not expose the new `close_window` natural-language operation.


### Task 1 caller audit and validation update — 2026-12-17

**Live branch:** `feature/vice-v10-ui-rebuild`  
**PR:** #24, open/draft, base `feature/pyside6-desktop-ui`.  
**Code under validation:** `60ea1bd8cb4f20848becf5d4e5aece049ae76af2`.

#### Caller audit findings

- **V10 shell:** `ViceV10Window` subclasses `ViceWindow` from `vice/pyside6_app.py`; it imports/reuses `_ApprovedActionTask` and inherits the task request, proposal, approval and execution pipeline. V10's application tile launch path separately creates a PolicyBroker proposal, skips only the duplicate confirmation for the explicit tile+Launch click, then consumes the one-use proposal.
- **Chat:** natural-language action requests enter `ViceWindow`'s action-request classifier and `_TaskInterpretationTask`; validated plans are processed by `_on_task_interpreted` and `_execute_next_task_step`. Each step is proposed by `_prepare_task_proposal`, direct intent is checked against the original request, confirmation is decided centrally by `requires_confirmation`, and every proposal is consumed through `PolicyBroker.approve(action_id, fingerprint)` before `_ApprovedActionTask` calls `execute_approved`.
- **Voice in the PySide6 UI:** push-to-talk transcription is placed into the shared composer; the user presses Send, so the recognized request enters the same chat action pipeline. This is not a separate voice-side executor. V10 overrides the listening/composer methods but delegates to the parent implementation.
- **Legacy Tk UI:** `main.py` has a separate PolicyBroker instance and shared `_approve_and_execute` helper. The legacy voice command entry delegates to `_send`; its direct window-control command uses `propose_window_action` and the shared approval helper. Legacy natural-language actions therefore remain a separate route from the PySide6 planner and need continued parity testing if the legacy UI remains a supported launch mode.
- **Close-window operation:** the current PySide6 planner allows `close_window` only with an exact title; PolicyBroker binds `("wm_close", exact_title)`; `execute_approved` rejects altered parameters; `system_controls.close_window` enumerates visible top-level windows and rejects zero or multiple exact-title matches, posts `WM_CLOSE`, then waits a bounded period for the HWND to disappear. It never force-terminates a process. If the window remains, the action reports that it is unverified and may be waiting for the application's unsaved-work prompt.
- **Automation/background workflows:** the inspected `vice/automation.py` is reminder/scheduling support and does not expose an alternate close-window execution route. The current close-window planner operation is a user-request task, not a background scheduler capability. Browser actions continue through their separate PolicyBroker proposals and `execute_approved` path.

#### CI evidence

- GitHub Actions run **#961 / 49903124163**, event `push`, exact code head `60ea1bd8cb4f20848becf5d4e5aece049ae76af2`: **success**.
- Steps passed: dependency installation, V10 UI/launcher compilation, V10 and existing PySide6 UI contracts, full repository regression suite, source ZIP packaging and artifact upload.
- Full regression output ended `OK (skipped=9)`; no test failures. The 9 skips are environment-dependent tests (including optional SQLCipher/font checks); this run does not prove those skipped integrations.
- Artifact: `VICE-AI-v10-UI.zip`, artifact ID `17048810571`, attached to run #961.
- The subsequent tracker-only commit does not alter code; run #961 validates the code commit above.

#### Remaining acceptance gates / limitations

- **Physical Windows acceptance is not performed by GitHub CI.** The current environment cannot interact with the user's live Windows desktop, so the real Notepad/Explorer/other-app close path has not been exercised on the HP Victus.
- Required manual Windows checks remain: close one uniquely titled visible window; reject two simultaneously visible windows with the same exact title without sending WM_CLOSE; preserve an application's unsaved-work prompt; and report timeout/unverified if the original HWND remains open. Do not mark Task 1 complete until these checks are run on Windows.
- The static audit confirms the PySide6 chat and voice-transcription paths share policy, but the legacy Tk UI is a separate route. The legacy app has its own policy helper; full parity for every legacy natural-language action is not established by the current CI suite.
- The current native close implementation has policy/executor mock coverage, but the fetched test inventory does not show a direct native Win32 WM_CLOSE integration test. Do not interpret the successful suite as proof of native Win32 behaviour.
- Task 1 therefore remains **In progress**. Task 9 must not start until the physical Windows acceptance and any required legacy-route parity work are completed.


### Task 1 implementation completion update — 2026-12-17

- Added graceful close_window execution to the legacy Tk rollback UI's natural-language task route. It creates the same exact-title PolicyBroker proposal and uses the existing _approve_and_execute helper, including direct-user-intent gating, one-use approval, and the shared execute_approved adapter. This closes the legacy-route parity gap found in the caller audit.
- Added tests/test_system_controls_close.py with direct adapter-level tests for: a single exact-title WM_CLOSE, duplicate exact-title rejection before any close message, and bounded timeout/unverified reporting when a window remains open (including the unsaved-work case). No force-kill path is introduced.
- Updated .github/workflows/vice-v10-ui.yml so changes to the new native-close tests trigger the Windows validation workflow.
- Commits: legacy parity 6d6617795d999b0ded76fca63ff795cf5a281877; adapter tests bac786334aa225c45d903f072bfde3fea0a9006b; CI trigger 4dc97eac8fedc25e7a97148803be8c19845dd34a.
- Windows workflow run #963 / 49906830409 was created for exact head 4dc97eac8fedc25e7a97148803be8c19845dd34a; it was still pending at the latest check. No test pass is claimed for this head until the run completes and its logs are inspected.
- Task 1 code implementation is now in place across the PySide6 v10 path and the legacy Tk rollback path. Task status is Implemented — PC acceptance pending, not Completed: physical PC checks are deferred until after the next two priority-list items. Required real-Windows checks remain: uniquely titled window close, duplicate-title rejection, app unsaved-work prompt preservation, and timeout reporting. Physical checks cannot be inferred from mocks or CI.
- No database schema change, merge, branch deletion, PR closure, or main modification was performed.


### Task 1 CI recheck — 2026-12-17

- Windows workflow run #963 / 49906830409 completed with failure on the full repository suite: 996 tests ran, 9 skipped, and 3 errors were all in the newly added `tests/test_system_controls_close.py` fake buffer. The fixture returned a `SimpleNamespace` without `__len__`, while the native adapter correctly passes the buffer length to `GetWindowTextW`.
- Fixed the test fixture by introducing a fake Unicode buffer with `__len__`; commit `0b34ab9231bf567063b87e1ad88092a06606eb6e`.
- Windows workflow run #964 / 49908477140 completed successfully against exact code commit 0b34ab9231bf567063b87e1ad88092a06606eb6e: V10/PySide6 UI contracts, full repository suite (996 tests, 9 skipped, no failures), ZIP packaging and artifact upload all passed. Native close adapter tests passed. Artifact ID: 17048823422.
- Task 1 remains Implemented — PC acceptance pending; automated validation passed on the code commit above. Physical HP Victus acceptance remains deferred until the first three priority items are implemented.


### Task 9 CI failure corrections — 2026-12-17

- Rechecked Windows runs #965 and #969. #965 exposed stale submenu assertions against the old child-widget visibility contract; #969 validated the updated panel contract but found two real regressions: selecting a filtered conversation caused the inherited _refresh_conversations rebuild to discard hidden-row state, and the reparented list did not have a reliably bounded viewport for its internal scrollbar.
- Corrected ViceV10Window._refresh_conversations to reuse the inherited database refresh and reapply the active V10 search filter after each rebuild (including selection/load lifecycle refreshes). This preserves the query and active conversation without changing persistence or schema.
- Replaced the inherited dialog-oriented list sizing with an explicit 160px bounded viewport, expanding horizontal policy, per-pixel scrolling, as-needed vertical scrollbar and uniform item sizing. The sidebar navigation remains outside the list's scroll area.
- Code commit: 9fece1f4ece80dcc3c962e37c6eba00310eea953.
- A fresh Windows workflow is expected from this source change. Focused tests, full regression suite, packaging and artifact upload are pending; no pass is claimed yet.
- Task 9 remains In progress. Do not start Task 10 until the exact commit passes CI. Physical visual acceptance remains deferred until the first three priority items are ready.


- Follow-up CI run #970 / 49911941883 passed compilation and dependency setup and ran 137 focused tests; search/filter and submenu tests now pass. One failure remains: the long-list test reports no scrollbar range. Updated the list to use an always-on vertical scrollbar, disable horizontal scrolling and wrapping, enforce top-to-bottom fixed flow, and add row spacing so the bounded recent-chat viewport owns scrolling. Correction commit: 2941403ad75ef92b78dfe7e78de67a42b11f3192. A fresh workflow is pending; no pass is claimed.


### Task 9 root-cause correction — 2026-12-17

- Rechecked Windows run #973 / 49914400136 against exact code head `a612fca5119658ba3a980c10bfd83dc32abe2737`. Compilation and dependency setup passed; 137 focused tests ran with one failure in the long Recent Chats scrolling contract.
- The failure was a test-fixture lifecycle bug, not a remaining Qt scrollbar configuration defect: the test patched `database.list_conversations` to return 60 conversations only while calling `_refresh_conversations()`, then exited the patch before showing/opening the Chats panel. `_open_chats_panel()` correctly refreshes history again, at which point the fixture reverted to setUp's one-conversation default. The test therefore measured a one-row list and incorrectly expected a scroll range.
- Corrected the test to keep the 60-conversation database fixture active through `show()`, `_open_chats_panel()`, and Qt event processing. Added an explicit `count() == 60` assertion before checking the scrollbar range and stationary Applications/Reminders navigation.
- Test-only correction commit: `c76e08ab7e7a2598536fbd565e1edbc979a0436d`.
- This is the first correction supported by the actual failure lifecycle. Windows CI for this exact commit is pending; do not mark Task 9 complete until the run passes. If it still fails with 60 rows confirmed, inspect live widget geometry/item extents and fix the production widget rather than weakening the assertion.


### Task 9 validation passed — 2026-12-17

- Windows GitHub Actions run **#974 / 49916064994** passed on exact code commit `c76e08ab7e7a2598536fbd565e1edbc979a0436d`.
- The corrected long-history test passed with the 60-conversation fixture kept active through the Chats-panel refresh; the scrollbar range was nonzero and Applications/Reminders navigation remained visible.
- Focused V10/PySide6 contract suite: **137 tests passed**.
- Full repository regression suite: **1,000 tests passed, 9 skipped, 0 failures**.
- Python 3.12 dependency installation and compile checks passed. ZIP packaging and artifact upload passed.
- Artifact: `VICE-AI-v10-UI.zip`, artifact ID `17052543355`; [run and artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49916064994).
- Task 9 automated implementation and CI validation are **Completed**. Physical visual acceptance on the HP Victus remains a separate manual acceptance gate; it is not represented as CI-validated.
- Task 10 may now begin in the approved order. PR #24 remains open/draft and unmerged; no changes to `main`.

### Task 10 CI validation passed — 2026-12-17

- Rechecked Windows workflow run **#983 / 49918800165**. It completed successfully against exact code commit `6f51e5d57c5a59ecae831071af89727248524939`.
- The preceding run #982 failure was isolated to a test that called the settings handler directly without changing the Qt checkbox. Corrected the test to call `floating_orb_toggle.setChecked(False)`, exercising the real Qt `toggled` signal and production settings-update path.
- Windows Python 3.12 CI passed: dependency installation, compile checks, focused V10/PySide6 UI contract suite (**157 tests passed**), full repository regression suite (**1,007 tests passed, 9 skipped, 0 failures**), source ZIP packaging, and artifact upload.
- Artifact: `VICE-AI-v10-UI.zip`, artifact ID `17052524910`, SHA-256 `fc95c6c11ca934064bc4f342bff64518c714d72f556586e87a97e1f299ac5a0d`. [Run #983 and artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49918800165).
- A Qt multimedia/device-query warning appeared in the log (`RuntimeError: device query failed`) but did not fail the tests; physical audio/device behaviour is not validated by this UI CI run.
- Task 10 status: **Automated implementation and CI validation passed; HP Victus physical acceptance pending.** Manual checks still required: orb animation and transition during real app launch, always-on-top behaviour, drag and persisted position after restart, restore-on-click, persistent-orb toggle including transient-only mode, size slider live preview/persistence, multi-monitor/display-change clamping, and no duplicate/orphaned overlay windows.
- Do not mark Task 10 fully Completed until those physical checks are performed. Next task in the approved order is Task 3 (Notification redesign), but it has not been started by this check.
- PR #24 remains open/draft and unmerged. No changes to `main`, database schema, or branch structure.


### Task 10 active-branch CI revalidation — 2026-12-17

- Verified the live `vice-v1-latest-ui-upload` branch head: `a397d5df98bae3dcb7247095ebb6049ebddef19f`.
- Windows GitHub Actions run **#994 / 49999279400** completed successfully against that exact commit. Job: **Windows Python 3.12 · PySide6 v10 contract**.
- Passed dependency installation, compile checks, supplied-workspace import smoke test, supplied navigation and existing PySide6 backend contracts, full repository regression suite, source ZIP packaging, and artifact upload.
- Artifact: `VICE-AI-v10-UI`, artifact ID `17091345043`, size 1,004,039 bytes, SHA-256 `3c89d40feb1feafbbb5b13f89c3e0ec9b966e6f2f860e9e42d1f38bd0f9649f0`, expiry 2026-12-31. [Run #994](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/49999279400).
- Run #994 corrected the earlier #993 test-contract failure; the production restore implementation remains in `_restore_from_floating_orb()` and the test asserts that method separately. The later integrated-branch run #1026 at commit `43986f559294c658597a7f8d8b97d0719b51a74d` also passed the full regression suite and release packaging, revalidating Task 10 in the integrated branch.
- Task 10 remains **Implemented — latest CI validation passed; physical acceptance pending**. CI does not validate real Windows focus, display topology, drag/restart persistence, app maximization, or duplicate/orphan overlay behaviour. Do not mark the task fully complete until the HP Victus checks are performed.

### Task 3 initial active-branch audit findings — 2026-12-17

- At audit start, the supplied UI and background scheduler used separate direct Windows-toast paths; reminder messages also relied on transient status-bar messages. There was no shared history, unread state, or in-app dismissal model.
- Existing `vice/notification_settings.py` persists the Windows toast opt-in in config.json. Preserve this preference and its atomic-write safeguards; do not conflate disabling OS toasts with suppressing in-app notification history.
- The supplied UI's Resume Actions control was located; the Notifications button is now placed directly beneath it.
- The initial audit findings led to the shared SQLite-backed service, in-app toast queue/history panel, scheduler integration, backup compatibility and privacy deletion coverage. Implementation and CI evidence are recorded in Task 3 above.


### Task 3 final integrated CI revalidation — 2026-12-17

- Run **#1028 / 50004922335** exposed one stale source-contract assertion after the toast lifetime was made pauseable while VICE is minimized. The production toast uses a five-second remaining-time counter and pauses/resumes its QTimer; the test still expected the previous literal `start(5000)` call.
- Corrected only `tests/test_supplied_ui_notifications_contract.py` to assert the five-second remaining-time initialization and timer start. The production pause/resume behaviour was retained.
- Latest branch head and exact validation commit: `f65e2ed47d74b22be025cb106013d59737892828`.
- Windows GitHub Actions run **#1029 / 50006321566** passed on that exact commit. Dependency installation, compile checks, supplied-workspace import smoke test, focused supplied UI/backend contracts, full regression, source ZIP packaging and artifact upload all passed.
- Focused supplied UI/backend contract suite: **427 tests passed**.
- Full repository regression suite: **1,224 tests passed, 8 skipped, 0 failures**.
- Artifact: `VICE-AI-v10-UI.zip`, artifact ID **17094270305**, size **1,015,345 bytes**, SHA-256 `43d5a8410592d808a216f24844f363ce56d544da11c3f2d0229c5927c84061cd`, expires 2026-12-31. [Run #1029 and artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50006321566).
- This run also revalidated the integrated Task 10 code through the full regression suite. It does not replace physical HP Victus acceptance.
- Task 3 remains **Implemented — automated validation passed; Windows visual acceptance pending**. Required on-device checks remain toast visibility/stacking, dismiss and history behaviour, unread count, background notification arrival, and timer pause/resume across minimize/restore.


### Approval policy correction — direct window controls — 2026-12-17

- User reaffirmed that ordinary close, minimize, maximize, restore and focus/activate window controls must not interrupt with approval dialogs when directly requested. Approval is reserved for genuinely sensitive/high-impact operations.
- Root cause found on the live supplied UI route: `_confirm_task_plan()` displayed a confirmation for every step in a plan containing a window action, even though `vice/permission_policy.py` already classified explicitly requested `window_action` as a direct-user action. The task-plan dialog was bypassing the shared provenance policy. The legacy `/windowaction` command also failed to mark its explicit command as directly requested.
- Correction: the task-plan UI now checks each non-read-only step against the latest user request and skips the dialog only when the window action verb and exact visible window target match. The backend preserves the action verb in the one-use proposal metadata. The shared provenance check now distinguishes close/minimize/maximize/restore/activate verbs so one requested action cannot authorize a different action. The PySide6 caller passes the planned action into the same check. The legacy slash command marks its parsed, explicit window action as directly requested.
- Safety remains: exact visible-window resolution, HWND/PID-bound one-use PolicyBroker proposal consumption, Emergency Stop checks, ambiguous/mismatched target confirmation, and normal WM_CLOSE behaviour (no force-kill) are retained. Other sensitive operations remain approval-gated.
- Automated validation for this correction is pending a fresh Windows CI run. No pass is claimed until the run completes. HP Victus interactive acceptance is also pending.


# Task 6 — Intelligent system-wide application recognition

**Execution position:** 10  
**Status:** Implemented — Windows automated validation passed; release-manifest integrity verified; physical Windows acceptance pending.

## Root cause and required correction

- The live application inventory was exposed as name-to-command pairs, so matching could not consistently use publisher, executable, package/AUMID, shortcut or version metadata.
- Chat/voice used a separate fuzzy matcher with hardcoded FC26 aliases; direct broker launches required exact names; the Applications page used substring search; Gaming Mode had its own exact matcher and FC aliases.
- These independent paths could select different targets or fail to understand the same user phrase. Adding more product-specific branches would only deepen the inconsistency.

## Implementation

- Added `vice/application_resolver.py` as the shared, inventory-driven resolver. It normalizes Unicode, punctuation and spacing; scores ordered tokens and bounded ASR typos; considers canonical names, publisher, executable, package/AUMID, shortcut and launch-command metadata; and returns matched, ambiguous or not-found results.
- Removed the FC26 product-specific alias table. Variants such as `fc26` and `fc 26` are resolved from the installed inventory; short names such as `fc` or `omen` return a clarification when multiple installed products match.
- Added user-managed spoken aliases keyed by stable launch identity and persisted in existing VICE config. Invalid aliases and collisions across different installed targets are rejected.
- Extended the existing Windows inventory discovery to retain publisher, version, install location, executable, package ID and Start Menu shortcut metadata without changing the established name-to-command API.
- Routed chat/voice explicit app requests, compound app requests, task-plan app steps, direct broker launches, Gaming Mode launches, Applications search and Gaming Mode search through the same resolver.
- Added context-menu controls to add/remove spoken aliases in the Applications and Gaming Mode lists. Rescan explicitly refreshes the installed-app inventory.
- Actual launches continue through the existing PolicyBroker and verified launch mechanism. Matching does not grant authorization, bypass approval, invent paths, or select ambiguous results.

## Regression coverage added

- FC26 inventory-derived matching and ambiguous short-name handling.
- OMEN Gaming Hub token matching and ASR spacing variants such as “oh men hub”.
- Bounded typo tolerance and installer/uninstaller exclusion.
- Publisher/version/package metadata preservation.
- Stable-identity alias save/remove and alias collision rejection.
- Fuzzy Applications search, Gaming Mode ambiguity, direct broker confirmation behaviour, and forced rescan.
- Windows registry metadata discovery using a mocked registry; physical host inventory acceptance remains separate.

## Validation checklist

- [x] Python compile/import checks passed on Windows Python 3.12 in run #1150.
- [x] Focused resolver, planner, broker, application-library and inventory tests passed; resolver/application-library cases are present in the full Windows test execution.
- [x] Full Windows regression suite passed on exact active-branch head `6cbc2502e7725cd5d3517f5c42b904d52202a12b`: 1,322 tests ran, 8 skipped, 0 failures.
- [x] Release manifest reconciliation — regenerated from the active source tree and verified against all 391 package payload files by the Windows CI manifest-sync step.
- [ ] Physical Windows acceptance: installed-app aliases, ASR variants, ambiguous names, launcher search, Gaming Mode, and inventory refresh.



### Task 6 active-branch Windows validation — 2026-12-17

- Verified active branch `vice-v1-latest-ui-upload` at exact head `6cbc2502e7725cd5d3517f5c42b904d52202a12b`.
- Windows GitHub Actions run **#1150 / 50063617159** completed successfully on that exact head. Dependency installation, Python 3.12 compile checks, supplied-workspace import smoke test, focused supplied navigation/backend contracts, full repository regression, ZIP packaging and artifact upload all passed.
- Full repository regression: **1,322 tests ran, 8 skipped, 0 failures**. Focused supplied/backend contract stage: **470 tests ran successfully**. Application resolver and application-library regression cases passed in the full execution.
- Artifact ID **17120804930**, name `VICE-AI-v10-UI`, size 1,064,323 bytes, SHA-256 `5db827b907ade3a47df8a687284630bf74d1d15ea2b7a466bddc2bf260868ec6`, expires 2026-12-31. [Run #1150](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50063617159).
- Task 6 is **Implemented — automated Windows validation and release-manifest integrity passed; physical Windows acceptance remains open**. Do not mark Completed until the manifest and on-device checks pass.
- Release manifest reconciliation is complete: the checked-in manifest was regenerated from the active source tree and verified against all 391 package payload files.
- No source implementation, branch, PR, database schema, or `main` changes were made during this validation update.


### Task 1 — explicit VICE window-action authorization correction — 2026-12-17

- Root cause found in `vice/permission_policy.py`: the explicit-target matcher considered the full window title and its final token(s), but not the first token. The supplied VICE window title begins with `VICE` (for example, `VICE AI`), so requests such as `minimize VICE`, `restore VICE`, or `close VICE` incorrectly fell through to the redundant approval dialog.
- Corrected matching to consider the first meaningful title token as well as the final meaningful token/suffix. It retains action-verb matching, word boundaries, per-clause authorization, and the fail-closed behavior for mismatched targets. It does not authorize arbitrary middle words from document/window titles or short ambiguous tokens such as `AI`.
- Added regression coverage for close/minimize/maximize/restore/activate against `VICE AI`, plus negative checks for unrelated targets, middle-title words, and short tokens.
- Active-branch commits: policy `854d951ef3f526fa05e963c08732dab94d1bc277`; regression tests `cebf72d26b3a46817ee95c744b5b78f14c8b297d`.
- Local focused validation on the final patch: `python -m pytest tests/test_permission_policy.py tests/test_supplied_ui_action_plan.py tests/test_supplied_ui_conversation_routing.py -q` — **83 passed, 109 subtests passed**.
- Windows CI Run #1156 (ID `50068469054`) completed successfully: 1,323 tests ran, 8 skipped, 0 failures. Earlier intermediate runs were superseded/cancelled; do not use them as final evidence.
- A separate local full-suite attempt is not counted as validation: this Linux container lacks PySide6, causing UI-dependent imports and the Tcl/PySide launcher check to fail. The Windows Python 3.12 workflow remains authoritative for full regression.
- Task 1 automated Windows CI passed; route-level and physical Windows acceptance remain pending.

### Release-manifest verification — 2026-12-17

- Rebuilt a clean package from the exact Run #1150 artifact bytes after removing an accidentally nested ZIP. The generated package contains 391 files total (390 hashed payload files plus the manifest); all **390/390** SHA-256 entries matched the actual ZIP contents, with zero missing files and zero mismatches.
- Package ZIP SHA-256: `2630316748be6ca8c598561c9dc3bbb7fd66dbb431b8a99381ee2de37cde7027`.
- The checked-in source-tree `VICE_RELEASE_MANIFEST.json` was regenerated from the active source tree and verified against all 391 package payload files. The package builder independently re-read every archived payload and verified every SHA-256 digest.


### Active-branch Task 1 final Windows CI validation — 2026-12-17

- Active branch: `vice-v1-latest-ui-upload`. Code/test commit validated: `cebf72d26b3a46817ee95c744b5b78f14c8b297d`. The current branch head `fd4a4764c648701c3ae4f4ca00fb6cec534af38b` is a tracker-only commit whose parent is the validated code/test commit.
- Windows GitHub Actions run **#1156 / 50068469054** completed with conclusion **success**. All 10 workflow steps passed, including dependency installation, Python 3.12 compilation, supplied-workspace import smoke test, focused contracts, full regression, package creation and artifact upload.
- Focused supplied UI/backend contract suite: **470 tests passed**.
- Full repository regression: **1,323 tests ran, 8 skipped, 0 failures**.
- Final policy regression includes the short-title-token guard: the final title token is considered only when it has at least three characters. This prevents a short ambiguous suffix such as `AI` from authorizing `minimize AI` against the `VICE AI` window. The existing first meaningful title-token matching and action-verb/provenance checks remain intact.
- Final policy/test commits: `854d951ef3f526fa05e963c08732dab94d1bc277` and `cebf72d26b3a46817ee95c744b5b78f14c8b297d`.
- Artifact: `VICE-AI-v10-UI.zip`, artifact ID **17124038581**, size **1,065,194 bytes**, SHA-256 `80f2e1e2d49b53f225b80d40f40e8aa89038086c119c55e76aba428d36f6d9e9`, expires 2026-12-31. [Run #1156](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50068469054).
- Task 1 automated Windows validation is passed. **HP Victus physical acceptance remains pending**, including direct minimize/restore/close, ambiguous target handling, and confirmation for destructive/high-impact actions. Do not mark Task 1 Completed until those checks pass.

### Active-branch Task 9 Windows CI revalidation — 2026-12-17

- Run **#1156 / 50068469054** also revalidated the supplied UI sidebar/search changes in the complete Windows test suite. Focused supplied UI/backend contract suite: **470 passed**; full regression: **1,323 ran, 8 skipped, 0 failures**.
- Sidebar-specific automated coverage includes search filtering/clearing, no-results state, selection preservation, long-list scrolling and stable navigation. Visual and interaction acceptance on the HP Victus remains pending.
- Task 9 status: **Implemented — Windows CI passed; visual acceptance pending**.

### Release-manifest audit against Run #1156 package — 2026-12-17

- Downloaded the exact artifact from Run #1156 (artifact ID **17124038581**) and inspected its nested source ZIP.
- The package contains **390 payload files** plus `VICE_RELEASE_MANIFEST.json`. The embedded checked-in manifest still declares **371** entries; **19 payload files are unlisted** and the existing digest set does not match the exact packaged bytes.
- This confirms the release-manifest issue is still open on the active branch. Do not treat a successful package upload as proof that the checked-in manifest is reconciled. Regenerate from exact package bytes, including the current tracker content, then verify every payload path and SHA-256 before committing and rerunning Windows CI.


### Release-manifest synchronization — Windows CI Run #1165 / 50073637987

- Branch: `vice-v1-latest-ui-upload`; workflow source commit: `b44a7015363b7668d2bbcff0922992aa1d43f155`.
- This step ran after the focused supplied UI/backend contracts and full repository regression had passed.
- It regenerated the checked-in manifest using `package_release.build()`; the builder verifies every SHA-256 digest by re-reading the generated archive.
- Verified payload count: **391**; manifest file_count: **392**. The source-tree manifest is included in the same commit as this tracker evidence.
- The final package archive and artifact upload are subsequent workflow steps; see the workflow run result for their completion status.


### Release-manifest synchronization — Windows CI Run #1168 / 50077616366

- Branch: `vice-v1-latest-ui-upload`; workflow source commit: `861288f2ed31012418caad10364aa62ada1d33e0`.
- This step ran after the focused supplied UI/backend contracts and full repository regression had passed.
- It regenerated the checked-in manifest using `package_release.build()`; the builder verifies every SHA-256 digest by re-reading the generated archive.
- Verified payload count: **391**; manifest file_count: **392**. The source-tree manifest is included in the same commit as this tracker evidence.
- The final package archive and artifact upload are subsequent workflow steps; see the workflow run result for their completion status.
