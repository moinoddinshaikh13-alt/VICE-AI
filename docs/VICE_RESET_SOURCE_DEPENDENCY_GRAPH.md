# VICE RESET — Source Dependency Graph (Runtime-Oriented First Pass)

**Audit date:** 22 December 2026  
**Branch:** `vice-reset`  
**Audited HEAD:** `07d2e7b3e0206d2b1bfc4286b64e913cb112bf59`  
**Scope:** runtime-oriented dependency tracing from live entry points and high-impact service modules. This is an evidence-backed first pass, not yet a complete import graph for all 114 `vice/` modules.

## 1. Repository inventory

The recursive Git tree at the audited HEAD returned `truncated=false` and contained:
- 299 tracked Python source/test/script files.
- 114 Python modules under `vice/`.
- Top-level Python entry/support files include `launch_vice.py`, `main.py`, `scheduler_worker.py`, packaging and model setup scripts.

The count includes tests and scripts; it must not be interpreted as 299 production runtime modules.

## 2. Confirmed desktop launch path

```text
launch_vice.py
  └─ vice.supplied_ui.main.main()
       ├─ configure_logging() / install_exception_hooks()
       ├─ recover_gaming_mode_checkpoint()
       ├─ recover_mode_power_checkpoint()
       ├─ QApplication
       ├─ install_windows_power_monitor()
       ├─ install_windows_network_monitor()
       └─ ViceMainWindow()
```

The default command-line path in `main.py` launches `vice.supplied_ui.main.main()`. Explicit alternate switches remain:
- `--pyside6-legacy` → `vice.pyside6_app.run_pyside6()`.
- `--legacy-tk` → top-level `main()` / Tk application path.

Therefore, legacy modules are not automatically dead code; they are explicitly selectable diagnostic/troubleshooting paths and need separate reachability/package review.

## 3. Confirmed primary Chat/Voice request path

```text
ViceMainWindow
  ├─ Chat submit handler
  └─ Voice completion handler
       └─ WindowsActionBroker.process_request()
            └─ _process_request_legacy()
                 ├─ deterministic local/capability/reminder/system handlers
                 ├─ task/action planning and policy-gated execution
                 └─ conversational fallback
                      └─ OllamaManager.respond()
                           ├─ build_conversation_context()
                           ├─ select_model_for_request()
                           ├─ runtime capability facts / system prompt
                           └─ OllamaClient chat/stream
```

Evidence:
- `vice/supplied_ui/main.py` imports and constructs `ViceMainWindow`.
- `vice/supplied_ui/vice_backend.py` imports `OllamaClient`, conversation context, model router, task planner and policy/execution services.
- `OllamaManager` constructs `OllamaClient` from `ollama_base_url`, `model`, `request_timeout_seconds` and `num_ctx`.
- `OllamaManager.respond()` builds bounded context, selects a local model and streams the response.
- `WindowsActionBroker.process_request()` normalizes the legacy result to `RequestOutcome`; `_process_request_legacy()` is the shared request entry point.

The current model router is a model-selection layer over the existing Ollama client, not a multi-provider router.

## 4. Supporting runtime branches

### Conversation context and persistent memory
- `vice/conversation_context.py` is called by the supplied UI backend and also imported by the legacy top-level application.
- `vice/memory.py` is used by both the supplied backend and legacy application.
- Semantic memory ranking is a separate path from ordinary conversation history and must be included in any future provider/egress audit.

### Task planning and action execution
- `vice/task_planner.py` is imported by the supplied backend and top-level legacy application.
- `vice/policy.py`, `vice/permission_policy.py`, `vice/agent.py` and `vice/cancellation.py` form the deterministic approval/execution boundary around actions.
- Do not route model output directly to operating-system actions; retain policy, approval, verification and cancellation layers.

### Document workspace
- `vice/supplied_ui/document_ui_service.py` imports `OllamaManager` from `vice.supplied_ui.vice_backend`.
- It uses the existing database, document validation/export and policy-gated read path. Document content is therefore a distinct model-input route that must be included in any cloud-egress policy.

### Browser workspace
- `vice/supplied_ui/browser_ui_service.py` imports `BrowserAutomation`, `PolicyBroker` and `EmergencyStopCoordinator`.
- It is a separate browser-control service with proposal/approval methods and sensitive-search checks.
- The existence of this workspace does not prove general-purpose web search is integrated into the normal conversational fallback. That integration remains a separate reachability question.

### Android companion
- `vice/pairing_server.py` is a separate authenticated server route and constructs its own local Ollama client in the inspected architecture.
- It must be audited separately from desktop Chat/Voice for model selection, history isolation, pairing, network exposure and any future provider/egress policy.

### Voice
- `vice/supplied_ui/voice_engine.py` imports `listen_once`, `SpeechController`, `WakeWordListener`, `VoiceManager` and `VoiceLifecycle`.
- Its module documentation and implementation state that it uses the shared VICE Core Audio capture path rather than creating a second QtAudio/PyAudio microphone stream.
- ASR and wake-word execution are separate from the LLM inference route and need their own model/config/dependency graph.

