# VICE Phase 1–2 roadmap status — 0.74.0-dev

This versioned copy supplements the older read-only roadmap. A feature is not considered complete merely because source code exists; device-specific behavior still needs Windows/Android validation.

## Phase 1 — Security and privacy

### Implemented foundations
- Windows DPAPI-protected 256-bit master-key storage primitive is implemented, but is not yet connected to database or backup encryption.
- Authenticated companion requests use timestamp validation, an in-memory replay guard and a persistent SQLite nonce table.
- Persistent nonce uniqueness is atomic per `(device_id, nonce)` and remains effective across service restarts.
- Expired nonce rows are pruned against the 180-second acceptance window.
- TLS certificate pinning, HMAC authentication, one-time pairing, token-hash storage, device revocation, bounded request workers and localhost-by-default binding remain in place.

### Remaining
- SQLCipher is now wired into managed DB connection routing behind an explicit OFF-by-default config flag. `/encryptdb`, key recovery, encrypted backup/restore and legacy plaintext-backup guards are implemented. Real SQLCipher wheel/API and Windows migration validation remain pending.
- Add user-facing recovery/export, key rotation and lifecycle UX; DPAPI storage and encrypted recovery-envelope primitives now exist but are not wired into database encryption.
- Encrypted backup archives and restore compatibility.
- Windows TLS private-key ACL hardening and verification.
- Direct DNS-pinned HTTP transport, public-address validation for all DNS answers, redirect re-resolution/revalidation and HTTPS downgrade blocking are implemented. Independent SSRF/DNS-rebinding review and Windows testing remain pending.
- Initial database row-count inventory and confirmed category-scoped deletion for chat, audit, tasks, memories, reminders and paired devices are implemented. Full inventory/deletion for backups, logs, browser profiles, exports and Android-local data remains pending.
- Exact direct dependency pins, pyproject and scripts for uv lock, pip-audit and CycloneDX SBOM are implemented. Full transitive uv.lock, actual SBOM and vulnerability scan remain pending because this environment could not resolve pypi.org.
- Security dashboard, threat-model review and independent security testing.
- Full Windows and Android integration validation.

## Phase 2 — Windows desktop capabilities

### Implemented foundations
- Read-only system, CPU, memory, storage, battery, process and network reports.
- Approved volume and primary-display brightness controls.
- Read-only window inventory and approved minimize/maximize/restore/activate.
- Explicit screenshot capture and bounded local OCR.
- Bounded file inventory and exact SHA-256 duplicate detection.
- Existing approved file search, read, copy, move, rename, folder creation and Recycle Bin workflows.

### Remaining
- Wi-Fi status, saved-profile listing and confirmed connect/disconnect are implemented; saved passwords are not read. Windows host/hardware validation remains pending.
- Bluetooth PnP inventory and confirmed enable/disable of exact enumerated devices are implemented; pairing/connect/disconnect of accessories is not implemented. Windows host/hardware/elevation validation remains pending.
- Broader device controls with read-back verification and rollback where supported.
- Multi-monitor work-area enumeration and exact-title tiling presets are implemented. Mixed-DPI and real Windows monitor validation remain pending.
- User-approved local image analysis through a configured Ollama vision-capable model is implemented. Automatic screenshot capture-to-analysis and real local-model validation remain pending.
- Approved document/PDF text previews, local image metadata/vision previews, bounded batch copy and batch move, safe ZIP create/inspect/extract, duplicate detection and DNS-pinned bounded public downloads are implemented. Windows host validation and richer conflict/recovery UX remain pending.
- Windows-specific integration tests on supported Windows versions, including permission failures and hardware without brightness/Bluetooth support.

## Validation boundary
0.56.0-dev has focused Python pairing and companion integration coverage. It is not a stable release. Android Gradle build, Windows runtime tests, Android emulator/physical-device tests, cross-device tests, penetration testing and independent security review remain pending.


## 0.57.0-dev increment

Local database inventory and category-scoped deletion are now implemented. These controls do not erase the database file or external stores and do not substitute for encrypted-at-rest storage. Phase 1 and Phase 2 remain incomplete.


## 0.58.0-dev increment

Windows DPAPI-backed key storage is implemented and unit-tested with an injected protector. The actual Windows DPAPI calls have not been exercised on a Windows host, and the key is not yet used to encrypt any VICE data. Phase 1 and Phase 2 remain incomplete.


## 0.59.0-dev increment

An opt-in Scrypt + AES-256-GCM recovery envelope utility is implemented and tested. It is not integrated into a user-facing workflow and does not encrypt VICE data yet. Phase 1 and Phase 2 remain incomplete.


## 0.60.0-dev increment

Encrypted backup/restore is now available through the VICE UI. The live SQLite database is still plaintext, so Phase 1 is not complete. Windows DPAPI and Android/Windows device integration still need host testing. Phase 2 remains in progress.


