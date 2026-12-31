# VICE RESET — Security, Privacy and Data-Flow Audit

**Status:** IN PROGRESS — initial source/data-flow pass recorded; security exit criteria remain open.  
**Branch:** `vice-reset`  
**Review date:** 22 December 2026  
**Scope:** Windows desktop, local model lanes, document/vision processing, browser automation, Android companion, storage, logging and dependency security.

This is a source-level audit checkpoint, not an independent penetration test, physical-device acceptance, or certification. The network/data-flow review uses the tested source package at SHA `f8235c3ea5d66e19da908633a8d8da83af918a7c` plus current branch inspection of the changed resolver/test files. No user database, configuration, key, or device was accessed or modified.

## Executive findings

1. VICE's primary chat, voice, ASR, TTS, document-analysis and image-analysis model path is local-first. The Ollama client accepts only exact loopback HTTP endpoints and disables inherited proxy settings.
2. No automatic telemetry, analytics SDK, crash-report upload or background chat-upload path was found in the source scan. Diagnostics explicitly report locally and do not upload.
3. Browser automation is the intentional public-Internet egress path. It uses a DNS-pinned proxy, rejects private/loopback destinations, validates redirects, blocks WebSockets through Playwright's dedicated context WebSocket route, and restricts browser requests to GET/HEAD/OPTIONS. Search terms and browsing requests are still sent to the external sites the user chooses.
4. The Android companion is opt-in. It defaults to localhost; LAN binding requires an explicit choice. Its API uses HTTPS, a manually compared certificate fingerprint, per-device token/HMAC/timestamp/nonce checks, persistent replay prevention, rate limits and biometric step-up for app actions. Android notification history is encrypted locally and is not forwarded to the PC.
5. **High-priority data-at-rest gap:** live desktop database encryption remains OFF by default. Windows ACLs restrict the database directory to the current user, but plaintext SQLite content remains readable to processes running as that user. The supplied PySide6 UI exposes opt-in SQLCipher migration, key rotation, missing-key and invalid-existing-key recovery. Comprehensive Validation #2204 passed all 13 jobs, including four real-Windows DPAPI/SQLCipher/ACL matrix jobs and clean-install/package smoke. Physical Windows/DPAPI acceptance, real-user-database migration, power-loss and cross-process tests remain open. No user database was migrated.
6. The initial BYOK path is implemented on `vice-reset`: Windows Credential Manager, one fixed OpenAI provider/model, DNS-pinned HTTPS, current-message-only per-turn consent, local hard budget reservations/usage ledger and a text-only Responses adapter behind a default-off feature flag. No other provider, voice, background, memory, document, Android or action-execution route is enabled. Fast Validation #51108792291 passed 2,020 tests (19 expected skips) and Sherpa smoke; Comprehensive Validation #51108792163 passed all 13/13 jobs including Windows native Credential Manager/SQLCipher/DPAPI/ACL, Linux Python 3.11–3.14, Android build, dependency/SBOM and clean-install/package smoke. See `docs/VICE_BYOK_SECURITY_REVIEW.md`.
7. Dependency audit Run #2191 found Pillow 13.0.0 affected by CVE-2026-137940. VICE removed Pillow, pytesseract and PyAutoGUI and replaced their uses with Qt QImageReader, MSS, native Windows input and Tesseract CLI stdin. Comprehensive Validation Run #2203 then passed universal lockfile checks, Linux/Windows dependency audits, CycloneDX SBOM generation and Windows package/installer smoke on `507777712d1d15278a19e60d932e273096448262`. SEC-06 is CI-validated; physical package/runtime review remains open.

## Data-flow map

| Capability | Data entering the path | Destination / egress | Current controls | Remaining concern |
|---|---|---|---|---|
| Chat and task planning | User text, bounded conversation context | Local Ollama on loopback | Strict loopback URL validation; HTTP proxy environment disabled; no remote fallback | Database at-rest encryption is off by default |
| Voice / ASR / wake word / TTS | Microphone audio and recognized text | Local ASR/wake/TTS runtimes and local Ollama | Local model lanes; Faster-Whisper cache uses local-only loading; no automatic cloud ASR/TTS path observed | Physical device and long-session acceptance remains open |
| Documents | Selected PDF/DOCX/XLSX/TXT contents | Local extraction and local Ollama | Bounded file sizes/pages/sheets/rows/text; no cloud document endpoint observed | Content persists in local conversation history unless deleted |
| Local vision / OCR | Selected image bytes and user question | Bounded Qt QImageReader, local Ollama loopback, local Tesseract CLI | File-root restrictions, symlink rejection, 20 MB source cap, 32 MP decode cap, bounded JPEG output; no remote image endpoint | Comprehensive Run #2203 passed lock/audit/SBOM/package gates; retain physical Windows OCR/vision acceptance |
| Browser automation | User-approved URL, page text, user-entered search query | Public websites via pinned proxy | Public IP validation, DNS pinning, redirect revalidation, private/loopback rejection, method allowlist, no WebSockets, cross-host restrictions after typing, downloads disabled, isolated browser context | Websites receive the requests/search terms the user intentionally sends; browser persistence is opt-in and retains cookies/site state |
| Diagnostics | Local config, Ollama inventory, DB integrity and installed modules | Local process and loopback Ollama only | Local report; no report upload; Ollama endpoint must be loopback | Continue reviewing all diagnostics/log call sites |
| Android pairing / chat | Pair code, paired-device token, phone chat, approved action | HTTPS over local LAN to VICE PC; local Ollama thereafter | TLS 1.2+, exact certificate fingerprint pin, HMAC-signed requests, timestamp/nonce replay checks, persistent nonce store, rate limits, bounded per-device in-memory chat sessions | Physical Poco/HP LAN and Windows Firewall acceptance remains open |
| Android notification history | Notification content granted by Android notification access | Android app private storage only | Per-record AES-GCM; wrapped key in Android Keystore; strong biometric required to decrypt; max 20 records; app backup disabled; never forwarded to PC | Verify on-device biometric/key invalidation and uninstall/re-pair behavior |
| Phone-to-PC transfer | User-selected phone file | `Documents\\ViceTransfers` on PC | Authenticated upload, bounded request, SHA-256, sanitized basename, atomic exclusive write, 512 MiB quota, no automatic deletion | Uploaded files remain until user removes them; no automatic malware scanning |
| PC-to-phone share | Files manually placed in `Documents\\ViceShare` | Authenticated paired phone over LAN | Explicit shared folder, bounded downloads, authenticated route, no arbitrary path read | User must understand that placing a file in the share folder exposes it to paired devices |
| Runtime logs | Operational events and error types | Local rotating log under VICE root | 1 MB × 3 rotation, redaction of secrets/query strings/paths, exception detail suppression, current-user ACL on Windows | Audit all log call sites for accidental content-bearing arguments |
| Database and memory | Conversations, summaries, memories, reminders, task/audit history, device metadata | Local SQLite by default; SQLCipher when explicitly enabled | Windows current-user ACL; encrypted backups; DPAPI-protected master key; opt-in migration, rotation, missing-key and invalid-key recovery, startup journal recovery | Encryption remains off by default; new invalid-key recovery awaits CI; physical Windows/DPAPI acceptance, cross-process exclusion and power-loss acceptance remain open |

