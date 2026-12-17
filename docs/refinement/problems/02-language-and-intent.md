# Category 02 — Language Understanding and Intent Recognition

**Status:** RECORDED / AUDIT REQUIRED  
**Priority range:** P0–P2  
**Problem IDs:** LANG-001…LANG-011

## Desired experience

Users should not need to phrase every request like a formal command. VICE should understand ordinary English, imperfect grammar, spelling errors, abbreviations, informal language, Hinglish and speech-to-text mistakes. It must preserve the exact meaning of sensitive content and ask when confidence is low.

## LANG-001 — Robust spelling and typo tolerance
**Priority:** P1 · **Status:** RECORDED

**Problem:** Existing typo tolerance is limited (notably leading action verbs and application-name matching).

**Examples:** “opne chrome”, “minmize notpad”, “find my resme”. VICE should infer likely intent when confidence is high, but should not silently alter a file path, URL, contact name or message.

**Expected:** Bounded correction using context and confidence; preserve original text; clarify ambiguous corrections.

**Likely areas:** `vice/task_planner.py`, `vice/application_resolver.py`, request normalization and entity resolution.

**Acceptance:** Typo test matrix covers verbs, app names, filenames, URLs, negation and ambiguous corrections. No unsafe auto-correction.

## LANG-002 — ASR transcription error tolerance
**Priority:** P1 · **Status:** RECORDED

**Problem:** Speech recognition can substitute, omit or merge words. Text-only normalization is not enough if the recognizer output is wrong.

**Example:** “open VS Code” transcribed as “open this code”.

**Expected:** Use utterance context and known app/entity inventory to rank interpretations; ask if multiple plausible meanings remain.

**Acceptance:** Replay corpus with known ASR substitutions yields correct intent or a clarification, never an unsafe guess.

## LANG-003 — Hinglish and colloquial language coverage
**Priority:** P1 · **Status:** RECORDED

**Problem:** Some selected Hinglish patterns exist, but coverage is incomplete and inconsistent.

**Examples:** “Chrome kholo”, “Notepad chhota kar do”, “kal 9 baje yaad dila dena”, “isko band kar”, “thoda volume kam karo”.

**Expected:** Understand common natural Hinglish/English mixing and colloquial forms while preserving operation semantics and risk policy.

**Acceptance:** Same supported request in English, Hinglish and informal phrasing resolves to equivalent intent and policy.

## LANG-004 — Intent classification must use meaning, not keywords alone
**Priority:** P0 · **Status:** RECORDED

**Problem:** Action-like verbs can be misclassified; ordinary requests can be pushed into the action planner and unsupported results can be rejected.

**Examples:** “Make me laugh” is conversation, not a file/folder creation action. “Can you open Notepad?” is an action request. “How do I open Notepad?” is an explanation request.

**Expected:** Distinguish question, explanation, conversation, action, multi-step task, clarification answer, correction, cancellation and capability question.

**Acceptance:** Contrastive tests for minimal pairs, negation, hypothetical requests and quoted commands.

## LANG-005 — Entity and target resolution
**Priority:** P1 · **Status:** RECORDED

**Problem:** Intent may be understood but the app, game, file, folder, website or window target can still be wrong or ambiguous.

**Expected:** Reuse inventory-based fuzzy matching and aliases. Rank candidates, reject unsafe matches, and ask the user when top candidates are too close.

**Acceptance:** Tests cover near-duplicate apps, version names, ASR spacing, typo variants, file duplicates and stale targets.

## LANG-006 — Multi-intent and compound requests
**Priority:** P1 · **Status:** RECORDED

**Problem:** Compound requests may be rejected, partially understood or executed in the wrong order.

**Example:** “Open VS Code and Chrome, then search my Downloads for the assignment PDF.”

**Expected:** Parse ordered steps, identify dependencies, explain the plan, and apply the right approval per step. Never run unrequested inferred steps.

**Acceptance:** Plan order and targets match user intent; partial failure is reported accurately.

## LANG-007 — Negation, correction and constraint preservation
**Priority:** P0 · **Status:** RECORDED

**Problem:** Normalization must not drop “don't”, “not”, “only”, “instead”, “without”, “except” or corrections.

**Example:** “Open Chrome, not Edge.” “Don't close it; minimize it.” “No, I meant the other PDF.”

**Expected:** Preserve constraints through normalization, planning, clarification and execution.

**Acceptance:** Negation/correction tests prove prohibited targets/actions are not proposed.

## LANG-008 — Natural clarification when interpretation confidence is low
**Priority:** P1 · **Status:** RECORDED

**Problem:** Current planner schema does not provide a complete first-class clarification outcome for all supported action types.

**Expected:** Structured clarification with one missing slot at a time (target, destination, date/time, device, etc.). Resume only when the user supplies the requested detail.

**Acceptance:** Multi-turn tests validate clarification state, expiration, cancellation and no accidental execution.

## LANG-009 — Preserve exact user-provided content
**Priority:** P0 · **Status:** RECORDED

**Problem:** Language correction must never mutate the content of messages, code, paths, URLs, names, passwords or other exact strings.

**Expected:** Separate intent normalization from payload preservation. Never “correct” message body or typed text unless explicitly asked.

**Acceptance:** Round-trip tests preserve exact payload bytes/characters for content-bearing operations.


## LANG-010 — Disambiguate applications with identical or near-identical names
**Priority:** P1 · **Status:** RECORDED

**Problem:** The installed-app inventory can contain two or more legitimate entries with the same display name or very similar names. A name-only match is not enough to choose the correct executable. VICE must not repeatedly ask the same vague question or silently launch the first result.

**Example:** The user says “open [app name]” and VICE finds two installed applications with that display name. It should present concise, distinguishable choices (for example publisher, install location, package identity, icon or other reliable metadata) and let the user choose one.

**Expected:** Rank candidates using exact name, aliases, publisher, package identity, install path and other trustworthy inventory metadata. If ambiguity remains, ask one focused clarification that identifies each option clearly. Store the selected candidate's stable identity for the pending request; when the user says “the first one”, “the Microsoft one” or “open this”, resolve that answer against the displayed choices. Do not repeat the same clarification after a valid selection.

**Likely areas:** `vice/application_resolver.py`, `vice/apps.py`, `vice/task_planner.py`, `vice/supplied_ui/vice_backend.py`, clarification/context state and UI choice presentation.

**Acceptance:** Tests with duplicate display names, same-name apps from different publishers/paths, near-duplicates, ambiguous metadata, user selection by ordinal/descriptor, cancellation, stale inventory and no-candidate outcomes. Verify the exact selected executable/package is launched.

## LANG-011 — Resolve spoken application names, abbreviations and number words
**Priority:** P1 · **Status:** RECORDED

**Problem:** Voice input can represent names as separated letters or spoken numbers (for example, “F C”, “F C twenty six”, or “EA Sports FC twenty six”). Trademark marks and punctuation may also appear in installed names. A clarification can be followed by a more explicit spoken name, but the second request may still be rejected as unsupported.

**Expected:** Combine ASR-aware normalization with known application/game aliases and installed inventory. Support bounded equivalents such as FC 26, EA FC 26, F C twenty six and EA Sports FC twenty six. Normalize irrelevant trademark punctuation without discarding meaningful distinctions. Preserve exact candidate identity and reject ambiguity rather than guessing. Ensure the resolved target can reach the normal launch/Gaming Mode executor.

**Acceptance:** Recorded-audio and text tests for letter names, spoken numbers, punctuation/trademark symbols, ASR substitutions, duplicate installed entries, clarification and verified launch.
