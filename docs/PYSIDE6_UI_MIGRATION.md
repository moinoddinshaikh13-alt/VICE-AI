# PySide6 desktop UI migration

## Decision

PySide6 is the desktop presentation layer for VICE. Electron is not part of this migration. The Python backend remains authoritative: Ollama, SQLite, voice/ASR, wake-word, PolicyBroker, Windows controls, scheduler, browser workflows, notifications, diagnostics and Android pairing are not being rewritten.

## Safety and compatibility rules

- Work only on `feature/pyside6-desktop-ui`; do not merge to `main` without explicit approval.
- Keep the current Tkinter application available as a rollback path until PySide6 reaches feature parity and passes target-device acceptance.
- Do not initialize two competing VICE runtimes or open two independent database-maintenance flows.
- UI work must call existing service APIs. Never reimplement permission checks or bypass PolicyBroker.
- All blocking model, audio, discovery and system operations must run off the Qt GUI thread and report results through Qt signals.
- A control must either invoke a real backend operation or be visibly unavailable; no simulated success.
- Preserve config format, database schema, conversation history, local model selection, voice models and existing user data.

## Implemented first slice

- Optional PySide6 desktop dependency in `desktop-requirements.txt`.
- New `vice/pyside6_app.py` presentation module.
- Single collapsible sidebar and focused workspace shell, with a separate Chats panel, local model selector, Auto/Quick/Think selection, streamed local Ollama chat, and the existing SQLite conversation store.
- Live 2×2 CPU/RAM/GPU/network monitor cards, an activity-aware neural orb, a push-to-talk composer control, and a four-stage WAKE/STT/OLLAMA/TTS status indicator.
- Qt worker-pool execution for model generation so streaming does not freeze the UI.
- Initial offscreen contract tests in `tests/test_pyside6_ui.py`.
- Natural-language action routing from chat through the existing `NaturalLanguageTaskPlanner`; ordinary questions bypass the action classifier.
- Deterministic installed-app resolution for explicit single-app launches, followed by the existing `PolicyBroker` proposal/one-use approval and `execute_approved` backend.
- Policy-controlled filesystem actions (search/read/summarize/copy/move/create-folder/rename/Recycle Bin), approved desktop text/shortcut actions, and safe public URL open/read operations.
- Per-step approvals for multi-step plans, durable task-run/step history, bounded failure handling, and no continuation after a rejected, failed or unverified step.
- Local document summarization with source-anchor validation; document contents are not copied into task-step summaries.
- Deterministic capability answers from live microphone, wake-word, file-root and Emergency Stop state; capability questions fail closed if runtime facts cannot be read.
- Natural-language GFG schedule requests with timezone-aware parsing and explicit confirmation before saving.
- GFG Classes controls for WakeToRun, separate automatic-attendance and lecture-audio consent, VICE-only persistent sign-in preparation, manual sign-in verification, exact-class preparation and browser-profile release.
- GFG browser actions run through a dedicated single-thread executor so the Playwright session stays thread-owned; shutdown closes the session and releases its profile.
- GFG automation retains the existing engine's safeguards: denied camera/microphone/screen-capture permissions, exact class matching, one Join attempt, independent joined-state verification, separate audio/provider opt-in, timestamped notes/PDF, bounded recovery and cleanup.
- Regression tests cover action routing, direct app launch policy, mutation approval, capability reporting, natural GFG scheduling and stopping after unverified actions.
- A target-Windows GFG acceptance checklist is maintained in `docs/PYSIDE6_GFG_ACCEPTANCE.md`; mocked tests and CI do not replace real WakeToRun, browser, WASAPI, ASR and PDF validation.

## Current UI controls and safeguards

- **Unload VRAM** confirms before acting, runs off the Qt GUI thread, requests `keep_alive=0`, and checks Ollama `/api/ps` before reporting success. It refuses to unload during active generation.
- The Chats dialog owns the single New conversation control; it is not duplicated in the sidebar.
- The orb remains static while idle and animates during active work, wake listening, push-to-talk capture or TTS speech.
- Existing backend capabilities remain connected through their current screens, Settings and the natural-language planner. PC-changing actions continue through PolicyBroker approval.

## Remaining migration slices

1. Extract an application/service runtime from the Tkinter-bound `ViceApp` lifecycle without changing backend semantics.
2. Complete target-device acceptance for voice controls, wake-word state, TTS, dictation and Core Audio device selection; fix any hardware-specific failures found during that validation.
3. Extend the current planner/PolicyBroker integration to remaining desktop controls and close the feature-parity gaps (including browser-session workflows and verified window controls).
4. Finish the GFG end-to-end acceptance path on Windows: WakeToRun behavior, persistent-profile release/reopen, real GFG selectors, joined-state evidence, loopback device selection, ASR streaming, notes/PDF output and bounded recovery. Then complete interactive browser workflows, reminders and saved-workflow parity.
5. Close remaining feature-parity gaps for diagnostics, privacy/security settings, backups, memory, notifications and Android pairing; retain the existing live system-monitor cards and Activity view.
6. Add responsive layouts, keyboard accessibility, empty/loading/error states, polished rich-text rendering and persisted UI preferences.
7. Add Windows CI smoke coverage, clean-install packaging, target HP Victus acceptance and feature-parity regression checks.
8. Switch the default launcher only after parity and acceptance; retain a documented rollback route during the release candidate.

The current slice is not feature parity and must not be presented as a complete VICE UI. The legacy Tkinter entry point remains the default until the later cutover gate is satisfied.