## Storage and key management findings

### Live database

- `database_encryption_enabled` defaults to `false` when absent and is false in the shipped example configuration.
- With encryption disabled, VICE opens ordinary SQLite. On Windows, the dedicated database directory and existing DB/WAL/SHM/journal files are hardened to the current Windows user ACL.
- This is useful against other local accounts, but it is not equivalent to encryption: another process running as the same user can read the database.
- SQLCipher helpers fail closed; they do not silently fall back to plaintext when encryption is enabled.
- The opt-in migration path creates a passphrase-encrypted pre-migration backup, a DPAPI-protected 256-bit master key, a separately passphrase-protected recovery envelope, and a validated SQLCipher staging database before replacing the live file. SQLCipher is available through the pinned `security` extra and `install_security_extras.bat`; it is not installed by the default desktop installer.
- The supplied PySide6 Tools → Data Protection page exposes explicit encryption enablement, key rotation and missing-key recovery. A standalone startup recovery dialog runs before the main window loads chat/reminder data. Pending rotation journals are resolved before the normal database-dependent UI is constructed.
- Fast Validation Run #569 passed 1,928 tests and the Sherpa real-model smoke job. These are CI results, not a physical Windows migration or key-loss acceptance test.

**Decision still required:** decide whether new installations should default to SQLCipher. Existing plaintext databases are not silently migrated, and the current default remains OFF. Do not change the flag or migrate a user's live database without explicit consent and verified, separately stored recovery material.

### Backups and recovery

- Encrypted backups use Scrypt and AES-256-GCM; the passphrase is not stored.
- Legacy plaintext ZIP backup creation is disabled by default and requires explicit caller/UI opt-in with a warning.
- Encrypted key-recovery envelopes use Scrypt + AES-GCM with a 12-character minimum passphrase; recovery material is explicitly user-created and not automatically exported.
- Key rotation stages and validates a replacement encrypted database, writes a DPAPI-protected journal, and has startup recovery logic.
- Never delete recovery files, journals or pre-migration backups as part of automatic cleanup.

### Logs, browser profile and local caches