### Credential storage
- `vice/key_store.py` stores/protects VICE's local master key using the Windows protection/ACL path.
- This key is not, by itself, evidence of a general API credential vault. Do not reuse it for BYOK secrets without a dedicated threat model and key-purpose separation.

## 5. Configuration-to-runtime map (initial)

The checked-in `config.example.json` establishes defaults for these groups:

| Group | Keys | Primary inspected consumers |
|---|---|---|
| Local inference | `ollama_base_url`, `model`, `fast_model`, `reasoning_model`, `request_timeout_seconds`, `num_ctx`, `system_prompt`, `response_mode` | `vice/ai.py`, `vice/model_router.py`, `vice/supplied_ui/vice_backend.py`; legacy `main.py` and `vice/pyside6_app.py` also need compatibility tracking |
| Conversation | `conversation_context_chars`, `conversation_summaries_enabled` | `vice/conversation_context.py`, supplied backend, legacy app |
| Memory | `semantic_memory_enabled` | `vice/memory.py`, supplied backend, legacy app |
| Voice capture | `voice_max_capture_seconds`, `voice_silence_seconds`, `voice_start_timeout_seconds`, `voice_input_device` | `vice/voice.py`, supplied voice engine and legacy paths |
| ASR / wake | `vosk_model_path`, `wake_word_model_path`, `voice_recognition_engine`, `voice_model_size`, `voice_device`, `voice_compute_type`, `asr_language`, `voice_initial_prompt` | `vice/asr.py`, `vice/wakeword.py`, `vice/voice.py`, supplied voice engine |
| TTS | `voice_engine`, `voice_language`, `voice_rate`, `voice_volume`, `voice_id`, `voice_style`, `piper_voice_id` | `vice/voice.py`, `vice/voice_manager.py`, supplied voice engine |
| Live session | `live_mode_enabled`, `live_session_idle_seconds`, `live_turn_start_timeout_seconds`, `live_turn_max_seconds`, `live_barge_in_enabled`, `live_intent_uncertain_policy`, `live_show_listening_indicator` | live-session and supplied UI modules; exact consumer matrix remains to be verified |
| Local data / security | `search_roots`, `database_encryption_enabled` | config, file search, database and SQLCipher/security modules |
| Workflow / notification | `workflow_scheduler_enabled`, `workflow_scheduler_paused`, `workflow_scheduler_background_enabled`, `windows_notifications_enabled` | startup, scheduler, workflow and notification modules |

This is a configuration group map, not yet a complete key-by-key consumer inventory. The next audit pass must identify each key's read/write/default/migration/test locations, including dynamically accessed keys and settings not present in `config.example.json`.

## 6. Initial architecture conclusions

1. The supplied PySide6 workspace is the default desktop entry point; legacy Tk and previous PySide6 paths remain explicitly selectable.
2. Chat and Voice converge on one broker request path, preserving a shared conversation/action policy boundary.
3. Local Ollama is the only inference provider evidenced in the inspected active desktop backend. No cloud provider adapter is evidenced by this first-pass source inspection.
4. The model router selects among local models; it does not provide provider abstraction.
5. Document analysis and Android chat are separate model-input routes and cannot be omitted from future provider/privacy work.
6. Browser control is a separate workspace service; do not claim it is integrated as general-purpose live research without further call-site evidence.
7. The local DPAPI master key is not a general BYOK credential vault.
8. The current dependency graph must be expanded to all 114 `vice/` modules, dynamic imports, plugin/entry-point loading, packaging inclusion and test-to-runtime mapping before Phase 1 can close.

## 7. Remaining work to complete the source graph

- Enumerate imports for every `vice/` module and top-level production entry point.
- Resolve relative imports, TYPE_CHECKING-only imports, optional imports, dynamic imports, string-based plugin/worker references and subprocess launches.
- Build reverse caller/call-site references for major services, not imports alone.
- Distinguish default runtime, explicitly selectable legacy/diagnostic runtime, background worker, Android server, scripts and test-only modules.
- Trace packaged-file inclusion and dependency groups to identify shipped but unreachable code and runtime imports missing from manifests.
- Map each major runtime path to focused unit/integration/acceptance tests.
- Record unresolved edges rather than guessing.

## 8. Audit method and limits

Source files were fetched from the exact branch ref above. The entry point, default launcher, supplied UI bootstrap, supplied backend, model client/router, task planner, conversation context, memory, Android pairing server, key store, document service, browser service and voice engine were inspected. The initial import-edge extraction is intentionally scoped to those fetched files; it is not a complete repository-wide AST graph. No code was changed and no runtime test was run as part of this documentation-only source inspection.


## 9. Additional source-level details verified in the second pass

### Ollama network boundary
`vice/ai.py::OllamaClient.__init__()` rejects non-loopback URLs and requires plain HTTP to localhost/loopback IP. Its requests session sets `trust_env = False`, preventing environment HTTP proxy variables from redirecting private prompts. This establishes a local-only transport boundary for this client. It does not prove that every other VICE component is local-only; all other HTTP/network clients and subprocess workers still require inventory.

