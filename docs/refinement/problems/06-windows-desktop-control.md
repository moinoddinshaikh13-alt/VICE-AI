# Category 06 — Windows and Desktop Control

**Status:** SOURCE IMPLEMENTATION COMPLETE — fast CI PASSED (500 tests); Windows hardware acceptance pending  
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


## Category 06 — Complete source reconciliation (2026-12-20)

The complete category was reconciled against the live refinement branch before changes. This table is the authoritative source-level status; the original problem statements above remain unchanged.

| ID | Reconciled status | Source/test evidence and boundary |
|---|---|---|
| DESK-001 | Implemented — fast CI pending | Multi-source discovery now retains candidate identities across Start Menu, packaged apps, registry, App Paths, Steam, EA, Epic, Xbox/GDK, Windows shortcuts and known folders. Fresh inventory is used for launch resolution. |
| DESK-002 | Already implemented; included in category validation | Native HWND/PID-bound window controls verify close/minimize/maximize/restore/activate postconditions. Explicit routine controls retain sensitive-only approval policy. |
| DESK-003 | Already implemented; included in category validation | Recent explicit action references use verified targets; ambiguity and stale identity are rejected rather than inferred. |
| DESK-004 | Already implemented; included in category validation | Configured-root file read/copy/move/rename/create/Recycle Bin paths retain path checks, no-overwrite rules and per-action verification. |
| DESK-005 | Implemented within supported search scope — fast CI pending | Search now supports filename terms, extension/type filters and bounded recent-modification filters (including “last week”); symlinks are skipped and scan/result limits are enforced. It does not claim full-content indexing of arbitrary PDFs or documents. |
| DESK-006 | Implemented — full CI validated; physical acceptance pending | Gaming Mode launch verification and rollback are covered by the prior full validation Run #2077. Physical testing with installed games/launchers remains required. |
| DESK-007 | Already implemented; included in category validation | Bounded Windows media-key allowlist and deterministic parsing are covered by existing regression tests. |
| DESK-008 | Implemented in source — fast CI pending; Windows hardware acceptance pending | Natural-language Wi-Fi/Bluetooth status, saved-profile inventory, connection/disconnection and exact-device enable/disable now route through PolicyBroker and the approved executor. Read-only checks avoid redundant approval; state changes require approval. Mutations remain explicitly unverified until a Windows postcondition can be read. Pairing and radio toggling are unsupported. |
| DESK-009 | Already implemented; included in category validation | Volume and brightness use bounded adapters, range validation and explicit command parsing. |
| DESK-010 | Already implemented; included in category validation | Capability reporting distinguishes local Windows access from phone/SMS/call/external-account integrations; absent connections are not simulated. |
| DESK-011 | Implemented — fast CI pending | Distinct launch identities with identical display names are preserved; ambiguity labels expose publisher/version/package or executable differentiators without choosing the first result. |
| DESK-012 | Already implemented; included in category validation | Normal close requests route through the existing window-action policy and WM_CLOSE path; no force termination is introduced. |
| DESK-013 | Implemented — fast CI pending | Resolver normalization is Unicode-aware; inventory aliases participate in matching; presentation deduplication now collapses only identical launch targets, not distinct apps sharing a display name. |
| DESK-014 | Implemented — fast CI pending; Windows hardware acceptance pending | Desktop/Documents/Downloads/Pictures/Videos use Windows Known Folder IDs, including redirected paths. Explorer folder handoff is only reported verified when Shell.Application reports the exact requested folder. |
| DESK-015 | Implemented within declared Windows discovery sources — fast CI pending; inventory acceptance pending | Discovery includes supported registered/launcher sources and preserves duplicate candidates. Standalone portable apps that have no registered launch entry or Start Menu shortcut are not guessed or found by scanning arbitrary disks. |

### Category 06 implementation batch

The source changes in this category are one coherent batch. The principal corrections are: duplicate-preserving application discovery and disambiguation; fresh launch inventory; Unicode-aware matching and alias resolution; known-folder API coverage including Videos; exact Explorer destination verification; natural-language wireless routing with read-only versus state-changing approval boundaries; and bounded filename/type/modified-date search.

The regression batch adds coverage for duplicate display names, alias matching, Unicode app/device names, known folders, exact Explorer postconditions, wireless parser/policy/executor behavior, and date/type-aware file search. The fast workflow includes the complete Category 06 subsystem suite. This is not a claim of Windows hardware acceptance; wait for the exact category commit's fast-CI result and record physical acceptance separately.



### Category 06 fast-CI closeout (2026-12-20)

**Fast CI passed.** GitHub Actions Run #50530211671 passed on exact source/test commit 40def49589e69717048abfceeb50c06eb6e3ac36: 500 tests passed, with Python compileall also successful. Run: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50530211671

This closes Category 06 for source implementation and fast-CI validation. It does not claim full 13-job release validation or physical HP Victus acceptance. Windows hardware acceptance remains open for actual Wi-Fi adapter/profile behavior, Bluetooth device inventory/state changes, redirected known folders, Explorer Shell postconditions and full installed-app inventory coverage. Wireless state changes remain accepted-but-unverified where Windows does not expose a trustworthy postcondition.

Next category: Category 07. Do not combine Category 07 work with this Category 06 batch.

