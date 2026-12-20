# Category 11 — VICE Self-Interface Control and Internal Voice Operations

**Status:** SOURCE IMPLEMENTATION COMPLETE — TIER 1 FAST CI PASSED; Windows Tier 2/package and physical UI/voice acceptance remain separate  
**Priority range:** P0–P1  
**Problem IDs:** SELF-001…SELF-010

## Desired experience

VICE must be able to understand, navigate and operate its own canonical PySide6 interface through the same natural-language and voice experience it uses for supported computer tasks. The interface must not be a blind spot to the assistant. A user should be able to ask VICE to open its own panels, change its own settings, control its voice session, manage chats and modes, and perform other supported in-app operations without being told to click the controls manually.

This is a first-class self-operation capability, not permission to bypass application policy or to let the language model click arbitrary coordinates. Prefer explicit, typed internal UI commands and state-aware application APIs. UI actions must run on the correct Qt/UI thread, report their actual postconditions, and preserve the existing canonical interface and architecture.

## SELF-001 — No complete self-interface command surface
**Priority:** P0 · **Status:** SOURCE IMPLEMENTED — typed allowlisted command inventory, stable IDs and bounded parameter validation; Tier 1 validated; platform/device acceptance pending

**Problem:** VICE does not appear to have a complete, discoverable command surface for operating its own interface. A voice or chat request about VICE's own panels and controls may be treated as unsupported or as a generic conversation rather than an executable in-app operation.

**Example:** User: “VICE, open your settings.” Current undesirable outcome: VICE explains where Settings is or says it cannot do that, instead of opening the Settings view.

**Expected:** Expose a typed inventory of supported self-interface operations (navigation, panels, settings, chat controls, modes, voice controls and window state). Route natural-language and voice requests into that inventory. Never invent a control that does not exist.

**Audit areas:** `vice/supplied_ui/main_window.py`, `vice/supplied_ui/vice_backend.py`, `vice/capabilities.py`, UI navigation/components and request routing.

**Acceptance:** Every supported self-interface operation has a stable command ID, declared parameters, current-state query, execution method and observable postcondition. Unsupported operations receive a truthful explanation.

## SELF-002 — Internal navigation by voice or chat
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — typed workspace/panel navigation through canonical UI handlers; Tier 1 validated; platform/device acceptance pending

**Problem:** VICE may not reliably navigate its own pages, drawers, panels, tabs or sections from a natural-language request.

**Examples:** “Show my recent chats.” “Open notifications.” “Take me to voice settings.” “Go back to the home screen.”

**Expected:** Navigate to the exact existing view, preserve current chat and in-flight work where appropriate, and announce completion only after the target view is active.

**Acceptance:** Tests cover every implemented navigation destination, aliases, back navigation, already-open views, unknown destinations and navigation during streaming/approval.

## SELF-003 — Self-settings read and modification
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — validated Think, capture, response style, speech rate and auto-speak setting commands; Tier 1 validated; platform/device acceptance pending

**Problem:** VICE may not be able to inspect or change its own exposed settings through natural language, or may confuse a setting's requested value with its actual applied value.

**Examples:** “Turn Think mode off.” “Make your responses shorter.” “Change your voice.” “Enable wake-word listening.”

**Expected:** Read current settings and change only settings that are genuinely exposed and supported. Validate values, apply changes through the owning service, persist only where the existing settings design requires it, and verify the resulting state. Sensitive privacy/security settings retain their explicit confirmation requirements.

**Acceptance:** Read/write tests for each supported setting, invalid values, persistence/restart behaviour, rejected changes and truthful state reporting.

## SELF-004 — Voice-session self-control
**Priority:** P0 · **Status:** SOURCE IMPLEMENTED — shared voice lifecycle controls for capture, wake-word, speech and generation; asynchronous state remains owner-confirmed; Tier 1 validated; platform/device acceptance pending

**Problem:** Voice actions that control VICE's own listening, speaking and capture lifecycle may not be reliably available through VICE's own voice/chat command path.

**Examples:** “Start listening.” “Stop listening.” “Mute yourself.” “Stop speaking.” “Switch to push-to-talk.” “Tell me whether the microphone is active.”

