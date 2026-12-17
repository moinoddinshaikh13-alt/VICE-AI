# Category 04 — Capability Awareness and Runtime Truth

**Status:** RECORDED / AUDIT REQUIRED  
**Priority range:** P0–P1  
**Problem IDs:** CAP-001…CAP-008

## Desired experience

VICE should know what the installed application actually supports, what this interface exposes, what is connected, what is ready right now, what policy permits, and what action has been verified. These are different states and must never be conflated.

## CAP-001 — Accurate Ollama connection and model inventory
**Priority:** P0 · **Status:** CONFIRMED DEFECT

**Current finding:** `OllamaManager.discover_models()` can add the configured active model to the returned model list even when Ollama did not report it as installed. Connection status may then be derived from a non-empty list.

**Expected:** Separate server reachable, actual installed models, configured model, loaded model, selected model and inference-ready state. Never fabricate installed inventory.

**Acceptance:** Offline server, empty inventory, missing configured model, model present but unloaded and successful inference are distinct tested states.

## CAP-002 — Capability versus readiness versus permission
**Priority:** P0 · **Status:** RECORDED

**Expected:** Report separately:
- implemented in the product;
- exposed in the current interface;
- connected/configured;
- ready/healthy now;
- permitted by policy;
- completed and verified for this request.

**Acceptance:** Capability matrix tests prevent statements such as “I can do it now” when the service is unavailable or not connected.

## CAP-003 — Capability answers should be natural and scoped
**Priority:** P1 · **Status:** RECORDED

**Problem:** Deterministic capability facts are useful, but regex detection and raw runtime-fact output can feel unnatural or incomplete.

**Expected:** Answer the user's exact question using authoritative facts, in concise natural language. Explain limitations only when relevant.

**Acceptance:** Common English/Hinglish capability questions return relevant answers, not an indiscriminate diagnostics dump.

## CAP-004 — One consistent source of truth
**Priority:** P0 · **Status:** RECORDED

**Problem:** System prompt, runtime facts, UI, help text, mode descriptions and action handlers can disagree.

**Expected:** Central structured capability registry or equivalent source, with per-interface availability and runtime readiness. No duplicated hardcoded claims.

**Acceptance:** Automated consistency tests compare registry, runtime facts, user-facing help and actual dispatch.

## CAP-005 — Graceful unavailable-feature handling
**Priority:** P1 · **Status:** RECORDED

**Expected:** Explain exactly what is unavailable, whether it is unsupported, unconfigured, disconnected, disabled or temporarily unhealthy, and provide the next valid step. Do not claim permanent inability if a feature merely needs configuration.

**Acceptance:** Each unavailable state maps to a distinct accurate message and recovery path.

## CAP-006 — Connected services and integrations must be truthful
**Priority:** P0 · **Status:** RECORDED

**Expected:** Do not claim access to phone notifications, contacts, calling, SMS, email, cloud accounts or external services unless a real integration is connected and authorized. Clearly distinguish local Windows control from external account access.

**Acceptance:** Capability tests for absent/present connector states; no invented data or access.

## CAP-007 — Model identity and routing transparency
**Priority:** P1 · **Status:** RECORDED

**Expected:** Report actual selected/installed model and actual Quick/Auto/Think routing. Do not state a model is loaded or used unless confirmed by runtime evidence.

**Acceptance:** Runtime route and displayed model state agree in all modes.

## CAP-008 — Runtime state freshness
**Priority:** P1 · **Status:** RECORDED

**Expected:** Capability facts should be refreshed or timestamped where state can change (microphone, model, scheduler, browser, emergency stop). Unknown is safer than stale certainty.

**Acceptance:** State changes invalidate stale status and UI facts.