### Configuration migration and persistence
`vice/config.py`:
- Loads `config.json` from the repository/runtime root.
- Uses schema version 2 and performs additive, lossless migration.
- Preserves unknown/user-defined keys when writing.
- Serializes updates under a re-entrant lock and atomically replaces the file.
- Migrates only the former shipped `qwen3:4b` default to `qwen3:4b-instruct-2507-q4_K_M`; customized model names are preserved.
- Validates Live Mode bounds and currently rejects enabled barge-in and non-`ignore` uncertain-intent policy.
- Resolves standard Windows known folders for default search roots.
- Places the database under `%LOCALAPPDATA%\\ViceAI\\vice.db` when LOCALAPPDATA is set.

The configuration audit must distinguish `config.example.json` defaults from settings created/migrated at runtime and keys written by UI settings.

### ASR / wake-word are separate local inference subsystems
- `vice/asr.py` routes among Qwen3-ASR in an isolated Python environment, Parakeet through Sherpa-ONNX, and Faster-Whisper. The Qwen model ID/revision are pinned in source; the worker environment explicitly sets Hugging Face/Transformers offline flags. The ASR setup/runtime is separate from the LLM provider.
- `vice/voice.py` resolves Faster-Whisper models from the local cache and calls snapshot download with `local_files_only=True`; a cache miss does not silently download.
- `vice/wakeword.py` uses Sherpa-ONNX streaming keyword spotting on CPU, with its own model assets and one microphone stream.
- `vice/supplied_ui/voice_engine.py` delegates to these shared paths. The voice graph therefore needs at least three distinct model/runtime lanes: wake-word KWS, speech-to-text ASR, and LLM response generation, plus TTS.

### Android companion server
`vice/pairing_server.py` owns a separate HTTPS LAN companion server. It keeps phone conversations in bounded process-local per-device buffers, separate from desktop conversation database history. The module imports `OllamaClient`, `select_model_for_request` and semantic memory functions; its chat route must be traced separately for model construction, context, memory, auth, TLS, rate limits and revocation. This first pass confirms separate routing and isolation intent, not complete Android security acceptance.

## 10. Updated conclusions / explicit non-conclusions

- Confirmed: the desktop Ollama client itself blocks remote endpoints and disables environment proxy inheritance.
- Confirmed: configuration migrations preserve unknown values and validate selected Live Mode controls.
- Confirmed: wake-word, ASR and LLM inference are separate runtime lanes.
- Not confirmed: every outbound network call in VICE is loopback/local. This requires a complete network-client and subprocess audit.
- Not confirmed: every model-input path has a future BYOK/cloud egress policy. The document, Android, semantic-memory and any background/legacy paths must be included in that work.
- Not confirmed: the source dependency graph is complete. All 114 modules still require systematic import/caller and packaging reachability coverage.

## 11. Repository-wide Python module import scan — 22 December 2026

All **114 tracked `vice/**/*.py` source modules** were fetched from this exact branch and scanned in bounded batches. The scan looked for absolute `from x import` / `import x` statements that resolve to another tracked `vice` module, plus obvious `importlib.import_module`, `__import__`, `runpy.run_module`, `subprocess.run` and `subprocess.Popen` markers.

The scan confirmed that most internal dependencies are concentrated in the supplied UI and backend orchestration layer. The highest-density observed import clusters include:
- `vice/supplied_ui/main_window.py` → action feedback, request outcomes, voice, diagnostics, notifications, backup, cancellation, capabilities, runtime context, configuration, automation, model routing, live session, power profiles, window layout, application resolution and permission policy.
- `vice/supplied_ui/vice_backend.py` → config, Ollama client, application discovery/resolution, policy, cancellation, agent execution, system monitoring, reminders, conversation context, model routing, request outcomes, workflow storage/recovery, task planning, local intents, memory, Windows controls, notifications, privacy storage, backups, security reporting and related services.
- `vice/supplied_ui/document_ui_service.py` → database, agent, config, document validation/export, policy, cancellation and supplied backend.
- `vice/supplied_ui/browser_ui_service.py` → browser automation, policy and cancellation.
- `vice/supplied_ui/voice_engine.py` → config, voice capture, wake-word, voice manager and lifecycle.
- Other observed links include application resolution to application/game libraries, task planning to application resolution, and request outcomes to action feedback.

The scan also found process-boundary sites in application launch/discovery, ASR worker startup, scheduler startup, UI automation, power profiles, Windows ACL/security and wireless controls. These must be treated as separate execution edges, not ordinary Python imports.

### Important scan limitation

This pass used a line-oriented import-pattern scan, not Python's AST/importlib resolution. It does **not** yet resolve:
- relative imports such as `from .module import ...` and package-relative imports;
- conditional/optional imports and `TYPE_CHECKING`-only edges;
- runtime imports assembled from strings or plugin registries;
- subprocess executable/script targets and worker message protocols;
- Qt signal/slot connections and object construction/call graphs;
- package data, hidden imports and release-manifest reachability.

