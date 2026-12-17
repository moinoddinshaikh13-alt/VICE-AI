# VICE AI — Conversation Refinement Research Review

**Reviewed:** 18 December 2026  
**Source:** User-provided research document, `Pasted markdown(5).md`  
**Disposition:** Useful design input; incorporate selectively into the existing refinement catalogue. This is not an implementation authorization or a replacement architecture.

## Executive assessment

The research is useful because it translates the desired assistant experience into behaviour, architecture, workflows, test cases and evaluation metrics. Its strongest contribution is the insistence that conversational quality is an end-to-end system property: language understanding, intent routing, context, clarification, capability awareness, policy, deterministic execution, verification and response composition must agree.

The research also independently supports several existing catalogue findings. It does not establish new code-level root causes, because the report itself says it could not inspect the private repository and inferred likely module names. Existing source-audit evidence and current code remain authoritative.

## Adopt into the existing workstream

1. **Conversation quality:** Friendly but not forced tone; answer the actual question; concise responses for simple requests; sufficient detail for complex failures; avoid repetitive canned offers. Maps to CONV-001…009.
2. **Robust language understanding:** Tolerate ordinary typos, imperfect grammar, abbreviations, colloquial language, Hinglish and ASR substitutions. Preserve negation, exact payloads and sensitive identifiers. Maps to LANG-001…009 and LANG-011.
3. **Multi-turn continuity:** Resolve pronouns, ellipsis, corrections, short answers and pending clarifications using scoped, current context. Maps to CTX-001…005 and CTX-010…011.
4. **Typed orchestration outcomes:** Distinguish ordinary conversation, direct answer, action proposal, clarification, unsupported capability, policy block, unavailable service, cancellation and execution failure. Reuse the existing backend/planner/policy/executor architecture rather than introducing a duplicate agent stack. Maps to CONV-003, LANG-004/008, ACT-001/002.
5. **Trust boundary:** Language model output may interpret and propose; deterministic policy authorizes; existing executors perform actions; independent postcondition checks establish success; response composer reports only evidenced outcomes. Maps to ACT-003…010.
6. **Capability truth:** Distinguish implemented, exposed in this UI, configured/connected, currently ready, policy-permitted and verified for this request. Maps to CAP-001…008.
7. **Shared Chat/Voice semantics:** Same intent, context, policy and action semantics for typed chat and voice, with only presentation differences where appropriate. Maps to CONV-005, CTX-001, SELF-009 and VOICE category.
8. **Notification retrieval and event handling:** Use one authoritative event/history source and make relevant notification/action history queryable, while avoiding persistent notification spam for routine successful actions. Maps to UI-006, UI-010 and UI-011.
9. **Mode workflows:** Treat modes as coordinated PC environment workflows under one assistant and one shared conversation, with preconditions, ordering, verification, rollback and restoration. Maps to MODE-001…011.
10. **Evaluation:** Build a labelled, versioned utterance and workflow corpus. Measure intent/slot accuracy, clarification correctness, false action proposals, exact target resolution, verified action success, response quality, latency, voice recovery and resource use. Include unseen applications and out-of-distribution phrasing.

## Important corrections and non-adopted recommendations

### A. Do not create a second orchestration architecture

The research diagram (conversation manager → intent extractor → policy → planner → executor → verifier → response composer) is a useful conceptual separation, not an instruction to add duplicate services. The existing VICE architecture already has a shared request path, task planner, PolicyBroker, deterministic executors and verification concepts. Audit and repair those actual components and their contracts first.

### B. Do not force a fixed short conversation window or feed unlimited history

The report suggests retaining a small number of recent exchanges. That is not a universal solution. Context selection must be evaluated against current bounded history, conversation summaries, task state and privacy defaults. Preserve relevant constraints and references without indiscriminately sending the entire transcript or silently enabling long-term memory.

### C. Do not switch models or download fallbacks based on speculative hardware estimates

The research's VRAM and model-fit statements are hypotheses to benchmark against the actual installed Ollama version, exact model tag/quantization, context length, GPU offload and measured runtime. Keep the currently approved Qwen3 4B setup. No model pull, replacement, automatic fallback or context-size change without explicit approval and measurement.

