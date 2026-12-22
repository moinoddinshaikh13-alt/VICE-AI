# VICE RESET — Architecture Decision Register

**Authority:** `docs/VICE_RESET_MASTER_DEVELOPMENT_PLAN.md`  
**Branch:** `vice-reset`  
**Updated:** 22 December 2026

| ADR | Date | Decision | Status | Rationale / constraints |
|---|---|---|---|---|
| ADR-001 | 2026-12-21 | Keep reset work isolated on `vice-reset`; do not merge/integrate the base branch without explicit approval. | ACCEPTED | Protect working source and preserve reviewable history. PR #28 remains draft. |
| ADR-002 | 2026-12-21 | Use the supplied PySide6 workspace as the default desktop UI; retain explicitly selected legacy paths until reachability and package review prove safe removal. | ACCEPTED | Avoid breaking troubleshooting/compatibility paths. |
| ADR-003 | 2026-12-21 | Keep one shared desktop Chat/Voice request broker and deterministic policy/approval boundary. | ACCEPTED | Shared behavior, consistent authorization and one source of truth for outcomes. |
| ADR-004 | 2026-12-21 | Local Ollama remains the current desktop inference baseline; model selection is not provider routing. | ACCEPTED | No provider adapter/BYOK implementation is evidenced in current active path. |
| ADR-005 | 2026-12-22 | Adopt Hybrid AI with Bring Your Own API Key (BYOK) as the future provider direction. | APPROVED — NOT IMPLEMENTED | Local inference remains available and default. Cloud is optional and explicit; no mandatory paid subscription, no silent fallback, no silent data egress or spend. |
| ADR-006 | 2026-12-22 | Treat every model-input path as a separate egress surface before enabling cloud providers. | ACCEPTED | Chat, Voice, planning, summaries, semantic memory, documents, Android, browser and legacy paths must be governed. |
| ADR-007 | 2026-12-22 | Do not reuse the existing DPAPI local master key as an API credential vault without a separate design. | ACCEPTED | Key purpose, scope, rotation, ACLs, backup and recovery must be independently specified. |
| ADR-008 | 2026-12-22 | Preserve historical documents and unique requirements; reset tracker/master plan are current status authorities. | ACCEPTED | Avoid loss of evidence while resolving contradictory old phase numbers and branch references. |
| ADR-009 | 2026-12-22 | Do not hand-edit `VICE_RELEASE_MANIFEST.json`; regenerate it through `package_release.py` in a controlled package build. | ACCEPTED | Manifest records generated archive contents and hashes; manual edits could misrepresent package evidence. |
| ADR-010 | 2026-12-22 | Do not declare Phase 1 complete until source/config/test/CI/package/documentation audit gaps are resolved or explicitly accepted. | ACCEPTED | Prevent false completion claims. |
| ADR-011 | 2026-12-22 | Keep database encryption default decision open pending key lifecycle, recovery and migration validation. | OPEN | Example config currently defaults encryption off; changing it without a recovery plan risks data loss or lockout. |
| ADR-012 | 2026-12-22 | Align `pyproject.toml` optional extras with the maintained installation manifests. | ACCEPTED — IMPLEMENTED, CI VALIDATED | Test/document/voice/Piper/dev-security extras were reconciled; the flexible Pillow range now admits the pinned Pillow 13 release; dependency-parity regression tests were added. Comprehensive dependency audit remains pending. |

## Decision change protocol
A decision changes only when evidence, trade-offs and impact are recorded here and the master plan is updated. Do not silently reinterpret an approved architecture direction as an implemented feature.

| ADR-013 | 2026-12-22 | Keep a committed universal `uv.lock`; generate/check it in comprehensive CI and commit only the lockfile from the dependency job. | IMPLEMENTED — CI VALIDATED | Lockfile committed at `b0871ec039c8d3c78c7da09d6909d77a2672be0c` (blob `767bf5dfb4b831c61727c89eec6f4dbf2897344d`). Comprehensive Run #2188 resolved and checked the lock; main and Qwen pip-audit jobs reported zero vulnerabilities and both CycloneDX SBOMs were generated. Comprehensive Run #2189 passed 13/13 jobs on the lock-bearing source SHA, including `uv lock --check`, Linux/Windows audits, SBOMs and Windows package/installer smoke.


## Phase 1 exit record — 22 December 2026

The Phase 1 source/config/import/process/test/documentation audit and final CI/package acceptance are closed. Comprehensive Validation Run #2189 passed 13/13 jobs on `7e5d01579d270a7da8bf8c2b66d34362ff881632`. The tracker records all P1-01…P1-12 tasks closed/CI-validated. This does not close cross-phase SEC-01/02/03, model quality, voice/device acceptance, Android security or BYOK implementation.


| ADR-014 | 2026-12-22 | Use Windows Credential Manager Generic Credentials for BYOK secrets; keep provider calls default-off and explicitly consented per request. | DESIGN COMPLETE — BYOK-01 IMPLEMENTED, CI PENDING | BYOK-01 adds current-user Credential Manager storage and password-masked Settings management; no cloud adapter is enabled. Secrets never enter config, SQLite, prompts, logs or backups. Provider URLs are fixed allowlists, transport is DNS-pinned HTTPS, payloads are minimized, costs are bounded, no silent fallback/retry occurs, and cloud output cannot bypass the local action broker. Full design: docs/VICE_BYOK_CREDENTIAL_VAULT_DESIGN.md. No API key was requested or stored. |
| ADR-015 | 2026-12-22 | Remove the vulnerable Pillow/pytesseract/PyAutoGUI dependency chain and replace it with Qt QImageReader, MSS capture, native Windows SendInput and the Tesseract CLI over stdin. | IMPLEMENTED — VALIDATION PENDING | VICE used only basic image decode/resize/OCR and local screenshot/click operations; it did not need Pillow's ImageMath API. Removing Pillow rather than suppressing CVE-2026-137940 reduces dependency attack surface and preserves local vision/OCR/screenshot features through Qt/MSS. Rebuild uv.lock and require clean Linux/Windows pip-audit/SBOM and UI/desktop acceptance before declaring the advisory resolved. |

| ADR-016 | 2026-12-22 | Permit explicit recovery from an invalid existing DPAPI database key only after the separate recovery envelope independently passes SQLCipher integrity; quarantine the original key rather than overwrite it. | IMPLEMENTED — FAST CI + WINDOWS SECURITY MATRIX VALIDATED | A key that still opens the database is never replaced. The original invalid file is moved intact to a unique sibling quarantine path after an identity recheck and exclusive destination reservation. Missing-key behavior remains unchanged. Startup and Tools → Data Protection expose the flow only for the invalid-key status. Fast Validation #711 passed 1,956 tests (18 expected skips) plus Sherpa smoke. Comprehensive Validation #2204 passed the Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL matrix and disposable invalid-key recovery harness; each Windows suite passed 1,956 tests (2 expected skips). The final package smoke is pending. Cross-process/power-loss and physical HP Victus acceptance remain open. |
