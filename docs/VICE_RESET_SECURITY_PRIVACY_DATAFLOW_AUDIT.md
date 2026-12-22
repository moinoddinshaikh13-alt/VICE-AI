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
5. **High-priority data-at-rest gap:** live desktop database encryption is OFF by default. Windows ACLs restrict the database directory to the current user, but SQLite content remains readable to processes running as that user. SQLCipher, DPAPI key storage, encrypted backups and key recovery/rotation exist, but the active supplied PySide6 UI exposes encrypted backup and not the full migration/recovery/key-rotation workflow that exists in the legacy Tk interface.
6. The BYOK/cloud-provider layer is not implemented. There is no current cloud LLM fallback or API-key vault; do not enable cloud model routing until the separate provider, credential-vault, egress and cost-control design is implemented.
7. Dependency audit Run #2191 found Pillow 13.0.0 affected by CVE-2026-137940. The vulnerable API is not used by VICE's current runtime source and a regression guard was added, but this is a reachability mitigation—not a patched dependency. The comprehensive dependency/package gate remains blocked.

## Data-flow map

| Capability | Data entering the path | Destination / egress | Current controls | Remaining concern |
|---|---|---|---|---|
| Chat and task planning | User text, bounded conversation context | Local Ollama on loopback | Strict loopback URL validation; HTTP proxy environment disabled; no remote fallback | Database at-rest encryption is off by default |
| Voice / ASR / wake word / TTS | Microphone audio and recognized text | Local ASR/wake/TTS runtimes and local Ollama | Local model lanes; Faster-Whisper cache uses local-only loading; no automatic cloud ASR/TTS path observed | Physical device and long-session acceptance remains open |
| Documents | Selected PDF/DOCX/XLSX/TXT contents | Local extraction and local Ollama | Bounded file sizes/pages/sheets/rows/text; no cloud document endpoint observed | Content persists in local conversation history unless deleted |
| Local vision / OCR | Selected image bytes and user question | Pillow preprocessing, local Ollama loopback, local Tesseract | File-root restrictions, symlink rejection, source/output size bounds; no remote image endpoint | Pillow CVE exception remains until fixed release/patch; image processing should remain local |
| Browser automation | User-approved URL, page text, user-entered search query | Public websites via pinned proxy | Public IP validation, DNS pinning, redirect revalidation, private/loopback rejection, method allowlist, no WebSockets, cross-host restrictions after typing, downloads disabled, isolated browser context | Websites receive the requests/search terms the user intentionally sends; browser persistence is opt-in and retains cookies/site state |
| Diagnostics | Local config, Ollama inventory, DB integrity and installed modules | Local process and loopback Ollama only | Local report; no report upload; Ollama endpoint must be loopback | Continue reviewing all diagnostics/log call sites |
| Android pairing / chat | Pair code, paired-device token, phone chat, approved action | HTTPS over local LAN to VICE PC; local Ollama thereafter | TLS 1.2+, exact certificate fingerprint pin, HMAC-signed requests, timestamp/nonce replay checks, persistent nonce store, rate limits, bounded per-device in-memory chat sessions | Physical Poco/HP LAN and Windows Firewall acceptance remains open |
| Android notification history | Notification content granted by Android notification access | Android app private storage only | Per-record AES-GCM; wrapped key in Android Keystore; strong biometric required to decrypt; max 20 records; app backup disabled; never forwarded to PC | Verify on-device biometric/key invalidation and uninstall/re-pair behavior |
| Phone-to-PC transfer | User-selected phone file | `Documents\\ViceTransfers` on PC | Authenticated upload, bounded request, SHA-256, sanitized basename, atomic exclusive write, 512 MiB quota, no automatic deletion | Uploaded files remain until user removes them; no automatic malware scanning |
| PC-to-phone share | Files manually placed in `Documents\\ViceShare` | Authenticated paired phone over LAN | Explicit shared folder, bounded downloads, authenticated route, no arbitrary path read | User must understand that placing a file in the share folder exposes it to paired devices |
| Runtime logs | Operational events and error types | Local rotating log under VICE root | 1 MB × 3 rotation, redaction of secrets/query strings/paths, exception detail suppression, current-user ACL on Windows | Audit all log call sites for accidental content-bearing arguments |
| Database and memory | Conversations, summaries, memories, reminders, task/audit history, device metadata | Local SQLite by default; SQLCipher when explicitly enabled | Windows current-user ACL; encrypted backup; protected DPAPI key; key rotation/recovery support | Encryption off by default; current supplied UI does not expose full migration/recovery/rotation |

