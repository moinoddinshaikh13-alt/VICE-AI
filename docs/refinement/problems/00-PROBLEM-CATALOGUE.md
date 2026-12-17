# VICE AI — Complete Refinement Problem Catalogue

**Branch:** `feature/vice-complete-refinement`  
**Purpose:** One source of truth for every problem, expected behaviour, verification and completion status.  
**Current phase:** Requirements capture and audit.  
**Implementation approval:** Not yet granted. Do not change application code based only on this catalogue.

## How to use this catalogue

Each category has a dedicated file. Problems use stable IDs (`CONV`, `INTENT`, `CTX`, etc.) so they can be referenced in commits, tests and review notes.

### Status definitions

- **RECORDED** — requirement/problem captured; not yet fully investigated.
- **AUDITING** — root cause and existing behaviour are being traced.
- **IN PROGRESS** — approved implementation is underway.
- **BLOCKED** — cannot proceed safely until a dependency or decision is resolved.
- **COMPLETED** — implementation, focused tests, regression tests and required verification all pass. Hardware-only acceptance is separately recorded.
- **WONTFIX** — explicitly rejected with rationale and user agreement.

A problem is not complete merely because code was edited, a test was added, or CI passed an unrelated workflow.

## Category index

| File | Category | IDs |
|---|---|---|
| [01 Conversational intelligence](01-conversational-intelligence.md) | Natural, human-like conversation and response quality | CONV-001… |
| [02 Language and intent](02-language-and-intent.md) | Spelling, ASR noise, Hinglish, intent and entity recognition | LANG-001… |
| [03 Context and memory](03-context-and-memory.md) | Multi-turn context, references, memory and clarification state | CTX-001… |
| [04 Capability awareness](04-capability-awareness.md) | Knowing what VICE can do, interface availability and live readiness | CAP-001… |
| [05 Action planning and safety](05-action-planning-and-safety.md) | Planning, approvals, execution, verification and truthful outcomes | ACT-001… |
| [06 Windows and desktop control](06-windows-desktop-control.md) | Applications, windows, files, media, system and wireless controls | DESK-001… |
| [07 Voice and audio](07-voice-and-audio.md) | Wake word, microphone, ASR, TTS, interruptions and device recovery | VOICE-001… |
| [08 Modes and workflows](08-modes-and-workflows.md) | Standard, Gaming, Work, Study, Coding and Relax orchestration | MODE-001… |
| [09 UI and notifications](09-ui-and-notifications.md) | Supplied PySide6 UI, chat, Orb, notifications and interaction lifecycle | UI-001… |
| [10 Reliability, privacy and release](10-reliability-privacy-release.md) | Threads, shutdown, security, persistence, packaging and release validation | REL-001… |
| [11 Self-interface control](11-self-interface-control.md) | VICE operating its own panels, settings, chats, modes, Orb and voice controls | SELF-001… |

## Global requirements (apply to every category)

1. Preserve the existing project architecture and canonical supplied PySide6 UI. Do not rebuild VICE from scratch.
2. Normal launch remains `launch_vice.py` → `vice.supplied_ui.main` → `ViceMainWindow`.
3. Read complete relevant files and inspect all callers before editing. Understand the current behaviour and tests first.
4. Fix root causes; do not hide symptoms with generic prompts, canned responses or duplicate services.
5. Chat and Voice should share the same intent, context, capability and action semantics wherever appropriate.
6. Natural-language interpretation must never grant execution authority. Deterministic policy, provenance, risk checks and one-use approvals remain authoritative.
7. Never claim an action, observation, connection, notification, playback or external interaction occurred unless the relevant capability performed it and the result was verified.
8. Preserve user privacy defaults, local-first design, configured data boundaries and existing user data. No silent model downloads, replacements or large disk consumption.
9. Ask a concise clarification when essential information is missing or ambiguous. Do not guess sensitive or consequential targets.
10. Do not ask unnecessary follow-up questions after every response. Offer one only when it is genuinely useful.
11. Keep a single coherent conversation history. Do not create separate personalities/assistants per mode.
12. Record source branch, commit SHA, changed files, focused tests, regression results, CI run and hardware acceptance separately.
13. A passing CI run is not proof of physical Windows audio, GPU, display, application or device behaviour.
14. Preserve existing working functionality and avoid unrelated refactoring.

## Priority definitions

- **P0:** Trust, false claims, core action correctness, or severe regressions.
- **P1:** Core assistant usability and major feature reliability.
- **P2:** Important feature completeness and workflow quality.
- **P3:** Polish, convenience and optional enhancements.

## Current known confirmed findings

These were identified in the initial source audit and need to remain visible until fixed and verified:

- **ACT/DESK P0:** Think OFF can still route to reasoning because the UI maps the unchecked state to Auto.
- **CAP P0:** Ollama model discovery can add the configured model to the returned list even when it is not actually installed; connection/readiness can therefore be misreported.
- **MODE/DESK P0:** Gaming Mode may report launch success and close VICE after a ShellExecute handoff even though the game window was not verified.
- **CONV/INTENT P1:** The task planner's unsupported result can be returned as a generic failure instead of returning to conversational handling or asking a useful clarification.
- **CTX P1:** Follow-up reference resolution exists for selected app/window/file pronouns but is not general multi-turn reference understanding.
- **LANG P1:** Bounded leading-verb typo correction and selected Hinglish patterns exist, but not general spelling/ASR-noise understanding.
- **CAP P1:** Capability facts are grounded but detection and presentation are partly regex-driven and can feel like raw diagnostics rather than natural answers.
- **MODE P1:** Work split-screen is explicitly unavailable; Coding and Relax modes are incomplete; several modes select labels/settings rather than orchestrating the promised environment.
- **UI P1:** No general optional natural follow-up mechanism after verified actions was found in the inspected UI path.

## Completion gate

A problem may be marked COMPLETED only after:
- root cause and scope are documented;
- all relevant source files/callers are inspected;
- implementation is reviewed for safety and compatibility;
- focused tests pass;
- related subsystem and full regression tests pass;
- Windows CI and packaging checks pass where applicable;
- source/branch/commit and test evidence are recorded;
- physical-device checks are marked separately as passed, failed, not run or not applicable.

See the category files for problem-level acceptance criteria.

## Latest previous-test additions (2026-12-18)

The 17 December 2026 test observations are consolidated in [the previous-test findings report](../test-reports/2026-12-17-previous-test-findings.md). The catalogue at that checkpoint contained **117 recorded problem entries**. The subsequent application-discovery clarification added DESK-015, bringing the current count to **118**. Newly added IDs across both updates: CONV-009, LANG-011, CTX-011, DESK-012…015, VOICE-010, UI-010…011, REL-012 and MODE-011. UI-006 was expanded for conversational notification-history retrieval.

All new items remain RECORDED / AUDIT REQUIRED. This update captures requirements and acceptance criteria only; it does not authorize implementation.

## Application discovery scope clarification (2026-12-18)

The named applications in the previous-test report are illustrative examples only. The user reports many additional installed applications are not recognized, and many capabilities have not yet been tested individually. Do not hardcode per-product fixes as the primary approach.

- **DESK-013** now requires general inventory-driven application matching, alias normalization, target-type classification, canonical identity and evidence-based deduplication.
- **DESK-015** requires comprehensive installed-application discovery across supported Windows installation sources, broad coverage measurement and unseen-application tests.
- Named apps remain regression fixtures only. Any small alias/override layer must be data-driven and justified by a demonstrated metadata gap.

The catalogue now contains **118 recorded problem entries**. This is still a partial test-derived inventory, not a claim that every VICE problem has been discovered.
