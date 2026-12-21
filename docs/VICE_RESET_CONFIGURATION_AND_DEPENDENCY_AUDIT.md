# VICE RESET — Configuration and Dependency Audit

**Initial audit ref:** `vice-reset` at `2c47134b6bffd3c5c927d58542a2fede1075e8de`; follow-up manifest and AST audit changes are recorded below.  
**Date:** 22 December 2026  
**Status:** static source/document audit; runtime configuration not inspected and no tests executed.

## 1. Configuration architecture verified

- `config.example.json` is the first-run template copied to root `config.json` by `install_and_run.bat` when no user config exists.
- `vice/config.py` owns `CONFIG_SCHEMA_VERSION = 2`, `PROMPT_SCHEMA_VERSION = 1`, migration, loading, database path resolution, database-encryption flag reading and serialized updates.
- `load_config()` reads the file, performs additive migration and may atomically write the migrated config. `save_config_updates()` performs locked read/modify/write and atomically replaces the file.
- Unknown keys are retained by migration and update logic; this supports extensions but means the example file is not a complete inventory of all runtime settings.
- Config path is repository/runtime-root `config.json`; database path is `%LOCALAPPDATA%\\ViceAI\\vice.db` when LOCALAPPDATA exists, otherwise repository `data/vice.db`.
- Standard user-folder aliases in search roots are resolved to Windows Known Folder locations. A legacy single Documents default is expanded; explicit custom roots are preserved.
- A config schema newer than the running build is rejected rather than downgraded.
- Live Mode safety settings are explicitly validated: booleans, bounded timeouts, barge-in must remain disabled, and uncertain-intent policy must be `ignore`.
- Migration changes only the former shipped `qwen3:4b` defaults for `model`, `fast_model` and `reasoning_model`; customized model names are preserved. Legacy response preference keys migrate into `vice_ui_personalization`.
- Database encryption is read from the explicit `database_encryption_enabled` flag and currently defaults to false if absent. This is a deployment/security posture to resolve, not proof of a data leak.

## 2. Example configuration inventory

The example file contains 48 top-level keys. Grouping below follows their purpose; exact consumers for every key are not yet proven. “Consumer mapping open” means the key was observed in the shipped template but a complete read/write/call-site search across all modules and UI settings has not yet been completed.

| Group | Keys | Audit observation |
|---|---|---|
| Identity and inference | `app_name`, `ollama_base_url`, `model`, `request_timeout_seconds`, `num_ctx`, `system_prompt`, `fast_model`, `reasoning_model`, `response_mode`, `vision_model` | Ollama client is loopback-only; model router is local model selection, not provider routing. Full per-key consumers and UI writers remain open. |
| File search | `search_roots`, `max_search_results` | Config loading normalizes roots and Windows Known Folder aliases. Exact readers and permission boundary need full mapping. |
| Wake word / ASR | `vosk_model_path`, `wake_word_model_path`, `asr_language`, `voice_recognition_engine`, `voice_model_size`, `voice_device`, `voice_compute_type`, `voice_initial_prompt` | Separate wake-word and ASR execution paths; Vosk path retained in config but must not be assumed active for full-sentence transcription. |
| Capture / live session | `voice_max_capture_seconds`, `voice_silence_seconds`, `voice_start_timeout_seconds`, `live_mode_enabled`, `live_session_idle_seconds`, `live_turn_start_timeout_seconds`, `live_turn_max_seconds`, `live_barge_in_enabled`, `live_intent_uncertain_policy`, `live_show_listening_indicator`, `voice_input_device` | Live settings are validated; barge-in and uncertain policy fail closed to unsupported values. Voice device identity/recovery needs Windows acceptance. |
| TTS | `voice_rate`, `voice_volume`, `voice_id`, `voice_engine`, `voice_style`, `voice_language`, `piper_voice_id` | Piper/Windows engine selection exists; exact UI write and runtime read sites still need exhaustive mapping. |
| Conversation / memory | `conversation_context_chars`, `conversation_summaries_enabled`, `semantic_memory_enabled` | Context and semantic memory have separate paths; summary and semantic ranking tests exist. |
| Notifications / storage | `windows_notifications_enabled`, `database_encryption_enabled` | Both default false in example. Verify user-facing opt-in, encryption-key lifecycle and migration behavior before changing defaults. |
| Workflow scheduler | `workflow_scheduler_enabled`, `workflow_scheduler_paused`, `workflow_scheduler_background_enabled` | Scheduler service and worker are distinct runtime paths; complete config writer and worker startup mapping remains open. |
| Schema | `config_schema_version`, `system_prompt_schema_version` | Managed by migration; direct writes to config_schema_version are rejected. |