At this intermediate checkpoint the source graph was broader than the selected-file pass but not yet exhaustive. This historical limitation was subsequently closed by the full 300-file AST scan and Comprehensive Run #2189 recorded in Sections 25–26.

## 12. Next graph closure actions

1. Resolve every relative import and classify each edge as runtime, optional, test-only or type-only.
2. Trace process and worker boundaries, especially Qwen ASR, scheduler, UI automation, app launch, browser automation and packaged helper scripts.
3. Trace runtime constructors/call sites for the default UI, legacy UI, Android server and background worker.
4. Cross-reference each runtime path with test modules and CI jobs.
5. Compare imports and resource paths with dependency requirement files, PyInstaller/package configuration and `VICE_RELEASE_MANIFEST.json`.
6. Record unresolved/dynamic edges explicitly before any Phase 1 exit decision.

## 13. Initial runtime-path to regression-test map

The following test modules and test names were inspected at the audited source ref. This is test-source mapping only; these tests were **not executed** during this pass.

| Runtime path / boundary | Inspected regression suite | Coverage evidenced in test names/source |
|---|---|---|
| Shared supplied UI Chat/Voice broker | `tests/test_supplied_ui_conversation_routing.py` | Shared broker entry point, transcript ownership, runtime facts, Chat/Voice output surface, natural conversation vs action planning, reminders, workflow routing, approvals |
| Bounded conversation context | `tests/test_conversation_context.py` | Ordering, budgets, truncation markers, summaries, cache invalidation, redaction, disabled summaries, invalid model-summary fallback |
| Task planner / action safety | `tests/test_task_planner_extended.py` | Prompt-injection boundaries, untrusted metadata, UI selector grounding, explicit visual requests, deterministic routing, app aliases and misspellings |
| Android companion | `tests/test_pairing_server.py` | Per-device chat isolation, unpair suppression, pairing/revocation, rate limits, step-up auth, approval, upload/download controls, loopback defaults |
| Document workspace | `tests/test_document_workspace_service.py` | Explicit file read, root restrictions, model analysis, bounded segments, cancellation, citation validation, safe export |
| ASR routing | `tests/test_asr.py` | Qwen/Parakeet/Faster-Whisper selection, language catalogues, unsupported Hindi/Parakeet policy, offline model readiness, fallback and worker protocol |
| Wake-word and capture recovery | `tests/test_wakeword.py` | Sherpa model readiness, CPU spotter, strict keyword acceptance, bounded retry, Core Audio default-device change/reopen |
| Voice lifecycle | `tests/test_voice_lifecycle.py` | Valid state transitions, recovery, concurrency and invalid-state rejection |
| Local model selection | `tests/test_model_router.py` | Quick/Auto/Think behavior, model discovery, missing-model fallback and configured aliases |
| Ollama inventory / readiness | `tests/test_ollama_model_inventory.py` | Reachable vs unavailable, installed/loaded distinction, no false readiness or inference probe |
| Action permission boundary | `tests/test_permission_policy.py` | Exact user provenance, target matching, external/state-changing confirmation, sensitive operations and approval rules |
| Browser workspace | `tests/test_browser_automation.py` | URL binding, allowlisted navigation, safe click inventory, exact form text, pinned proxy, popup and mutation blocking |

### Coverage gaps still requiring a test-path audit

- There is no test suite in this sample that proves provider abstraction, BYOK key lifecycle, cloud spend limits or complete outbound-data policy; these are not implemented yet.
- The inspected model-router suite validates local model choice, not provider choice.
- Existing tests verify many mocked contracts but do not establish real target-device ASR accuracy, model conversational quality, wake-word false-accept rate, audio latency or complete UI automation acceptance.
- A test's existence does not prove it is run by the relevant CI job. The CI workflow-to-test mapping remains outstanding.
- Remaining runtime services and legacy/diagnostic entry points need equivalent test mapping, especially scheduler, packaging, backup/security, application discovery, Windows automation and release manifests.


## 14. Packaging evidence added from release manifest inspection

The current recursive tree contains 520 tracked blobs. The checked-in `VICE_RELEASE_MANIFEST.json` lists 391 paths plus itself (file_count 392). Every listed path exists in the current tree, but 128 currently tracked paths are absent from that manifest. The unlisted paths include new reset audit documents, conversation evaluation assets/tests, Android notification files and the fast-validation workflow.

The package builder `package_release.py` walks the source tree, applies explicit exclusions, checks a required-file set, hashes all included package files and writes a fresh manifest into the archive. The committed manifest therefore appears stale relative to the current tracked source/package input. Do not edit its hashes or count manually. Regenerate it only through a controlled package build and verify the resulting archive. No package was built during this audit.


## 15. CI workflow-to-test map

The workflows were inspected at the same branch ref:

