# VICE AI — Complete Refinement Tracker

**Status:** Repository audit completed; refinement plan proposed; implementation changes are **NOT APPROVED / NOT STARTED**.  
**Scope:** Continue and refine the existing VICE AI project. This is not a rebuild.  
**Canonical desktop UI:** `vice/supplied_ui/main_window.py`  
**Canonical launcher:** `launch_vice.py`

## 1. Baseline and branch evidence

- Repository: `moinoddinshaikh13-alt/VICE-AI`
- Source branch: `vice-v1-latest-ui-upload`
- Source branch HEAD at audit: `fa592135329b3f630cceef2c537140ab28e1daf8`
- New refinement branch: `feature/vice-complete-refinement`
- New branch parent: `fa592135329b3f630cceef2c537140ab28e1daf8`
- New branch was verified to resolve to the exact same SHA immediately after creation.
- No source files, tests, configuration, manifests or existing trackers were changed during the audit.
- No changes were made to `main`; no PR was merged; PR #24 and its source branch remain untouched.
- The repository comparison reports the source branch is two commits behind `main`. No merge/rebase is authorized or performed.
- A local Git checkout is not attached to this session. Remote refs and files were inspected through GitHub; local working-tree status cannot be reported.
- Initial tracker creation commit: `fa6b54bc6372ea70493fb3589525047c347e58a6`. Subsequent tracker-only audit updates are recorded in Git history.

## 2. Current architecture discovered

Normal startup is:

`launch_vice.py` → `vice.supplied_ui.main.main()` → `QApplication` → `ViceMainWindow`.

The supplied UI is a standalone PySide6 window. It is not embedded in the legacy Tkinter window. The main window uses the existing `OllamaManager`, `WindowsActionBroker`, shared conversation persistence, voice adapters, browser/document workers, notifications and system monitors.

Chat and Voice share `WindowsActionBroker.process_request()`. Voice intent execution is a compatibility wrapper around the same request path. The task planner produces constrained proposals; PolicyBroker and deterministic executors enforce policy. Model output is not unrestricted shell access.

Major service areas:
- AI: `vice/ai.py`, `vice/model_router.py`, `vice/conversation_context.py`
- Request/action: `vice/supplied_ui/vice_backend.py`, `vice/task_planner.py`, `vice/policy.py`, `vice/permission_policy.py`, `vice/agent.py`
- Voice: `vice/supplied_ui/voice_engine.py`, `vice/voice.py`, `vice/asr.py`, `vice/wakeword.py`, `vice/core_audio.py`, `vice/qwen_asr_worker.py`
- Windows: `vice/apps.py`, `vice/application_resolver.py`, `vice/system_controls.py`, `vice/windows_control.py`, `vice/wireless_controls.py`
- Browser/documents: `vice/browser_automation.py`, `vice/pinned_proxy.py`, `vice/safe_http.py`, `vice/documents.py`
- Persistence/workflows: `vice/database.py`, `vice/workflow_store.py`, `vice/workflow_recovery.py`, `vice/memory.py`, `vice/notifications.py`, `vice/scheduler_worker.py`
- UI: `vice/supplied_ui/main_window.py`, `vice/supplied_ui/main.py`, `vice/supplied_ui/vice_backend.py`

## 3. Existing implementation classification

Legend: **Working in source** means the path is present and has automated coverage; it does not mean target-device acceptance is complete. **Partial** means material functionality or acceptance is missing.

