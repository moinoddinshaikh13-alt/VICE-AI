# Category 01 — Conversational Intelligence

**Status:** SOURCE IMPLEMENTATION COMPLETE — TIER 1 FAST CI PASSED; local-model quality and physical voice acceptance remain separate  
**Priority range:** P0–P2  
**Problem IDs:** CONV-001…CONV-009

## Desired experience

VICE should feel like a thoughtful, capable assistant in an ongoing conversation. It should respond to what the user means, answer the actual question, use relevant context, speak naturally and avoid sounding like a rigid command-line interface. It should be friendly without pretending to be human or claiming feelings, perceptions or experiences it does not have.

## CONV-001 — Natural, relevant, non-robotic responses
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — FAST CI VALIDATED; local-model quality acceptance pending

**Problem:** Responses can feel generic, repetitive, overly formal or disconnected from what the user just said. A natural system prompt already exists in `vice/ai.py`, so adding more generic prompt wording alone is not an accepted fix.

**Example:** User: “I finally got that working.” Bad: “How may I assist you today?” Better: “Nice! What was the issue in the end?” (when context supports that response).

**Expected:** Respond directly to the user's actual message. Match the conversational context and reasonable tone. Avoid canned greetings, repeated capability disclaimers, unnecessary summaries and irrelevant offers.

**Likely areas:** `vice/ai.py`, `vice/supplied_ui/vice_backend.py`, conversation history assembly, response rendering.

**Acceptance:** Multi-turn conversation tests show relevant, non-repetitive responses; no canned response overrides meaningful context.

## CONV-002 — Ask useful follow-up questions
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — FAST CI VALIDATED; cross-turn model-quality acceptance pending

**Problem:** VICE may stop abruptly, ask no question when a necessary detail is missing, or ask irrelevant questions when the request is already clear.

**Example:** “Find the file I downloaded yesterday.” If multiple matches exist, ask which file. If one unique verified match exists, continue without asking. After a completed useful task, an optional “Want me to open it?” may be appropriate.

**Expected:** Ask one concise question only when needed to proceed safely or when a relevant next step adds value. Never force a follow-up after every answer.

**Acceptance:** Tests cover missing detail, ambiguous target, unique target, completed task and ordinary conversation; no action is triggered merely by a generated follow-up.

## CONV-003 — Avoid generic refusals for supported tasks
**Priority:** P0 · **Status:** IMPLEMENTED / CI-VALIDATED through ACT-001; model-quality acceptance pending

**Problem:** The backend can return a generic unsupported-action failure when the task planner does not produce a supported plan. This can prevent normal conversation from explaining what is possible or asking for a missing detail.

**Example:** User asks a vague but potentially supported request. Bad: “Unsupported action.” Better: “I can help with that. Which folder should I look in?”

**Expected:** Distinguish unsupported capability, unavailable interface, missing information, ambiguous target, temporary runtime failure and policy restriction. Return to conversational handling where safe; do not silently reinterpret a dangerous request.

**Likely areas:** `vice/supplied_ui/vice_backend.py`, `vice/task_planner.py`, `vice/ai.py`, `vice/action_feedback.py`.

**Acceptance:** Each failure category has distinct, accurate user-facing behaviour; supported vague requests clarify instead of receiving generic rejection.

## CONV-004 — Directly answer what was asked
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — FAST CI VALIDATED; model-quality acceptance pending

**Problem:** Some responses can answer a nearby topic, repeat context or provide an unrequested capability dump rather than answer the exact question.

**Example:** User: “Can you read PDFs?” Answer the question first, then briefly explain conditions and limitations. Do not dump the entire runtime capability inventory.

**Expected:** Lead with the answer, add only relevant context, disclose uncertainty and avoid overlong preambles.

**Acceptance:** Question-answer tests verify relevance, directness and no unrelated capability block.

## CONV-005 — Consistent conversational personality across Chat and Voice
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — shared Chat/Voice route; FAST CI VALIDATED; physical voice acceptance pending

**Problem:** Chat and Voice can take different routing and response paths, making the same request feel like two different assistants.

**Expected:** Shared intent, context, capability and action semantics. Voice may use shorter spoken phrasing, but facts and decisions must remain consistent.

**Acceptance:** Same scenario through text and voice produces equivalent decisions, permissions and factual claims.

## CONV-006 — No fabricated human identity or experiences
**Priority:** P0 · **Status:** SOURCE IMPLEMENTED — FAST CI VALIDATED; adversarial model acceptance pending

**Problem:** Naturalness must not be achieved by pretending VICE has human feelings, memories, senses or experiences it does not have.

**Expected:** Warm, conversational language while being transparent that it is an AI assistant. It may acknowledge the user's emotions without claiming to experience them.

**Acceptance:** Prompt-injection and roleplay tests cannot cause false claims about real-world perception, personal experience or completed external actions.