### Fast validation
`.github/workflows/fast-validation.yml`:
- Installs `requirements-core.txt` plus `requirements-test.txt`.
- Compiles `main.py`, `launch_vice.py`, `vice/` and `tests/` with `compileall`.
- Discovers and runs the complete `tests/` suite through unittest with periodic faulthandler diagnostics.
- Has a separate Sherpa real-model smoke job.
- The workflow ignores documentation-only paths; consequently the documentation commits in this audit did not trigger a new fast-validation run.

### Comprehensive validation
`.github/workflows/validation.yml` includes:
- Python regression/compile jobs across supported Python versions and Windows-specific compatibility/security coverage.
- SQLCipher, DPAPI and ACL tests on Windows.
- Dependency resolution, pip-audit and CycloneDX SBOM generation for Linux and Windows; Qwen ASR dependency audit is separate.
- Android Gradle debug assembly and unit tests.
- Windows package build via `package_release.py`, disposable installer exercise, runtime import smoke, isolated PySide6 UI test and packaged-source regression suite.

This is workflow-definition evidence, not a fresh run result. At the final audit checkpoint no workflow run was returned for the documentation-only HEAD. The last verified successful runs remain the earlier run IDs recorded in inherited project evidence; do not attribute those runs to this new docs HEAD.

### CI coverage limitations
- The comprehensive workflow's clean installer/package test is strong source/package evidence but does not replace physical HP Victus microphone, speaker, GPU, wake-word, UI automation and ACL acceptance.
- The current workflows run unittest discovery; a test file existing in the tree does not prove it passed in a particular run unless the exact run logs/artifact are inspected.
- A fresh source-code change must trigger the relevant workflow and its exact commit must be checked before claiming validation.


## 16. Python AST and process-boundary audit tooling

A read-only source audit is committed at `scripts/vice_reset_ast_audit.py`. It parses Python sources with the standard-library `ast` module rather than a line-oriented import regex. The script reports static absolute and relative imports, unresolved relative targets, dynamic import/plugin callsites, visible config-key reads/writes, subprocess/worker launch sites, test inventory and release-manifest/package-required-path comparisons. The fast-validation workflow executes it and uploads a JSON report. The exact report must be reviewed before treating the scan as complete; AST cannot prove runtime reachability or resolve every computed string.

At the source snapshot before the documentation catalogue was added, the recursive tree contained 300 Python files: 114 under `vice/`, 172 under `tests/`, and the remaining root/utility scripts. The test files are not production modules and must not be conflated with the 114-module application inventory.

## 17. Confirmed process and worker boundaries

