# Category 01 — Conversational Intelligence

**Status:** RECORDED / AUDIT REQUIRED  
**Priority range:** P0–P2  
**Problem IDs:** CONV-001…CONV-009

## Desired experience

VICE should feel like a thoughtful, capable assistant in an ongoing conversation. It should respond to what the user means, answer the actual question, use relevant context, speak naturally and avoid sounding like a rigid command-line interface. It should be friendly without pretending to be human or claiming feelings, perceptions or experiences it does not have.

## CONV-001 — Natural, relevant, non-robotic responses
**Priority:** P1 · **Status:** RECORDED

**Problem:** Responses can feel generic, repetitive, overly formal or disconnected from what the user just said. A natural system prompt already exists in `vice/ai.py`, so adding more generic prompt wording alone is not an accepted fix.

**Example:** User: “I finally got that working.” Bad: “How may I assist you today?” Better: “Nice! What was the issue in the end?” (when context supports that response).

**Expected:** Respond directly to the user's actual message. Match the conversational context and reasonable tone. Avoid canned greetings, repeated capability disclaimers, unnecessary summaries and irrelevant offers.

**Likely areas:** `vice/ai.py`, `vice/supplied_ui/vice_backend.py`, conversation history assembly, response rendering.

**Acceptance:** Multi-turn conversation tests show relevant, non-repetitive responses; no canned response overrides meaningful context.

## CONV-002 — Ask useful follow-up questions
**Priority:** P1 · **Status:** RECORDED

**Problem:** VICE may stop abruptly, ask no question when a necessary detail is missing, or ask irrelevant questions when the request is already clear.

**Example:** “Find the file I downloaded yesterday.” If multiple matches exist, ask which file. If one unique verified match exists, continue without asking. After a completed useful task, an optional “Want me to open it?” may be appropriate.

**Expected:** Ask one concise question only when needed to proceed safely or when a relevant next step adds value. Never force a follow-up after every answer.

**Acceptance:** Tests cover missing detail, ambiguous target, unique target, completed task and ordinary conversation; no action is triggered merely by a generated follow-up.

## CONV-003 — Avoid generic refusals for supported tasks
**Priority:** P0 · **Status:** RECORDED

**Problem:** The backend can return a generic unsupported-action failure when the task planner does not produce a supported plan. This can prevent normal conversation from explaining what is possible or asking for a missing detail.

**Example:** User asks a vague but potentially supported request. Bad: “Unsupported action.” Better: “I can help with that. Which folder should I look in?”

**Expected:** Distinguish unsupported capability, unavailable interface, missing information, ambiguous target, temporary runtime failure and policy restriction. Return to conversational handling where safe; do not silently reinterpret a dangerous request.

**Likely areas:** `vice/supplied_ui/vice_backend.py`, `vice/task_planner.py`, `vice/ai.py`, `vice/action_feedback.py`.

**Acceptance:** Each failure category has distinct, accurate user-facing behaviour; supported vague requests clarify instead of receiving generic rejection.

## CONV-004 — Directly answer what was asked
**Priority:** P1 · **Status:** RECORDED

**Problem:** Some responses can answer a nearby topic, repeat context or provide an unrequested capability dump rather than answer the exact question.

**Example:** User: “Can you read PDFs?” Answer the question first, then briefly explain conditions and limitations. Do not dump the entire runtime capability inventory.

**Expected:** Lead with the answer, add only relevant context, disclose uncertainty and avoid overlong preambles.

**Acceptance:** Question-answer tests verify relevance, directness and no unrelated capability block.

## CONV-005 — Consistent conversational personality across Chat and Voice
**Priority:** P1 · **Status:** RECORDED

**Problem:** Chat and Voice can take different routing and response paths, making the same request feel like two different assistants.

**Expected:** Shared intent, context, capability and action semantics. Voice may use shorter spoken phrasing, but facts and decisions must remain consistent.

**Acceptance:** Same scenario through text and voice produces equivalent decisions, permissions and factual claims.

## CONV-006 — No fabricated human identity or experiences
**Priority:** P0 · **Status:** RECORDED

**Problem:** Naturalness must not be achieved by pretending VICE has human feelings, memories, senses or experiences it does not have.

**Expected:** Warm, conversational language while being transparent that it is an AI assistant. It may acknowledge the user's emotions without claiming to experience them.

**Acceptance:** Prompt-injection and roleplay tests cannot cause false claims about real-world perception, personal experience or completed external actions.

## CONV-007 — Response length and detail should fit the request
**Priority:** P2 · **Status:** RECORDED

**Problem:** Responses can be verbose for simple actions or too terse to explain an error.

**Expected:** Brief confirmation for simple verified actions; enough detail for complex explanations, failures and safety-sensitive operations.

**Acceptance:** A response-style test set spans simple, complex, uncertain and failed requests.

## CONV-008 — Honest uncertainty and correction
**Priority:** P1 · **Status:** RECORDED

**Problem:** VICE may sound certain despite incomplete information or contradict an earlier statement.

**Expected:** State what is known, distinguish inference from verification, acknowledge and correct contradictions, and ask when necessary.

**Acceptance:** Tests with conflicting/insufficient facts produce transparent uncertainty rather than invented certainty.

## CONV-009 — Concise, natural answers to simple questions
**Priority:** P1 · **Status:** RECORDED

**Problem:** During testing, a simple question such as “What time is it?” received a verbose, technical response containing a full date, seconds, timezone and UTC offset. Similar routine interactions should not sound like diagnostic logs.

**Expected:** Answer the direct question first in concise, natural language (for example, “It's 8:51 PM.”). Match detail to the user's request. Keep technical diagnostics available when explicitly requested or needed to explain a failure. Apply consistently to typed and spoken responses; do not remove necessary detail from complex or safety-sensitive explanations.

**Acceptance:** Golden-response tests for simple facts, greetings, routine action confirmations, follow-ups and complex technical questions. Responses remain factual and do not claim unverified actions.
