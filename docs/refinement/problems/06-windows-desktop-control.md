# Category 06 — Windows and Desktop Control

**Status:** RECORDED / AUDIT REQUIRED  
**Priority range:** P0–P2  
**Problem IDs:** DESK-001…DESK-014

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
**Priority:** P0 · **Status:** CONFIRMED DEFECT

**Current finding:** Gaming launch can report success and close VICE after an unverified ShellExecute handoff.

**Expected:** Close/minimize VICE only after the selected game's launch condition is verified. If handoff occurred but the game window is not confirmed, keep VICE recoverable and report the uncertainty. Preserve checkpoint/recovery behaviour.

**Acceptance:** Verified launch, delayed launch, failed launch, launcher-only handoff, crash and rollback tests.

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

## DESK-013 — Canonical defaults and aliases for common Windows applications
**Priority:** P1 · **Status:** RECORDED

**Problem:** The resolver presents irrelevant or duplicate shortcut entries for common names, or chooses a utility instead of the expected Windows application. Reported cases:
- “Open file manager” launches 7-Zip File Manager instead of Windows File Explorer.
- “Open XAMPP” presents XAMPP Control Panel and the htdocs folder as competing choices.
- “Open VLC” presents normal VLC, skinned VLC and reset-preferences shortcuts.
- “Open Settings” presents Windows Settings and HP PC Privacy Settings.
- “Open CMD” includes unrelated iediag; “Open PowerShell” presents standard, x86 and ISE variants without a sensible default.
- “Chrome” and “Google Chrome” appear as separate choices even when they refer to the same installed executable.

**Expected:** Define canonical generic aliases/defaults for common system applications while preserving explicit access to specialized variants. Deduplicate entries that resolve to the same canonical executable/package. Generic names should prefer Windows File Explorer, XAMPP Control Panel, normal VLC Media Player, Windows Settings, standard Command Prompt, standard 64-bit Windows PowerShell and Google Chrome respectively. Explicit names such as “7-Zip”, “PowerShell ISE”, “PowerShell x86”, “HP PC Privacy Settings”, “VLC skinned” and “XAMPP htdocs” must remain addressable. Use exact/canonical matches before fuzzy matching; do not hide genuinely distinct applications.

**Acceptance:** Regression matrix for every listed generic and explicit name, duplicate shortcut identities, install variants and missing defaults. Verify exact launched target.

## DESK-014 — Navigate File Explorer to known Windows folders
**Priority:** P1 · **Status:** RECORDED

**Problem:** “Open pictures folder in file explorer” produced a generic “could not prepare a safe action plan” response, rather than navigating to the user's Pictures folder.

**Expected:** Distinguish launching File Explorer from navigating within it. Resolve standard known folders (Pictures, Documents, Downloads, Desktop and Videos) through Windows known-folder APIs or an equivalent trusted resolver, not hard-coded assumptions about usernames or paths. Open Explorer at the resolved location and verify the resulting folder/window. Ask only when the requested folder is ambiguous or unavailable.

**Acceptance:** Tests for each known folder, redirected/moved known folders, unavailable locations, non-ASCII usernames, Explorer already open and verified destination.