- Runtime logs are local and bounded. The privacy formatter removes exception details and redacts common secrets, URL query strings and user paths.
- Browser persistence is off by default. When explicitly enabled, Chromium profile/cookie/site state is stored under the VICE user-local application-data directory.
- VICE-managed ASR model, Piper voice, isolated ASR environment and shared Python environment directories are now included in the storage inventory (Fast Validation #528). Faster-Whisper's Hugging Face cache and the external Ollama model store are not VICE-managed directories and remain outside the current inventory; transfer files remain user data on disk.
- Conversation and memory records remain in the local DB until the user deletes them; no global automatic conversation-retention expiry was identified in this pass.

## Authentication and authorization findings

- Desktop sensitive operations are gated by normal action approval plus a fresh Windows Hello user-consent check for the explicit sensitive-operation set. Failures are fail-closed; no weaker fallback is attempted. Physical HP Victus prompt acceptance remains unverified.
- Android remote app launch uses a phone-generated P-256 signing key in Android Keystore with strong biometric authorization. The server challenge is bound to device ID, action ID, certificate fingerprint and a short-lived challenge; invalid signatures cancel after repeated failures.
- Pairing tokens are stored on Android encrypted with AES-GCM and an Android Keystore key. Server stores a token hash, not the raw token.
- The PC companion server has no arbitrary shell, arbitrary path, remote desktop, file-delete or arbitrary file-read endpoint.
- This is step-up protection for sensitive actions, not a general Windows login/MFA gate for opening VICE.

## Dependency-security remediation and gate

- [CVE-2026-137940](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) affects Pillow 13.0.0's `ImageMath` integer division/modulo edge case. The upstream source fix was merged at [f1d7ae17507a9131ee5f7599dd045a6ef4d40e08](https://github.com/python-pillow/Pillow/commit/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08), but no fixed stable Pillow release was available at this checkpoint.
- VICE no longer needs Pillow: local vision uses bounded Qt QImageReader; screen capture uses MSS 10.2.0; visual clicks use native Win32 SendInput with a screen-corner failsafe; OCR invokes the installed Tesseract executable using PNG bytes on stdin and parses bounded TSV output.
- Removed Pillow, pytesseract and PyAutoGUI from pyproject optional extras and the direct system, desktop and test requirements manifests. The AST regression test now forbids PIL imports and ImageMath use across VICE source. Added image decode/scaling, MSS capture, Tesseract transport and native-input tests.
- At this historical checkpoint, the committed uv.lock had not yet been regenerated. This was subsequently resolved by Comprehensive Run #2203; see Section 18 for the verified lock/audit/SBOM/package result.
- Required gate (now passed in CI): Comprehensive Run #2203 checked the universal uv.lock, passed Linux and Windows pip-audit, generated both CycloneDX SBOMs, and passed Windows package/installer smoke. No vulnerability ignore/suppression was used. Physical runtime/package review remains open.

## Open P0 security tasks

1. **SEC-01 — Complete egress/data-flow review:** verify every runtime network path, browser redirect/DNS-rebinding/WebRTC behavior, model download route, log call site and companion endpoint. Add negative tests for private IPs, DNS rebinding, redirects, non-GET requests, WebSockets and cross-host data entry.
2. **SEC-02 — BYOK vault and provider boundary:** BYOK-01..06 implementation and internal source review are complete on `vice-reset`: current-user Credential Manager, fixed OpenAI Responses endpoint, DNS-pinned HTTPS, exact current-message preview/consent, single-use receipts, hard local spend reservations, text-only output and red-team acceptance. Fast Validation #51108792291 passed 2,020 tests (19 expected skips) and Sherpa smoke. Comprehensive Validation #51108792163 passed 13/13 jobs. Manual installed-app/live-provider acceptance remains open. Additional providers remain prohibited pending separate review.
3. **SEC-03 — Database encryption and recovery acceptance:** migration, key rotation, missing-key recovery and startup journal recovery are implemented in the supplied UI/service path and passed Fast Validation #569 (1,928 tests plus Sherpa smoke). SQLCipher is available as an optional pinned security extra. Remaining work: validate the newly implemented invalid-existing-key recovery path in CI; decide the default for new installations; test actual migration, key rotation and recovery on disposable Windows databases and the HP Victus; validate power-loss and cross-process behavior; and verify backup restoration without touching user data.
4. **SEC-04 — Data inventory/deletion/retention:** implemented user-triggered aggregate database inventory, confirmed category-scoped DB deletion for seven categories, and confirmed cleanup of explicitly VICE-owned logs/backups/recovery/browser profile/settings/watchlist. Chat, memories, reminders, tasks, audit and notifications remain until deletion; paired devices require authenticated revoke so live phone chat sessions are cleared. Battery samples expire after 7 days (max 500), and replay nonces expire outside the 180-second request window. Shared model caches, config, database/key material, models/environments, user-selected exports and phone transfer/share folders are not generic cleanup targets. See `docs/VICE_RESET_PRIVACY_RETENTION_DELETION_ACCEPTANCE.md`. Fast Validation #736 and Comprehensive Validation #2206 passed; physical-device, packet-capture and live storage-path acceptance remain open.
5. **SEC-05 — Physical authentication and LAN acceptance:** validate Windows Hello on the HP Victus; validate Android strong-biometric pairing/step-up, certificate rotation/re-pair, Windows Firewall Private-only scope, LAN disconnect/reconnect and revoked-device behavior on the Poco.
6. **SEC-06 — Dependency security:** CI lockfile, all-extras dependency audit, Linux/Windows pip-audit, SBOM and Windows package/installer gates passed in Comprehensive Run #2203. Physical HP Victus package/runtime review remains open.

## Explicit non-actions

- No live user database, config, key, backup, browser profile or Android device was opened or modified.
- No encryption flag was changed; no database migration or key rotation was run.
- No API key was requested, stored or transmitted.
- No telemetry/upload mechanism was enabled.
- No branch was merged or integrated.


## 13. Egress and storage-inventory corrections — 22 December 2026

### Browser WebSocket control

The first source pass found that `_guard_route()` checked `request.resource_type == "websocket"`, but this alone was not a reliable WebSocket interception boundary. Playwright documents dedicated `browser_context.route_web_socket()` support beginning in v1.48; ordinary request routing is a separate API. See the [Playwright 1.48 release notes](https://playwright.dev/python/docs/release-notes#version-148) and [Python BrowserContext API](https://playwright.dev/python/docs/api/class-browsercontext#browser-context-route-web-socket).

VICE now registers `context.route_web_socket("**/*", ...)` before creating/navigating a page and closes every routed socket with policy close code 1008 without connecting it to a server-side peer. The existing pinned proxy remains a second layer. Tests verify the route is registered before page creation and the handler closes without forwarding. Fast Validation Run #525 passed 1,905 tests, including this control.

### Storage inventory

The local privacy inventory now includes VICE-managed ASR model files, Piper voice models, isolated ASR Python environments and the shared Python environment directory. They are inventory-only categories and cannot be deleted through the storage-category deletion helper. Fast Validation Run #528 passed 1,907 tests, including path resolution and non-deletability checks.

The Hugging Face Faster-Whisper cache and the external Ollama model store remain outside the VICE-managed path inventory; these require a separate explicit cache-location strategy before they can be safely enumerated without counting unrelated user models.


## 14. Encryption-state visibility — 22 December 2026

The read-only local security status report now includes the live database-encryption state. When encryption is disabled it explicitly states that Windows current-user ACLs are not equivalent to encryption; when SQLCipher is enabled it identifies the encrypted state. If the config status cannot be read, the report says the status is unavailable rather than guessing.

Fast Validation Run #530 passed 1,908 tests, including assertions for both enabled and disabled report states. This improves visibility only; it does not enable encryption, migrate the database, create a key, or change user data. The supplied UI migration/recovery/rotation gap remains open.


## 14. Opt-in SQLCipher migration workflow added — 22 December 2026

The initial audit's finding that the supplied PySide6 UI lacked the complete database-encryption migration workflow is now partially addressed. The following implementation is present on `vice-reset`:

- `vice/database_protection.py` provides an explicit, opt-in migration orchestrator. It is not called during startup.
- The supplied UI's Tools → Data Protection page now exposes **Enable SQLCipher database encryption**. It asks for two distinct passphrases and a destination for the separate master-key recovery envelope. It warns the user to close other VICE instances and requires explicit confirmation.
- SQLCipher driver preflight runs before creating a backup, DPAPI key or recovery file. If SQLCipher is unavailable, the operation stops without creating artifacts.
- The pre-migration backup is encrypted and explicitly includes paired-device state for this recovery-only operation. Ordinary user-created encrypted backups continue to omit pairing tokens.
- The DPAPI-protected master key is generated/loaded through the existing key store. A separate Scrypt + AES-GCM recovery envelope is exported outside both the live DB directory and the full `LOCALAPPDATA\\ViceAI` data root. The exported file is decrypted and compared with the protected key before migration.
- The existing SQLCipher staged migration is then invoked. Only after it succeeds does the workflow verify and enable the configuration flag, then open the encrypted DB and run a final `PRAGMA quick_check`.
- The entire in-process workflow holds the database RLock so VICE's own DB transactions cannot interleave between backup and migration. The UI warns that other VICE instances must be closed; this is not a cross-process mutex.
- If the migration fails, generated encrypted recovery material is preserved. If migration succeeds but the config flag cannot be committed, the error explicitly says not to restart or delete recovery files and reports their paths.

### Key rotation, missing-key recovery and startup gating

The key-lifecycle surface has since been extended:

- The Data Protection page now displays a verified database/key state and enables only the action appropriate to that state: enable encryption, rotate a verified encrypted key, or recover a missing key.
- Key rotation creates a full encrypted pre-rotation backup including pairing state, exports a new passphrase-protected recovery envelope, and uses the existing journaled/staged SQLCipher rotation service. The new key is validated with a final integrity check.
- Missing-key recovery verifies that the selected recovery envelope opens the encrypted database and passes `PRAGMA quick_check` before installing the key through Windows DPAPI. It refuses to overwrite any existing key file.
- A standalone startup recovery dialog runs before `ViceMainWindow` is constructed. This is necessary because normal window initialization loads chats and reminders from the database; without the key, the normal UI cannot start. The recovery dialog uses a background worker and cannot be closed while verification is running.
- Startup also detects pending rotation journals and invokes the existing journal recovery before normal database-dependent UI loads.
- The status inspection was corrected to avoid calling `database.connect_database()`, because that startup path can mutate a pending rotation journal. It reads the protected key and uses a direct encrypted connection for integrity checking; a pending journal is reported without mutation.
- A source-level correction replaced a mistakenly double-escaped SQLite header literal with the shared exact `_SQLITE_HEADER` constant. This was necessary for correct plaintext/encrypted state classification.

### Validation and remaining limitations

- [Fast Validation Run #569](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51021336810) passed **1,928 tests**; both jobs passed, including Sherpa real-model keyword/acoustic smoke. The tests cover migration orchestration, SQLCipher preflight, rotation/recovery service contracts, status/header mismatch, pending journal non-mutation, startup recovery gating and UI controls.
- No live user DB/config/key was opened or changed. No physical Windows SQLCipher migration or key-recovery exercise has been performed.
- Existing invalid/corrupt key-file recovery has now been implemented on `vice-reset`: the recovery envelope is authenticated and must pass SQLCipher integrity before the old key is considered; a key that still opens the DB is never replaced; an invalid regular key file is moved intact to a unique quarantine path before DPAPI installation. Startup and Tools → Data Protection expose the explicit recovery path. Fast Validation #711 passed 1,956 tests (18 expected skips) plus Sherpa real-model smoke. Comprehensive Validation #2204 passed all Linux Python 3.11–3.14 jobs, Android assembleDebug, dependency lock/audit/SBOM and all four Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL jobs. Each Windows job passed 1,956 tests (2 expected skips) and the disposable real-Windows invalid-key recovery harness. The final Windows clean-install/package smoke job remains in progress.
- The policy for making encryption the default on new installations remains a separate decision. Existing users are never silently migrated.
- Cross-process exclusion is not enforced by a named OS mutex. The user is instructed to close other VICE instances; multi-process acceptance and crash/power-loss tests on Windows remain open.


## 15. Database recovery package-integrity gate — 22 December 2026

A packaging review found that the source package builder recursively included the new database-protection files, but its explicit `REQUIRED` set did not name them. This meant a future packaging regression could omit a critical recovery module without the package builder's required-file check identifying the omission.

Corrected `package_release.py` to require the supplied startup recovery dialog, background worker, database-protection orchestrator, DPAPI key store, recovery envelope, key-rotation service, SQLCipher backend, security settings, Windows ACL helper, security dependency manifest, security-extra installer and their related tests. Extended `tests/test_package_release.py` to assert that these files are present in both Android-inclusive and Windows-only package archives.

Fast Validation Run #571 passed 1,928 tests and both jobs, including Sherpa real-model keyword/acoustic smoke. Both Android-inclusive and Windows-only package tests confirmed the database recovery modules, security dependency manifest, installer and related tests are present in the archives. No live user data was accessed or modified.


## 16. P0 security remediation continuation — 22 December 2026

### BYOK design completed

The provider and credential-vault threat model is documented in `docs/VICE_BYOK_CREDENTIAL_VAULT_DESIGN.md` and `docs/VICE_BYOK_SECURITY_REVIEW.md`. BYOK-01..06 implementation exists: Windows Credential Manager Generic Credentials, one fixed OpenAI host/path/model, DNS-pinned HTTPS, default-off cloud selection, current-message-only per-request consent, local spend reservation/ledger, text-only output, red-team coverage and internal source review. Comprehensive Validation #51108792163 passed 13/13 jobs. No live API key or provider request was used.

### Pillow dependency removal — historical checkpoint (superseded by Section 18)

A source/dependency review found Pillow was present only for local image decode/resize/OCR and indirectly through PyAutoGUI/pytesseract. Those functions have been moved to bounded Qt QImageReader, MSS 10.2.0, native Windows SendInput and local Tesseract CLI over stdin. Pillow, pytesseract and PyAutoGUI were removed from the direct pyproject, desktop, system and test manifests. New regression tests cover image decoding/scaling, MSS capture, Tesseract TSV transport, native click/failsafe and absence of PIL imports.

At this historical checkpoint the universal uv.lock still required regeneration. Comprehensive Run #2203 later passed the lock, audit, SBOM and package gates; see Section 18.

### Real Windows acceptance harness

Added `scripts/windows_security_acceptance.py`, which uses an isolated temporary app-data/config/database/key/backup sandbox to exercise real Windows DPAPI, SQLCipher migration, key rotation, missing-key recovery, integrity and ACL behavior. The comprehensive Windows matrix runs it for each supported Python version and uploads its report. This does not touch the user's live database or key. Hosted-runner evidence is not physical HP Victus acceptance; that remains a manual target-device gate.

To perform the physical HP Victus check after updating the working tree to `vice-reset`, open PowerShell in the repository root and run:

```powershell
.\.venv\Scripts\python.exe scripts\windows_security_acceptance.py
```

The script requires the SQLCipher security extra and Windows DPAPI. It creates and removes a unique temporary sandbox; it does not open the configured live VICE database, current key or existing backups. A successful JSON result should report every check as true. Keep the output as acceptance evidence. Do not use the script to migrate the personal database.

### Current blockers

- SEC-01: complete egress/log-callsite and physical Android/LAN/Windows review remains open.
- SEC-02: design complete; implementation and provider tests remain open.
- SEC-03: hosted Windows acceptance pending; physical device, power-loss and multi-process tests remain open.
- SEC-06: CI validation passed in Comprehensive Run #2203; physical HP Victus package/runtime review remains open.


## 17. Network egress route review — source-level result, 22 December 2026

The current source has four intentionally distinct network paths. This is a source review of the current implementation, not a packet capture or physical LAN penetration test.

| Route | Initiator and destination | Source controls found | Evidence/tests |
|---|---|---|---|
| Local inference | Desktop/voice/document/vision clients to local Ollama | Exact loopback endpoint validation; no arbitrary remote host; Ollama requests disable inherited proxy settings | Ollama client contract tests and local vision loopback tests |
| Public read-only browsing/download | User-provided public URL to public HTTP(S) origin | DNS resolution is pinned to numeric public IPs; all returned addresses must be global; redirects are revalidated/re-resolved; HTTPS downgrade, embedded credentials, private IPs and non-default ports are blocked; direct client sends GET only and bounds body size | tests/test_safe_http.py; tests/test_download_manager.py |
| Interactive browser | User-initiated Playwright context through VICE loopback pinned proxy | Proxy validates/pins destination; private destinations blocked; mutating methods and ambiguous framing rejected; redirect targets revalidated; HTTPS downgrade blocked; WebSockets are closed using dedicated route_web_socket; typed data prevents later cross-host navigation | tests/test_pinned_proxy.py; tests/test_browser_automation.py |
| Android companion | Opt-in phone connection to the PC over local HTTPS | Server binds localhost by default; LAN bind requires explicit host choice; TLS 1.2 minimum and certificate fingerprint; per-device token hash, HMAC, timestamp and nonce; nonce acceptance persisted in DB; per-device/route rate limits; bounded body, worker and transfer quotas; phone chat contexts isolated per device; app launch requires local broker approval and biometric step-up signature | tests/test_pairing_server.py; tests/test_step_up_auth.py |

Other network activity:

- Installer/package setup contacts PyPI/GitHub/model-hosting endpoints to retrieve software or model files after the user starts installation. This is software/model download traffic, not conversation or microphone upload.
- Ollama model pulls are requested through the local Ollama service; the model service contacts its configured registry. VICE does not forward chat history as part of model download.
- Browser search planning opens a user-requested search URL in the browser path; search terms are sent to that chosen public search provider.
- The only cloud LLM egress now present is the explicit OpenAI chat path documented in Section 19. There is still no automatic telemetry SDK or background conversation upload path.

### Source-level conclusion

The main public egress routes are user-initiated and separated from local inference. The direct HTTP and browser proxy code includes DNS pinning and redirect revalidation; the Android companion is a separate opt-in local-LAN surface. No code path found in this pass forwards microphone audio, local conversation history or desktop screenshots to a remote inference endpoint.

### Remaining SEC-01 verification

- Complete line-by-line review of all log/exception call sites and model-download manifests remains open; the route review above is not a proof that no accidental content can enter every diagnostic.
- Verify Windows Firewall Private-only scope, certificate rotation/re-pair, LAN disconnect/reconnect, phone revocation and biometric key invalidation on the HP Victus/Poco.
- Perform a packet-capture acceptance with the user’s normal workload and confirm only the listed user-initiated destinations appear. The GitHub runner cannot observe the user's physical network.
- Re-run the network-negative suites on the comprehensive lock-bearing source commit.


### Fast regression result for the imaging-stack replacement

Fast Validation Run #602 passed on code SHA `2c7ad08e649bccc1c32fb656fe6747156476844e`: **1,939 Python tests passed** and the Sherpa real-model keyword/acoustic smoke job passed. The suite includes Qt image decode/scaling, MSS capture, Tesseract stdin/TSV parsing, native Win32 keyboard/mouse event contracts, screen-corner fail-safe and AST checks for forbidden PIL/PyAutoGUI/pytesseract imports in VICE source. This is not the comprehensive dependency audit; uv.lock still requires regeneration and package/SBOM/Windows matrix acceptance.


## 15. Runtime logging call-site review — 22 December 2026

A branch-specific static pass fetched and reviewed all 117 Python modules under `vice/` on `vice-reset` and enumerated direct `logger/log/logging` calls for debug, info, warning, error, exception and critical levels.

Findings:

- No direct logging argument in the inspected call sites intentionally contains chat message text, conversation summaries, prompts, raw audio, document bodies, screenshots, browser page contents, API request/response bodies, pairing tokens or authorization headers.
- The ASR path logs bounded runtime state (engine/device/load/inference timing) and selected failure reasons. The privacy formatter redacts common credential assignments, bearer values, URL credentials/query strings and local/user/network paths.
- VAD and callback paths log exception objects or exception traces in a small number of diagnostic fallbacks. `_PrivacyFormatter.formatException()` suppresses exception detail and traceback text; callback messages are static. The Qwen worker protocol parser logs a static malformed-output message rather than raw worker output.
- Pairing revocation logs only the exception type; pending-action cleanup uses a static message with exception details suppressed.
- The older explicitly selectable PySide6 v10 path contains one system-metrics warning that passes a failure message. It is covered by the same VICE namespace privacy formatter; the message is generated by the system-metrics task, not from user content.
- Windows network/power and scheduler call sites log event type, status code, counters or exception class rather than payloads.

**Conclusion:** no direct user-content logging defect was identified in this static call-site pass. This is not a proof that every third-party/native library is silent, nor a review of the contents of the user's existing runtime log. Keep physical log review and runtime packet/log capture in the device-acceptance gate. The formatter's regex redaction is defense in depth, not a substitute for keeping sensitive values out of log arguments.

## 16. External model cache ownership boundary — 22 December 2026

The current VICE storage inventory intentionally includes VICE-managed ASR/Piper model folders and VICE-managed Python environments, but does not recursively scan or delete the shared Hugging Face cache or the external Ollama model store. Those locations can contain models downloaded by other applications or manually by the user; treating them as VICE-owned would risk deleting unrelated data.

The inventory/deletion contract remains:

- Keep external Hugging Face and Ollama model stores outside VICE-managed deletion categories.
- If they are surfaced in a future storage view, resolve only the configured/default cache root and report it as **externally managed / shared**, with read-only aggregate metadata. Do not enumerate model names or inspect model contents unless the user explicitly asks.
- Never delete, prune or relocate external model caches from VICE's privacy cleanup controls. Give the user an explicit manual path and explain that Ollama models may be shared with other apps.
- User-selected exports and files in the explicit phone-share folder remain user-managed data, not disposable cache.

The Data Protection page initially provided only a user-triggered, read-only aggregate inventory. That was insufficient because database and file deletion helpers were not user-accessible. The UI now exposes confirmed category-scoped database deletion and VICE-owned file cleanup; the updated retention/deletion contract is recorded in Section 21. Shared model caches, user-selected exports and phone transfer/share folders remain outside VICE cleanup.


## 18. Comprehensive dependency-security and Windows package gate — 22 December 2026

Comprehensive Validation Run #2203 completed successfully on commit `507777712d1d15278a19e60d932e273096448262`, with all **13/13 jobs successful**. The verified job set includes:

- Linux Python 3.11, 3.12, 3.13 and 3.14 compatibility suites.
- Windows Python 3.11, 3.12, 3.13 and 3.14 SQLCipher/DPAPI/ACL suites.
- Dependency lock, Linux dependency audit and SBOM.
- Windows dependency audit and SBOM.
- Android companion `assembleDebug`.
- Windows clean-install smoke and Phase 1 package.

The run published Linux/Windows dependency-security reports, four disposable Windows security-acceptance reports, the Phase 1 test package and the Android debug artifact. This closes the CI portion of SEC-06 and corroborates the Phase 1 exit record. It does not constitute physical HP Victus runtime acceptance, review of the final release artifact by the user, or an Android device security test.



## 19. Read-only storage inventory surfaced in Data Protection — 22 December 2026

The supplied UI's Tools → Data Protection page now has a **Refresh local storage inventory** action. It dispatches the existing bounded `storage_inventory()` helper through the background-worker service only after the user requests a refresh, keeping the GUI thread responsive. It displays category, file/folder counts, aggregate bytes, and the resolved local path. It does not open file contents and does not expose a delete action. Categories that hit the scan cap are visibly marked as truncated.

The UI explicitly excludes shared Hugging Face/Ollama model caches and user-selected exports from VICE-managed inventory and states that they are not removed by VICE cleanup. The helper continues to filter the global temporary directory by VICE-owned audio filename prefixes and the database directory by VICE database filename prefixes; it does not recursively inventory those shared roots.

Fast Validation Run #694 passed on UI/test SHA `c01f17ac3b316b2f459f1cc417161958ee318c5c`: **1,952 tests passed (18 expected skips)** and Sherpa real-model keyword/acoustic smoke passed. Run #696 passed on the follow-up asynchronous-worker change at `c2493ebe558e75eda04e06fd8014db0bfa43e60e`, again with **1,952 tests passed (18 expected skips)** and Sherpa smoke passed. The new static UI contract test passed in both runs. This verifies the integration contract and regression suite; physical UI responsiveness and real storage-path review on the HP Victus remain open. SEC-04 remains open for retention semantics, user-managed phone-transfer/share explanation and final device acceptance.


## 20. Invalid protected-key recovery — implementation checkpoint, 22 December 2026

The previous recovery path handled a missing key file but deliberately refused any existing key file, even when DPAPI could not unprotect it or it could not open the encrypted database. The service and both supplied UI entry points now support explicit invalid-key recovery.

Safety order:

1. Authenticate the user-selected `.vicekey` recovery envelope.
2. Open the live encrypted database with the recovered key and require `PRAGMA quick_check = ok` before touching the existing key file.
3. If an existing key is present, independently test it. If it still opens the database and passes integrity, refuse replacement even when the invalid-key option was requested.
4. If the existing key fails, require the explicit invalid-key recovery path and move the original file to a uniquely named sibling quarantine file using exclusive destination reservation and an identity recheck. Original bytes remain preserved.
5. Install the recovered key using the existing DPAPI store's exclusive-create behavior, then reopen the configured database and run a final integrity check.

If installation fails immediately after quarantine, the service attempts to restore the original key to its active path; if that cannot be done, the error retains the quarantine path. A symbolic-link or non-regular key path is not replaced. A corrupt database cannot trigger quarantine because the recovery key must pass the first integrity check.

Regression tests cover successful invalid-key quarantine, refusal to replace a valid key, and refusal to quarantine when the recovery key fails database integrity. Fast Validation #711 and Comprehensive Validation #2204 passed; all 13 comprehensive jobs succeeded, including Windows clean-install/package smoke. This does not prove cross-process exclusion, power-loss behavior or physical HP Victus DPAPI/SQLCipher acceptance; SEC-03 remains open.


## 21. Privacy retention and deletion controls — 22 December 2026

The current supplied UI now offers aggregate database inventory, explicit category-scoped database deletion for seven categories and confirmed cleanup of VICE-owned storage files. Paired-device removal is deliberately restricted to the authenticated companion unpair/revoke flow because that flow clears live in-memory phone chat sessions; generic row deletion is refused.

### Database deletion categories

- Chat history and conversation context (messages, conversations, summaries and conversation action state).
- Saved memories.
- Tasks and saved workflows (task steps, including legacy orphan rows, are explicitly deleted and counted).
- Reminders (one-time and recurring).
- Device/battery history.
- Notifications.
- Audit events.

The UI requires a separate confirmation, runs deletion through the existing background worker and database transaction lock, and refreshes the aggregate inventory. Chat deletion is blocked while an inference worker is active; after successful deletion it clears the supplied UI's in-memory chat list and model summary cache to prevent stale content from remaining available in the running session.

### Paired-device lifecycle exception

Paired-device removal is deliberately not exposed as a generic database delete. The authenticated companion unpair/revoke flow marks the device revoked and clears its in-memory phone chat session. Generic row deletion would bypass that live-session cleanup and could leave a stale session available if the same device identifier were paired again. The database deletion helper therefore fails closed for the paired-device category. Replay nonces expire automatically outside the 180-second request window.

### VICE-managed file cleanup

Confirmed cleanup is exposed only for runtime logs, VICE backup archives, VICE recovery archives, the VICE-only browser profile, browser settings and the app watchlist. The storage helper matches narrow VICE filename patterns for backup/recovery/log files, rejects symlink roots and preserves unrelated files. Browser-profile cleanup is limited to VICE's isolated profile and does not touch a personal browser profile.

The actual ASR temporary path was corrected in the inventory: ASR WAV files are written under `ViceAI/temp/vice-asr-*.wav`, not the process-wide temporary directory. The inventory now scans that VICE-owned directory using a strict prefix and `.wav` suffix filter.

### Retention contract

- Chat, memories, reminders, tasks/workflows, audit history, notifications and paired-device records are retained until authenticated revocation. Battery samples expire after 7 days and are capped at 500; replay nonces expire outside the 180-second request window.
- Runtime logs rotate at 1 MB with three rotated files.
- Stale ASR temporary WAV files older than 24 hours are cleaned when the next ASR temp file is created; normal ASR processing also removes its current temp file.
- Backup and recovery archives are retained until user-directed cleanup. The UI warns that these files may be the only restore/key-recovery path.
- Deleting a DB category does not rewrite existing backups, recovery archives or user-selected exports; those copies must be managed separately.
- User-selected exports and phone transfer/share folders are user-managed. Shared Ollama/Hugging Face caches, VICE-managed models/environments, config, database, master key and pairing TLS material are not generic deletion targets.

### Evidence and remaining gates

New regression coverage is in `tests/test_data_privacy.py`, `tests/test_privacy_storage.py` and `tests/test_supplied_ui_navigation_contract.py`. Existing `tests/test_audio_temp.py`, `tests/test_runtime_logging.py`, browser, safe HTTP and Android pairing tests cover adjacent controls, including authenticated unpair clearing the in-memory phone chat session. Fast Validation #733 passed on source/test snapshot `3057552393e77dca351cda19845a0a083f2c7e81`: 1,965 tests passed (18 expected skips) and Sherpa real-model keyword/acoustic smoke passed. Comprehensive cross-platform/package validation is requested next.

Hosted CI cannot verify the actual HP Victus storage paths, real UI confirmation flow, the user's existing backup/export copies, Windows Firewall or packet capture, nor Poco LAN pairing/revocation. These remain explicit physical acceptance gates. Deletion is not claimed to securely erase SSD wear-levelled blocks, filesystem snapshots, backups or user-managed copies.


### BYOK implementation checkpoint — 2026-12-22

The first vault implementation slice is recorded in `vice/credential_vault.py` and `tests/test_credential_vault.py`. It uses the current Windows user's Generic Credential store, fixed provider identifiers, deterministic namespaced targets, bounded UTF-8 secrets, native add/read/delete APIs and no non-Windows production fallback. The release package gate explicitly requires the module and tests. Fast Validation run 51099952974 was queued for the source/test changes at the time this checkpoint was written; no passing result is claimed here. Remaining BYOK transport, adapter, consent, budget, UI and routing gates are still open. No cloud egress is enabled.


## 19. BYOK-02 through BYOK-06 source review — 22 December 2026

The initial cloud route is intentionally narrower than the approved long-term hybrid architecture:

- **Only OpenAI** is registered, at the fixed `api.openai.com:443/v1/responses` endpoint, with the reviewed `gpt-6-luna` model. The user cannot supply a URL, port, path or arbitrary model.
- DNS resolution rejects any answer set containing a non-global address. VICE connects to one numeric address, preserves the provider hostname for TLS SNI/certificate verification, uses a direct socket without proxy environment inheritance, rejects redirects and never retries a POST.
- The transport bounds requests to 256 KiB and responses to 1 MiB, uses bounded connect/read timeouts, supports cancellation, and accepts only uncompressed JSON success responses.
- The chat composer defaults to Local. Cloud is disabled in configuration by default and must be enabled explicitly in Settings. The user must select OpenAI for a turn and approve a modal showing the exact current message, model, output cap and estimated cost.
- The cloud payload contains only the current user message. Previous turns, system prompts, memories, documents, files, screenshots, audio, browser state, task plans and local runtime context are excluded. Payload receipts are digest-bound, expire after 120 seconds and are single-use.
- The adapter sends text messages with `store:false`, no tools and a bounded output cap. Function/tool output, non-text output and incomplete/malformed responses are rejected. Cloud output cannot invoke the local action broker or desktop automation.
- The local usage ledger is in the VICE database. It stores provider/model, time, token counts, reserved/actual micro-USD, status and a sanitized provider request ID—not prompts or API keys. Tools → Data Protection has a BYOK usage deletion category. The additive table is allowed by backup validation.
- Defaults are USD $0.10/request, $1/day and $5/month. Users may adjust them subject to per-request ≤ daily ≤ monthly. Reservation uses a conservative character-based token estimate plus margin, and the output cap is 512 tokens. Unknown/stale prices fail closed; the local table expires 22 March 2027.
- Ambiguous network outcomes retain the full reservation. No retry, automatic fallback or silent provider switch occurs.

### Source-level review findings

No request key is written to the JSON body, URL, config or usage table. Transport errors are sanitized and response error bodies are not surfaced. The request ID persisted in the ledger is strictly pattern-validated. The BYOK service reads the credential only after the per-request consent and before the budgeted POST. The chat path is separate from the action broker; no tool list is sent.

### Acceptance evidence and residual limitations

Fast Validation #51108792291 passed 2,020 tests (19 expected skips) and the Sherpa real-model smoke. Comprehensive Validation #51108792163 passed 13/13 jobs, including all Linux/Windows Python matrices, native Credential Manager, SQLCipher/DPAPI/ACL, Android build, dependency/SBOM and Windows clean-install/package smoke. The packaged-source regression suite passed 2,020 tests (2 expected skips). The BYOK test suites cover DNS rebinding, endpoint substitution, redirect rejection, cancellation/no-retry, secret egress, consent replay/tampering, context minimization, budget ceilings, tool-call rejection, disabled-feature behavior, config migration, ledger deletion and package inclusion.

Comprehensive Validation #51108792163 passed 13/13 jobs at this checkpoint. No real API key or live provider request was used. Physical installed-app acceptance and a user-initiated live API smoke remain manual checks.

The local spend gate is not a provider-enforced invoice cap: provider invoices remain authoritative, and unexpected pricing/metering/fees can differ from VICE's conservative estimate. Python immutable strings cannot be guaranteed zeroized; malware executing as the same Windows user may access that user's Credential Manager. The ledger contains metadata only; if VICE database encryption is disabled, it inherits the database's existing at-rest protection. This review is internal, not an independent third-party penetration test.



## FreeLLMAPI gateway and Private Mode review — 22 December 2026

The new gateway is a separate egress boundary from direct OpenAI BYOK:

- VICE constructs only `http://127.0.0.1:<port>/v1` from a validated port (desktop default 31415). The client rejects arbitrary hosts/paths, disables requests proxy inheritance, blocks redirects, bounds request/response sizes and accepts only JSON. The gateway key is a separate current-user Windows Credential Manager target named `freellmapi`.
- VICE sends only the current user message to `/chat/completions`, with model `auto:vice-free`, `stream:false`, a bounded output cap and no system prompt, chat history, memory, files, screenshots, audio, browser state, tools or local action payload. Consent warns that the gateway may try multiple upstream providers with the same message. A successful response must identify the actual route through `X-Routed-Via`; fallback metadata is sanitized. Tool/function calls and tool finish reasons are rejected.
- Connection testing performs only `GET /v1/models` and verifies the named alias; it does not send a prompt. No retries or VICE-side mode fallback occur. FreeLLMAPI owns its internal provider retries/failover and quota manager.
- Private Mode is persisted and rechecked by both cloud services at preview/send boundaries. The chat selector is forced to Local AI; cloud choices are disabled. Enabling the lock requests cancellation of an active cloud worker. Cancellation cannot retract a message already received by an upstream provider.
- Direct OpenAI BYOK and its local spend ledger remain separate. Ollama remains the local path and fresh-install default. Voice and local action execution do not route through FreeLLMAPI.

**Residual limitation:** the FreeLLMAPI unified API does not prove that a named chain contains only no-cost models or that upstream accounts cannot incur charges. The user must configure `vice-free` using recurring free/no-payment-method routes and exclude trial credits, payment-dependent/paid routes and privacy-unreviewed providers. VICE explicitly discloses this limitation; no zero-bill guarantee is claimed. The gateway's HTTP loopback service also assumes the local FreeLLMAPI process and user's Windows profile are trusted. Real FreeLLMAPI install, key, profile and request smoke tests are manual acceptance and have not yet been performed.
