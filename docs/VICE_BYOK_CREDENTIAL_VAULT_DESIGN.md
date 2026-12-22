# VICE AI — BYOK Provider and Windows Credential Vault Design

**Status:** DESIGN COMPLETE — BYOK-01 vault and local Settings management implemented; CI pending; provider boundary and cloud routing remain disabled  
**Branch:** vice-reset  
**Date:** 22 December 2026  
**Authority:** ADR-005 through ADR-007  
**Scope:** Design only. This document does not enable a cloud provider, request/store an API key, or change runtime behavior.

## 1. Security objective

VICE remains local-first. Local Ollama is the default and remains fully usable without an account, subscription, API key or Internet connection. BYOK is an optional, explicitly selected path for users who choose to pay a third-party provider directly.

A cloud request is a user-authorized data export to that named provider. It must never be treated as a transparent model upgrade or automatic fallback.

### Non-negotiable defaults

- Cloud providers are disabled on fresh installs and after upgrades.
- No API key is generated, requested, imported or transmitted during installation.
- No cloud fallback when Ollama is stopped, slow, missing a model or returns an error.
- No background cloud calls for summaries, memory, embeddings, reminders, notifications, document indexing or agent planning.
- No audio, microphone stream, wake-word data, raw recording, screenshot, desktop capture, Android notification or browser cookie/session is sent to a cloud provider in the first BYOK release.
- No API key, secret, authorization header or provider response containing secret material is written to config, SQLite, logs, crash reports, backups, exports, telemetry or the prompt.
- No arbitrary user-configurable provider URL. Provider endpoints are compiled into a reviewed allowlist.
- Cloud use is unavailable unless the user explicitly enables a provider and confirms the individual request's data scope.

## 2. Credential storage decision

### Windows Credential Manager — Generic credentials

Use the Windows Credential Manager Generic Credential API through a small, audited ctypes wrapper:

- CredWriteW to add or replace a credential after explicit user action.
- CredReadW to retrieve a credential only immediately before an approved provider request.
- CredDeleteW to remove a credential when the user deletes or disconnects a provider.
- Credential type: CRED_TYPE_GENERIC.
- Persistence: CRED_PERSIST_LOCAL_MACHINE for the current Windows user's local profile, not a machine-wide shared credential.
- Target names are deterministic and namespaced, for example VICE-AI/Provider/openai/default; provider IDs come from a fixed allowlist.
- Enforce a conservative UTF-8 secret limit of 2,048 bytes, below the Windows Generic Credential blob limit. Reject empty, oversized, malformed or NUL-containing values.
- Read and write only under the current user's Windows logon context. Do not use LocalSystem, machine-scope DPAPI or a shared service account.

Credential Manager protects stored credentials using Windows facilities, including DPAPI. It is not protection against malware or an attacker already executing as the same logged-in user. VICE must state that limitation in its security UI.

### Explicitly prohibited storage

API keys must never be stored in:

- config.json, environment variables, command-line arguments or registry values created by VICE;
- VICE SQLite tables, conversation context, memory, task history, audit-event payloads or app settings;
- the existing database DPAPI master-key file or its SQLCipher rotation journal;
- source files, .env files, installer defaults, sample configs or test fixtures containing real secrets;
- VICE backups, recovery envelopes, Android pairing records, logs, telemetry or crash dumps.

The existing vice/key_store.py database key is purpose-specific. It must not be repurposed as a generic provider vault.

### Metadata

VICE may persist non-secret metadata only: provider ID, account label chosen by the user, credential-present boolean, enabled/disabled state, last successful validation time, and local usage counters. Metadata must not contain a key prefix, suffix, hash, fingerprint or recoverable fragment of the secret.

Never reveal a stored key in the UI. The UI shows only “key stored” / “not configured” and lets the user replace or delete it.

## 3. Vault lifecycle

1. Add: user chooses one supported provider, pastes a key into a password-masked field, sees the provider and permission warning, and explicitly saves. The value is written directly to Credential Manager; it never enters app config or the model context.
2. Validate: optional Test connection sends a minimal provider-specific health/model-list request. It must not send chat history or prompt content. A failed test reports a sanitized status only.
3. Use: the provider adapter reads the secret just in time, constructs the Authorization header in memory, sends the approved request, then drops references as soon as possible. Python cannot guarantee zeroization of immutable string copies; do not claim secure memory erasure.
4. Replace/rotate: user supplies a new key and explicitly confirms replacement. VICE does not retain the old value. If the provider supports key revocation, show the provider's official key-management page as a link; never attempt account administration automatically.
5. Delete: user confirms deletion; call CredDeleteW, remove non-secret metadata and disable the provider. Deleting a key does not revoke it at the provider; explain that the user must revoke it with the provider.
6. Recovery: there is no VICE key export or recovery-file feature. If the Windows profile/Credential Manager entry is lost, the user must enter a newly issued provider key. This avoids adding another exportable secret file.