## 3. Configuration risks and actions

| ID | Finding | Severity / status | Required action |
|---|---|---|---|
| CFG-01 | Example config has 48 keys, but unknown/runtime-created keys are preserved and UI personalization migrates legacy keys. | Coverage gap — open | Build full key registry from all reads, writes, UI controls, migrations and tests; do not treat example JSON as exhaustive. |
| CFG-02 | Only Live Mode and schema/prompt migration controls are clearly validated in the inspected config module. | Validation gap — open | Inventory type/range/enum validation for every setting; define safe defaults and fail-closed behavior. |
| CFG-03 | `database_encryption_enabled` is false in the example and absent flag reads as false. | Security posture — open | Decide whether encrypted DB becomes default for new installs; document recovery/key lifecycle and compatibility before changing. |
| CFG-04 | Config lives at runtime root while database is under LOCALAPPDATA. | Data-location design — understood, acceptance open | Verify ACLs, backup/restore and package exclusion on Windows. |
| CFG-05 | Existing config migration preserves user values and unknown keys. | Positive design evidence | Add migration tests for custom/unknown keys and forward-version rejection; preserve this behavior. |
| CFG-06 | Model config keys select Ollama models; no provider abstraction or BYOK credential setting is evidenced. | Architecture gap | Keep Phase 7 implementation separate; add provider policy, key vault, egress policy and cost safeguards only after security design. |

## 4. Dependency and installation audit

### Core
- `requirements.txt` and `requirements-core.txt` were identical in the inspected snapshot: requests, pypdf, python-docx, cryptography, psutil and tzdata, all pinned.
- `pyproject.toml` project dependencies mirror that core set and declares Python `>=3.11,<3.15`.
- `install_and_run.bat` selects Python 3.11–3.14 (or an explicitly requested supported version), prepares a shared environment, checks the supplied PySide6 workspace imports, creates config from the example if absent, runs model setup and launches VICE unless install-only mode is requested.
- Existing compatible per-folder environments are preserved; shared environment uses a versioned dependency fingerprint and a Windows junction.

### Optional groups
`pyproject.toml` declares system, security, notifications, documents, browser, desktop, voice, tests and dev-security extras. Separate Windows requirement manifests and setup scripts also exist for desktop, browser, documents, notifications, security, system, voice, Piper and Qwen ASR.

### Dependency-manifest consistency reconciliation
- `pyproject.toml` extras were expanded to include the direct dependencies declared by `document-requirements.txt`, `voice-requirements.txt`, `voice-optional-requirements.txt`, `piper-requirements.txt`, and `dev-security-requirements.txt`.
- The `tests` extra now includes reportlab[shaping] and NumPy; NumPy is pinned consistently at 2.3.2 across the test and voice manifests.
- `system-requirements.txt` now permits Pillow 13 (`Pillow>=11,<14`), matching the pinned manifest and `pyproject.toml`'s `Pillow==13.0.0`.
- The isolated Qwen ASR manifests remain separate by design because they use a dedicated Python 3.12 environment and a separately selected PyTorch wheel index.
- The core `requirements.txt` and `requirements-core.txt` remain identical. A committed universal `uv.lock` is still required; the comprehensive workflow currently generates a temporary lock on the runner rather than checking a committed lockfile.

