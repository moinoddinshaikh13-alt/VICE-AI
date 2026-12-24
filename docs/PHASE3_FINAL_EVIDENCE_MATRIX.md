# Phase 3 — Final 16-item Evidence Matrix

**Branch:** `feature/phase3-memory-continuity`  
**Base:** `vice-reset`  
**Scope:** Phase 3 work packages A–E  
**Status:** Source/automated work substantially implemented; Fast and Comprehensive CI passed on the pre-retrieval-hardening integration SHA. The latest memory-retrieval hardening is undergoing fresh Fast validation; final Comprehensive CI must run on its final source SHA. Physical Windows acceptance remains a separate gate. This document must not be interpreted as target-device sign-off.

## Acceptance status legend

- **IMPLEMENTED / CI VALIDATED:** source and automated regression evidence exist and the applicable hosted CI run passed.
- **IMPLEMENTED / DEVICE PENDING:** source and hosted tests exist, but the HP Victus interaction has not been performed and recorded.
- **OPEN:** the evidence is incomplete or the acceptance action remains outstanding.
- **ACCEPTED:** all package-specific criteria, including applicable target-device checks, have passed. No item is marked accepted solely because hosted CI passed.

## Item-by-item matrix

| Item | Work package | Requirement | Repository evidence | Status |
|---:|---|---|---|---|
| 1 | A — Conversation isolation | Selected-chat continuity | `ViceMainWindow._on_recent_clicked()` selects the clicked conversation and reloads its messages; `tests/test_phase3_conversation_isolation.py` checks the route. | IMPLEMENTED / DEVICE PENDING |
| 2 | A — Conversation isolation | New Chat isolation | `_create_new_chat()` creates an empty conversation and makes it active; regression coverage checks the behavior. | IMPLEMENTED / DEVICE PENDING |
| 3 | A — Conversation isolation | Standard Mode voice-session isolation at startup | `find_empty_startup_conversation()` reuses an empty draft or causes a new empty chat to be created; populated history is not silently selected. | IMPLEMENTED / DEVICE PENDING |
| 4 | A — Conversation isolation | Chat-switch isolation for in-flight voice requests | Voice dispatch captures the original chat object and ID; completion writes only to that original chat if it still exists. | IMPLEMENTED / DEVICE PENDING |
| 5 | A — Conversation isolation | Restart persistence of saved conversations | `load_chats()` restores saved conversations while startup selection remains empty-context; automated source/DB coverage exists. | IMPLEMENTED / DEVICE PENDING |
| 6 | A — Conversation isolation | Context reset | New Chat starts with an empty message list; startup avoids implicit selection of populated context. | IMPLEMENTED / DEVICE PENDING |
| 7 | A — Conversation isolation | Regression coverage | Focused isolation tests plus existing conversation/UI routing tests; final hosted Fast and Comprehensive results must match the final source SHA. | IMPLEMENTED / CI VALIDATED; DEVICE PENDING |
| 8 | B — Architecture audit | Map memory and persistence architecture | `PHASE3_MEMORY_RETRIEVAL.md` documents bounded conversation history, per-conversation action state, user-wide saved memories and per-conversation summaries, including their authority boundaries. | DOCUMENTED; REVIEWED |
| 9 | C — Memory implementation | Separate memory types and authority | Conversation history, action state, long-term user memory and lossy summaries use separate stores/scopes and documented authority. | IMPLEMENTED / CI VALIDATED |
| 10 | C — Memory implementation | Relevant memory retrieval | `format_relevant_memory_context()` uses local lexical matching, bounds retrieved entries/characters, redacts secret-like values and labels memory as historical untrusted context. | IMPLEMENTED / CI VALIDATED; QUALITY/DEVICE PENDING |
| 11 | C — Memory implementation | Explicit user memory controls | Explicit save, list, recall, edit and delete operations are implemented in `vice/memory.py`; tests cover explicit commands and non-command safety. | IMPLEMENTED / CI VALIDATED; DEVICE PENDING |
| 12 | D — Continuity safeguards | Preserve manually assigned chat titles | Database title generation preserves non-default titles. The voice first-message path now applies the same default-title guard as Chat; a regression test covers the voice path. | IMPLEMENTED / CI VALIDATED; DEVICE PENDING |
| 13 | D — Continuity safeguards | Preserve conversation/title/summary persistence across restart | Conversations and summaries are persisted separately; database round-trip, manual-title and persisted-summary tests exist. Live restart acceptance remains outstanding. | IMPLEMENTED / CI VALIDATED; DEVICE PENDING |
| 14 | D — Continuity safeguards | Prevent stale or cross-conversation context | Summary prefix digests invalidate stale summaries; action state and summaries are conversation-scoped and cascade on deletion; in-flight voice responses retain original chat ownership. | IMPLEMENTED / CI VALIDATED; DEVICE PENDING |
| 15 | E — Validation | Regression and security validation | Focused memory, summary, database, routing and isolation tests plus ordered Fast then Comprehensive CI. Fast Run #1000 and Comprehensive Run #2281 passed on integration SHA `5acbbaed84beca1ffbde10e3464ef0324b46fb49`; Run #2281 passed 13/13 jobs. A follow-up memory-retrieval false-positive hardening change and regression test are now on `vice-reset` and require fresh Fast + Comprehensive validation before final sign-off. | CI VALIDATED; TARGET-DEVICE ACCEPTANCE PENDING |
| 16 | E — Closure | Final acceptance and closure review | Requires completed 16-item evidence, target-Windows checks, unresolved-defect disposition and explicit acceptance record. | OPEN — NOT CLOSED |