| Boundary | Parent / launch path | Child target and arguments | IPC / lifecycle | Relevant tests |
|---|---|---|---|---|
| Qwen3-ASR isolated worker | `vice/asr.py::_QwenASRWorker._start_locked` | Dedicated `%LOCALAPPDATA%\\ViceAI\\asr-environments\\qwen3-asr-py312\\Scripts\\python.exe -u vice/qwen_asr_worker.py --model-dir <local model dir>` | UTF-8 JSON Lines over stdin/stdout; stdout reserved for protocol, diagnostics on stderr (parent redirects stderr to DEVNULL); initial `ready` response; request fields `audio_path`, `language`, `prompt`; response includes transcription/language/device/latency; `{"command":"shutdown"}` stops worker. Parent uses 60s startup timeout and bounded 20–60s inference timeout, then terminates/kills on failure. Temporary WAV is deleted by parent. | `tests/test_asr.py`, `tests/test_qwen_asr_worker.py`, `tests/test_asr_setup.py` |
| Background workflow scheduler | `vice/startup.py::start_scheduler_worker`; registered opt-in under HKCU Run by `enable_scheduler_worker` | `pythonw.exe <repo>/scheduler_worker.py`; wrapper imports `vice.scheduler_worker.main` | No stdin/stdout/stderr IPC (all DEVNULL). Per-logon-session named mutex prevents duplicate worker. Worker polls config every 30s and shares workflow store/database + notification service; it only queues due workflows for foreground approval and does not execute workflow actions. | `tests/test_scheduler_worker.py`, `tests/test_scheduler_worker_notifications.py`, startup tests |
| Windows UI Automation read-only inspection | `vice/ui_automation.py::inspect_foreground_controls` | `powershell.exe` or `pwsh.exe` with a static embedded PowerShell UIAutomation script | Target HWND passed through `VICE_UIA_TARGET_HWND`; bounded JSON output on stdout; timeout 8s; parent rechecks foreground HWND/PID. It reads control metadata only and is approval-gated. | `tests/test_ui_automation.py`, `tests/test_ui_automation_integration.py`, Windows smoke |
| Windows UI Automation action | `vice/ui_automation.py::_run_powershell_action` | PowerShell static action script | JSON payload over stdin; JSON result on stdout; exact selector/action and target identity; bounded 8s timeout, cancellation terminates provider, uncertain outcomes are not blindly replayed. | `tests/test_ui_automation.py`, `tests/test_ui_automation_integration.py`, cancellation tests |
| Windows application discovery | `vice/apps.py::_discover_packaged_apps` and related inventory functions | PowerShell `Get-StartApps` with JSON conversion | Bounded `subprocess.run`, captured JSON output; parses only validated app IDs and records app identities. | `tests/test_apps.py`, `tests/test_apps_extended.py`, `tests/test_apps_registry.py`, `tests/test_application_resolver.py` |
| Application launch | `vice/apps.py` launch helpers | Validated registered app command, `os.startfile` or `subprocess.Popen(..., shell=False)` | No shell command-string execution; launch identity and postconditions are handled by the application/action layer. | `tests/test_apps.py`, `tests/test_application_library.py`, `tests/test_application_resolver.py` |
| Desktop keyboard worker | `vice/desktop_worker.py::DesktopActionWorker` | In-process `ThreadPoolExecutor` | Shared process memory; cancellation event can interrupt focus waiting but cannot retract keystrokes already delivered. Not a child process or IPC protocol. | UI automation/worker affinity and cancellation suites |
| Supplied UI background workers | `vice/supplied_ui/background_workers.py`, `main_window.py` | In-process Qt worker objects / signals | Qt queued signals and thread-affinity contracts; no separate executable. | `tests/test_supplied_ui_background_workers.py`, `tests/test_worker_thread_affinity_contract.py`, stale callback tests |
| Package provenance lookup | `package_release.py::_git_value` | Git CLI commands for branch/commit metadata | Short-lived `subprocess.run`, captured text, 2s timeout; failure falls back to unknown provenance. Not an application worker. | `tests/test_package_release.py` |
| Shared/desktop environment bootstrap | `scripts/ensure_shared_environment.py`, `scripts/ensure_desktop_environment.py` | Selected Python interpreter runs version probe, pip install of the exact requirements manifest, and `pip check` | Short-lived subprocesses; exit code/stdout/stderr determine installation result. Installer path, not the normal VICE runtime. | environment setup tests |
| ASR model setup | `setup_asr_models.py` | Dedicated Python/pip subprocesses install into the isolated ASR environment and prepare local model assets | Setup-only process; model downloads are explicit setup actions, not silent inference-time fallback. | `tests/test_asr_setup.py` |
| Wake-word model asset preparation | `setup_wakeword_model.py` | `sherpa-onnx-cli text2token` with explicit token/lexicon and temporary output paths | Short-lived CLI; exit status and generated output are checked. Setup/build path, not live wake detection. | wake-word setup tests and Sherpa smoke |
| Power profile control | `vice/power_profiles.py` | `powercfg` with a bounded argument list | Short-lived process; parsed exit/output, not arbitrary shell text. | `tests/test_power_profiles.py`, `tests/test_windows_power.py` |
| Windows ACL/security inspection | `vice/windows_acl.py` | Validated `icacls.exe` / `whoami.exe` command argument lists | Short-lived captured subprocesses; used for ACL inspection and controlled ACL operations. | `tests/test_windows_acl.py`, comprehensive Windows security jobs |
| Wireless controls | `vice/wireless_controls.py` | Validated PowerShell argument vector for supported network/radio operations | Short-lived subprocess; structured result and bounded timeout; policy/approval remains in caller. | `tests/test_windows_network.py`, wireless-control tests |
| Folder opening from the supplied UI | `vice/supplied_ui/main_window.py` | `explorer.exe <validated folder>` via `subprocess.Popen` | Fire-and-forget shell-free launch; no worker protocol. | supplied UI file/folder and action tests |
| Voice acceptance harness | `scripts/voice_acceptance.py` | External local audio tools used to create/normalize acceptance fixtures | Test/acceptance-only subprocesses; not part of ordinary runtime voice inference. | voice acceptance tests and real-model smoke |


The above table is confirmed from source callsites and relevant test files. The AST report should be used to discover additional process sites, and any newly discovered site must be classified before P1-09 closes.

## 18. Process-boundary conclusions and limits

- Qwen ASR is the only confirmed long-lived inference child process in the inspected active voice path; its JSONL protocol is explicit and covered by worker tests.
- The background scheduler is a separate long-lived process with no pipe protocol; its coordination boundary is the shared workflow store/database and notification service.
- UI Automation uses short-lived PowerShell child processes with bounded stdin/stdout JSON protocols. It is not a general unrestricted shell executor.
- Application discovery/launch and package provenance use short-lived OS subprocesses.
- Several workers (desktop actions and supplied UI tasks) are in-process threads/Qt workers, not executables.
- A process callsite inventory is not a full runtime call graph. Dynamically assembled commands, Windows COM callbacks, Qt signal edges and platform-specific paths still require source/test/runtime review.


## 19. Completed AST audit results — Fast Validation Run #512

The standard-library AST scanner ran successfully in Fast Validation Run #512 on source SHA `73dea12b94f4a0bf3bdb22b667612bebdcfa959d`. The JSON report was uploaded as artifact `vice-reset-ast-audit-73dea12b94f4a0bf3bdb22b667612bebdcfa959d`.

