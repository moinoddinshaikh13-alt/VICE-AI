# VICE RESET — Privacy, Retention and Deletion Acceptance

**Date:** 22 December 2026  
**Branch:** `vice-reset`  
**Scope:** local desktop data, backups/exports, browser state, diagnostics, temporary audio, Android pairing state and network egress.

This document defines the current retention contract and the evidence required to accept it. It does not claim physical-device or packet-capture acceptance.

## 1. Retention policy

VICE uses **user-controlled retention** for most durable personal data. Chat, memories, reminders, tasks/workflows, audit history, notifications and paired-device records remain until user deletion/revocation. Battery samples expire after 7 days and are capped at 500; replay nonces are pruned when older than the 180-second request window.

This avoids silently deleting user history or scheduled work. The user can inspect aggregate database row counts without exposing record contents and can delete one category from Tools → Data Protection. The deletion operation is explicit, confirmed, category-scoped and executed through the existing database transaction/lock path.

| Data | Storage / retention | User control |
|---|---|---|
| Chats, messages, summaries, conversation action state | Local VICE SQLite/SQLCipher database; no automatic expiry | Delete **Chat history and conversation context**. The operation removes the persisted rows and clears the supplied UI's active chat list and summary cache. |
| User memories | Local database; no automatic expiry | Delete **Saved memories** |
| One-time/recurring reminders | Local database; no automatic expiry | Delete **Reminders** |
| Task runs, steps and saved workflow definitions | Local database; no automatic expiry | Delete **Tasks and saved workflows**; task steps including legacy orphan rows are explicitly deleted and counted |
| Paired-device records and request nonces | Paired-device records remain until authenticated revoke; replay nonces are pruned when older than the 180-second request window | Use the authenticated companion unpair/revoke flow; generic database deletion is deliberately refused so live phone chat sessions are cleared |
| Battery/device history | Local database; samples expire after 7 days and are capped at the newest 500 | Delete **Device/battery history** |
| Notifications | Local database; no automatic expiry | Delete **Notifications** |
| Audit events | Local database; no automatic expiry | Delete **Audit events** |
| Runtime logs | Local `vice-runtime.log`; rotates at 1,000,000 bytes with three rotated files | Delete **VICE runtime logs** |
| ASR temporary WAV | VICE-owned `ViceAI/temp/vice-asr-*.wav`; stale files older than 24 hours are cleaned when the next ASR temp file is created; normal processing also removes its current temporary file | Aggregate inventory only; no broad temp-folder deletion |
| TTS temporary WAV | Narrow VICE-prefixed WAV inventory in the process temp directory; not a user recording archive | Aggregate inventory only; no broad temp-folder deletion |
| Browser cookies/site data | In-memory browser context by default; VICE-only persistent profile only after explicit opt-in | Clear the isolated VICE browser profile; does not touch the user's personal browser profile |
| Browser settings and app watchlist | VICE-owned local files | Explicit file cleanup controls |
| Encrypted backups and recovery archives | Retained until user explicitly deletes them; no automatic expiry | Explicit cleanup controls. Preserve recovery archives while they may be needed for restore/key recovery. |
| User-selected exports and phone transfer/share folders | User-managed locations; not owned by VICE cleanup | User manages these files at their chosen destination |
| Shared Ollama and Hugging Face caches | External/shared model stores; not VICE-owned | Never deleted or pruned by VICE privacy controls |
| VICE-managed voice/ASR models and Python environments | Local managed storage; no automatic cleanup | Inventory only; not included in destructive cleanup controls |
| Config, database, DPAPI master key and pairing TLS material | Security-critical state | Not exposed as generic delete categories; use supported key rotation/recovery, device revoke and uninstall procedures |

**Backup copies matter:** deleting a database category does not retroactively edit an already-created backup, recovery archive or user-selected export. Users must separately remove those copies if they want them gone. Do not delete a recovery archive while it may be the only recovery path.

## 2. Deletion implementation and safeguards

Tools → Data Protection now exposes:
- Aggregate database inventory (table row counts and database size only).
- Explicit category-scoped deletion for chat, memories, tasks/workflows, reminders, device history, notifications and audit events. Paired-device removal is handled only by authenticated companion unpair/revoke.
- Explicit cleanup for VICE runtime logs, VICE backup archives, VICE recovery archives, the isolated VICE browser profile, browser settings and app watchlist.
- A confirmation dialog before each destructive operation.
- Background-worker execution so file scans/deletion do not block the UI.
- A post-delete database inventory refresh.

Safety boundaries:
- Database, master-key, pairing TLS, models, environments, user-selected exports, phone transfers/shares and shared Ollama/Hugging Face caches are not generic deletion targets.
- Backup/recovery cleanup warns that those files may be needed to restore or recover the database.
- Browser profile deletion is limited to VICE's isolated profile.
- File cleanup is limited to exact VICE-owned filename patterns and refuses a symlink at the selected root; unrelated files in shared folders are preserved.
- Chat deletion is blocked while inference workers are active, then clears the live chat list and in-memory summary cache after the database transaction succeeds.
- Database deletion remains category-scoped; there is no destructive “delete everything” option.

