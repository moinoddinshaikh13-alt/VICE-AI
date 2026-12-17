# Category 03 — Conversation Context and Memory

**Status:** RECORDED / AUDIT REQUIRED  
**Priority range:** P0–P2  
**Problem IDs:** CTX-001…CTX-011

## Desired experience

VICE should remember what is being discussed in the current conversation, understand references and corrections, and use explicitly saved long-term memory appropriately. It should not confuse conversations, invent remembered facts or silently store sensitive information.

## CTX-001 — Reliable multi-turn conversation continuity
**Priority:** P1 · **Status:** RECORDED

**Example:** “Find my project folder.” → “Open it.” → “Now open the main Python file.”

**Expected:** Maintain the relevant conversational task state and resolve each follow-up to the latest verified context.

**Acceptance:** Long multi-turn scenarios pass across typed Chat and Voice.

## CTX-002 — Pronoun and reference resolution
**Priority:** P1 · **Status:** RECORDED

**Problem:** Current verified action reference support is limited to selected app/window/file references.

**Examples:** “Open it”, “close that one”, “the other file”, “go back to the previous app”, “do the same thing there”.

**Expected:** Resolve references only when there is a clear antecedent. If multiple candidates exist, ask. Never reuse stale process/window IDs without revalidation.

**Acceptance:** Pronoun, demonstrative, comparative and multi-entity tests; stale references are rejected.

## CTX-003 — Clarification state survives the next turn safely
**Priority:** P1 · **Status:** RECORDED

**Expected:** Persist the original request and the specific missing slot. A short answer should fill only that slot, then revalidate the complete request and policy. It must not inherit authorization from unrelated conversation text.

**Acceptance:** Correct resume, cancellation, timeout, new-topic interruption and ambiguity tests.

## CTX-004 — User corrections override prior interpretation
**Priority:** P0 · **Status:** RECORDED

**Example:** “Open Chrome.” → “No, I meant Edge.”

**Expected:** Update target and invalidate any previous unexecuted proposal. Never execute the superseded request.

**Acceptance:** Corrections invalidate pending proposals and stale clarification data.

## CTX-005 — Context summaries remain faithful
**Priority:** P1 · **Status:** RECORDED

**Problem:** Bounded context and optional summaries exist; summaries are disabled by default. Their influence on planning and response consistency requires audit.

**Expected:** Summaries preserve names, constraints, negation, decisions and unresolved questions. They must be treated as lossy context, not authority or ground truth.

**Acceptance:** Summary fidelity tests cover corrections, negation, dates, names, uncertainty and long conversations.

## CTX-006 — Explicit, transparent long-term memory
**Priority:** P1 · **Status:** RECORDED

**Expected:** Keep existing explicit memory operations and privacy defaults. Do not silently convert ordinary chat into permanent memory. Users can inspect, edit and delete saved memory according to existing supported controls.

**Acceptance:** Tests prove no implicit memory writes and that edit/delete affects the intended record.

## CTX-007 — Conversation isolation
**Priority:** P0 · **Status:** RECORDED

**Problem:** A reference or memory from one chat must not leak into another.

**Expected:** Scope pending action state and context to the correct conversation; validate chat identity before applying asynchronous results.

**Acceptance:** Switching/deleting chats cannot cause cross-chat action or response insertion.

## CTX-008 — Current facts versus remembered facts
**Priority:** P1 · **Status:** RECORDED

**Expected:** Distinguish live runtime state, current chat context, user-approved saved memory and model inference. Live device/app state must override stale remembered state.

**Acceptance:** Tests with stale memory and changed runtime state return current verified state.

## CTX-009 — Natural continuation without over-personalization
**Priority:** P2 · **Status:** RECORDED

**Expected:** Use relevant context without repeatedly recapping personal details or inserting irrelevant personal references.

**Acceptance:** Context-relevance tests show useful continuity and no unrelated memory injection.


## CTX-010 — Resolve “this/that/first/second one” against the active clarification
**Priority:** P1 · **Status:** RECORDED

**Problem:** When VICE asks the user to choose between multiple application candidates, a short reply such as “open this”, “the second one” or “that one” must be interpreted as an answer to the outstanding clarification. The current experience can repeat the original question instead of advancing the request.

**Example:** User: “Open App X.” VICE: “I found two: App X by Publisher A and App X by Publisher B. Which one?” User: “The second one.” VICE should select Publisher B's candidate and continue the original launch request, not repeat the two choices.

**Expected:** Keep a typed, conversation-scoped clarification record containing the original request, missing slot, candidate IDs, candidate descriptions, expiry and current state. Resolve ordinal and demonstrative replies only against that active candidate set. Revalidate the selected candidate before execution. Clear or invalidate the clarification on cancellation, timeout, new unrelated request, inventory change or superseding correction. If “this” has no unambiguous active referent, ask one concise question rather than guessing.

**Acceptance:** Multi-turn typed-chat and voice tests for “first”, “second”, “the other one”, “that”, “this”, corrections, repeated answers, cancellation, timeout, new topic, chat switching and stale candidate IDs. Assert the clarification is consumed exactly once and the original request is not repeated after a valid selection.

## CTX-011 — Retry must resume the original pending action
**Priority:** P1 · **Status:** RECORDED

**Problem:** After a failed application-close attempt, the user said “Retry closing WhatsApp.” VICE acknowledged the retry conversationally but then returned a generic claim that it lacked permission/system access, rather than reliably reusing the original target and invoking the application-control path.

**Expected:** A retry is a new explicit user instruction to repeat the same operation against the still-valid original target. Recover the prior operation and target from conversation-scoped verified context, revalidate the current process/window identity and policy, then execute through the normal deterministic executor. If the target is stale or no longer identifiable, ask a focused question. Do not treat the assistant's earlier promise as execution or authorization.

**Acceptance:** Retry after transient failure, already-closed target, stale PID/HWND, app restart, multiple matching windows, cancellation and chat switch. Assert the executor is invoked only for a revalidated target and feedback reflects the verified result.