| Area | Audit classification | Evidence / boundary |
|---|---|---|
| Canonical PySide6 UI and launcher | Working in source | Launcher imports only supplied UI; installer explicitly refuses silent fallback. |
| Shared Chat/Voice request path | Working in source | Both route through the same broker and conversation persistence. |
| Ollama streaming and cancellation | Working in source; performance acceptance pending | Explicit `think` request field, bounded output, continuation and partial-response notices. |
| Quick/Auto/Think routing | Implemented but needs correction | Think OFF maps to Auto; Auto can select reasoning. |
| Installed-model reporting | Needs correction | Discovery inserts configured model even when not returned by Ollama; readiness/connection can be misleading. |
| Conversation context | Working in source; quality acceptance pending | Bounded chronology, persisted digest-bound summaries, redaction; summaries disabled by default. |
| User memory | Working in source, explicit-only | Save/list/search/edit/delete; no silent memory extraction. |
| Voice pipeline | Implemented; hardware acceptance pending | Sherpa KWS, Core Audio/WASAPI mapping, Qwen3-ASR, Parakeet, Faster-Whisper, Piper/Windows speech; shared capture ownership. |
| App discovery/resolution | Implemented; target-PC acceptance pending | Registry/Start Menu/game inventory, aliases, fuzzy matching and ambiguity rejection. |
| Window controls | Implemented; target-PC acceptance pending | HWND/PID identity, native actions, postcondition checks and graceful WM_CLOSE. |
| File operations | Implemented within configured roots | Bounded read/search, create folder, copy/move/rename and Recycle Bin actions. |
| Wi-Fi/Bluetooth | Partial | Bounded module exists; complete natural-language and supplied-UI control path is not demonstrated. Bluetooth chat route explicitly says control is not exposed through chat. |
| Browser | Implemented; adversarial/device acceptance pending | Isolated Playwright context, per-action approval, public URL validation and connection-pinning proxy. |
| Documents | Implemented; format/device acceptance pending | Extraction, source-grounded analysis, citation checks and export. |
| Notifications | Implemented; retrieval/idempotency refinements pending | Persistent history, five-second toast, close control, unread count and optional Windows toast. `/notifications` only reports preference. |
| Reminders/workflows | Implemented; lifecycle acceptance pending | One-time/recurring reminders, task history, saved definitions, approval queue and conservative recovery. |
| Background scheduler | Implemented conservatively | Opt-in worker queues due workflows for foreground approval; does not execute actions while VICE is closed. |
| Floating Orb | Implemented in supplied UI; hardware acceptance pending | Movable/resizable overlay, saved position and app-launch transition. |
| Gaming Mode | Partial | Checkpoint, scheduler pause, model unload, game launch and graceful shutdown exist; unverified ShellExecute handoff can still be treated as successful. |
| Work Mode | Not implemented as requested | Split-screen action is explicitly disabled; backend returns unavailable. |
| Study Mode | Partial | Study Focus Timer exists; activation resets the display to 25:00. Preserve existing behavior and test state transitions. |
| Coding Mode | Partial | Current activation primarily selects Think; no complete development-environment workflow. |
| Relax Mode | Partial | Controls are disabled; no demonstrated power-saving profile and media workflow. |
| Standard Mode | Basic | General assistant path exists; mode selection is not a complete workflow orchestrator. |
| Connectors | Not implemented beyond presentation | Provider OAuth/account actions are not implemented. |
| Skills | Partial | Browser and document services connected; Codebase Diagnostics and Clipboard Intelligence are explicitly unconnected. |
| Work split-screen | Not implemented | UI is visibly disabled and has a regression test asserting this. |

## 4. Confirmed defects and root causes

### P0 — Correctness / truthful status

1. **Think OFF can still reason.**  
   Root cause: `ViceMainWindow._toggle_think()` assigns `auto` when the Think checkbox is unchecked. `should_use_think()` and the model router allow Auto to choose reasoning for complex requests.  
   Planned solution: represent Quick, Auto and Think as distinct explicit states; make the UI label/state, model choice and Ollama `think` payload consistent.  
   Candidate files: `vice/supplied_ui/main_window.py`, `vice/model_router.py`, `vice/supplied_ui/vice_backend.py`, `vice/ai.py`.  
   Tests: Quick never reasons; Auto may reason by documented policy; Think always reasons; explicit Think OFF does not accidentally enable reasoning; model/payload/state agreement.

2. **Model discovery can misreport readiness.**  
   Root cause: `OllamaManager.discover_models()` inserts the configured active model into the returned list and returns `bool(models)`. An empty installed-model response can therefore appear non-empty.  
   Planned solution: separate server reachability, installed-model inventory, configured model, loaded-model inventory and inference readiness. Never present a configured-but-missing model as installed.  
   Candidate files: `vice/supplied_ui/vice_backend.py`, `vice/ai.py`, `vice/supplied_ui/main_window.py`.  
   Tests: offline server, empty model list, missing configured model, installed fast/reasoning model, discovery failure and recovery.