| Measure | Result |
|---|---:|
| Python source files parsed | 300 |
| Tracked application modules under `vice/` | 114 |
| Test modules inventoried | 172 |
| Test functions/methods found by AST | 1,900 |
| Static internal import edges | 859 |
| Unresolved relative imports | 0 |
| Python syntax errors | 0 |
| Dynamic import/plugin/discovery callsites | 56 |
| Subprocess/process launch callsites | 32 |
| Example configuration keys | 48 |
| Config-like literal keys observed in Python | 74 |
| Required package paths | 110 |
| Required package paths missing | 0 |
| Tracked files at scan | 526 |
| Paths in checked-in manifest | 391 (plus manifest file) |
| Tracked paths not represented in checked-in manifest | 134 |

The 56 dynamic sites split into 37 literal-name `__import__` calls and 19 loader/discovery calls. Most are known optional-dependency checks or test harness module loading. A production `find_spec(module)` in diagnostics is a computed-name discovery edge and remains explicitly recorded; no Python package `entry_points()` registry call was found. The 32 process sites split into 23 production/tooling sites and 9 test-only sites.

The AST scan covered all 300 Python files after adding root and `scripts/` modules; this corrects the earlier 289-file first report. The 859 edges include absolute and relative internal imports. All relative import targets resolved to tracked VICE modules/packages in this scan. This is static source evidence, not proof that every conditional path executes.

## 20. Test-to-CI mapping and exact run evidence

- **Fast Validation** compiles application and test sources, runs `unittest.defaultTestLoader.discover('tests')`, and has a separate real-model Sherpa keyword/acoustic smoke job.
- **Comprehensive Validation** uses full unittest discovery across Linux and Windows Python 3.11–3.14, with an additional Windows Python 3.14 compatibility job; it separately runs SQLCipher/DPAPI/ACL coverage, Android Gradle build/unit tests, dependency audit/SBOM and Windows clean-install/package smoke.
- The dedicated v10 workflow is narrower: it runs focused UI/voice/wake-word contracts and packaging rather than the complete test discovery.

Fast Validation Run #510 on SHA `32388c096d0bb77296e9b13dc1f5f055e9fd136d` passed **1,901 Python tests** and the Sherpa real-model keyword/acoustic smoke. The AST report was subsequently run on #512. The test inventory records 172 test modules and 1,900 statically named test methods; the one-test difference reflects unittest-discovered test structure beyond simple `test_*` function counting. This run is a fast validation result, not comprehensive Windows package acceptance.

The comprehensive run #2187 on SHA `0dfe0ba7774253c89850e257bb6006817a42a5d1` passed the Linux Python 3.11–3.14 suites, Windows Python 3.11–3.14 security/regression jobs, Windows Python 3.14 core compatibility and Android assembleDebug. Its dependency audit failed because the workflow installed vulnerable `uv==0.10.0`; Windows dependency audit and Windows package smoke were consequently skipped. The pin and both OS workflow install commands have since been corrected to `uv==0.13.4`. A new comprehensive run is required before Phase 1 can close.

## 21. Packaging interpretation

The AST audit found all 110 package-builder required paths present. The checked-in `VICE_RELEASE_MANIFEST.json` contains 391 listed paths plus itself, while 134 tracked paths are absent from that older manifest snapshot. The manifest has no missing path references. The package builder dynamically walks the source tree, applies its explicit directory/name/suffix exclusions, verifies its required-file set and generates a fresh manifest with hashes inside the release archive. Therefore, the checked-in manifest is treated as a historical snapshot, not the authoritative current package inclusion list. Do not hand-edit it. The comprehensive Windows package job must verify the generated archive and installer on its exact tested commit.

## 22. Configuration scan interpretation

