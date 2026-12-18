# Category 05 — Action Planning, Execution and Safety

**Status:** RECORDED / AUDIT REQUIRED  
**Priority range:** P0–P1  
**Problem IDs:** ACT-001…ACT-010

## Desired experience

VICE should understand a task, create a safe and accurate plan, execute only the requested steps, use risk-based approval, verify the result and explain the outcome naturally. Natural language must not bypass deterministic policy.

## ACT-001 — Unsupported planner result must not end useful conversation
**Priority:** P0 · **Status:** PARTIALLY IMPLEMENTED / CI-VALIDATED

**Current finding:** A planner result of `unsupported` is converted to a generic action failure in the backend.

**Expected:** Re-enter conversational handling when safe. Explain a genuine unsupported capability, or ask for a missing detail when the request may be supported. Do not retry indefinitely or invent an action.

**Acceptance:** Supported-but-vague requests clarify; truly unsupported requests receive specific explanations; no action is executed without a validated plan.

**Implementation update (2026-12-18):** When the planner returns `unsupported`, the shared request router now falls through to normal conversation instead of returning a generic action failure. This allows VICE to explain a genuine limitation or ask for missing details using the ordinary response policy. No action proposal is created by this fallback. Regression coverage verifies that the original request reaches conversational response and `prepare_task_plan` is not called. Commit: `5701581ca2c1a904af775375a1b0f31f1d9077fc` (test syntax correction: `a05b8ca7d393fd18bce4f9340c0e6b9000fb4af4`). Exact-SHA validation: run #1906 passed all 12 jobs; all Linux/Windows regression matrices reported 1,339 tests, dependency audits/SBOM and Windows clean-install/Phase 1 package smoke passed. This is a partial implementation: model-quality acceptance for accurate explanations/clarification remains pending.

## ACT-002 — Structured intent outcomes
**Priority:** P1 · **Status:** RECORDED

**Expected:** Distinguish chat, answer, action plan, clarification, unsupported capability, policy blocked, unavailable service, cancellation and error. Avoid overloading one generic failure type.

**Acceptance:** Every outcome has a typed schema and deterministic UI handling.

## ACT-003 — Risk-based approval
**Priority:** P0 · **Status:** IMPLEMENTED / CI-VALIDATED; physical HP Victus acceptance pending

**Expected:** Routine, explicitly requested and target-verified local operations—including app open/close, window minimize/maximize/restore/focus, normal browser navigation, safe bounded file operations and routine reversible controls—must not trigger redundant confirmation. Sensitive, destructive, privacy/security-impacting, privileged, externally consequential and ambiguous actions remain gated. Emergency Stop always overrides.

**Acceptance:** Permission matrix and provenance tests for direct, inferred, ambiguous, compound and corrected requests.

**Implementation update (2026-12-19):** The accepted sensitive-only policy is implemented in the shared permission policy and supplied UI. Explicit ordinary window close is direct; an unsaved-work dialog remains owned by the application. Unknown/missing verbs, mismatched targets and inferred actions do not inherit authorization. Sensitive steps in mixed plans are approved individually. Exact regression and clean-install evidence is recorded in the tracker approval-boundary closeout (Run #1979 and later exact-HEAD regression runs). Do not reinstate the earlier narrow rule that required confirmation for every close.

## ACT-004 — Exact user-intent provenance
**Priority:** P0 · **Status:** RECORDED

**Expected:** The action target and operation must be grounded in the current user request or a clarified target. Model-generated suggestions, summaries and assistant follow-up questions are never permission.

**Acceptance:** Prompt injection, quoted instructions, prior turns and generated follow-up tests cannot create authority.

## ACT-005 — Plan ordering and partial failure
**Priority:** P1 · **Status:** RECORDED

**Expected:** Preserve requested order and dependencies. Report completed, failed, skipped and unattempted steps accurately. Do not claim the entire plan succeeded if one step failed.

**Acceptance:** Multi-step tests cover failure at every step and safe recovery.

## ACT-006 — Verify action postconditions
**Priority:** P0 · **Status:** PARTIALLY IMPLEMENTED / CI-VALIDATED; other operation families pending

**Expected:** Define a verification condition for each operation (window identity, file existence/content, browser state, process/game window, setting value, etc.). Distinguish requested, proposed, approved, dispatched, accepted, verified and failed.

**Acceptance:** Fault injection for launch handoff, stale HWND, timeout and partial completion never produces false success.

**Implementation update (2026-12-18):** Application launches now return a string-compatible structured outcome with completed_verified or accepted_unverified status. The supplied UI fails closed when the result is unverified; Gaming Mode does not proceed to its close/minimize transition, and multi-step plans record an uncertain checkpoint and stop later steps. This is a partial implementation of ACT-006 only; verification contracts for other operation types and physical Windows acceptance remain open. Commit: 40ec5843e1c32ca5b5973fe61f8013f1810f1c04. Its Linux/Windows regression matrices passed in run #1902; the clean-install package smoke was still running at this documentation checkpoint.

## ACT-007 — Action result language must reflect evidence
**Priority:** P0 · **Status:** PARTIALLY IMPLEMENTED / CI-VALIDATED; other operation families pending

**Expected:** “Opened” only after verified window; “request sent” only after send API confirms; “saved” only after persistence confirms. Use “started but not verified” where appropriate.

**Implementation update (2026-12-18):** Direct application launch now reports an attempted-but-unverified outcome rather than unconditional success when Windows accepts a handoff but no matching application window is confirmed. Gaming Mode receives the same verified/unverified result. This does not yet establish truthful outcomes for every action family.

**Acceptance:** Typed result-to-message mapping tested for every operation class.

## ACT-008 — Cancellation and emergency stop consistency
**Priority:** P0 · **Status:** PARTIALLY IMPLEMENTED / CI-VALIDATED; broader voice/device acceptance pending

**Expected:** Stop model generation, voice capture, queued actions and pending proposals according to the documented scope; reject late results; never resume a cancelled action automatically.

**Acceptance:** Race-condition tests for stop during planning, approval, execution and streaming.

**Implementation update (2026-12-19):** Structured planner cancellation/active-response closure and pre-proposal cancellation checks are present; generic post-side-effect exceptions now persist as uncertain; uncertain state remains untrusted follow-up context and is never automatically replayed. Focused regressions cover these paths. Remaining acceptance includes full voice capture/ASR/TTS interruption, hardware endpoint changes and broader approval/execution races.

## ACT-009 — Errors should be actionable, not robotic
**Priority:** P1 · **Status:** RECORDED

**Expected:** Explain what failed, whether anything changed, and the next safe step. Hide raw tracebacks from ordinary chat while preserving diagnostic logs.

**Acceptance:** Failure taxonomy tests produce clear messages and truthful state.

## ACT-010 — Keep model output untrusted
**Priority:** P0 · **Status:** RECORDED

**Expected:** Model can interpret and explain but cannot grant permission, synthesize shell commands, alter policy or invent tool results. Keep allowlists, path constraints, URL validation, one-use proposals and approval provenance.

**Acceptance:** Adversarial model output cannot execute arbitrary operations or bypass policy.