**Expected:** Control the existing shared voice services rather than creating a second microphone stream. Distinguish wake-word, push-to-talk, active capture, transcription, generation, speech output and muted/stopped states. Stop/interrupt must remain immediately available and must not require approval.

**Audit areas:** `vice/supplied_ui/voice_engine.py`, `vice/voice.py`, `vice/wakeword.py`, `vice/core_audio.py`, voice worker lifecycle and UI signals.

**Acceptance:** State-machine tests plus Windows hardware tests for start/stop, mute, interruption, device removal/recovery and repeated commands.

## SELF-005 — Chat and conversation management from within VICE
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — conversation create/select/search/rename/delete routes; deletion retains native confirmation; Tier 1 validated; platform/device acceptance pending

**Problem:** VICE may not be able to manage its own chat workspace through natural-language requests.

**Examples:** “Start a new chat.” “Open the previous conversation.” “Rename this chat.” “Find the chat where we discussed Python.” “Delete this conversation.”

**Expected:** Support only operations actually exposed by the chat store/UI. Search and open the correct conversation; require confirmation for destructive deletion where appropriate. Preserve one coherent conversation history and prevent an action response from being inserted into the wrong chat.

**Acceptance:** Chat create/select/search/rename/delete tests, ambiguity handling, active-stream switching and persistence tests.

## SELF-006 — Mode and workspace control from inside VICE
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — existing shared mode coordinator route with supported-mode validation; Tier 1 validated; platform/device acceptance pending

**Problem:** VICE may not reliably activate and operate its own modes/workspaces from voice or chat.

**Examples:** “Switch to Gaming Mode.” “Activate Study Mode.” “Return to Standard Mode.” “Open the Coding workspace.”

**Expected:** Invoke the same mode coordinator used by the UI, not a separate voice-only implementation. Explain unavailable or partially implemented modes accurately. Verify the active mode and its side effects before reporting success.

**Acceptance:** Cross-check UI, chat and voice mode transitions; test rollback, repeated activation, unavailable mode and state persistence.

## SELF-007 — Own window and Orb controls
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — canonical window and Floating Orb control routes; Tier 1 validated; platform/device acceptance pending

**Problem:** VICE may not be able to control its own window lifecycle and floating Orb consistently through natural requests.

**Examples:** “Minimize VICE.” “Bring yourself back.” “Move your Orb to the bottom-right.” “Make the Orb smaller.” “Hide the main window but keep the Orb visible.”

**Expected:** Use the existing window/Orb APIs, preserve the approved movable/resizable Orb design, and distinguish hiding, minimizing, closing and exiting. Restore/focus actions should be reliable. These ordinary reversible UI operations must not trigger high-risk approval unnecessarily.

**Acceptance:** Minimize/restore/focus/hide/show/Orb position/size tests across multi-monitor and display-scaling configurations.

## SELF-008 — UI state awareness and postcondition verification
**Priority:** P0 · **Status:** SOURCE IMPLEMENTED — authoritative state queries and GUI-thread revalidation; async controls report requested state until owner confirmation; Tier 1 validated; platform/device acceptance pending

**Problem:** Even when VICE can issue an internal UI command, it may not know whether the requested panel, toggle, mode or setting actually changed. This can cause false success messages or contradictory status.

**Example:** User: “Turn voice activation off.” VICE says “Done” while the wake-word worker is still running.

**Expected:** Query authoritative state from the owning component, execute through a typed interface, then verify the postcondition. Distinguish requested, in-progress, applied, failed and unavailable states. Do not infer state from a button click or stale UI label.

**Acceptance:** Tests deliberately simulate failed, delayed and partial UI operations; the assistant response must match the actual service and UI state.

## SELF-009 — Shared voice/chat self-operation intent and context
**Priority:** P1 · **Status:** SOURCE IMPLEMENTED — shared broker command path for typed Chat and Voice, with verified context and policy boundaries; Tier 1 validated; platform/device acceptance pending

**Problem:** Self-interface commands may be understood differently depending on whether they arrive through typed chat, push-to-talk or wake-word voice. Follow-up references such as “open that,” “turn it back on,” or “go to the previous one” may lose their target.