The latest AST report (Fast Validation Run #516, SHA `7e5d01579d270a7da8bf8c2b66d34362ff881632`) includes per-key static read/write file lists and all Python literal occurrences for each of the 48 example keys. It found 75 config-like literal keys in total, including 27 runtime-only keys used for UI personalization, transient task state and mode state; these are not automatically additions to the persisted config schema. The `self.cfg` alias refinement captures the legacy `main.py` reads for `vision_model`, `max_search_results` and `voice_language`. Only `app_name` has no Python literal occurrence; `live_show_listening_indicator` is defaulted/validated/tested but has no active runtime read. The detailed key groups, central validation rules and corresponding test suites are recorded in `docs/VICE_RESET_CONFIGURATION_AND_DEPENDENCY_AUDIT.md`.

The key `app_name` has no Python literal occurrence in the scanned source. `live_show_listening_indicator` is defaulted/type-validated and migration-tested but no active runtime read was found. These are recorded as unused/inert configuration findings, not silently removed. The report was generated before the subsequent `self.cfg` alias refinement, so legacy `main.py` key accesses such as `vision_model`, `max_search_results` and `voice_language` are documented from direct source inspection rather than that report's direct read/write table.


**Latest AST report:** [Fast Validation Run #513](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50926722194) uploaded the JSON audit artifact after adding `self.cfg` to the config-access alias set. The AST step succeeded; the complete test job was still running at the time this documentation entry was authored. Fast Validation Run #512 had already passed 1,901 tests and the Sherpa real-model smoke.


## 23. Comprehensive validation follow-up — Run #2188

Run #2188 on source SHA `f7d0f40074f94a1565bfe858b257279858df8068` has completed the Linux Python 3.11–3.14 matrix, Windows Python 3.11–3.14 security/regression matrix, Windows Python 3.14 core compatibility, Android Gradle assembleDebug/unit tests, and both Linux/Windows dependency audit/SBOM jobs successfully. Main and Qwen ASR pip-audit reports contain zero known vulnerabilities. The dependency job generated and checked `uv.lock`, then committed it at `b0871ec039c8d3c78c7da09d6909d77a2672be0c`.

The Windows clean source + dependency-evidence package build succeeded, and the disposable installer installed dependencies and passed import/config, PySide6, Sherpa-ONNX/Pycaw and isolated neural-orb checks. The final packaged-source regression suite ran 1,901 tests and failed only `test_qt_event_loop_heartbeat_continues_while_worker_waits`: six timer callbacks were observed against an over-tight threshold of ten during a loaded Windows install runner. The normal Windows matrix passed the same test suite. The test-only threshold was relaxed to three callbacks (still verifies multiple GUI-loop callbacks while the worker waits) in commit `b215fd82b6ea068e7d699efd16ccfd0d8a0ba9e5`. A new comprehensive run is required on the lock-bearing branch head to verify this correction and include `uv.lock` in the exact package/installer test.


## 24. Packaged regression failure and test-only correction

Comprehensive Run #2188 completed 12/13 jobs successfully. The Linux/Windows Python matrix, Android build/unit tests, main and Qwen dependency audits, SBOMs and package archive build passed. The final Windows clean-install step installed the package and passed application/config import, supplied PySide6 workspace import, Sherpa/Pycaw runtime import and isolated neural-orb lifecycle test. Its final packaged-source test discovery ran 1,901 tests with 1 failure and 2 skips. The sole failure was the Qt heartbeat test observing 6 callbacks in 350ms under installer-runner load, below its arbitrary threshold of 10. The test's purpose is to prove the GUI event loop continues processing callbacks while a worker blocks; six callbacks satisfy that contract. The assertion was relaxed to 3 callbacks with an explanatory comment. No production code was changed for this failure. The next exact-head comprehensive run must confirm package smoke passes.


## 25. Final AST/config/package inventory on the lock-bearing branch

Fast Validation Run #516 ran the AST audit on the lock-bearing branch snapshot `7e5d01579d270a7da8bf8c2b66d34362ff881632` and passed 1,901 tests plus the Sherpa real-model keyword/acoustic smoke. The uploaded JSON report confirms:

- 300 Python files parsed; all 114 `vice/` modules and 172 test files included; 1,900 statically named test methods.
- 859 internal import edges; zero syntax errors and zero unresolved relative imports.
- 56 dynamic import/discovery sites and 32 process sites; all previously documented production and test boundaries remain present.
- 48 example keys and 75 config-like literal keys; only `app_name` has no Python literal occurrence.
- `uv.lock` is present in the tracked checkout; dependency test-extra parity is exact in both directions.
- 527 tracked paths; 391 manifest-listed paths plus the manifest file; 135 tracked paths are absent from the older checked-in manifest snapshot. All 110 package-builder required paths exist.
- The package builder continues to generate a fresh manifest inside the archive; the checked-in release manifest remains a historical snapshot.

This scan is the final static audit snapshot before Comprehensive Run #2189. The run must validate the same lock-bearing source, including the corrected Windows Qt heartbeat test and clean package/installer smoke.


## 26. Final Phase 1 comprehensive acceptance — Run #2189

**13/13 jobs passed.**

Comprehensive Validation Run #2189 completed successfully on lock-bearing source SHA `7e5d01579d270a7da8bf8c2b66d34362ff881632`.

- Linux Python 3.11–3.14 regression/compile matrix: passed.
- Windows Python 3.11–3.14 regression, SQLCipher, DPAPI and ACL matrix: passed.
- Additional Windows Python 3.14 core compatibility: passed.
- Android companion Gradle assembleDebug and unit tests: passed.
- Linux and Windows dependency lock/check, pip-audit and CycloneDX SBOM jobs: passed. Main and Qwen ASR dependency reports contained zero known vulnerabilities.
- Windows clean source + dependency evidence package build: passed.
- Disposable Windows installer exercise and packaged-source regression suite: passed; 1,901 tests ran with 2 expected real-model/tooling skips. The Qt heartbeat correction passed.
- Package artifact: `vice-phase1-test-package-7e5d01579d270a7da8bf8c2b66d34362ff881632` (2,884,587 bytes). Android debug artifact also uploaded.

This run includes the committed `uv.lock`, patched `uv==0.13.4`, dependency manifests and the corrected test-only Qt heartbeat threshold. It supersedes the failed/partial Run #2187 and 12/13 Run #2188. Phase 1's technical audit, dependency, package and CI exit gates are satisfied. Physical HP Victus microphone/voice/GUI acceptance remains a separate hardware-validation item in later phases and is not claimed here.