## 4. Provider adapter boundary

Introduce a typed provider-neutral interface only after the vault and transport tests exist. Suggested request contract:

- provider ID and model ID from fixed allowlists;
- user message plus explicitly selected context fragments;
- bounded maximum input/output tokens;
- cancellation token and request correlation ID;
- explicit data-class consent receipt;
- per-request cost ceiling and budget reservation.

The adapter must not receive database handles, filesystem access, browser cookies, raw microphone buffers or unrestricted tool execution capabilities. It returns typed text/usage/status data, not executable actions.

The current local Ollama client remains a separate local adapter. Provider routing must not weaken its exact loopback-only validation.

## 5. Egress and transport controls

- HTTPS only; certificate verification is mandatory. No verify=False, HTTP downgrade or custom certificate bypass.
- Fixed provider host allowlist and fixed endpoint paths. User-supplied base URLs, IP literals, localhost, private destinations and redirect destinations outside the exact provider host are rejected.
- Reuse a reviewed DNS-pinned safe transport. Do not create an ordinary requests session that follows redirects or inherits ambient proxy settings.
- Redirects are disabled by default. If a provider requires a redirect, it must be separately reviewed and constrained to a documented exact host.
- Authorization material is sent only in the provider-required header. Never put keys in URLs, query strings, JSON bodies, exception text or logs.
- Bound request size, response size, connect/read timeouts and concurrency. Honor cancellation; do not silently retry a request after bytes may have reached the provider.
- A timeout after request transmission is an ambiguous billing outcome. Tell the user not to retry automatically; provide the request ID if the provider supports it.
- Provider errors are normalized. Strip authorization values, headers, query strings, user content and filesystem paths before displaying/logging errors.
- No analytics, model telemetry or provider usage dashboard polling without a separately documented consent.

## 6. Consent and data minimization

### Cloud mode

A global cloud-enabled switch is insufficient by itself. Every request must visibly identify:

- Cloud request rather than Local;
- provider and model;
- exactly which data classes will leave the PC (current message, selected prior turns, selected document text, selected image, or user-selected memory);
- approximate input/output size and cost ceiling;
- a clear Send to Provider action.

The first request to each provider requires a separate first-use consent. Consent is revocable and does not authorize future background tasks.

### Context rules

- Default payload: only the current user message and the minimum recent turns needed for the response.
- Saved memories, long-term summaries, reminders, task history and user profile are excluded unless individually selected for that request.
- Documents and images are excluded unless the user explicitly attaches/selects them and sees a preview of what will be sent.
- Voice transcript text is excluded by default. A later voice-cloud feature requires its own consent and visible microphone/session indicator. Raw audio is out of scope.
- Android companion chat remains local-only. A desktop cloud setting must not silently change phone behavior.
- Browser research remains a separate public-web egress path. Do not forward browser cookies, authenticated profile state or full page contents to a model provider automatically.

## 7. Cost and spend controls

- No provider call before the user explicitly confirms the request.
- Per-provider daily and monthly hard ceilings, plus per-request maximum output tokens.
- Use a versioned local pricing table. If provider/model pricing is unknown or stale, block the request or require a one-request explicit cost-unknown confirmation with a user-entered ceiling; never assume free.
- Reserve estimated spend before sending. Reconcile with provider-reported token usage after response. Keep a conservative local estimate if usage metadata is absent.
- Stop before a request if the configured budget would be exceeded. Do not permit background calls to bypass the budget.
- No automatic retries after an ambiguous timeout. No parallel duplicate requests unless the provider supports a verified idempotency mechanism.
- Display cumulative local estimates and clearly label them estimates; the provider's invoice is authoritative.

## 8. Tool and action safety

A cloud model is an untrusted planner, not an execution authority.

- First BYOK release is text response only: no provider-originated tool calls, shell, PowerShell, file operations, app launch, browser clicks or settings mutation.
- Later tool support must return typed proposals to the existing local request broker. The local policy engine revalidates arguments, target identity, risk tier, approval and postcondition. Cloud output can never grant itself permission.
- User approval is bound to the exact action and arguments, not to a general trust-this-provider setting.
- Provider prompt injection, malicious output and malformed tool arguments are treated as untrusted input.

## 9. Logging, audit and retention

Permitted local metadata: provider ID, model ID, timestamp, request correlation ID, success/failure category, token counts and estimated cost. Do not log request/response bodies, prompts, selected document contents, authorization headers, key values or provider error dumps.

A user-visible history can show that a cloud request occurred and its provider/cost estimate, but it must not retain the prompt solely for billing. User chat history retention follows the normal VICE conversation deletion policy. Provider usage records remain local and are deletable under the retention UI.