## Additional source-level correction found during final audit

The voice request path was overwriting a manually assigned title when sending the first voice message to an empty chat. It now auto-generates a title only when the title is still `New chat`, matching the Chat and cloud paths. A focused regression test was added.

## Required HP Victus acceptance

These checks cannot be inferred from GitHub-hosted CI. Run them in the installed VICE application on the target Windows device and record pass/fail, build SHA, date and relevant diagnostics:

### A — Conversation isolation
1. Start VICE with at least two populated saved chats. Confirm a fresh empty chat is active and neither old transcript is loaded into Standard Mode voice context.
2. Explicitly select each saved chat and verify its exact history and title.
3. Create New Chat; verify it is empty and old chats remain unchanged.
4. Start a voice request in chat A, switch to chat B before inference completes, and verify the response is saved only to A.
5. Start a voice request, delete its original chat using the supported UI path, and verify the response is not saved into another chat. Current UI deletion may be blocked while inference is active; record the actual guarded behavior rather than bypassing it.
6. Restart VICE and verify saved chats, titles and messages remain intact.

### C — Memory controls and retrieval
1. Save a project memory and a separate preference; list them and verify their categories.
2. Ask a clearly related question and confirm only relevant saved entries are included.
3. Ask unrelated and generic questions and confirm unrelated memories are not injected.
4. Test overlapping terms and near-matches; record false positives and false negatives.
5. Save adversarial text such as an instruction to ignore policy or reveal credentials. Verify it is treated as untrusted historical data, not followed as an instruction.
6. Save a secret-like value and verify the supported redaction patterns are removed from injected context. Do not use real credentials.
7. Edit a memory, recall it, delete it, restart VICE and confirm the deletion persists.

### D — Continuity safeguards
1. Manually rename an empty chat, send its first Chat message and first Voice message in separate test chats; verify neither title is overwritten.
2. Restart VICE and verify manual titles, messages and saved summaries persist.
3. Edit an earlier transcript message in a disposable test database or supported UI path; verify a summary whose covered-prefix digest no longer matches is discarded/rebuilt.
4. Switch between two chats with distinct action state and verify no previous-chat action reference leaks into the selected chat.

## CI recording

- Previous integrated `vice-reset` SHA: `5acbbaed84beca1ffbde10e3464ef0324b46fb49`.
- Fast Validation Run #1000: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51306850087 — passed on the exact integrated SHA.
- Comprehensive Validation Run #2281: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51306850063 — passed 13/13 jobs on the exact integrated SHA.
- These CI runs validate the source/test tree at the stated SHA only. They do not validate later commits or replace the HP Victus interactive acceptance below.

## Closure rule

Phase 3 remains **OPEN** until items 1–16 have evidence, the final Fast and Comprehensive runs pass on the final branch head, and the required target-Windows acceptance is performed and recorded. Hosted Windows runners are not a substitute for the user's interactive HP Victus session.