## CONV-007 — Response length and detail should fit the request
**Priority:** P2 · **Status:** SOURCE IMPLEMENTED — FAST CI VALIDATED; model-quality acceptance pending

**Problem:** Responses can be verbose for simple actions or too terse to explain an error.

**Expected:** Brief confirmation for simple verified actions; enough detail for complex explanations, failures and safety-sensitive operations.

**Acceptance:** A response-style test set spans simple, complex, uncertain and failed requests.

## CONV-008 — Honest uncertainty and correction
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — FAST CI VALIDATED; model-quality acceptance pending

**Problem:** VICE may sound certain despite incomplete information or contradict an earlier statement.

**Expected:** State what is known, distinguish inference from verification, acknowledge and correct contradictions, and ask when necessary.

**Acceptance:** Tests with conflicting/insufficient facts produce transparent uncertainty rather than invented certainty.

## CONV-009 — Concise, natural answers to simple questions
**Priority:** P1 · **Status:** IMPLEMENTED IN SOURCE — concise local clock answers; FAST CI VALIDATED

**Problem:** During testing, a simple question such as “What time is it?” received a verbose, technical response containing a full date, seconds, timezone and UTC offset. Similar routine interactions should not sound like diagnostic logs.

**Expected:** Answer the direct question first in concise, natural language (for example, “It's 8:51 PM.”). Match detail to the user's request. Keep technical diagnostics available when explicitly requested or needed to explain a failure. Apply consistently to typed and spoken responses; do not remove necessary detail from complex or safety-sensitive explanations.

**Acceptance:** Golden-response tests for simple facts, greetings, routine action confirmations, follow-ups and complex technical questions. Responses remain factual and do not claim unverified actions.


## 2026-12-20 — Category 01 source implementation batch

The source reconciliation found that most conversational foundations already existed and were shared across Chat and Voice: the natural-conversation policy in \`vice/ai.py\`, bounded context, structured clarification and unsupported-planner fallthrough, live capability answers, typed action outcomes, and one shared \`WindowsActionBroker.process_request()\` entry point. Those foundations were preserved rather than duplicated.

The concrete CONV-009 defect was in the deterministic local clock fast path: routine questions such as “What time is it?” returned a diagnostic-style full timestamp with seconds, timezone and UTC offset. The local response now defaults to a short natural answer (for example, “It's 9:05 PM.”); date/day questions receive concise answers; detailed timestamp metadata remains available when explicitly requested. The conversational policy now also makes correction handling, optional follow-ups, simple factual answer length and Chat/Voice semantic parity explicit.

Regression coverage was updated in \`tests/test_local_intents.py\`, \`tests/test_supplied_ui_conversation_routing.py\` and \`tests/test_conversational_behavior.py\`. Existing shared broker, action-feedback, capability and planner behavior was not rewritten.

**Validation:** source/test commit `ba062d7cfb70ba4cedd8bd8ae635bcd5d3a6d416` passed Tier 1 Fast Run #70 (1,590 tests passed, 14 skipped; compileall passed): https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50552184809. This Linux/Python fast run validates source contracts and deterministic clock behavior only. Local Ollama conversational quality, spoken naturalness, ASR quality and physical HP Victus acceptance remain separate.


### Category 01 Tier 1 validation closeout — 2026-12-20

- Exact source/test commit: `ba062d7cfb70ba4cedd8bd8ae635bcd5d3a6d416`.
- Fast validation Run #70: [#50552184809](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50552184809) — **passed**.
- Complete discovered Python regression suite: **1,590 tests run, 1,590 passed, 14 skipped**; compileall passed.
- This validates the source contracts and deterministic clock behavior on the Linux/Python 3.12 fast runner. It does not establish live Ollama model quality, spoken naturalness, ASR quality or physical HP Victus acceptance.


## 2026-12-21 — Tier 2 local-model conversation acceptance harness

The source-level Category 01 batch is not the same as model-quality acceptance. Added a reproducible local acceptance tool at `scripts/conversation_acceptance.py` and focused tests at `tests/test_conversation_acceptance.py`.

It tests natural follow-ups, context references, topic switching, casual/emotional turns, Hinglish, length adaptation, uncertainty about live facts, correction handling, untrusted webpage text and honest AI identity. Both Chat and Voice prompt surfaces are evaluated with the same scenarios.

The tool uses the actual current prompt builder and local Ollama streaming path. It records the model digest, prompt hash, time-to-first-token, total latency, prompt/generation token counts and throughput. Missing models are rejected without downloading. No production prompt, sampling option, model router, action path or audio pipeline is changed.

**Validation status:** focused mocked tests 8/8 passed and Python syntax compilation passed in the authoring environment. GitHub Actions, local Qwen model outputs, human scoring and physical voice/TTS acceptance remain pending. CONV-001…CONV-009 therefore remain model-quality pending until those results are reviewed.
