# FreeLLMAPI integration and AI modes

## Purpose

VICE can use the local FreeLLMAPI gateway as an optional cloud inference route. FreeLLMAPI manages the individual provider credentials, model catalogue, quota observations, routing and provider failover. VICE does not implement or duplicate those provider adapters.

The integration is additive. Existing local Ollama and direct OpenAI BYOK paths remain available.

## User-facing choices

- **Local AI:** the existing Ollama model on the user's PC. This is the default.
- **Automatic Free AI:** sends an approved text-only request to the local FreeLLMAPI gateway. The gateway selects a model and may fail over across providers in the configured profile.
- **OpenAI Direct:** the existing direct OpenAI Responses adapter and its separate local estimated-spend ledger.
- **Private Mode:** a global AI privacy lock. It forces the chat selector to Local AI, disables cloud choices and is enforced again inside both cloud services. It does not uninstall keys or revoke provider credentials.

Local AI and Private Mode both use Ollama. Private Mode differs because it prevents cloud AI requests from being selected or sent until the user disables the lock.

## FreeLLMAPI connection contract

- Desktop default: **http://127.0.0.1:31415**.
- Standalone FreeLLMAPI default: port **3001**; VICE lets the user change the port.
- The host is not configurable. VICE uses the IPv4 loopback literal only.
- VICE uses **Authorization: Bearer [unified-key]**.
- The unified key is stored under the **freellmapi** credential namespace in current-user Windows Credential Manager. It is never written to config, SQLite, logs, prompts or backups.
- VICE calls only **GET /v1/models?execution_status=ready** and **POST /v1/chat/completions**.
- Redirects are rejected; proxy environment variables are ignored; response bodies are bounded; requests are non-streaming and text-only.
- The model identifier is fixed to **auto:vice-free**. VICE will not silently use FreeLLMAPI's global auto chain or another profile.
- The FreeLLMAPI dashboard must contain a named profile **vice-free** with a ready fallback chain. The connection test verifies that auto:vice-free is present and its available field is true, which means the profile has at least one enabled model route and an enabled provider key. This is not a live quota or billing guarantee.

## Free-only policy and its limitation

The vice-free profile must contain only models/routes whose current provider terms allow use without payment or a payment method. Exclude trial-credit, promotional, paid-overage, payment-method-dependent and privacy-unreviewed routes. The user should review each provider's current terms and privacy policy in FreeLLMAPI before adding it to this profile.

VICE requires an explicit user acknowledgement before enabling the profile, and verifies that the named profile reports at least one enabled model route and enabled provider key (`available=true`); it does not verify live quota. However, the public inference API does not expose a trustworthy, universal billing guarantee for every upstream provider. Therefore VICE cannot prove that a model is free merely from its model ID or a successful /v1/models response. If a paid route is added to vice-free, the upstream provider may bill the account. The UI and per-request consent explicitly disclose this limitation.

FreeLLMAPI performs automatic routing and failover within the profile. VICE makes one gateway request and does not implement its own retries or paid fallback. If the gateway/profile is unavailable, VICE reports an error; it does not silently fall back to OpenAI or Ollama.

## Per-request privacy and consent

Before a FreeLLMAPI request, VICE displays the exact current user message and requires explicit approval. The request includes only one user message and excludes prior chat turns, VICE system prompts, memories, files, images, audio, screenshots, browser state and local tools.

The consent screen explains that FreeLLMAPI may forward the same message to more than one external provider while trying the configured fallback chain. The provider/model that actually served the response is shown from the X-Routed-Via response header when available; the fallback trail is shown when safely parseable.

FreeLLMAPI provider privacy and retention terms still apply. The local gateway does not make upstream providers private.

## Transport and response restrictions

The gateway client:
- connects only to 127.0.0.1 on the configured port;
- disables environment proxy inheritance;
- rejects redirects;
- accepts only the two fixed API paths above;
- bounds request and response sizes;
- uses a finite connect/read timeout;
- never serializes the unified key into the JSON body;
- rejects tool calls and non-text/oversized output;
- does not pass a provider response into VICE's action broker.

The gateway is expected to be the local FreeLLMAPI process. Keep FreeLLMAPI LAN access disabled. The loopback HTTP interface is not an encrypted remote transport; do not expose it to the network.

## Cost accounting

The OpenAI direct path keeps the existing VICE per-request/daily/monthly estimated spending reservations. Those limits apply only to direct OpenAI requests.

FreeLLMAPI requests do not use the OpenAI pricing table or OpenAI budget ledger. FreeLLMAPI tracks provider/model quotas and applies its own routing/cooldown rules. VICE cannot guarantee zero upstream charges if the vice-free profile is misconfigured or a provider changes its terms.

## Configuration and defaults

- freellmapi_enabled: false by default.
- freellmapi_port: 31415 by default.
- freellmapi_free_profile_confirmed: false by default; the user must explicitly acknowledge that the vice-free profile contains only no-charge, privacy-reviewed routes before enabling cloud use.
- ai_private_mode: false by default.
- byok_enabled: remains false by default.
- Chat defaults to Local AI.
- All cloud requests require per-message approval.
- Private Mode is checked in the UI and again in both cloud services.

## Setup checklist