3. **Gaming Mode can close VICE after an unverified game launch.**  
   Root cause: `execute_approved()` can return a ShellExecute handoff message that explicitly says the window is unverified; `WindowsActionBroker.launch_game()` nevertheless returns success for any returned message; UI then announces launch success and closes VICE.  
   Planned solution: return typed launch outcomes (verified / accepted-but-unverified / failed). Do not close VICE unless the required game launch postcondition is verified. Preserve rollback and scheduler checkpoint behavior.  
   Candidate files: `vice/agent.py`, `vice/apps.py`, `vice/supplied_ui/vice_backend.py`, `vice/supplied_ui/main_window.py`.  
   Tests: verified process/window, existing window, ShellExecute handoff, early process exit, ambiguous window, cancellation and rollback.

### P1 — Capability gaps

4. Implement the requested mode workflows through one shared workflow coordinator, preserving one global conversation history. Work, Coding and Relax are not complete; Study timer state must be preserved; Gaming must not report unverified success.
5. Expose bounded Wi-Fi/Bluetooth functions through explicit intent routing and UI only after caller/policy review. Keep saved-profile and exact-device boundaries.
6. Add conversational notification-history retrieval; keep the persistent UI history and avoid duplicate event delivery.
7. Keep Connectors and unconnected Skills controls visibly unavailable until real services and security boundaries exist. Do not simulate them.
8. Complete direct natural-language follow-up coverage for files, windows, apps, reminders and multi-step tasks without treating context as authorization.

### P2 — Quality and reliability

9. Benchmark local model latency, tokens/sec, context behavior, model switching and VRAM before considering model changes.
10. Benchmark ASR providers on identical local recordings for English, Hindi/Hinglish and accents; verify wake-word false accepts/misses, device handoff, interruption and long-session recovery.
11. Review worker ownership, GUI-thread affinity, cancellation, stale callbacks, shutdown and sleep/resume. Reuse existing services; do not create another voice pipeline.
12. Review notification idempotency, scheduler races, workflow recovery and reminder delivery.
13. Review database compatibility, optional encryption, backup/restore, file boundaries, browser SSRF/prompt-injection protections and dependency integrity.

## 5. Packaging and CI baseline

- Version in `VERSION.txt`: `0.85.0.dev0`.
- `package_release.py` builds a source package, excludes runtime databases/config/secrets/model caches, creates a SHA-256 manifest and verifies every archived payload.
- Its manifest currently contains product/version/package type/file count/file hashes/runtime-data exclusion, but no source branch, commit SHA or unique build identifier.
- Checked-in `VICE_RELEASE_MANIFEST.json` currently reports 392 entries (391 payload files plus manifest).
- The package required-file list includes legacy `main.py` and `vice/pyside6_app.py` for compatibility/rollback. This does not make them normal startup paths.
- `launch_vice.py` imports only `vice.supplied_ui.main.main`.
- `install_and_run.bat` validates the supplied workspace and explicitly stops rather than silently falling back. `setup_model.py` asks before downloading the configured Ollama model; no silent model pull was found.
- The installer provisions dependencies from requirement files; dependencies are not all bundled as offline wheels.
- Latest source-branch workflow: Windows Python 3.12 / PySide6 v10 contract, run #1168, ID `50077616366`. All listed steps completed successfully: dependency install, compile/import smoke, focused contracts, full repository regression, release-manifest regeneration/verification, source ZIP packaging and artifact upload.
- Workflow source SHA: `861288f2ed31012418caad10364aa62ada1d33e0`.
- The workflow then created manifest/tracker synchronization commit `fa592135329b3f630cceef2c537140ab28e1daf8`, which is the current source-branch HEAD and the new refinement branch parent. The sync commit changes the tracker and manifest, not application source.
- Artifact from run #1168: `VICE-AI-v10-UI`, ID `17128192669`, size 1,071,215 bytes, SHA-256 `bbfea0b62877955b49dab1608cda6121dc78a8c684d3a1abbc63dffa3eed1e1b`, expiry 2026-12-31. This is a source-branch artifact, not a refinement-branch build and not approved as a test package.
- The run's job summary does not expose the exact full-suite test count. Do not invent one.
- The uploaded source ZIP workflow and the clean-install/package workflow are distinct. The latest run #1168 does not by itself prove a physical launch through `launch_vice.py` on the HP Victus.
- Current status documents disagree on their checkpoint SHAs/runs: `CURRENT_STATE.md` cites 36726/#936; the reliability checklist cites 591dd/#925; the 10-task tracker records #1168/fa592. Reconcile documentation only after preserving historical evidence.
- No CI has yet been run for the newly created refinement branch.

