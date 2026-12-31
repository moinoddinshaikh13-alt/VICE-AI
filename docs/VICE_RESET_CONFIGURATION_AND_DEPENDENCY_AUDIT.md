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
- Schema v5 migrates exact former shipped model defaults to `qwen3.5:4b`, preserves customized model names, and configures `qwen3:4b-instruct-2507-q4_K_M` as the fallback. The obsolete standalone `qwen3:4b` is retained only as a legacy migration identifier; it is not an active default or recommended selectable model. Legacy response preference keys migrate into `vice_ui_personalization`.
- Database encryption is read from the explicit `database_encryption_enabled` flag and currently defaults to false if absent. This is a deployment/security posture to resolve, not proof of a data leak.

## 2. Example configuration inventory

The example file contains 48 top-level keys. This section preserves the initial grouped map; the complete per-key static read/write/literal-occurrence and test mapping is recorded in Section 10.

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
- The core `requirements.txt` and `requirements-core.txt` remain identical. The universal `uv.lock` is now committed and checked by Comprehensive Validation; see Section 11 for its exact commit and final run evidence.

## 5. Packaging and release-manifest audit

- Recursive tree at audited HEAD: 520 tracked blobs.
- Checked-in `VICE_RELEASE_MANIFEST.json`: `file_count=392`, 391 listed entries plus the manifest itself.
- All 391 listed paths exist in the current tracked tree.
- At the earlier 520-blob snapshot, 128 tracked paths were not represented in the checked-in manifest. The later 526-path AST snapshot found 134 unlisted paths, and the committed `uv.lock` adds one more (135 at the lock-bearing branch head). The unlisted set includes reset documentation, audit tooling, tests, Android notification additions and workflows. The package builder regenerates the manifest in each release archive; do not hand-edit the checked-in historical snapshot.
- `package_release.py` builds a fresh package manifest by walking the source tree, applying explicit exclusions, verifying a required-file set, hashing included files and checking the generated archive. It deliberately excludes runtime config, databases, logs, caches, local model files, credentials and key material.
- Therefore the checked-in manifest is stale relative to the current tracked tree/package inputs. Do not hand-edit hashes or file_count. Regenerate it only through the package builder in a controlled release/package run and verify archive contents; this audit did not create a package.

### Packaging actions
1. Determine whether the checked-in manifest is intended to describe a committed release artifact or current source snapshot.
2. Run package builder in a clean Windows environment and regenerate manifest/archive as part of a release-validation job.
3. Verify all required files, hidden imports, data assets, Android source inclusion and sensitive-file exclusions.
4. Add a CI check that compares generated manifest with package output and fails on stale committed manifest if that is the intended contract.
5. Keep user config, local database, DPAPI master key, browser state, models, logs and backups excluded.

## 6. Phase 1 closure gaps

At the time this initial dependency audit was written, Phase 1 was not closed. The following evidence gaps have since been resolved by the AST report, dependency/CI changes and Comprehensive Run #2189:
- Exact key-by-key configuration map: completed in Section 10; 48 template keys and 75 config-like Python keys mapped, with test suites and inert/unused keys dispositioned.
- Relative/dynamic imports and process workers: completed by the 300-file AST scan and process-boundary map; zero unresolved relative imports.
- Packaging and dependency lock: universal `uv.lock` committed; 110 required paths present; package archive/installer smoke passed in Run #2189.
- CI workflow-to-test mapping: complete test discovery and 13/13 comprehensive run evidence recorded in the source graph and master.
- Documentation classification: 121-file catalogue and scope notices completed.
- Windows clean-install/package smoke: passed in Run #2189.


At this initial documentation-only checkpoint, no production application source, runtime config, database, installed dependency or model was changed. Later audit work updated test-only code, audit tooling, dependency manifests, the universal lockfile and CI workflow; no user runtime data was changed.


## 7. CI workflow implications

The fast workflow installs both `requirements-core.txt` and `requirements-test.txt`, compiles the application/test trees and runs unittest discovery. The comprehensive workflow additionally covers Python compatibility, Windows SQLCipher/DPAPI/ACL tests, dependency audits/SBOMs, Android Gradle unit tests and a Windows package/installer smoke test. The documentation-only commits made during this audit did not trigger a workflow because the fast workflow ignores docs paths. No fresh CI run is claimed for this checkpoint.


## 8. Static AST audit and configuration/process inventory

A read-only audit tool is now committed at `scripts/vice_reset_ast_audit.py`. It uses Python's `ast` module to resolve static absolute/relative internal imports, enumerate dynamic import/plugin callsites, capture statically visible config reads/writes and subprocess/worker launch sites, inventory tests and compare package requirements with the committed release manifest. `.github/workflows/fast-validation.yml` runs it and uploads the JSON report as a workflow artifact. The exact report and CI result must be attached after the current fast validation completes; the script's report is evidence, not a proof of runtime reachability.

