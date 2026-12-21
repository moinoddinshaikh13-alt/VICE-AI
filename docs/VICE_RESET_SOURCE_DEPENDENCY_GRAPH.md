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
