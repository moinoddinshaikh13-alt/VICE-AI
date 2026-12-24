# Phase 4 — Capability Awareness and Action Outcome Contract

**Date:** 24 December 2026  
**Branch:** `vice-reset`  
**Source implementation SHA:** `671e88d9a08037358c1b1da61f5b17f7ada5f481`  
**Documentation checkpoint HEAD before this milestone:** `b1ba353fdc7b09286258446ebcf1014eda701795`  
**Status:** Fast validation passed; comprehensive validation pending; physical HP Victus acceptance remains open.

## Implementation

- Added exhaustive structured capability contracts in `vice/capability_contract.py`, tied to `CAPABILITY_REGISTRY`. Missing metadata for a newly registered capability fails closed.
- Added evidence-driven capability state resolution: supported, available, degraded, permission-required, temporarily unavailable and unsupported.
- Included dependencies, prerequisites, interface exposure, implementation status, permission requirements and verification methods in the runtime capability context.
- Added immutable canonical action outcome types: `VERIFIED_SUCCESS`, `PENDING_APPROVAL`, `FAILED`, `NOT_SUPPORTED`, `UNVERIFIED`.
- Preserved separation between request classification, policy authorization and verified execution.
- Preserved legacy `RequestOutcome` two-item tuple unpacking and `ActionExecutionResult` string compatibility.
- Added UI status messages for all five lifecycle outcomes. Verification errors remain unverified and cannot be upgraded to success.
- No changes to the model defaults, BYOK routing, production wake-word engine, or audio capture path.

## Fast validation evidence

- Fast Validation #1177 initially failed one new contract assertion because the deferred integrations descriptor had no dependency. That metadata defect was fixed.
- Fast Validation #1178 passed on exact source SHA `671e88d9a08037358c1b1da61f5b17f7ada5f481`: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51619337129
- Full Python regression suite: 2,107 tests expected after the added Phase 4 tests; confirm exact runner count from the completed job log.
- Sherpa real-model acoustic smoke: passed.
- Comprehensive validation: pending this milestone commit.

## Changed implementation and tests

- `vice/action_outcome.py`
- `vice/capability_contract.py`
- `vice/agent.py`
- `vice/request_outcome.py`
- `vice/capabilities.py`
- `vice/supplied_ui/main_window.py`
- `tests/test_action_outcome.py`
- `tests/test_capability_contract.py`
- `tests/test_phase4_outcome_integration.py`
- `tests/test_capabilities.py`

## Device acceptance still required

On the HP Victus, verify real capability answers against actual interface exposure and live worker/service state; unavailable dependencies; emergency stop and approval boundaries; denied, timed-out and partial actions; accepted-but-unverified actions; and verified app/file postconditions. Hosted CI is not physical acceptance.

## Exit status

Phase 4 must not be marked fully accepted/closed until comprehensive CI passes and the target-device acceptance record is complete.