### D. Do not force-close applications as a generic retry strategy

A blanket `taskkill` fallback can cause data loss and bypass graceful shutdown. First use the existing verified window-control path and normal close protocol; distinguish close request, process termination, unsaved-work warning and forced termination. Forced termination must be separately classified by risk and require appropriate authorization.

### E. Do not close VICE before the game launch is verified

The research's proposed Gaming Mode sequence unloads the model and exits VICE before reliable launch verification. This conflicts with the existing P0 requirement. Preserve VICE recoverability and verify the selected game window/process before any configured minimize/exit transition. Model unloading and VICE lifecycle must be designed from measured resource needs and explicit user preference.

### F. Do not append every routine action as a persistent notification

The report suggests logging every assistant-action notification in chat. The accepted design is to keep routine success feedback in the conversation, reserve persistent notifications for events needing attention, and retain queryable event history without duplicate rendering or activity-log spam.

### G. Do not use arbitrary fallback folder locations or invented defaults

If a requested folder cannot be resolved, report that accurately or ask. Do not silently open a generic root. Generic application aliases must be based on target type and trustworthy inventory evidence, not a list of hardcoded per-product mappings.

### H. Do not assume Notepad++ flags, Windows APIs or module names without source/runtime verification

The research's proposed encoding flag, COM/Win32 examples, module names and fixes are hypotheses. Inspect the existing implementation and test the actual supported API before changing anything.

### I. Treat proposed numeric targets as hypotheses, not release gates

Targets such as 95% intent accuracy, 98% task success, under two-second latency, 24-hour uptime and a fixed clarification percentage are not yet validated. Establish baselines using a representative labelled dataset, define severity-weighted error costs (especially false actions), and set thresholds from measured user experience and hardware constraints. Safety-critical false positives should not be hidden by aggregate accuracy.

## Recommended evaluation framework

Build a reusable test corpus and report results by subsystem, not one blended score:

- **Language:** intent, slot/entity and constraint accuracy across typos, Hinglish, ASR noise, negation, corrections and unseen phrasing.
- **Context:** correct antecedent resolution, clarification completion, cancellation, stale-state rejection and cross-chat isolation.
- **Application discovery:** inventory coverage, false negatives, false positives, duplicate normalization, candidate ranking and exact target launch; include applications absent from curated aliases.
- **Action safety:** invalid-proposal rejection, policy correctness, approval provenance, cancellation races and truthful postcondition reporting.
- **Conversation:** directness, relevance, response-length appropriateness, repetition and unnecessary clarification.
- **Voice/UI:** capture uptime, recovery success, event-loop responsiveness, interruption, latency and long-session stability.
- **Modes:** workflow completion, rollback, restoration, shared chat continuity and verified side effects.
- **Runtime:** actual model/tag, context tokens, prompt size, inference latency, CPU/RAM/VRAM and model load/unload behaviour on the target HP Victus.

Report sample size, environment, exact commit, pass/fail counts and confidence/limitations. Keep hardware acceptance separate from mocked tests and CI.

## Relationship to existing catalogue

This research mostly strengthens requirements already recorded; it does not justify inflating the issue count with duplicate entries. Cross-link the concepts to existing IDs:

- Conversation: CONV-001…009
- Language/intent: LANG-001…011
- Context: CTX-001…011
- Capability: CAP-001…008
- Planning/safety: ACT-001…010
- Desktop actions: DESK-001…015
- Voice: VOICE-001…010
- Modes: MODE-001…011
- UI/notifications: UI-001…011
- Self-interface: SELF-001…010
- Reliability: REL-001…012

## Decision and next step

**Decision:** Accept the research as a behavioural and evaluation reference, with the corrections above. Preserve the current VICE architecture and inspect the real code before deciding whether any component needs extension or refactoring. Do not start implementation, alter models, weaken policy or change mode lifecycle based solely on this document.

**Next audit deliverable:** Produce an end-to-end conversation flow map for typed Chat and Voice using exact current source files and call sites. For each stage record inputs, outputs, context ownership, error/clarification outcomes, policy boundary, executor and verification source, then map existing tests and missing tests. This will reveal the smallest root-cause fixes without rebuilding working subsystems.
