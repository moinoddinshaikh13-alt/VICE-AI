# Category 03 — Conversation Context and Memory

**Status:** SOURCE IMPLEMENTATION COMPLETE — TIER 1 FAST CI PASSED; Windows Tier 2 and hardware acceptance remain separate  
**Priority range:** P0–P2  
**Problem IDs:** CTX-001…CTX-011

## Desired experience

VICE should remember what is being discussed in the current conversation, understand references and corrections, and use explicitly saved long-term memory appropriately. It should not confuse conversations, invent remembered facts or silently store sensitive information.

## CTX-001 — Reliable multi-turn conversation continuity
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — bounded conversation chronology, verified action state and safe follow-up references; long-session quality acceptance pending

**Example:** “Find my project folder.” → “Open it.” → “Now open the main Python file.”

**Expected:** Maintain the relevant conversational task state and resolve each follow-up to the latest verified context.

**Acceptance:** Long multi-turn scenarios pass across typed Chat and Voice.

## CTX-002 — Pronoun and reference resolution
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — ordinal/other-file selection and verified previous-app navigation; ambiguous or stale references fail closed

**Problem:** Current verified action reference support is limited to selected app/window/file references.

**Examples:** “Open it”, “close that one”, “the other file”, “go back to the previous app”, “do the same thing there”.

**Expected:** Resolve references only when there is a clear antecedent. If multiple candidates exist, ask. Never reuse stale process/window IDs without revalidation.

**Acceptance:** Pronoun, demonstrative, comparative and multi-entity tests; stale references are rejected.

## CTX-003 — Clarification state survives the next turn safely
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — slot-tagged clarification persistence, current-turn resume, cancellation and expiry (Category 02 implementation)

**Expected:** Persist the original request and the specific missing slot. A short answer should fill only that slot, then revalidate the complete request and policy. It must not inherit authorization from unrelated conversation text.

**Acceptance:** Correct resume, cancellation, timeout, new-topic interruption and ambiguity tests.

## CTX-004 — User corrections override prior interpretation
**Priority:** P0 · **Status:** SOURCE IMPLEMENTED — current corrections take precedence; pending clarification can be superseded and prior actions are never silently replayed

**Example:** “Open Chrome.” → “No, I meant Edge.”

**Expected:** Update target and invalidate any previous unexecuted proposal. Never execute the superseded request.

**Acceptance:** Corrections invalidate pending proposals and stale clarification data.

## CTX-005 — Context summaries remain faithful
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — summary prompt explicitly preserves named entities, corrections, negation, exclusions, constraints and unresolved questions

**Problem:** Bounded context and optional summaries exist; summaries are disabled by default. Their influence on planning and response consistency requires audit.

**Expected:** Summaries preserve names, constraints, negation, decisions and unresolved questions. They must be treated as lossy context, not authority or ground truth.

**Acceptance:** Summary fidelity tests cover corrections, negation, dates, names, uncertainty and long conversations.

## CTX-006 — Explicit, transparent long-term memory
**Priority:** P1 · **Status:** IMPLEMENTED — explicit-only memory save/update/delete and bounded read-only recall retained

**Expected:** Keep existing explicit memory operations and privacy defaults. Do not silently convert ordinary chat into permanent memory. Users can inspect, edit and delete saved memory according to existing supported controls.

**Acceptance:** Tests prove no implicit memory writes and that edit/delete affects the intended record.

## CTX-007 — Conversation isolation
**Priority:** P0 · **Status:** IMPLEMENTED — conversation action state remains isolated by conversation ID and cascades on deletion

**Problem:** A reference or memory from one chat must not leak into another.

**Expected:** Scope pending action state and context to the correct conversation; validate chat identity before applying asynchronous results.

**Acceptance:** Switching/deleting chats cannot cause cross-chat action or response insertion.

## CTX-008 — Current facts versus remembered facts
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — saved memory is historical context; live runtime facts and verified action results take precedence

**Expected:** Distinguish live runtime state, current chat context, user-approved saved memory and model inference. Live device/app state must override stale remembered state.

**Acceptance:** Tests with stale memory and changed runtime state return current verified state.

## CTX-009 — Natural continuation without over-personalization
**Priority:** P2 · **Status:** SOURCE IMPLEMENTED — natural conversational continuity and relevant-only memory use are explicit system guidance

**Expected:** Use relevant context without repeatedly recapping personal details or inserting irrelevant personal references.

