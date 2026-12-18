# Category 06 — Windows and Desktop Control

**Status:** RECORDED / AUDIT REQUIRED  
**Priority range:** P0–P2  
**Problem IDs:** DESK-001…DESK-015

## Desired experience

VICE should operate supported Windows applications and controls reliably, understand natural target names, preserve user data and accurately report what happened. All actions must use existing deterministic services and risk policy.

## DESK-001 — Application discovery and launch
**Priority:** P1 · **Status:** RECORDED

**Expected:** Discover actual installed applications, resolve aliases and bounded fuzzy matches, reject ambiguous or unsafe installer entries, launch exact selected target and verify the window/process identity.

**Examples:** “Open VS Code”, “start Omen Hub”, “launch FC 26”.

**Acceptance:** Inventory, aliases, ambiguity, stale shortcuts and verified window tests. Preserve existing application resolver coverage.

## DESK-002 — Window controls without unnecessary approval
**Priority:** P0 · **Status:** RECORDED

**Expected:** Explicit low-risk close/minimize/maximize/restore/activate requests for a uniquely identified window should follow the approved risk-based policy without repeated approval prompts. Ambiguous or destructive cases remain guarded.

**Acceptance:** Exact window identity and verb provenance tests; no stale HWND operation.

## DESK-003 — Contextual window references
**Priority:** P1 · **Status:** RECORDED

**Examples:** “minimize it”, “bring that back”, “switch to the other window”.

**Expected:** Use current verified window references; ask if multiple windows match.

**Acceptance:** Multi-window and stale-reference tests.

## DESK-004 — File and folder actions
**Priority:** P1 · **Status:** RECORDED

**Expected:** Search configured roots; read/summarize supported files; create folders where explicitly supported; copy/move/rename/recycle with exact paths and approvals. Deletion continues to use Recycle Bin; no silent permanent delete.

**Acceptance:** Path traversal, symlink, duplicate filename, permission failure, Recycle Bin and file verification tests.

## DESK-005 — Natural file search and document references
**Priority:** P1 · **Status:** RECORDED

**Example:** “Find the resume I edited last week” should search available configured roots and explain that metadata may not establish edit intent with certainty.

**Expected:** Search by name/type/date/content only where supported; ask when multiple results match; maintain verified result references.

**Acceptance:** Search result ranking and ambiguity tests.

## DESK-006 — Gaming launch and lifecycle verification
**Priority:** P0 · **Status:** IMPLEMENTED / CI-VALIDATED; physical game-launch acceptance pending

**Current finding:** The previous flow could report success and close VICE after an unverified ShellExecute handoff. The current broker returns a non-success outcome when launch verification is absent, and the UI only starts its close transition for a verified successful result.

**Expected:** Close/minimize VICE only after the selected game's launch condition is verified. If handoff occurred but the game window is not confirmed, keep VICE recoverable and report the uncertainty. Preserve checkpoint/recovery behaviour.

**Acceptance:** Verified launch, delayed launch, failed launch, launcher-only handoff, crash and rollback tests.

**Implementation update (2026-12-19):** `WindowsActionBroker.launch_game()` requires a structured execution result and returns failure for `ACCEPTED_UNVERIFIED`; the UI rolls back the Gaming Mode checkpoint and keeps VICE open unless `ok` is true. Tests cover unverified launch, launch transition/rollback, scheduler checkpoint recovery and launch controls. The full Python 3.11–3.14 Linux/Windows matrix and Windows clean-install package smoke passed in Run #2077. Physical testing with installed games/launchers remains pending.

## DESK-007 — Media controls
**Priority:** P2 · **Status:** RECORDED

**Expected:** Control supported system media sessions/Windows media keys and verify only what the API can establish. Do not claim a specific streaming service or video is playing unless the player state is actually observable.

**Acceptance:** No-player, multiple-player, paused and unavailable-device tests.

## DESK-008 — Wi-Fi and Bluetooth
**Priority:** P1 · **Status:** RECORDED

**Problem:** Some backend inventory/control exists but complete natural-language integration is not established.

**Expected:** Report adapter/device state accurately; support only verified bounded actions; distinguish inventory, connection and pairing. Pairing/disconnection changes require suitable confirmation.

**Acceptance:** Hardware-independent mocked tests plus Windows hardware acceptance.

## DESK-009 — Display, volume and system controls
**Priority:** P2 · **Status:** RECORDED

**Expected:** Use verified Windows APIs, respect valid ranges and device support, and confirm actual resulting values. Do not report success from command dispatch alone.

**Acceptance:** Unsupported hardware, API failure, range and postcondition tests.

## DESK-010 — No invented desktop or phone access
**Priority:** P0 · **Status:** RECORDED

**Expected:** Clearly separate local Windows desktop capabilities from phone notifications, calls, SMS and third-party accounts. No implied remote access without a real connected integration.

**Acceptance:** Capability and action tests prove absent integrations are never simulated.


## DESK-011 — Exact application identity and duplicate-name selection
**Priority:** P1 · **Status:** RECORDED

**Problem:** The Windows application inventory may expose multiple launchable entries with the same display name. VICE needs a safe way to distinguish and launch the intended one. Selecting the first match, guessing based on inventory order, or looping the same clarification is unacceptable.

**Examples:** Two entries are both named “App X” but have different publishers, package identities or executable paths. User asks to open “App X”. VICE should show both with useful identifying details and ask which one. After the user chooses, VICE launches that exact entry and verifies the resulting process/window identity.