**Expected:** Reuse the shared conversational orchestration, intent/entity resolution and verified action context for Chat and Voice. Resolve references only when unambiguous and current. Ask a concise clarification when necessary; never let conversational context bypass policy.

**Acceptance:** Equivalent typed/voice test suites for aliases, Hinglish, ASR errors, follow-ups, ambiguity, corrections and stale references.

## SELF-010 — Safe, non-coordinate-based internal UI action architecture
**Priority:** P0 · **Status:** SOURCE IMPLEMENTED — typed allowlisted actions, Qt GUI-thread execution, no coordinate-click path and Emergency Stop policy; Tier 1 validated; platform/device acceptance pending

**Problem:** Self-control must not depend on fragile screen-coordinate clicking, uncontrolled keyboard injection or unrestricted model-generated scripts. Such approaches can hit the wrong control after layout changes and can bypass ownership and thread-safety boundaries.

**Expected:** Prefer explicit Qt signals/slots, controller methods, stable action IDs and typed parameters. Execute UI mutations on the Qt main thread; use workers only for blocking service work and return through signals. Keep deterministic policy, permission checks and risk classification authoritative. Emergency stop and privacy controls must remain protected.

**Acceptance:** Architecture review confirms no arbitrary model-generated UI scripts or coordinate-only control path; tests verify thread affinity, cancellation, permission boundaries and layout-independent operation.

## Cross-category dependencies

- Category 01: natural conversation and response lifecycle.
- Category 02: spelling, Hinglish, ASR noise and intent recognition.
- Category 03: follow-up references and conversation context.
- Category 04: live capability awareness and truthful readiness.
- Category 05: typed proposals, risk policy, approvals and verified outcomes.
- Category 07: shared capture, wake-word, ASR, TTS and interruption lifecycle.
- Category 09: canonical PySide6 navigation, chat, settings, Orb and notifications.
- Category 10: Qt thread affinity, worker shutdown, privacy and reliability.

## Audit checklist before implementation

1. Inventory every visible button, toggle, navigation destination, dialog, menu, mode selector and voice control in the canonical supplied UI.
2. Map each control to its owning method/service, persisted setting (if any), authoritative state source and observable postcondition.
3. Trace typed-chat and voice request paths to determine which self-interface actions currently work, partially work or are unsupported.
4. Identify UI operations that can safely be invoked through existing methods/signals without synthetic clicks.
5. Identify actions requiring confirmation, especially destructive chat/data operations and privacy/security changes.
6. Test that VICE can control itself while streaming, speaking, listening, waiting for approval, minimized and restored.
7. Verify all UI mutations occur on the Qt main thread and all long-running work remains off the UI thread.

**Implementation boundary:** This file records requirements only. It does not authorize application-code changes. Mark an item COMPLETED only after its focused tests, regressions and applicable Windows hardware checks pass.


### Category 11 Tier 1 validation closeout — 2026-12-20

- Exact source/test HEAD: `b7827fb54d6c89c42169dcc8553bd402d7876c7f`.
- Fast validation Run #82: [#50593828257](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50593828257) — **passed**.
- Complete Python regression suite: **1,651 tests run, 1,651 passed, 14 skipped**; compileall passed.
- The exact-HEAD suite covers typed Chat/Voice self-interface routing, all declared command families, parameter validation, Emergency Stop policy, native delete confirmation contract, GUI-thread guard, no coordinate-click path, sanitized local chat search and lazy preview evaluation.
- Windows Tier 2/package validation and physical HP Victus UI/voice/display/Orb acceptance remain separate. Asynchronous microphone/wake-word operations report requested state until their owning lifecycle confirms completion.


### Status reconciliation — 2026-12-20

The source implementation and Tier 1 closeout above supersede the original RECORDED labels in this requirements catalogue. Fast Run #82 passed on exact source/test HEAD `b7827fb54d6c89c42169dcc8553bd402d7876c7f` (1,651 tests passed, 14 skipped; compileall passed): https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50593828257. This is source/fast-CI evidence. It does not certify Windows GUI-thread behavior on the HP Victus, microphone/wake-word lifecycle, voice-device recovery, display scaling or multi-monitor Orb behavior. Windows Tier 2/package validation remains separately tracked.