## 9. Dependency security finding

Comprehensive Run #2187 on `0dfe0ba7774253c89850e257bb6006817a42a5d1` generated an ephemeral `uv.lock` and a resolved dependency export. `pip-audit` found three known vulnerabilities in `uv==0.10.0` (PYSEC-2026-4321, CVE-2026-114110 and GHSA-4gg8-gxpx-9rph). The direct dev-security pin was updated to `uv==0.13.4`, the minimum fix version reported by the audit advisories. The corrected pin was verified in Comprehensive Runs #2188 and #2189; main and Qwen audits on Linux and Windows reported zero known vulnerabilities, and SBOMs were generated.


## 10. Configuration read/write/validation/test map

### 10.1 Central configuration lifecycle

Source: `vice/config.py`.

- `CONFIG_SCHEMA_VERSION=2`; `PROMPT_SCHEMA_VERSION=1`.
- `load_config()` loads the local JSON object, applies additive migrations, preserves unknown keys and user-defined values, then normalizes standard Windows known-folder aliases for `search_roots`.
- `_migrate_config()` rejects malformed/negative/future schema versions; migrates former shipped defaults to `qwen3.5:4b`, adds `qwen3:4b-instruct-2507-q4_K_M` as fallback, and preserves custom model choices.
- Missing Live Mode defaults are added without overwriting user values. Boolean fields are type-checked; `live_session_idle_seconds` must be 5–300, `live_turn_start_timeout_seconds` 2–30, and `live_turn_max_seconds` 3–60. Barge-in is explicitly rejected as unsupported, and the uncertain-intent policy currently accepts only `ignore`.
- The system-prompt schema migration preserves the saved prompt and advances only the schema marker. Legacy response preference keys migrate into `vice_ui_personalization`.
- Writes use an RLock, temporary file, fsync and atomic replace; updates preserve unknown keys. The database path is under `%LOCALAPPDATA%\\ViceAI\\vice.db` on Windows.
- Database encryption is a separate flag/readiness path. The example default remains false; this audit does not change that default.

### 10.2 Exact example-key groups and runtime consumers