**Acceptance:** Context-relevance tests show useful continuity and no unrelated memory injection.


## CTX-010 — Resolve “this/that/first/second one” against the active clarification
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — stable app candidate selection plus verified search-result ordinal and other-file references

**Problem:** When VICE asks the user to choose between multiple application candidates, a short reply such as “open this”, “the second one” or “that one” must be interpreted as an answer to the outstanding clarification. The current experience can repeat the original question instead of advancing the request.

**Example:** User: “Open App X.” VICE: “I found two: App X by Publisher A and App X by Publisher B. Which one?” User: “The second one.” VICE should select Publisher B's candidate and continue the original launch request, not repeat the two choices.

**Expected:** Keep a typed, conversation-scoped clarification record containing the original request, missing slot, candidate IDs, candidate descriptions, expiry and current state. Resolve ordinal and demonstrative replies only against that active candidate set. Revalidate the selected candidate before execution. Clear or invalidate the clarification on cancellation, timeout, new unrelated request, inventory change or superseding correction. If “this” has no unambiguous active referent, ask one concise question rather than guessing.

**Acceptance:** Multi-turn typed-chat and voice tests for “first”, “second”, “the other one”, “that”, “this”, corrections, repeated answers, cancellation, timeout, new topic, chat switching and stale candidate IDs. Assert the clarification is consumed exactly once and the original request is not repeated after a valid selection.

## CTX-011 — Retry must resume the original pending action
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — explicit operation-and-target retry is a fresh request; generic replay remains restricted to completed app launches

**Problem:** After a failed application-close attempt, the user said “Retry closing WhatsApp.” VICE acknowledged the retry conversationally but then returned a generic claim that it lacked permission/system access, rather than reliably reusing the original target and invoking the application-control path.

**Expected:** A retry is a new explicit user instruction to repeat the same operation against the still-valid original target. Recover the prior operation and target from conversation-scoped verified context, revalidate the current process/window identity and policy, then execute through the normal deterministic executor. If the target is stale or no longer identifiable, ask a focused question. Do not treat the assistant's earlier promise as execution or authorization.

**Acceptance:** Retry after transient failure, already-closed target, stale PID/HWND, app restart, multiple matching windows, cancellation and chat switch. Assert the executor is invoked only for a revalidated target and feedback reflects the verified result.


## 2026-12-20 — Category 03 context and memory implementation batch

Conversation action references remain per-conversation and are based only on verified results. The context resolver now supports numbered search-result selection, exact result names/paths, and “the other file” only when exactly two verified results exist and a previously selected file identifies which one is current. Duplicate names, missing results, unverified entries and stale selections do not resolve automatically.

A verified previous-app reference is maintained separately from the current app. Opening a different verified app shifts the former current app to \`previous_app\`; switching to it revalidates the visible window through the existing window-action policy and swaps the two references. Closing either tracked window clears only its matching reference. This state remains scoped to the conversation and is deleted with that conversation.

“Retry closing WhatsApp” and similar operation-plus-target phrases normalize to a fresh explicit request. The normal planner, target resolver, policy and executor run again; the previous action's parameters are never blindly replayed. Generic “retry the last action” and “do the same thing there” do not trigger execution. Existing repeat behavior remains limited to completed app-launch plans.

Conversation summaries now explicitly preserve named entities, corrections, decisions, negation, exclusions, constraints and unresolved questions. The natural-conversation system prompt distinguishes saved memory from current runtime state and says to use saved memory only when relevant. Explicit-only memory storage, per-conversation state isolation, summary redaction/digest invalidation and delete cascades remain unchanged.

Regression coverage is added in \`tests/test_context_memory_refinement.py\`; the existing action-state database round-trip test now includes \`previous_app\`.

**Validation:** source/test HEAD `e651ac1da567cf2fd713a020d6180339b2423c54` passed Tier 1 Fast Run #75 (1,614 tests passed, 14 skipped; compileall passed): https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50555085517. Live Windows window switching, file inventory changes and long-session conversation quality remain target-device acceptance.


### Category 03 Tier 1 validation closeout — 2026-12-20

- Exact source/test HEAD: `e651ac1da567cf2fd713a020d6180339b2423c54`.
- Fast validation Run #75: [#50555085517](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50555085517) — **passed**.
- Complete Python regression suite: **1,614 tests run, 1,614 passed, 14 skipped**; compileall passed.
- Windows Tier 2 execution of previous-app/window switching and package smoke, plus physical HP Victus acceptance, remain separate.