## Storage and key management findings

### Live database

- `database_encryption_enabled` defaults to `false` when absent and is false in the shipped example configuration.
- With encryption disabled, VICE opens ordinary SQLite. On Windows, the dedicated database directory and existing DB/WAL/SHM/journal files are hardened to the current Windows user ACL.
- This is useful against other local accounts, but it is not equivalent to encryption: another process running as the same user can read the database.
- SQLCipher helpers fail closed; they do not silently fall back to plaintext when encryption is enabled.
- The migration path creates a passphrase-encrypted pre-migration backup, a DPAPI-protected 256-bit master key, a separately passphrase-protected recovery envelope, and a validated SQLCipher staging database before replacing the live file.
- The migration/key-rotation/recovery command workflow is present in the legacy Tk entry point. The active supplied PySide6 UI currently has encrypted backup controls but no equivalent complete migration/recovery/rotation workflow.

**Decision required before implementation:** design a first-run default for new installations and a safe migration experience for existing plaintext databases. Do not flip the flag or migrate the user's live database silently. SQLCipher must be installed and a separately stored recovery file verified before the live DB is replaced.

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

## Dependency-security exception and gate

- [CVE-2026-137940](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) affects Pillow 13.0.0's `ImageMath` integer division/modulo edge case.
- Upstream fix: [f1d7ae17507a9131ee5f7599dd045a6ef4d40e08](https://github.com/python-pillow/Pillow/commit/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08).
- Pillow 13.1.0 remains unreleased as of this audit date; do not pin an unpublished version.
- Current VICE runtime source uses Pillow only for ordinary image decode/verify, EXIF transpose, thumbnail, RGB conversion and JPEG encoding/OCR. No `PIL.ImageMath` import/call was found. `tests/test_local_vision.py` now has an AST regression guard against introducing that API.
- Run #2191 passed all 10 Linux/Windows Python and Android jobs but failed the dependency audit; Windows dependency audit and Windows package/installer smoke were skipped. Do not report a clean dependency audit.

## Open P0 security tasks

1. **SEC-01 — Complete egress/data-flow review:** verify every runtime network path, browser redirect/DNS-rebinding/WebRTC behavior, model download route, log call site and companion endpoint. Add negative tests for private IPs, DNS rebinding, redirects, non-GET requests, WebSockets and cross-host data entry.
2. **SEC-02 — BYOK vault and provider boundary:** not implemented. Define credential storage, DPAPI/OS vault protection, prompt/data egress policy, explicit cloud consent, cost ceilings and per-provider disable controls before adding any cloud provider.
3. **SEC-03 — Database encryption and recovery UX:** make SQLCipher available in the supported install path, decide the encrypted-by-default policy for new installs, add a complete supplied-UI migration/recovery/rotation workflow, and test backup restoration/key loss/power loss without touching existing user data.
4. **SEC-04 — Data inventory/deletion/retention:** include DB, browser profile, logs, model caches, local config, backups, transfers and exports. Define user-visible retention/deletion behavior and ensure no automatic deletion of user-created files.
5. **SEC-05 — Physical authentication and LAN acceptance:** validate Windows Hello on the HP Victus; validate Android strong-biometric pairing/step-up, certificate rotation/re-pair, Windows Firewall Private-only scope, LAN disconnect/reconnect and revoked-device behavior on the Poco.
6. **SEC-06 — Dependency security:** resolve the Pillow advisory when a fixed stable release or reviewed patched-wheel strategy is available; rerun Linux/Windows audits, SBOMs and clean-install/package smoke.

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
- Existing invalid/corrupt key-file recovery remains fail-closed and requires a separate reviewed recovery procedure; the UI only offers direct recovery when the protected key file is verified missing.
- The policy for making encryption the default on new installations remains a separate decision. Existing users are never silently migrated.
- Cross-process exclusion is not enforced by a named OS mutex. The user is instructed to close other VICE instances; multi-process acceptance and crash/power-loss tests on Windows remain open.