The full machine-readable report records exact per-key source references and all Python literal occurrences. At the latest AST checkpoint (Run #513, SHA `954b9f8e31e2af8d37d269c13023167d22c056fb`), 48 keys were present in `config.example.json`; 75 config-like literal keys were observed in Python, including 27 runtime-only UI/task-state keys. The report distinguished the following groups:

| Config group | Keys | Main read/write paths | Validation/test suites |
|---|---|---|---|
| Local inference and response | `ollama_base_url`, `model`, `fast_model`, `reasoning_model`, `num_ctx`, `request_timeout_seconds`, `system_prompt`, `response_mode`, `vision_model`, `max_search_results` | Active supplied backend/model router/capability and Android pairing paths; legacy `main.py` and diagnostic PySide6 paths remain separately identified. Model and provider settings are read from config; UI model selection writes through the backend. | `test_model_router.py`, `test_ollama_model_inventory.py`, `test_ai_streaming.py`, `test_pairing_server.py`, `test_conversation_acceptance.py`, `test_search_files.py` |
| Conversation and memory | `conversation_context_chars`, `conversation_summaries_enabled`, `semantic_memory_enabled` | Supplied backend, document service, conversation context and Android pairing server. | `test_conversation_context.py`, `test_supplied_ui_conversation_routing.py`, `test_pairing_server.py`, memory tests |
| ASR, capture and speech output | `vosk_model_path`, `wake_word_model_path`, `asr_language`, `voice_recognition_engine`, `voice_model_size`, `voice_device`, `voice_compute_type`, `voice_initial_prompt`, `voice_max_capture_seconds`, `voice_silence_seconds`, `voice_start_timeout_seconds`, `voice_input_device`, `voice_engine`, `voice_language`, `voice_rate`, `voice_volume`, `voice_id`, `voice_style`, `piper_voice_id` | Shared supplied voice engine plus explicit legacy/diagnostic paths; main UI/backend writes persisted TTS and device preferences. ASR engine selection is distinct from LLM selection. | `test_asr.py`, `test_asr_setup.py`, `test_wakeword.py`, `test_voice.py`, `test_voice_lifecycle.py`, `test_config_preferences.py`, voice settings/manager suites |
| Live conversation | `live_mode_enabled`, `live_session_idle_seconds`, `live_turn_start_timeout_seconds`, `live_turn_max_seconds`, `live_barge_in_enabled`, `live_intent_uncertain_policy`, `live_show_listening_indicator` | Supplied main window writes the opt-in flag and reads idle/turn bounds. `vice/config.py` owns the central validation; barge-in remains unsupported and uncertain-intent policy is fail-closed. | `test_config_migrations.py`, `test_live_session.py`, `test_supplied_ui_voice_state.py`, conversation routing tests |
| Data roots and schema/security | `search_roots`, `database_encryption_enabled`, `config_schema_version`, `system_prompt_schema_version` | Config migration/known-folder resolution, file and document services, diagnostics and security settings. | `test_config_migrations.py`, `test_config_preferences.py`, `test_config_encryption_flag.py`, SQLCipher integration tests, file/document tests |
| Notifications and scheduler | `windows_notifications_enabled`, `workflow_scheduler_enabled`, `workflow_scheduler_paused`, `workflow_scheduler_background_enabled` | Notification settings, scheduler worker, startup and supplied backend/UI. | `test_notification_settings.py`, `test_scheduler_worker.py`, scheduler notification tests |
| App metadata | `app_name` | No Python literal occurrence or static consumer was found. | No direct test found; treat as unused template metadata unless a non-Python consumer is demonstrated. |

### 10.3 Explicitly unresolved or unsupported configuration semantics

- `app_name` has no Python literal occurrence in the AST scan; it is currently template-only metadata.
- `live_show_listening_indicator` is defaulted and type-validated and appears in migration tests, but no active runtime read was found in the scanned Python source.
- `live_barge_in_enabled` is validated and rejected when true; do not advertise barge-in as implemented.
- `live_intent_uncertain_policy` is validated and currently supports only `ignore`.
- Keys such as `vision_model`, `max_search_results` and `voice_language` are referenced in the legacy `main.py` path; they must not be mistaken for proof that the default supplied PySide6 path exposes the same feature.
- Dynamic/computed dictionary keys and config values passed through wrappers may not be attributed by a static AST key scan. The report includes literal-occurrence evidence so these cases can be manually checked. No key is removed as part of this audit.

### 10.4 Test and CI evidence

- `tests/test_config_migrations.py`: 9 focused cases covering schema migration, custom-value preservation, Live Mode defaults and safety validation, future-schema rejection, unknown-key preservation and prompt schema migration.
- `tests/test_config_preferences.py`: 9 cases covering atomic/concurrent updates, voice language separation, model migration, custom search roots and known-folder aliases.
- `tests/test_config_encryption_flag.py`: 3 cases covering false default, explicit true and invalid type.
- `tests/test_scheduler_worker.py`: 9 cases covering disabled/paused states, due-work queueing, notification opt-in, mutex lifecycle and shutdown.
- `tests/test_notification_settings.py`: 4 cases covering enable/disable persistence and malformed/invalid config handling.
- The complete test directory is discovered by both Fast Validation and Comprehensive Validation. Exact full-suite run evidence is recorded in the reset tracker and master checkpoint.

The latest AST JSON artifact is attached to [Fast Validation Run #516](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50930039349). The scan includes the `self.cfg` alias used by the legacy Tk path, so `vision_model`, `max_search_results` and `voice_language` are mapped to their `main.py` consumers. The report found only `app_name` without a Python literal occurrence; `live_show_listening_indicator` remains defaulted/validated/tested but has no active runtime read. Test-extra package-name and specifier parity is exact in both directions (no differences), and the committed `uv.lock` is present. This report is static source evidence; a literal occurrence or test name is not, by itself, proof of runtime behavior.


## 11. Lockfile and dependency security validation — Comprehensive Run #2188

- Comprehensive Validation Run #2188 resolved the full universal dependency graph with patched `uv==0.13.4`, ran `uv lock --check --python 3.12`, and successfully committed the generated lockfile to `vice-reset`.
- Lockfile commit: `b0871ec039c8d3c78c7da09d6909d77a2672be0c`; `uv.lock` blob SHA: `767bf5dfb4b831c61727c89eec6f4dbf2897344d`; size 754,955 bytes.
- The resolved main dependency audit and the isolated Qwen ASR dependency audit both completed successfully with zero reported vulnerabilities. The JSON audit outputs list every resolved package with an empty vulnerability list; `uv` resolves to 0.13.4.
- CycloneDX SBOMs were generated for both the main environment and isolated Qwen ASR environment. The run artifact contains `uv.lock`, the resolved requirements export, both pip-audit JSON reports and both SBOMs.
- The dependency job's `contents: write` permission is job-scoped; checkout does not persist credentials, and the token is exposed only to the final step that commits `uv.lock`. Dependency resolution and pip-audit run without the write token in their environment.
- Comprehensive Run #2188 passed the Linux and Windows Python 3.11–3.14 matrices, Windows Python 3.14 core compatibility, Android assembleDebug/unit tests, both OS dependency audits and SBOM jobs. The package archive build and its import/config, PySide6, Sherpa/Pycaw and isolated neural-orb checks passed. The final packaged-source regression suite ran 1,901 tests with one failure: the Qt heartbeat test observed 6 callbacks vs an over-tight threshold of 10 under install-runner load. The threshold was reduced to 3 (multiple callbacks still prove the event loop is responsive) in test-only commit `b215fd82b6ea068e7d699efd16ccfd0d8a0ba9e5`. Run #2188 therefore finished 12/13 jobs. The test-only correction was validated by Fast Run #516 and then by Comprehensive Run #2189 on the lock-bearing SHA `7e5d01579d270a7da8bf8c2b66d34362ff881632`: 13/13 jobs passed, including Windows clean-install/package smoke and 1,901 packaged-source tests (2 expected real-model/tooling skips). The package artifact `vice-phase1-test-package-7e5d01579d270a7da8bf8c2b66d34362ff881632` was uploaded (2,884,587 bytes).


**Final lock-bearing AST checkpoint:** Fast Validation Run #516 on `7e5d01579d270a7da8bf8c2b66d34362ff881632` passed 1,901 tests and Sherpa real-model smoke. The AST report confirms 300 Python files, 114 VICE modules, 172 test files, 859 internal import edges, 56 dynamic/discovery sites, 32 process sites, 527 tracked paths, 135 paths absent from the older checked-in release manifest, all 110 package-required paths present, and `uv.lock` tracked. Comprehensive Run #2189 passed 13/13 jobs, including the Windows package/installer gate.


**Historical dependency and package exit evidence:** [Comprehensive Validation Run #2189](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50930039233) passed 13/13 jobs on the committed-lock source SHA. This was superseded by Run #2191, which exposed a newly published Pillow advisory; see Section 12. Do not use the earlier zero-vulnerability statement as the current dependency status.


## 12. New dependency-security finding — 22 December 2026

**Current status: OPEN — dependency audit and package release gate blocked.**

[Comprehensive Validation Run #2191](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51011380269) ran on milestone SHA `26891269fd14d754c49bc1536cb37613cef77682`. All 10 Linux/Windows Python compatibility/security-matrix jobs and the Android companion build passed. The Linux dependency lock/audit/SBOM job failed; the Windows dependency audit and clean-install/package smoke were skipped because they depend on the Linux dependency gate.

The exported dependency report identified exactly one finding:

- Package: `Pillow 13.0.0`
- Advisory: [CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)
- Affected operation: `PIL.ImageMath` integer-mode division/modulo when an INT32_MIN pixel is divided/moduloed by -1; the result can raise a native arithmetic exception and crash the process. The advisory is medium severity and requires a local/user-interaction path.
- Upstream fix commit: [f1d7ae17507a9131ee5f7599dd045a6ef4d40e08](https://github.com/python-pillow/Pillow/commit/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08). It guards the `INT32_MIN / -1` and `INT32_MIN % -1` cases and adds upstream regression coverage.
- Release availability: as of 22 Dec 2026, Pillow 13.1.0 is still marked unreleased in the [upstream release notes](https://pillow.readthedocs.io/en/latest/releasenotes/13.1.0.html); PyPI lists 13.0.0 as the latest stable release. Do not pin a future/unpublished version.

### VICE reachability assessment

A source-package scan of the tested tree found Pillow usage only in:
- `vice/local_vision.py`: image open/verify, EXIF transpose, thumbnail, RGB conversion and JPEG encoding before sending the image to the local Ollama loopback endpoint.
- `vice/desktop_inspection.py`: image open/thumbnail before local Tesseract OCR.
- Tests that create local fixture images.

No production VICE module imports or calls `PIL.ImageMath`, `ImageMath.lambda_eval` or `ImageMath.unsafe_eval`. The CVE's vulnerable operation is therefore not reachable through the current VICE image-processing paths. A new AST regression test in `tests/test_local_vision.py` rejects future references to the vulnerable API.

This is a **reachability mitigation, not a patched dependency**. Pillow 13.0.0 remains a vulnerable third-party component until VICE moves to an upstream fixed release or a separately built, verifiably patched wheel. No `pip-audit` ignore has been added and no claim of a clean dependency audit is made. Re-run the complete Linux/Windows audit, SBOM and package/installer gates after the fixed release becomes available or a reviewed patch strategy is accepted.
