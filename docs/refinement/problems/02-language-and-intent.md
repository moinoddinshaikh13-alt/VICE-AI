# Category 02 — Language Understanding and Intent Recognition

**Status:** SOURCE IMPLEMENTATION COMPLETE — TIER 1 FAST CI PASSED; Windows Tier 2 and recorded-audio/target-device acceptance remain separate  
**Priority range:** P0–P2  
**Problem IDs:** LANG-001…LANG-011

## Desired experience

Users should not need to phrase every request like a formal command. VICE should understand ordinary English, imperfect grammar, spelling errors, abbreviations, informal language, Hinglish and speech-to-text mistakes. It must preserve the exact meaning of sensitive content and ask when confidence is low.

## LANG-001 — Robust spelling and typo tolerance
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — bounded verb and inventory typo tolerance; FAST CI VALIDATED; filename/audio corpus acceptance pending

**Problem:** Existing typo tolerance is limited (notably leading action verbs and application-name matching).

**Examples:** “opne chrome”, “minmize notpad”, “find my resme”. VICE should infer likely intent when confidence is high, but should not silently alter a file path, URL, contact name or message.

**Expected:** Bounded correction using context and confidence; preserve original text; clarify ambiguous corrections.

**Likely areas:** `vice/task_planner.py`, `vice/application_resolver.py`, request normalization and entity resolution.

**Acceptance:** Typo test matrix covers verbs, app names, filenames, URLs, negation and ambiguous corrections. No unsafe auto-correction.

## LANG-002 — ASR transcription error tolerance
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — spoken letter/number normalization and bounded ASR alias coverage; FAST CI VALIDATED; recorded-audio replay pending

**Problem:** Speech recognition can substitute, omit or merge words. Text-only normalization is not enough if the recognizer output is wrong.

**Example:** “open VS Code” transcribed as “open this code”.

**Expected:** Use utterance context and known app/entity inventory to rank interpretations; ask if multiple plausible meanings remain.

**Acceptance:** Replay corpus with known ASR substitutions yields correct intent or a clarification, never an unsafe guess.

## LANG-003 — Hinglish and colloquial language coverage
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — English/Hinglish action patterns and relative volume controls; FAST CI VALIDATED; recorded-audio acceptance pending

**Problem:** Some selected Hinglish patterns exist, but coverage is incomplete and inconsistent.

**Examples:** “Chrome kholo”, “Notepad chhota kar do”, “kal 9 baje yaad dila dena”, “isko band kar”, “thoda volume kam karo”.

**Expected:** Understand common natural Hinglish/English mixing and colloquial forms while preserving operation semantics and risk policy.

**Acceptance:** Same supported request in English, Hinglish and informal phrasing resolves to equivalent intent and policy.

## LANG-004 — Intent classification must use meaning, not keywords alone
**Priority:** P0 · **Status:** SOURCE IMPLEMENTED — typed planner outcomes and deterministic negation guard; FAST CI VALIDATED; local-model intent-quality acceptance pending

**Problem:** Action-like verbs can be misclassified; ordinary requests can be pushed into the action planner and unsupported results can be rejected.

**Examples:** “Make me laugh” is conversation, not a file/folder creation action. “Can you open Notepad?” is an action request. “How do I open Notepad?” is an explanation request.

**Expected:** Distinguish question, explanation, conversation, action, multi-step task, clarification answer, correction, cancellation and capability question.

**Acceptance:** Contrastive tests for minimal pairs, negation, hypothetical requests and quoted commands.

## LANG-005 — Entity and target resolution
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — shared inventory resolver, stable identities and ambiguity handling; FAST CI VALIDATED; hardware inventory acceptance pending

**Problem:** Intent may be understood but the app, game, file, folder, website or window target can still be wrong or ambiguous.

**Expected:** Reuse inventory-based fuzzy matching and aliases. Rank candidates, reject unsafe matches, and ask the user when top candidates are too close.

**Acceptance:** Tests cover near-duplicate apps, version names, ASR spacing, typo variants, file duplicates and stale targets.

## LANG-006 — Multi-intent and compound requests
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — ordered compound/multi-step planning retained and regression-covered; FAST CI VALIDATED

**Problem:** Compound requests may be rejected, partially understood or executed in the wrong order.

**Example:** “Open VS Code and Chrome, then search my Downloads for the assignment PDF.”

**Expected:** Parse ordered steps, identify dependencies, explain the plan, and apply the right approval per step. Never run unrequested inferred steps.

**Acceptance:** Plan order and targets match user intent; partial failure is reported accurately.

## LANG-007 — Negation, correction and constraint preservation
**Priority:** P0 · **Status:** SOURCE IMPLEMENTED — negative leading-clause normalization and deterministic excluded-target/operation validation; FAST CI VALIDATED

**Problem:** Normalization must not drop “don't”, “not”, “only”, “instead”, “without”, “except” or corrections.

**Example:** “Open Chrome, not Edge.” “Don't close it; minimize it.” “No, I meant the other PDF.”

**Expected:** Preserve constraints through normalization, planning, clarification and execution.

**Acceptance:** Negation/correction tests prove prohibited targets/actions are not proposed.

## LANG-008 — Natural clarification when interpretation confidence is low
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — slot-tagged clarification state with safe resume, cancellation, expiry and app-choice continuation; FAST CI VALIDATED

**Problem:** Current planner schema does not provide a complete first-class clarification outcome for all supported action types.

**Expected:** Structured clarification with one missing slot at a time (target, destination, date/time, device, etc.). Resume only when the user supplies the requested detail.

