# FreeLLMAPI Integration — Security and Compatibility Acceptance

**Status:** Source review, regression implementation and hosted CI accepted; live gateway/device acceptance remains deferred  
**Branch:** `feature/freellmapi-integration`  
**Scope:** VICE's optional FreeLLMAPI local gateway integration. This is not an audit of FreeLLMAPI itself or its upstream providers.

## 1. Credential persistence, update and recovery

VICE stores the FreeLLMAPI unified gateway key in the current Windows user's Credential Manager Generic Credentials store. Its deterministic target is `VICE-AI/Provider/freellmapi/default`; persistence is `CRED_PERSIST_LOCAL_MACHINE`. The key is not written to VICE configuration, SQLite, logs, prompts, package archives, backup archives or environment variables.

The credential target is independent of the VICE install directory. The current installer/upgrade entry point (`install_and_run.bat`) prepares or reuses a Python environment and launches VICE; it does not call Credential Manager deletion. The release packager includes `vice/credential_vault.py` but excludes user configuration, database files and the DPAPI master-key file. It does not package Credential Manager contents.

A fresh `CredentialVault` instance resolves the same deterministic target, so a normal VICE update/restart does not require a new FreeLLMAPI key. Regression coverage now verifies persistence across vault reinitialization and asserts the installer/package contract does not delete or export credentials. The Windows CI round-trip test also reads the saved value from a separately constructed vault instance.

If the credential is missing, unreadable or malformed, VICE fails closed. It has no plaintext/config/SQLite/environment fallback. Recovery is to re-enter the unified key copied from the local FreeLLMAPI dashboard. VICE intentionally does not back up or export the credential. A Windows reinstall, different Windows user, damaged profile or Credential Manager reset may require re-entry. Deleting the VICE-side key does not revoke the gateway key; revoke or rotate it in FreeLLMAPI separately.

## 2. Upstream API compatibility review

Reviewed against the FreeLLMAPI upstream `main` source and documentation at `https://github.com/tashfeenahmed/freellmapi`.

- Windows desktop app: documented listener `127.0.0.1:31415`.
- Standalone/Docker server: documented default port `3001`; VICE's port setting supports this.
- OpenAI-compatible endpoints: `GET /v1/models` and `POST /v1/chat/completions`.
- Profile selection: named fallback chains are exposed as `auto:<name>`; the configured VICE profile `vice-free` is valid under upstream naming rules.
- Model discovery: the model list includes named profile entries and an `available` field. VICE now requires `auto:vice-free` to exist and `available` to be exactly true. This rejects profiles with no enabled model route/provider key.
- Request fields: VICE sends only `model`, one current-message `messages` item, `max_tokens`, and `stream:false`.
- Response attribution: upstream documents `X-Routed-Via`, `X-Fallback-Attempts`, and `X-Fallback-Trail`; VICE sanitizes and displays provider/model and fallback trail when present.
- Routing: FreeLLMAPI owns its provider retry, cooldown and failover loop. VICE sends one request to the fixed named profile and does not retry or switch to another cloud route.

The upstream profile's `available` field is not a quota guarantee. Its named-chain listing checks that at least one enabled model is associated with an enabled provider key; it does not guarantee remaining request/token allowance at the instant of the next call. Provider quota can change or be exhausted between connection test and inference.

## 3. VICE security and privacy controls

| Boundary | VICE control |
|---|---|
| Gateway destination | Literal IPv4 loopback `127.0.0.1`; bounded port; no caller-supplied host |
| Proxy leakage | Requests session disables environment proxy inheritance |
| Redirect abuse | Redirects are not followed; 3xx is rejected |
| API surface | Only ready-model catalogue and chat-completions paths are allowed |
| Credential storage | Current-user Windows Credential Manager; separate FreeLLMAPI namespace |
| Profile selection | Fixed `auto:vice-free`; no global `auto` or arbitrary profile |
| Consent | Exact current-message preview and single-use, expiring receipt per cloud request |
| Context | One user message only; no prior turns, system prompt, memory, files, images, audio, browser state or tools |
| Response | Bounded JSON; text-only; tool/function and non-text responses rejected |
| Local authority | Cloud answer does not enter the action broker or desktop automation |
| Private Mode | UI and service-layer checks block both cloud adapters and force Local AI |
| Failover | Gateway failover is disclosed to user; VICE does not retry or use paid fallback |