## 6. Proposed implementation order (approval required)

| Order | Workstream | Priority | Dependencies | Initial status |
|---:|---|---|---|---|
| 0 | Baseline tests, tracker and source-of-truth reconciliation | P0 | New branch | Audit complete; documentation only |
| 1 | Truthful model status, Quick/Auto/Think and gaming launch verification | P0 | Baseline | Planned; not started |
| 2 | Shared conversational context, follow-ups, intent routing and memory quality | P1 | Workstream 1 | Planned; not started |
| 3 | Windows app/window/file/system action parity, Wi-Fi/Bluetooth integration | P1 | Shared policy and intent contracts | Planned; not started |
| 4 | Voice reliability, ASR benchmarking, wake-word and TTS lifecycle | P1 | Shared cancellation/worker audit | Planned; not started |
| 5 | Standard/Gaming/Work/Study/Coding/Relax workflow orchestration | P1 | Workstreams 1–4 | Planned; not started |
| 6 | Supplied UI refinement, Floating Orb, notifications and workspace parity | P1 | Stable service contracts | Planned; not started |
| 7 | Memory, reminder, notification and workflow lifecycle refinement | P1 | Context and persistence audit | Planned; not started |
| 8 | Security, privacy, threading, reliability and dependency audit | P0 release gate | All preceding changes | Planned; not started |
| 9 | Release packaging, manifest/build identity and hardware acceptance | P0 release gate | All approved implementation batches | Planned; not started |

No workstream is marked complete merely because source code exists. Any feature requiring the target Windows machine remains hardware-acceptance pending.

## 7. Required verification strategy

For each meaningful change:
1. Read the complete target file and all callers/dependencies before editing.
2. Record the root cause and expected behavior.
3. Add focused regression tests without weakening existing tests.
4. Run focused tests and the relevant subsystem suite.
5. Run the complete available regression suite for each coherent batch.
6. Run Windows Python 3.12/PySide6 CI and the applicable broader CI matrix.
7. Rebuild and inspect the exact package from the refinement branch.
8. Verify package branch, source commit, build ID, entry point, included files, manifest count and every SHA-256 digest.
9. Run launcher/import/smoke checks; do not claim a physical launch from import tests.
10. Record CI run, artifact ID/digest, commit SHA and hardware acceptance separately.

### Target HP Victus acceptance (not yet performed)

- Confirm actual Ollama installation and installed models without pulling anything.
- Benchmark Quick/Auto/Think, streaming latency, context and VRAM.
- Exercise application discovery, launch, close, minimize, maximize, restore and focus with real installed apps.
- Exercise Gaming Mode with a verified game and an unavailable/unverified target; confirm VICE only closes after verified launch.
- Test Core Audio default-device changes, headset disconnect/reconnect, wake-word, push-to-talk, English/Hindi/Hinglish transcription, Stop Speech, TTS and long sessions.
- Test browser navigation, redirects, approvals, prompt injection and cancellation.
- Test reminders/notifications, minimize/restore, sleep/resume and background scheduler recovery.
- Visually inspect the supplied PySide6 UI, Floating Orb, notifications and app-launch transition at the laptop's actual display scaling.
- Verify clean install/startup through `install_and_run.bat` and `launch_vice.py`, preserving existing user data/config compatibility.

## 8. Approval boundary and remaining work

**Current status:** Audit findings and proposed plan recorded. Implementation is not authorized yet.

Before implementation:
- User reviews and approves the plan and priorities.
- No application source, test, configuration or database schema changes are to be made before approval.
- No model downloads, model replacements, optional storage activation or privacy-setting changes are authorized.
- No PR merge, main-branch update or unrelated cherry-pick is authorized.

After approval, update this tracker for every workstream with:
- Root cause and discovered behavior.
- Exact files affected.
- Planned and actual solution.
- Tests and exact pass/fail/skip counts.
- CI run URL/ID and result.
- Hardware acceptance result or explicit pending status.
- Commit SHA.
- Remaining work and blockers.

**Definition of done:** The feature works through the canonical supplied UI and launcher, passes focused and full regression tests, retains safety/privacy boundaries, is verified in a package built from the refinement branch with exact source/build identity, and passes applicable target-Windows acceptance.