## 5. Packaging and release-manifest audit

- Recursive tree at audited HEAD: 520 tracked blobs.
- Checked-in `VICE_RELEASE_MANIFEST.json`: `file_count=392`, 391 listed entries plus the manifest itself.
- All 391 listed paths exist in the current tracked tree.
- 128 tracked paths are not represented in the checked-in manifest. The unlisted set includes newer reset documentation, conversation acceptance files/tests, Android notification additions and `.github/workflows/fast-validation.yml`.
- `package_release.py` builds a fresh package manifest by walking the source tree, applying explicit exclusions, verifying a required-file set, hashing included files and checking the generated archive. It deliberately excludes runtime config, databases, logs, caches, local model files, credentials and key material.
- Therefore the checked-in manifest is stale relative to the current tracked tree/package inputs. Do not hand-edit hashes or file_count. Regenerate it only through the package builder in a controlled release/package run and verify archive contents; this audit did not create a package.

### Packaging actions
1. Determine whether the checked-in manifest is intended to describe a committed release artifact or current source snapshot.
2. Run package builder in a clean Windows environment and regenerate manifest/archive as part of a release-validation job.
3. Verify all required files, hidden imports, data assets, Android source inclusion and sensitive-file exclusions.
4. Add a CI check that compares generated manifest with package output and fails on stale committed manifest if that is the intended contract.
5. Keep user config, local database, DPAPI master key, browser state, models, logs and backups excluded.

## 6. Phase 1 closure gaps

This audit is not a claim that Phase 1 is closed. Remaining evidence required:
- Exact key-by-key config read/write/default/migration/validation/test map, including dynamic settings.
- Relative import resolution and full Python AST dependency graph.
- Subprocess/worker executable and IPC mapping.
- Full packaging inclusion and dependency lock parity, including all requirement manifests.
- CI workflow-to-test mapping and current branch workflow result.
- Full documentation classification and stale-reference reconciliation.
- Windows clean-install, package smoke and user-device acceptance evidence.

No application source, runtime config, database, installed dependency or model was changed.


## 7. CI workflow implications

The fast workflow installs both `requirements-core.txt` and `requirements-test.txt`, compiles the application/test trees and runs unittest discovery. The comprehensive workflow additionally covers Python compatibility, Windows SQLCipher/DPAPI/ACL tests, dependency audits/SBOMs, Android Gradle unit tests and a Windows package/installer smoke test. The documentation-only commits made during this audit did not trigger a workflow because the fast workflow ignores docs paths. No fresh CI run is claimed for this checkpoint.


## 8. Static AST audit and configuration/process inventory

A read-only audit tool is now committed at `scripts/vice_reset_ast_audit.py`. It uses Python's `ast` module to resolve static absolute/relative internal imports, enumerate dynamic import/plugin callsites, capture statically visible config reads/writes and subprocess/worker launch sites, inventory tests and compare package requirements with the committed release manifest. `.github/workflows/fast-validation.yml` runs it and uploads the JSON report as a workflow artifact. The exact report and CI result must be attached after the current fast validation completes; the script's report is evidence, not a proof of runtime reachability.

## 9. Dependency security finding

Comprehensive Run #2187 on `0dfe0ba7774253c89850e257bb6006817a42a5d1` generated an ephemeral `uv.lock` and a resolved dependency export. `pip-audit` found three known vulnerabilities in `uv==0.10.0` (PYSEC-2026-4321, CVE-2026-114110 and GHSA-4gg8-gxpx-9rph). The direct dev-security pin was updated to `uv==0.13.4`, the minimum fix version reported by the audit advisories. A new exact-SHA comprehensive audit is required to verify the update; no clean audit claim is made yet.
