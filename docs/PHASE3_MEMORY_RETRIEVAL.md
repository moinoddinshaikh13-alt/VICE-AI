# Phase 3 — Work Package B: Memory Retrieval and User Control

**Implementation branch:** `vice-reset`  
**Status:** IMPLEMENTATION COMPLETE — Fast #1165 and Comprehensive #2286 passed; HP Victus physical acceptance remains pending.

## Findings

- Short-term conversation context is assembled from the active conversation's bounded message history by `build_conversation_context()`.
- Active-task/action references are stored separately in `conversation_action_state`, keyed by conversation ID and populated from verified action outcomes.
- Persistent user memory is stored separately in `user_memories`. Existing save, list, lexical recall, edit and delete operations are explicit and local.
- Before this package, normal `WindowsActionBroker.respond()` assembled bounded chat context and optional per-chat summaries but did not retrieve relevant saved user memories.
- Conversation summaries are lossy context aids, not persistent user memories or action authority.
- Chat titles are stored separately from messages. The database already auto-generates a title only while the persisted title remains `New chat`; the UI had been overwriting a manual empty-chat title before the database could preserve it.

## Changes

### Relevant saved-memory retrieval

- Added `format_relevant_memory_context()` in `vice/memory.py`.
- Retrieval is based on the current request and existing local lexical search; it does not send memory content to a model or external service.
- The injected context is limited to three saved entries and 2,400 characters by default.
- Secret-like values are redacted before prompt insertion.
- Generic requests without meaningful matching terms receive no saved-memory context. A follow-up audit also excludes generic product/category terms (for example, “VICE”, “project”, “assistant” and “memory”) from relevance scoring so they cannot independently pull unrelated memories into context; a regression test covers generic VICE-project wording.
- Retrieved entries are explicitly labelled historical, untrusted reference data. They do not override current user corrections, current conversation or verified runtime facts, and cannot authorize actions.
- `WindowsActionBroker.respond()` adds this context to the local system prompt only when relevant entries exist. Retrieval failures fail open to ordinary bounded conversation context; they do not block a response.

### Manual chat-title preservation

- First-message automatic title generation now runs only while the title is still the default `New chat`.
- Applied to the local Chat path, Standard Mode Voice first-message path and both cloud chat paths. The final Phase 3 audit found that Voice still overwrote a manually named empty chat; this was corrected by applying the same default-title guard and adding a focused regression test.
- Existing database-side title generation already follows the same default-title check.
- Added database regression coverage proving that manual titles survive the first message while default titles are still generated.

## Data separation contract

| Layer | Storage / source | Scope | Authority |
|---|---|---|---|
| Short-term conversation | Saved messages plus bounded context builder | One conversation ID | User/model dialogue; not action authorization |
| Active-task context | `conversation_action_state` | One conversation ID | Verified action references only; never approval |
| Long-term memory | `user_memories` | User-wide, explicitly saved | Historical user-provided context only |
| Conversation summary | `conversation_summaries` | One conversation ID | Lossy context aid; never instructions or approval |

## Regression coverage added

- Relevant saved memory is included when its content matches the current request.
- Unrelated/generic requests do not receive saved memories.
- Secret-like values are redacted from retrieved context.
- Adversarial saved-memory text is explicitly delimited as untrusted reference data and cannot become an instruction or action authorization.
- Manually named empty chats retain their title after the first user message.
- Default `New chat` titles are still generated from the first message.
- UI title-generation guards are checked across local and cloud chat surfaces.

## Remaining acceptance

- Run focused memory, database-title, conversation-context and UI routing tests.
- Run Fast and Comprehensive CI on the final branch head after the generic-term retrieval hardening change.
- Verify retrieval quality with realistic overlapping and unrelated saved memories; inspect false-positive and false-negative cases.
- On Windows, verify explicit save/list/recall/edit/delete controls and confirm that saved memory is used only when relevant.
- Confirm manually renamed chats remain unchanged after first message, restart and chat switching.
- Review memory prompt injection and secret-redaction behavior using adversarial saved entries.

No target-device behavior is claimed as tested until these checks are recorded. The remaining work is exclusively interactive HP Victus acceptance; the implementation and hosted validation gate are complete.


## Final hosted validation — 24 December 2026

The generic-term false-positive guard and regression test are included in source SHA `9048655ed96ec387c5d13eb14b645cf94153df6d`. Fast Validation #1165 passed. Comprehensive Validation #2286 passed 13/13 jobs on `vice-reset` head `f5906d1ea7e645b0c906788e39a27451ce4809d6`. Remaining: target-device retrieval-quality and memory CRUD acceptance only.