FreeLLMAPI's gateway listener uses HTTP on loopback. This is not an encrypted remote transport. Keep the app bound to loopback and LAN access disabled. Local administrators, malware or other sufficiently privileged local processes are outside the protection offered by a loopback address and current-user Credential Manager.

## 4. Free-tier and privacy limitations

VICE cannot independently prove that every route inside `vice-free` is free, that no payment method is required, or that a provider will not bill for overage. Nor can VICE impose a provider-enforced invoice cap on the gateway route. The profile must be manually curated and periodically reviewed by the user. Provider retention, training and data-processing terms apply to the message forwarded by FreeLLMAPI. The per-request consent warns that the gateway may forward the same text to multiple upstream providers during failover.

The VICE-side direct OpenAI spend ledger and limits do not apply to FreeLLMAPI requests. Gateway quota and provider accounting are managed by FreeLLMAPI and the upstream accounts.

## 5. Regression coverage

- Credential vault tests cover provider namespace isolation, input bounds, add/read/replace/delete, malformed values, missing credentials, and restart/reinitialization persistence.
- The Windows native Credential Manager test performs a disposable-profile write/read/delete and now reads through a second vault instance.
- Installer/package contract test checks that the update entry point does not delete Credential Manager entries and that the vault implementation is packaged while user configuration and master-key files remain excluded.
- FreeLLMAPI client tests cover enabled profile availability, missing/disabled/keyless profile rejection, loopback, proxy suppression, redirect rejection, size limits, fixed route/model, current-message payload, response attribution, and tool-call rejection.
- Service/UI tests cover explicit consent, profile attestation, Private Mode, key replacement reset, missing-credential fail-closed behavior with no gateway request, no OpenAI budget reservation for the gateway route, and separation from action execution.

## 6. Hosted CI evidence — 23 December 2026

- Fast Validation [#51147751133](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51147751133) passed on final milestone source SHA `d044e46e4f6cda9ff5ec7b4aa3219ce1e8a72a62`: 2,051 tests passed, 19 expected skips, and Sherpa real-model keyword/acoustic smoke passed.
- Comprehensive Validation [#51147751061](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51147751061) passed **13/13 jobs** on the same SHA: Linux Python 3.11–3.14; Windows Python 3.11–3.14 SQLCipher/DPAPI/ACL; Windows Python 3.14 core compatibility; Linux/Windows dependency audit and SBOM; Android assembleDebug; and Windows clean-install/package smoke.
- Each Windows security matrix completed 2,051 tests (2 expected skips) and the disposable real-Windows SQLCipher/DPAPI/ACL recovery harness. The native Credential Manager test wrote, read through a second vault instance and deleted a disposable test credential.
- Windows clean-install/package smoke passed dependency setup, clean install/import/config checks, supplied UI and voice runtime imports, isolated PySide6 lifecycle test, and the packaged-source regression suite (2,051 passed, 2 expected skips).
- No real FreeLLMAPI gateway, provider API key or live provider request was used.

## 7. Acceptance limits
Passing hosted CI establishes the tested VICE source/package behavior. It does not establish that the user's installed FreeLLMAPI build matches upstream `main`, that provider keys are valid, that a provider quota has been exhausted, that failover works with the user's selected models, or that no upstream invoice can occur. Real gateway/provider tests and physical HP Victus UI acceptance are intentionally deferred until the user installs FreeLLMAPI and selects models.

This review is an internal source-level review, not an independent third-party penetration test.
