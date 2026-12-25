# Category 04 — Capability Awareness and Runtime Truth

**Status:** SOURCE IMPLEMENTED — PHASE 4 FAST CI #1178 PASSED; COMPREHENSIVE CI AND HP VICTUS ACCEPTANCE PENDING  
**Priority range:** P0–P1  
**Problem IDs:** CAP-001…CAP-008

## Desired experience

VICE should know what the installed application actually supports, what this interface exposes, what is connected, what is ready right now, what policy permits, and what action has been verified. These are different states and must never be conflated.

## CAP-001 — Accurate Ollama connection and model inventory
**Priority:** P0 · **Status:** IMPLEMENTED / CI-VALIDATED; real Ollama runtime acceptance pending

**Current finding:** The previous defect could add the configured active model to the installed list even when Ollama did not report it. The current implementation no longer does this.

**Expected:** Separate server reachable, actual installed models, configured model, loaded model, selected model and inference-ready state. Never fabricate installed inventory.

**Acceptance:** Offline server, empty inventory, missing configured model, model present but unloaded and successful inference are distinct tested states.

**Implementation update (2026-12-19):** `OllamaClient.model_inventory()` distinguishes reachable-empty from unreachable and only returns names reported by the server. `OllamaManager.discover_model_state()` keeps installed, configured, loaded and inference-readiness states separate; discovery does not load or pull models or claim inference readiness. Regression coverage: `tests/test_ollama_model_inventory.py`. The full Python 3.11–3.14 Linux/Windows matrix passed in Run #2077. Real Ollama service/model runtime acceptance remains a separate local-PC check.

## CAP-002 — Capability versus readiness versus permission
**Priority:** P0 · **Status:** IMPLEMENTED / FAST CI-VALIDATED; full matrix and hardware acceptance pending

**Expected:** Report separately:
- implemented in the product;
- exposed in the current interface;
- connected/configured;
- ready/healthy now;
- permitted by policy;
- completed and verified for this request.

**Acceptance:** Capability matrix tests prevent statements such as “I can do it now” when the service is unavailable or not connected.

## CAP-003 — Capability answers should be natural and scoped
**Priority:** P1 · **Status:** IMPLEMENTED / FAST CI-VALIDATED; full matrix and hardware acceptance pending

**Problem:** Deterministic capability facts are useful, but regex detection and raw runtime-fact output can feel unnatural or incomplete.

**Expected:** Answer the user's exact question using authoritative facts, in concise natural language. Explain limitations only when relevant.

**Acceptance:** Common English/Hinglish capability questions return relevant answers, not an indiscriminate diagnostics dump.

## CAP-004 — One consistent source of truth
**Priority:** P0 · **Status:** IMPLEMENTED / FAST CI-VALIDATED; full matrix and hardware acceptance pending

**Problem:** System prompt, runtime facts, UI, help text, mode descriptions and action handlers can disagree.

**Expected:** Central structured capability registry or equivalent source, with per-interface availability and runtime readiness. No duplicated hardcoded claims.

**Acceptance:** Automated consistency tests compare registry, runtime facts, user-facing help and actual dispatch.

## CAP-005 — Graceful unavailable-feature handling
**Priority:** P1 · **Status:** IMPLEMENTED / FAST CI-VALIDATED; full matrix and hardware acceptance pending

**Expected:** Explain exactly what is unavailable, whether it is unsupported, unconfigured, disconnected, disabled or temporarily unhealthy, and provide the next valid step. Do not claim permanent inability if a feature merely needs configuration.

**Acceptance:** Each unavailable state maps to a distinct accurate message and recovery path.

## CAP-006 — Connected services and integrations must be truthful
**Priority:** P0 · **Status:** IMPLEMENTED / FAST CI-VALIDATED; full matrix and hardware acceptance pending

**Expected:** Do not claim access to phone notifications, contacts, calling, SMS, email, cloud accounts or external services unless a real integration is connected and authorized. Clearly distinguish local Windows control from external account access.

**Acceptance:** Capability tests for absent/present connector states; no invented data or access.

## CAP-007 — Model identity and routing transparency
**Priority:** P1 · **Status:** IMPLEMENTED / FAST CI-VALIDATED; full matrix and hardware acceptance pending

**Expected:** Report actual selected/installed model and actual Quick/Auto/Think routing. Do not state a model is loaded or used unless confirmed by runtime evidence.

**Acceptance:** Runtime route and displayed model state agree in all modes.

## CAP-008 — Runtime state freshness
**Priority:** P1 · **Status:** IMPLEMENTED / FAST CI-VALIDATED; full matrix and hardware acceptance pending

**Expected:** Capability facts should be refreshed or timestamped where state can change (microphone, model, scheduler, browser, emergency stop). Unknown is safer than stale certainty.

**Acceptance:** State changes invalidate stale status and UI facts.


## Validation closeout — 2026-12-19

- Category implementation commit: 6a36942fe1c1d2a5b93bc6ca4517fd729fe66f01.
- Fast workflow validation: Run #4 passed on workflow/source tree SHA 6e0d8bf1a1d4937dcbe12d22eaa80b0c9af4adf1; 222 focused tests passed in 0.952 seconds after dependencies were installed.
- Run #4: https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50400793635
- This closes Category 04 for source implementation and fast-CI validation. Comprehensive multi-platform CI and physical HP Victus acceptance remain separate release/operational gates; no model download, inference benchmark or hardware test was performed.


## Cross-category fast-suite regression — 2026-12-19

The expanded fast suite exposed that a broad capability answer could omit the current Emergency Stop state. The concise capability summary now surfaces the authoritative stop-state fact without dumping the full runtime diagnostic block. When active, it explicitly says new approved actions are blocked until resumed; when inactive, it reports that state. Targeted capability answers also include the same global action-state summary. The integration test now asserts this user-relevant state and rejects raw runtime-fact dumps. This is a narrow Category 04 follow-up discovered while validating Category 05; exact fast CI is pending.


## Category 04 follow-up validation (2026-12-19)

The live Emergency Stop state is now overlaid from the broker's authoritative policy state before capability answers are generated, so stale or incomplete runtime snapshots cannot hide an active stop. Fast workflow Run #14 passed 330 tests on exact HEAD `028777abab425d98c2adfad6a4f616e3314de9df`; Run #15 passed 332 tests on descendant HEAD `7ab322ffff5bc64fa2cf325d9011b652b71d3a64`. The additional regression confirms a stale `not active` snapshot is overridden by the live active policy state. Physical HP Victus acceptance remains separate.


## Phase 4 reset-branch contract integration — 2026-12-24

The reset branch now has an exhaustive structured capability contract in `vice/capability_contract.py`, with implementation status, exposed interfaces, dependencies, prerequisites, permission requirement and verification method. Evidence-driven resolution distinguishes supported, available, degraded, permission-required, temporarily unavailable and unsupported; absent evidence never becomes an availability claim. Deferred integrations are explicitly unsupported.

The five canonical action lifecycle states are implemented in `vice/action_outcome.py`. Request classification remains separate from execution status, and existing tuple/string compatibility is preserved. The supplied UI displays lifecycle states, and a postcondition verification exception remains `UNVERIFIED` rather than being promoted to success.

Fast Validation #1178 passed on `671e88d9a08037358c1b1da61f5b17f7ada5f481`, including the full Python regression suite and Sherpa real-model acoustic smoke. Comprehensive CI and interactive HP Victus acceptance remain separate required gates. See `docs/PHASE4_CAPABILITY_ACTION_OUTCOME_CONTRACT.md`.