**Expected:** Preserve all valid candidates through resolution and clarification. Use stable candidate identity (package family/app ID or canonical executable/shortcut identity), not display name alone. Show safe, concise differentiators; do not expose sensitive full paths unnecessarily. Once selected, pass the exact identity through policy validation, launch and postcondition verification. If the chosen candidate disappears or changes before launch, refresh and ask again.

**Likely areas:** `vice/application_resolver.py`, `vice/apps.py`, `vice/supplied_ui/vice_backend.py`, action proposal schema and conversation clarification state.

**Acceptance:** Mocked duplicate inventory, identical labels with different publishers, duplicate shortcuts to same executable, package apps, stale/deleted candidate, exact selected launch and verified postcondition. No silent first-match fallback.

## DESK-012 — Route ordinary application-close requests to window control
**Priority:** P1 · **Status:** RECORDED

**Problem:** Direct requests such as “Close Workshop” and “Close WhatsApp” were rejected with “operation not supported”, despite the project having an application/window-control subsystem. A retry request also fell into a misleading capability explanation (see CTX-011).

**Expected:** Resolve the named application to its current verified window/process and route ordinary close requests through the existing window-control executor and risk-based policy. Do not require approval for a clearly identified routine close where policy classifies it as low risk. Ask if multiple windows/apps are ambiguous. Report failure only when resolution, close dispatch or postcondition verification actually fails. Preserve unsaved-work warnings and higher-risk safeguards where applicable.

**Acceptance:** Direct close and retry tests for Workshop, WhatsApp and other installed apps; multiple windows; no window; already closed; stale identity; close refusal; unsaved work; no unnecessary approval; verified closure.

## DESK-013 — Generic application matching, alias handling and duplicate-entry normalization
**Priority:** P1 · **Status:** RECORDED

**Problem:** Application lookup can return irrelevant shortcuts, confuse a generic application request with a related folder/utility, treat aliases for the same installed application as separate candidates, or rank a specialized variant above the ordinary intended application. The few names listed in the previous-test report are illustrative reproductions only, not an exhaustive application list and not a request to hardcode per-app exceptions.

**Expected:** Build a general, inventory-driven resolution pipeline that:
- discovers applications from supported Windows sources and retains trustworthy metadata;
- distinguishes applications, folders, documents, installers, maintenance shortcuts, command variants and other launch targets by type and launch semantics;
- normalizes names and aliases while preserving meaningful distinctions;
- deduplicates entries only when evidence establishes that they resolve to the same canonical package/executable/target;
- ranks exact identity and strong metadata matches ahead of fuzzy similarity;
- uses generic intent and target type to prefer an ordinary application over unrelated utilities or folders, without inventing universal defaults;
- preserves explicit access to genuinely distinct variants;
- asks a useful clarification when evidence does not establish a safe winner.

Do not create a hardcoded exception for every installed product. Any curated alias/override mechanism must be small, data-driven, documented, testable, and reserved for cases where general metadata cannot resolve a stable ambiguity. It must not replace discovery or fuzzy matching.

**Acceptance:** Property-based and fixture-driven tests across a broad, varied application inventory: different publishers, versions, package/Win32 apps, duplicate shortcuts, aliases, localized names, portable apps, utilities, folders, command variants, missing metadata and unseen application names. Include the previously reported examples as regression fixtures only. Verify no unrelated candidate is promoted and no genuinely distinct target is incorrectly deduplicated.

## DESK-014 — Navigate File Explorer to known Windows folders
**Priority:** P1 · **Status:** RECORDED

**Problem:** “Open pictures folder in file explorer” produced a generic “could not prepare a safe action plan” response, rather than navigating to the user's Pictures folder.

**Expected:** Distinguish launching File Explorer from navigating within it. Resolve standard known folders (Pictures, Documents, Downloads, Desktop and Videos) through Windows known-folder APIs or an equivalent trusted resolver, not hard-coded assumptions about usernames or paths. Open Explorer at the resolved location and verify the resulting folder/window. Ask only when the requested folder is ambiguous or unavailable.

**Acceptance:** Tests for each known folder, redirected/moved known folders, unavailable locations, non-ASCII usernames, Explorer already open and verified destination.

## DESK-015 — Comprehensive discovery and recognition of installed applications
**Priority:** P1 · **Status:** RECORDED

**Problem:** The user reports that many applications beyond the few named test examples are not recognized by VICE. The previous test was not an exhaustive inventory audit; the examples must not be treated as the complete set of affected apps.

**Expected:** Audit the completeness and freshness of the installed-application inventory across supported Windows discovery sources. Identify which app types and install methods are currently discoverable, which are omitted, and why. Improve general discovery, metadata extraction, indexing, alias/entity matching and launch-target validation so VICE can recognize applications it has not been specifically configured for. Separate discovery failure from name-understanding failure, ambiguity, unsupported launch type and launch failure. Never fabricate an app or silently fall back to an unrelated candidate. Do not hardcode the examples as the solution.

**Acceptance:** Build a representative test inventory spanning packaged and classic desktop apps, per-user and machine-wide installs, Start Menu shortcuts, registered applications, portable apps where support is intended, localized/renamed shortcuts, multiple versions, missing/uninstalling targets and apps installed after inventory creation. Measure discovery coverage, false positives, false negatives, alias resolution, deduplication and exact launch identity. Add unseen-app tests to prove generalization beyond curated names.
