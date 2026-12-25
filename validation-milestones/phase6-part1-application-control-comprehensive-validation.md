# Phase 6 Part 1 — Application discovery and PC control comprehensive validation

Milestone purpose: run the repository's comprehensive VICE validation workflow against the exact `vice-reset` source checkpoint containing the Phase 6 Part 1 application discovery, identity, launch verification, task continuity, compound navigation, clarification, UI automation and capability-reporting changes.

Acceptance evidence required from this run:
- Linux Python 3.11, 3.12, 3.13 and 3.14 full regression suites and compilation.
- Windows Python 3.11, 3.12, 3.13 and 3.14 full regression suites plus disposable real-Windows SQLCipher, DPAPI, ACL, migration and recovery acceptance.
- Windows Python 3.14 desktop/Tk runtime and regression smoke.
- Dependency lock verification, Linux and Windows dependency audits and SBOM generation.
- Android companion build and unit tests.
- Windows clean-install/package smoke and packaged-source regression suite.

This hosted validation does not replace physical acceptance on the user's HP Victus. In particular, live WhatsApp/packaged-app window discovery, actual Chrome navigation, interactive UI Automation against installed desktop applications, and user-specific app inventory still require device acceptance.

Do not mark Phase 6 Part 1 fully accepted unless all required jobs pass and physical-device acceptance is recorded separately.

## Latest source checkpoint — packaged-app window identity hardening

The latest fast-validation checkpoint adds these Phase 6 Part 1 safeguards and regression tests:
- Every Windows Start-app row is validated independently; a valid sibling display name cannot authorize a malformed AppID.
- Multiple valid AUMIDs sharing one display name remain distinct canonical launch candidates.
- Visible-window inspection now reads the process Application User Model ID where Windows exposes it, using query-only process access.
- Packaged-app launch verification compares the exact requested AUMID and rejects same-title windows belonging to a different package.
- If Windows does not expose a process AUMID, existing conservative title-based verification remains available; no launch is reported verified without a matching visible window.

Fast validation on this source checkpoint: passed, including the complete Python regression suite and Sherpa real-model acoustic smoke. The comprehensive workflow must now run again against this exact milestone commit.


## Fast-validation correction checkpoint — vendor-prefixed installers

Commit: 3dfc79133308ced8c1369ba419ac8291e4d8d29e

The prior fast run on 9a0f765 exposed two failures in the newly added regression test: vendor-prefixed installer and uninstaller names were not covered by the support-binary expression. The matcher now excludes vendor-prefixed uninstallers, installers, setup, repair, maintenance, runtime redistributable, updater and crash-reporter executable names, including when support entries are explicitly requested.

Fast Validation for this correction: run 51666133932 — both jobs passed:
- Fast Python safety and action contracts (full Python regression suite included).
- Sherpa real-model keyword and acoustic smoke.

This milestone requests a fresh comprehensive validation of the exact source commit 3dfc79133308ced8c1369ba419ac8291e4d8d29e. Hosted CI does not replace physical HP Victus acceptance.


## Item 3 — Window continuity fast-validation checkpoint

Source commit: 2894af81b2078d4fc52bf4a6b725741e353bc4b1

Fast Validation run 51671502196 completed successfully:
- Fast Python safety and action contracts — passed (full Python regression suite).
- Sherpa real-model keyword and acoustic smoke — passed.

Window continuity now binds approved operations to HWND/PID plus executable path and packaged-app AUMID, rejects stale or mismatched live identity, persists verified process/package identity on launch, and updates the recent-window reference after switching back to a previous app. Regression coverage includes stale/reused handles, path/AUMID mismatches, identity persistence, close-state clearing, and activation swapping.

A comprehensive CI run for this checkpoint is requested next. Physical Windows acceptance remains deferred until the user's requested full Phase 6 acceptance window.


## Item 3 — Window continuity implementation checkpoint

Source commit: 825b42417ec74f192107027604a84540add639be

Fast Validation run 51674362102 passed both jobs:
- Fast Python safety and action contracts: full regression suite, 2,154 tests passed, 19 skipped.
- Sherpa real-model keyword and acoustic smoke: passed.

Implementation completed in this checkpoint:
1. Recent-window selection uses saved verified HWND/PID plus executable path/AUMID and revalidates the live window before approval. Duplicate window titles can be resolved through the exact saved HWND/PID instead of title-only guessing.
2. A bounded per-conversation recent-window history tracks up to 20 verified windows independently. Opening a second window preserves the first; closing removes only the exact matching HWND/PID; the most recent remaining verified window becomes the follow-up target.
3. Close uses a normal WM_CLOSE/window close request and never force-terminates the process. Close verification waits for the target HWND to disappear and detects common modal confirmation/save dialogs, returning a clear unresolved-prompt outcome instead of claiming a clean close.
4. Minimize, maximize, restore and activate are verified by actual Windows window state/foreground read-back.
5. Switching to the previous app uses its stored exact identity and refreshes the current HWND/PID/path/AUMID.
6. Stale or replaced recent-window identities fail closed and are removed from conversation action state; VICE does not silently retarget a restarted process based only on a reused title or HWND.
7. Chat/task execution and the application launcher persist verified launch state through the same conversation-scoped action-state mechanism; the voice path uses the same conversation request pipeline.
8. Regression coverage includes duplicate titles, stale handles, process/package mismatches, recent-window history, exact close removal, previous-app activation and stale-state recovery.

The earlier comprehensive validation run 51671898413 passed all 13 jobs, but it validated the preceding Item 3 source checkpoint (eeb858c8617da5e06c917888399d974ed55f4273). A fresh comprehensive run is required for the exact source commit above. Physical HP Victus acceptance remains deferred until all ten Phase 6 items are implemented, per user direction.