1. Install and start the FreeLLMAPI desktop app locally.
2. In its dashboard, add provider keys and create a profile named vice-free.
3. Put only reviewed no-charge free-tier models in that profile; exclude providers/routes with unclear privacy or payment conditions.
4. Copy the FreeLLMAPI unified API key from its tray/dashboard.
5. In VICE Settings, add that unified key, set the local port if using standalone server mode, and run **Test Connection**.
6. Tick the free-profile acknowledgement only after verifying every route in vice-free. This is a user attestation, not an automatic provider billing audit.
7. Enable Automatic Free AI. Select **Free Cloud** in the chat composer.
8. Review and approve every message before it leaves the PC.
9. Turn on **Private Mode** whenever all AI requests must remain on the laptop.

## Validation scope

Unit and UI-contract tests cover loopback URL construction, proxy suppression, redirect rejection, response size limits, fixed profile enforcement, key storage namespace, text-only payloads, consent binding, no silent fallback, Private Mode enforcement and release-package inclusion.

A live gateway connection, provider account quota exhaustion/failover and physical Windows UI acceptance require a user-installed FreeLLMAPI instance and provider accounts; they are not claimed by source-only CI.
## Update-safe credential persistence and recovery

- VICE stores only the FreeLLMAPI unified gateway key in the current Windows user's Credential Manager Generic Credentials under the fixed target `VICE-AI/Provider/freellmapi/default`.
- The credential is persisted with `CRED_PERSIST_LOCAL_MACHINE`, outside the VICE application folder. Replacing the VICE application files, refreshing the Python environment or building a release archive does not delete this Credential Manager entry.
- The VICE installer path does not call Credential Manager delete APIs. Release packaging excludes `config.json`, database files and the DPAPI master-key file; it includes the vault implementation but never exports a credential.
- A new VICE process uses the same deterministic target and can read the existing credential. Replacing the gateway key first disables Automatic Free AI and clears the profile acknowledgement; only then does it store the replacement. The user must retest and explicitly re-enable the route.
- If the Windows user profile/Credential Manager entry is lost or unreadable, VICE fails closed. It does not fall back to plaintext, config, environment variables, SQLite or backups. Re-enter the unified gateway key from FreeLLMAPI. VICE intentionally does not export or back up this key.
- Removing the key from VICE deletes only VICE's local unified-key credential; it does not revoke the key in FreeLLMAPI. Revoke/rotate it in FreeLLMAPI separately if it may have been exposed.
- A Windows reinstall, a different Windows account or a damaged Windows credential store may make the local entry unavailable. Keep the unified key in the user's own secure password manager if recovery is needed; do not put it in VICE backups or source files.

## Source compatibility review

The integration was checked against the FreeLLMAPI upstream repository's current `main` source and documentation:

- The Windows desktop app documents its loopback listener at `127.0.0.1:31415`; the standalone/Docker server defaults to port `3001`. VICE uses `31415` by default and permits changing the port for standalone mode.
- The OpenAI-compatible routes are `GET /v1/models` and `POST /v1/chat/completions`. The `execution_status=ready` query is supported, and the chat request uses the documented `model`, `messages`, `max_tokens` and `stream` fields.
- Named profiles are exposed as `auto:<profile-name>` model IDs. `vice-free` is within the upstream profile naming rules and does not collide with a reserved routing name.
- The model-list entry for a named chain exposes `available`. VICE now requires `auto:vice-free` to exist and `available` to be exactly true; this blocks empty/keyless/disabled profiles from passing connection test.
- Successful responses expose `X-Routed-Via`; fallback responses may expose `X-Fallback-Trail` and `X-Fallback-Attempts`. VICE reads and sanitizes the first two headers and displays them when present.
- FreeLLMAPI owns provider selection, rate-limit tracking, cooldowns and fallback. VICE makes one request to the fixed named profile and does not implement its own retry or paid-provider fallback.

Compatibility limitation: FreeLLMAPI's named-profile `available` value proves that the profile has an enabled model and an enabled provider key; it does not prove a provider's current quota, remaining free allowance, no-payment-method condition, data-retention terms or zero-cost billing. Provider quota can be exhausted between the connection test and a chat request. The user must curate and periodically review the profile.

## Security acceptance boundary

Source-level controls and regression coverage are complete for the VICE client boundary: loopback-only URL construction, proxy suppression, redirect rejection, request/response limits, fixed paths/profile, credential isolation, explicit per-request consent, current-message-only payload, text-only response, no tool/action execution and Private Mode enforcement. This does not secure or audit FreeLLMAPI's internal provider credentials, database, dashboard account, update mechanism or upstream provider terms. Keep its listener bound to loopback and do not enable LAN access.

Automated CI cannot test a real FreeLLMAPI installation, real provider key, provider quota exhaustion or billing. Those remain deliberately deferred until final device acceptance.
## Hosted validation

Fast Validation #51147751133 passed 2,051 tests (19 expected skips) and Sherpa real-model keyword/acoustic smoke. Comprehensive Validation #51147751061 passed 13/13 jobs on source SHA `d044e46e4f6cda9ff5ec7b4aa3219ce1e8a72a62`, including Linux/Windows Python 3.11–3.14, real Windows Credential Manager plus SQLCipher/DPAPI/ACL harnesses, Android assembleDebug, Linux/Windows dependency audit/SBOM, and Windows clean-install/package smoke. The packaged-source suite passed 2,051 tests (2 expected skips).

These results validate VICE's source and package contracts. They do not replace the deferred live FreeLLMAPI install, real provider key, quota exhaustion/failover, provider billing and HP Victus UI checks.
