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
- The FreeLLMAPI dashboard must contain a named profile **vice-free** with a ready fallback chain. The connection test verifies that auto:vice-free appears in the ready model catalogue.

## Free-only policy and its limitation

The vice-free profile must contain only models/routes whose current provider terms allow use without payment or a payment method. Exclude trial-credit, promotional, paid-overage, payment-method-dependent and privacy-unreviewed routes. The user should review each provider's current terms and privacy policy in FreeLLMAPI before adding it to this profile.

VICE requires an explicit user acknowledgement before enabling the profile, and verifies that the named profile has a ready route. However, the public inference API does not expose a trustworthy, universal billing guarantee for every upstream provider. Therefore VICE cannot prove that a model is free merely from its model ID or a successful /v1/models response. If a paid route is added to vice-free, the upstream provider may bill the account. The UI and per-request consent explicitly disclose this limitation.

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
