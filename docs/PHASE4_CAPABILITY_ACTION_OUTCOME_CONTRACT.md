# Phase 4 — Capability Awareness and Action Outcome Contract

**Branch:** `vice-reset`  
**Scope:** Phase 4 of `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md`  
**Status:** IMPLEMENTATION + FAST + COMPREHENSIVE CI COMPLETE; HP VICTUS ACCEPTANCE REMAINS OPEN.

## 1. Contract boundaries

VICE now separates four concepts that must not be conflated:

1. **Product capability:** what the application implements, defined by `vice.capabilities.CAPABILITY_REGISTRY`.
2. **Exposure and prerequisites:** which interface exposes the feature and what dependencies/prerequisites it requires, defined by `vice.capability_contract`.
3. **Policy authorization:** whether the current request is allowed or needs approval, decided only by the existing policy/action broker.
4. **Action completion:** whether the operation's postcondition was independently verified, represented by `vice.action_outcome.ActionOutcomeStatus`.

The language model can explain a result. It cannot grant permission, change the policy decision, or upgrade an unverified operation to success.

## 2. Structured capability metadata

`capability_contracts()` is exhaustive against the canonical capability registry. Each capability has:
- implementation status;
- exposed interfaces;
- runtime dependencies;
- prerequisites;
- permission requirement;
- verification method.

Adding a capability without adding its metadata fails closed with a contract mismatch. Deferred integrations are reported as unsupported, not as available. `resolve_capability_state()` accepts explicit live dependency/prerequisite evidence and resolves to one of:
- `supported`: implemented, but current readiness evidence is incomplete;
- `available`: every declared dependency and prerequisite is confirmed healthy;
- `degraded`: partial health evidence shows a mixture of healthy and unavailable requirements;
- `permission_required`: readiness is established but policy requires authorization;
- `temporarily_unavailable`: a required dependency or prerequisite is unavailable;
- `unsupported`: unknown, deferred, or not exposed in the requested interface.

Missing evidence never becomes an availability claim. These states are descriptive; they do not authorize actions.

The supplied runtime capability prompt includes this metadata while explicitly stating that requirements are not live health or authorization. Existing per-request runtime facts continue to provide actual microphone, worker, notification, model and Emergency Stop state.

## 3. Canonical action outcomes

`vice.action_outcome.ActionOutcomeStatus` defines the five lifecycle results:
- `VERIFIED_SUCCESS`: a postcondition was checked and confirmed;
- `PENDING_APPROVAL`: the action is prepared but the policy broker has not authorized execution;
- `FAILED`: the request/action failed, was blocked, cancelled or its required service was unavailable;
- `NOT_SUPPORTED`: the requested capability is not implemented/exposed;
- `UNVERIFIED`: an operation may have been accepted or a side effect may have occurred, but its postcondition is not confirmed.

`ActionOutcome` is immutable and carries bounded reason metadata. `ActionExecutionResult.outcome_status` maps only verified executor results to `VERIFIED_SUCCESS`; accepted-but-unverified results map to `UNVERIFIED`. A plain string or missing executor result cannot be promoted to verified success.

`RequestOutcome.action_status` maps request-flow classifications to lifecycle status without changing its legacy two-element tuple API. Conversational answers and ordinary chat have no action status. Existing broker policy remains the sole authority for approval and execution.

## 4. Safety and compatibility

- No action is executed by the model or by the outcome mapper.
- Existing PolicyBroker, Emergency Stop, proposal fingerprint and approval checks remain intact.
- Verified follow-up references are still persisted only after verified execution.
- Existing `ActionExecutionResult` string compatibility is preserved.
- Existing `RequestOutcome` two-value unpacking is preserved.
- No model defaults, cloud routing, API-key handling, wake-word engine or production audio path is changed.
- Missing or partial runtime evidence does not become a claim of readiness or success.

## 5. Regression coverage

New tests:
- `tests/test_action_outcome.py`: all five statuses, verified/unverified distinction, pending approval, failed/unsupported, immutability and bounded reason metadata.
- `tests/test_capability_contract.py`: exhaustive metadata, deferred/unknown capability handling, interface exposure, evidence requirements, permission gating, degraded and unavailable states.
- `tests/test_phase4_outcome_integration.py`: request classification mapping, tuple compatibility, executor mapping and refusal to promote plain strings to success.
- `tests/test_capabilities.py`: structured requirements appear in runtime facts without implying live readiness.

Existing regression suites remain required:
- `tests/test_capabilities.py`
- `tests/test_request_outcomes.py`
- `tests/test_verified_action_results.py`
- `tests/test_runtime_context.py`
- `tests/test_runtime_context_integration.py`
- all Python, Windows security, package and Android jobs in comprehensive CI.

## 6. Remaining acceptance

Hosted Fast and Comprehensive CI must pass on the final source tree. Physical HP Victus acceptance must separately confirm:
- capability answers reflect the actual live interface and service states;
- missing/stopped Ollama, browser, document, notification and microphone dependencies are not reported as ready;
- Emergency Stop and policy approval cannot be overridden by model wording;
- a denied, failed, timed-out or partial action is not described as successful;
- an accepted-but-unverified operation is explicitly described as unverified;
- successful file/app operations are reported complete only when their postconditions are verified.

Hosted CI is not a substitute for interactive target-device acceptance.


## Final hosted validation — 24 December 2026

- Fast Validation #1178 passed on source SHA `671e88d9a08037358c1b1da61f5b17f7ada5f481`: 2,106 tests, 19 expected skips, plus Sherpa real-model acoustic smoke. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51619337129
- Comprehensive Validation #2288 passed all 13/13 jobs on branch HEAD `154be137a5ec728a14fd33d3457f2ca039790122`, including Windows clean-install/package smoke. https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51619701074
- Automated implementation/validation exit criteria are met. Physical HP Victus checks in Section 6 remain mandatory before full phase acceptance/closure.