## 10. Threat model and residual risks

| Threat | Required mitigation | Residual limitation |
|---|---|---|
| Key copied from config, logs or backup | Credential Manager only; no secret serialization; redaction tests | Same-user malware can retrieve a credential while the user is logged in |
| Malicious or substituted provider endpoint | Fixed host allowlist, DNS-pinned transport, TLS validation, redirects disabled | Provider infrastructure and DNS trust remain external dependencies |
| Accidental cloud data egress | Local default, per-request preview/consent, explicit context selection, no silent fallback | User can knowingly authorize disclosure to a provider |
| Prompt injection causing PC action | First release text-only; local broker remains authority | Cloud-generated text can still be misleading |
| Unbounded spend | Request confirmation, hard budgets, bounded tokens, no blind retries | Provider billing/tokenization may differ from local estimates |
| Lost Windows profile | Re-enter newly issued provider key | VICE cannot recover a deleted Credential Manager secret |
| Process crash/memory dump | Short-lived secret scope, no debug dumps of request objects, no logs | Python strings and OS process memory cannot be guaranteed zeroized |
| Credential deletion mistaken for provider revocation | Clear UI warning and provider key-management link | User must revoke at provider separately |

## 11. Required implementation and acceptance gates

Do not enable any cloud provider until all gates pass:

1. Credential Manager wrapper: add/read/replace/delete, user-scope persistence, size limits, malformed data, access denied and missing credential tests on real Windows.
2. Secret hygiene: tests prove keys never appear in config, SQLite, logs, exception strings, crash reports, backups, prompts or package files.
3. Transport: exact host allowlist, DNS pinning, TLS, no redirects, proxy environment isolation, timeouts, cancellation and response bounds.
4. Consent: default-off, first-use consent, per-request payload preview, context exclusion, provider disable and no fallback tests.
5. Cost: budget reservation, hard stop, unknown-price behavior, ambiguous timeout/no retry, usage reconciliation and reset-window tests.
6. Provider adapters: contract tests using fake servers; no live provider key in CI. Optional real health check is user-triggered and never part of CI.
7. Policy: cloud output cannot bypass local approval, action broker or postcondition verification.
8. Security review: inspect the complete diff and data flow, run Linux/Windows tests and dependency audits, and conduct a focused threat-model review before release.

## 12. Implementation sequence

- BYOK-01: Windows Credential Manager wrapper and isolated tests.
- BYOK-02: provider registry and DNS-pinned HTTPS transport with no adapters enabled.
- BYOK-03: consent/payload preview and context minimization.
- BYOK-04: budget engine and local usage ledger.
- BYOK-05: one provider adapter behind an explicit feature flag; text-only.
- BYOK-06: red-team tests, Windows acceptance and independent review.
- BYOK-07: add further providers only after repeating the provider-specific endpoint, auth, pricing and data-handling review.

**Current status:** design complete; no credential-vault or cloud-provider implementation is present. The local-only product path remains unchanged.


## 13. Implementation checkpoint — BYOK-01

The first implementation slice is now present on `vice-reset`:

- `vice/credential_vault.py` wraps Windows Credential Manager Generic Credentials using `CredWriteW`, `CredReadW`, `CredDeleteW` and `CredFree`.
- Provider IDs are constrained to a fixed identifier allowlist; target names are deterministic and do not contain key material.
- Secrets are UTF-8 validated, reject empty/NUL/oversized values, and are capped at 2,048 bytes.
- Persistence is `CRED_PERSIST_LOCAL_MACHINE` in the current user's Credential Manager profile. Non-Windows production construction fails closed; there is no file/config/SQLite/environment fallback.
- `tests/test_credential_vault.py` covers provider isolation, add/read/replace/delete, malformed values, size limits and a disposable-profile real Windows API round-trip. The native Windows test refuses to overwrite an existing Google credential.
- `package_release.py` requires the vault module and lifecycle test; archive assertions verify they are packaged.
- The supplied desktop Settings page allows add/replace/delete for the allowlisted provider IDs using a password-masked prompt. It clearly states that cloud inference remains disabled, does not write secrets to config, and warns that local deletion does not revoke the provider-side key.
- Presence checks use native Credential Manager read/free without copying the secret into Python bytes.

**Not complete:** no provider endpoint registry/transport/adapter, per-request consent, cost ledger, cloud routing or cloud request is enabled. Settings UI currently manages storage only. The local Ollama path remains the only active inference path. Do not enter or send a real API key until the remaining gates are implemented and reviewed.


The implementation has also added a settings card in the supplied PySide6 workspace. It supports password-masked add/replace/delete and status inspection only. It does not enable cloud inference. The UI warns that deleting a local credential does not revoke the provider-side key.