## 0.61.0-dev increment

Windows Wi-Fi saved-profile connection/disconnection and Bluetooth PnP inventory/device enable-disable controls are implemented behind explicit UI confirmation. Nine mocked tests pass. Actual Windows hardware behavior remains unverified. Phase 1 remains incomplete and Phase 2 is still in progress.


## 0.62.0-dev increment

Multi-monitor-aware window tiling is implemented with explicit confirmation and exact-title uniqueness checks. Eight mocked tests pass. Real Windows monitor validation remains pending. Phase 1 remains incomplete; Phase 2 is in progress.


## 0.63.0-dev increment

Local Ollama vision analysis of user-selected images is implemented with confirmation, strict loopback transport and bounded preprocessing. Seven mocked/unit tests pass. Real vision-model validation on Windows remains pending. Phase 1 remains incomplete and Phase 2 remains in progress.


## 0.64.0-dev increment

Approved document preview and bounded batch copy are implemented with existing policy checks and SHA-256 verification. Twelve tests cover the new workflow. Phase 1 remains incomplete and Phase 2 remains in progress.


## 0.65.0-dev increment

Safe bounded ZIP archive creation, inspection and extraction are implemented with configured-root restrictions, traversal/symlink/duplicate checks and explicit confirmation. Twelve tests pass. Phase 1 remains incomplete; Phase 2 remains in progress.


## 0.66.0-dev increment

Public page reads now use direct DNS-pinned connections with redirect revalidation, and user-confirmed downloads are restricted to configured roots and 100 MB. Fourteen transport/download tests pass. Independent security review and live Windows network tests remain pending. Phase 1 remains incomplete because live SQLite encryption/key lifecycle and other security requirements are outstanding. Phase 2 remains in progress.


## 0.67.0-dev increment

Windows toast notifications and opt-in process-name monitoring are implemented, with 17 tests. Notifications are disabled by default and process monitoring requires an explicit watchlist/start action. Actual Windows behavior remains unverified. Phase 1 remains incomplete due to live database encryption/key lifecycle and other security requirements; Phase 2 is code-feature complete except remaining validation and refinements.


## 0.68.0-dev increment

An optional SQLCipher 4 backend and guarded migration utility are added, with seven mocked tests. The real driver could not be installed/tested in this environment and the live database still uses standard SQLite. Phase 1 is not complete. Phase 2 feature code is largely implemented; Windows host acceptance tests remain pending.


## 0.69.0-dev increment

Windows current-user/SYSTEM ACL hardening is now applied to the DPAPI master-key and companion TLS private-key storage. Nine ACL/TLS tests pass. Actual Windows ACL behavior remains unverified. Phase 1 still needs live SQLCipher integration, key lifecycle/rotation, dependency security and final Windows review. Phase 2 features remain implemented with Windows host acceptance tests pending.


## 0.70.0-dev increment

SQLCipher-aware database routing and explicit migration/recovery UI are implemented, with encrypted backup/restore compatibility paths and fail-closed behavior. The real SQLCipher wheel could not be installed in this environment; all SQLCipher-specific integration tests are mocked. Live database encryption remains OFF by default. Phase 1 is not complete until real Windows SQLCipher and recovery testing passes. Phase 2 feature code is substantially implemented; Windows hardware acceptance remains pending.


## 0.71.0-dev increment

Added metadata-only inventory and confirmed deletion for selected VICE-managed file stores. Eight tests pass. User-selected exports/downloads and Android-local data remain outside inventory. Phase 1 remains incomplete; SQLCipher real-driver validation and key lifecycle work remain open.


## 0.72.0-dev increment

Core and optional dependencies have exact direct pins refreshed to current PyPI releases, and lock/audit/SBOM generation scripts are added. PyPI DNS failure prevented actual uv.lock generation and vulnerability/SBOM runs. Phase 1 remains incomplete until those supply-chain checks and real SQLCipher/Windows tests pass.


## 0.73.0-dev increment — Phase 2 feature implementation

Image previews now use local vision when configured and enforce search-root/symlink restrictions. Approved batch move is implemented with per-file policy approvals and partial-completion reporting. **Phase 2 feature code is complete** across Windows system, wireless, window/monitor, screenshot/OCR/vision, file manager, batch operations, downloads/archives, notifications and app monitoring. Phase 2 is not host-validated: Windows 10/11 acceptance tests remain pending. Phase 1 is still incomplete because real SQLCipher validation, full dependency lock/audit and independent security review remain open.


## 0.74.0-dev increment

Added bounded local action-audit review (`/audit [1-200]`), explicit-consent Ollama model setup, Python 3.10–3.14 installer checks and companion approval expiry/rejection integration coverage. The Python suite now has 250 passing tests. These improvements do not close the SQLCipher real-driver/key-rotation, dependency audit/SBOM, Windows/Android host validation or independent security-review gates.