### Paired-device lifecycle exception

Paired-device removal is deliberately not exposed as a generic database delete. The authenticated companion unpair/revoke flow marks the device revoked and clears its in-memory phone chat session. Generic row deletion would bypass that live-session cleanup and could leave a stale session available if the same device identifier were paired again. The database deletion helper therefore fails closed for the paired-device category. Replay nonces expire automatically outside the 180-second request window.

## 3. Data-flow and egress review

The current source review records four distinct paths:

1. **Local inference:** desktop/voice/document/vision clients call the local Ollama loopback endpoint. The client validates the exact loopback endpoint and disables inherited proxy settings.
2. **Public read-only HTTP:** user-requested public URL access uses DNS pinning, rejects private/mixed DNS answers, revalidates redirects, blocks HTTPS downgrade and embedded credentials, and limits direct requests to safe methods and bounded bodies.
3. **Interactive browser:** the user-initiated Playwright context uses VICE's pinned proxy, rejects private destinations and mutating methods, revalidates redirects, blocks downgrade and closes WebSockets.
4. **Android companion:** opt-in local-LAN service; localhost by default, explicit LAN binding, TLS, certificate fingerprint, per-device token hash/HMAC/timestamp/nonce, persisted replay protection, rate/size/worker limits, isolated phone chat context and broker approval for app launch.

Additional boundaries:
- Search terms are sent to the selected public search provider when the user requests web search.
- Installer and explicit model/setup workflows may contact package/model hosting services to download software or models; this is not a background conversation/audio upload.
- The active desktop path has no cloud LLM provider adapter, API-key vault or automatic telemetry SDK. BYOK remains a separately approved but unimplemented design.
- User-selected exports are local files at the user's chosen destination; VICE does not automatically upload them.
- No source path identified in the current route review forwards microphone audio, local conversation history or desktop screenshots to a remote inference endpoint.

The runtime logging review covered direct logging call sites across 117 VICE Python modules. It found no direct logging arguments intentionally containing chat/prompt/audio/document/screenshot/browser payloads or credentials. The formatter redacts common secrets and local paths and suppresses exception details. This does not prove that third-party/native dependencies emit no diagnostics or that the user's existing log contains no sensitive data.

## 4. Tests and acceptance evidence

Relevant existing/new regression coverage:
- `tests/test_data_privacy.py`: content-free inventory, category-scoped deletion, chat summary/action-state deletion, task/workflow/task-step deletion including legacy orphan rows, authenticated paired-device revoke boundary, 7-day battery retention, 180-second nonce expiry, audit/device-history/notification deletion and invalid-category fail-closed behavior.
- `tests/test_privacy_storage.py`: VICE-owned filename filtering, backup/recovery selective deletion, log rotation file cleanup, browser profile/settings/watchlist cleanup, symlink refusal, external/user-owned storage exclusions and ASR temporary-audio path inventory.
- `tests/test_supplied_ui_navigation_contract.py`: Data Protection inventory, explicit confirmation, deletion worker routing, user-visible retention boundaries and clearing of in-memory chat state.
- `tests/test_audio_temp.py`: stale temporary audio cleanup restricted to old regular VICE-prefixed files.
- `tests/test_runtime_logging.py`: privacy formatter and bounded rotating log behavior.
- `tests/test_pinned_proxy.py`, `tests/test_safe_http.py`, `tests/test_pairing_server.py` and `tests/test_step_up_auth.py`: network and Android negative-path controls.

The source/test changes are committed on `vice-reset`. Fast Validation #736 passed on source/test SHA `6c2debd101427b8d736636a0507c346c70b574f9`. Comprehensive Validation #2206 passed all 13/13 jobs on the same SHA: Linux Python 3.11–3.14, Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL, Windows Python 3.14 core compatibility, Android companion build, Linux/Windows dependency lock/audit/SBOM, and Windows clean-install/installer/package smoke. This hosted evidence does not replace physical HP Victus storage-path/UI/backup inspection or packet-capture and Android LAN acceptance.

## 5. Remaining acceptance gates

These cannot be completed by hosted CI alone:
- Inspect the actual HP Victus data paths and confirm the inventory matches the live install.
- Verify log ACLs and inspect the user's actual log files locally.
- Confirm the browser persistent-profile setting and clear-profile behaviour on the physical PC.
- Exercise category deletion with a real user backup first, then verify no stale chat/summary remains in the running UI.
- Verify backup/recovery deletion only after a separate known-good restore path is established.
- Perform packet capture during normal desktop, browser, ASR and Android pairing use; compare destinations with the route matrix.
- Verify Windows Firewall profile/scope, LAN pairing, revocation and certificate rotation with the Poco device.
- Confirm phone-transfer/share files are understood as user-managed and are removed manually by the user when required.

**Status:** implementation in progress pending CI. Physical device, packet-capture and Android LAN acceptance remain open. No privacy claim in this report should be interpreted as proof of secure erasure from SSD wear-leveling, backups, filesystem snapshots or external/user-managed copies.