**Acceptance:** Multi-turn tests validate clarification state, expiration, cancellation and no accidental execution.

## LANG-009 — Preserve exact user-provided content
**Priority:** P0 · **Status:** SOURCE IMPLEMENTED — exact Unicode payload preservation and native Windows Unicode input; FAST CI VALIDATED; Windows Tier 2/physical typing acceptance pending

**Problem:** Language correction must never mutate the content of messages, code, paths, URLs, names, passwords or other exact strings.

**Expected:** Separate intent normalization from payload preservation. Never “correct” message body or typed text unless explicitly asked.

**Acceptance:** Round-trip tests preserve exact payload bytes/characters for content-bearing operations.


## LANG-010 — Disambiguate applications with identical or near-identical names
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — numbered/descriptor choices revalidated against stable installed-app identity; FAST CI VALIDATED

**Problem:** The installed-app inventory can contain two or more legitimate entries with the same display name or very similar names. A name-only match is not enough to choose the correct executable. VICE must not repeatedly ask the same vague question or silently launch the first result.

**Example:** The user says “open [app name]” and VICE finds two installed applications with that display name. It should present concise, distinguishable choices (for example publisher, install location, package identity, icon or other reliable metadata) and let the user choose one.

**Expected:** Rank candidates using exact name, aliases, publisher, package identity, install path and other trustworthy inventory metadata. If ambiguity remains, ask one focused clarification that identifies each option clearly. Store the selected candidate's stable identity for the pending request; when the user says “the first one”, “the Microsoft one” or “open this”, resolve that answer against the displayed choices. Do not repeat the same clarification after a valid selection.

**Likely areas:** `vice/application_resolver.py`, `vice/apps.py`, `vice/task_planner.py`, `vice/supplied_ui/vice_backend.py`, clarification/context state and UI choice presentation.

**Acceptance:** Tests with duplicate display names, same-name apps from different publishers/paths, near-duplicates, ambiguous metadata, user selection by ordinal/descriptor, cancellation, stale inventory and no-candidate outcomes. Verify the exact selected executable/package is launched.

## LANG-011 — Resolve spoken application names, abbreviations and number words
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — generic spoken letter/number normalization and inventory-based ASR substitutions; FAST CI VALIDATED; recorded-audio replay pending

**Problem:** Voice input can represent names as separated letters or spoken numbers (for example, “F C”, “F C twenty six”, or “EA Sports FC twenty six”). Trademark marks and punctuation may also appear in installed names. A clarification can be followed by a more explicit spoken name, but the second request may still be rejected as unsupported.

**Expected:** Combine ASR-aware normalization with known application/game aliases and installed inventory. Support bounded equivalents such as FC 26, EA FC 26, F C twenty six and EA Sports FC twenty six. Normalize irrelevant trademark punctuation without discarding meaningful distinctions. Preserve exact candidate identity and reject ambiguity rather than guessing. Ensure the resolved target can reach the normal launch/Gaming Mode executor.

**Acceptance:** Recorded-audio and text tests for letter names, spoken numbers, punctuation/trademark symbols, ASR substitutions, duplicate installed entries, clarification and verified launch.


## 2026-12-20 — Category 02 language and intent implementation batch

The batch keeps the existing bounded fuzzy application resolver and shared task planner. It adds generic spoken-letter grouping and spoken tens/units normalization (for example, “F C twenty six” → “fc 26”), plus the common ASR substitution “this code” as an inventory alias for Visual Studio Code. No FC 26-specific execution path was added.

Explicit negation is now preserved through normalization: a leading negative clause is discarded only when it is followed by a separately explicit positive action (for example, “Don't close it; minimize it” becomes only “minimize it”). Before any proposal is created, a deterministic guard rejects model plans containing an explicitly excluded installed-app target or window operation.

Clarification is now a typed, slot-tagged outcome. The broker stores the original request, missing slot, question and timestamp in per-conversation action state; it resumes only with a current user answer, expires after five minutes, supports cancellation, and re-enters the same planner/policy path. Ambiguous installed-app choices are numbered and stored as non-reversible stable identity tokens; ordinal or publisher selection is revalidated against the current inventory before an ordinary approval plan is prepared.

Literal desktop text no longer loses leading/trailing spaces in planner validation. Printable Unicode is supported through Win32 Unicode SendInput events without touching the clipboard; Enter, Tab and other control characters remain rejected. Hinglish relative volume commands route through the existing allowlisted media-key path.

Regression coverage is in \`tests/test_language_intent_refinement.py\`. Existing source for bounded typo tolerance, compound ordered plans, answer/clarification outcomes, cancellation and the shared Chat/Voice broker was preserved.

**Validation:** exact source/test HEAD `d20740c14e5e46c2adef8fd73673250c787200d4` passed Tier 1 Fast Run #74 (1,606 tests passed, 14 skipped; compileall passed): https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50553797242. Recorded-audio ASR replay, native Windows Unicode keyboard input, full installed-app inventory and physical HP Victus acceptance remain separate.


### Category 02 Tier 1 validation closeout — 2026-12-20

- Exact source/test HEAD: `d20740c14e5e46c2adef8fd73673250c787200d4`.
- Fast validation Run #74: [#50553797242](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50553797242) — **passed**.
- Complete Python regression suite: **1,606 tests run, 1,606 passed, 14 skipped**; compileall passed.
- This is Linux/Python fast-CI evidence. Windows Tier 2 execution of native Unicode SendInput, packaged-source smoke, recorded-audio ASR replay and physical HP Victus acceptance remain pending.
