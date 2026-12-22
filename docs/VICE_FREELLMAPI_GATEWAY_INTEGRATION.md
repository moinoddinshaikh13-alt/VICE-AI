# VICE FreeLLMAPI Gateway Integration

**Status:** Implementation in progress on `vice-reset`  
**Date:** 22 December 2026  
**Purpose:** Add FreeLLMAPI as VICE's automatic multi-provider free-model gateway without replacing Ollama or the existing direct OpenAI BYOK route.

## User-approved AI choices

1. **Automatic Cloud AI:** FreeLLMAPI, connected through its local OpenAI-compatible API. It uses the dedicated `auto:vice-free` named fallback chain so the gateway can automatically fail over among models configured in that chain.
2. **Direct API:** Preserve the existing explicit OpenAI BYOK path, its Credential Manager storage, exact-payload consent and local spend reservations.
3. **Local AI:** Existing Ollama inference on this PC. This remains the fresh-install default.
4. **Private Mode:** A persistent local-only privacy lock. While enabled, every cloud inference path is rejected, cloud composer choices are unavailable, and chat/voice continue through local Ollama. Turning it off requires an explicit user action.

## Simple user-facing distinction

- **Local AI** is the provider selected for this chat turn: Ollama answers on this PC. The user can choose a cloud provider on a later turn if cloud features are enabled.
- **Private Mode** is a persistent privacy lock, not a different model. It forces the selector to Local AI, blocks both cloud services at their service boundaries, disables cloud choices, and asks any in-flight cloud request to cancel. A provider may already have received a request before cancellation, so the UI must not promise to retract transmitted data.
- **Direct API** is the existing separately enabled OpenAI key, with its own estimated spend limits.
- **Automatic Cloud AI** is the FreeLLMAPI local gateway and its dedicated `auto:vice-free` chain.

## Integration boundary

VICE does not implement or duplicate FreeLLMAPI's provider adapters, quota engine, cooldowns, model catalog or failover logic. FreeLLMAPI remains a separate local application/service. VICE is only an authenticated OpenAI-compatible client.

The FreeLLMAPI desktop default is loopback port 31415. Standalone deployments commonly use 3001. VICE stores only a port number (not an arbitrary URL) and constructs `http://127.0.0.1:<port>/v1`. HTTP is accepted only on the literal IPv4 loopback address; no LAN, DNS hostname, proxy environment, redirects, userinfo or arbitrary endpoint is permitted. The unified key is stored in the current user's Windows Credential Manager under a distinct `freellmapi` credential target.

## Free-only chain requirement and honest limitation

VICE sends `model: auto:vice-free`, not global `auto`. The user must create a named FreeLLMAPI fallback profile called `vice-free` and configure it with models/accounts whose terms provide recurring $0 access without payment-card/credit overage. Do not include trial-credit, paid, payment-method-dependent, promotional-only or privacy-unreviewed routes. The gateway's unified key alone does not reveal the full membership or billing terms of a named chain, so VICE cannot cryptographically prove that the operator configured it as free-only. The setup UI must explain this and must not claim a provider-enforced $0 guarantee. Never describe the aggregate catalog token figure as the user's personal quota.

VICE must not use global `auto`, `auto:cheap`, or a pinned model in this mode. A missing/unready `auto:vice-free` chain is a connection/configuration error; do not silently fall back to another profile, Direct API or Ollama.

## Data and consent boundary

The first gateway adapter is text-only and non-streaming. It sends only the current user message, with no system prompt, conversation history, memory, documents, browser state, screenshots, audio, tools or action payloads. The consent preview must say the message goes to FreeLLMAPI and may be attempted against multiple upstream providers in the named chain. It must show the exact payload and require a one-request, single-use, expiring consent receipt. Tool/function outputs are rejected. The gateway response is untrusted text and never reaches the local action broker.

Voice, reminders, memory, document analysis, planning and background tasks remain local-only in this first integration. No automatic switch from Local/Private/Direct API to FreeLLMAPI or vice versa.

## Mode and configuration policy

- Fresh installs remain `local`.
- `freellmapi_enabled` defaults false.
- `byok_enabled` and the existing OpenAI key/budget settings remain independent.
- Private Mode defaults false but is a persistent override; while true, cloud requests are blocked even if cloud features are enabled.
- FreeLLMAPI gateway port defaults to 31415 and is validated as an integer port.
- FreeLLMAPI profile is fixed to `auto:vice-free` in the initial integration; no caller-supplied model, host or path.
- Direct OpenAI continues using its fixed public HTTPS/DNS-pinned transport. That transport is never reused for loopback HTTP.

## Acceptance gates

1. Config migration is additive and preserves all user settings; invalid mode/port/flags fail closed.
2. Credential target is separate from OpenAI; secrets never enter config, SQLite, logs, prompts or test fixtures.
3. Loopback client rejects remote hosts, proxy inheritance, redirects, non-JSON, oversized responses, tool calls and malformed responses.
4. Model discovery verifies the configured named chain; no inference request is sent during connection testing.
5. Each cloud turn previews exact current-message payload and warns about multi-provider routing before consent.
6. Private Mode blocks both cloud adapters at the UI and service boundaries; no request leaves VICE.
7. Existing OpenAI BYOK and Ollama tests continue to pass.
8. Regression tests cover mode switching, private lock, no fallback, gateway route selection, redaction and cancellation.
9. Fast and comprehensive CI pass on the exact source commit. Real FreeLLMAPI installation/account smoke is a separate manual acceptance and must not be claimed from mock CI.

## Out of scope for first gateway integration

- Installing or managing FreeLLMAPI automatically.
- Creating/editing its named fallback profile through its dashboard-authenticated management API.
- Cloud voice, audio, image, video, embeddings, tools, local action execution or browser integration.
- Automatically switching between Local, FreeLLMAPI and Direct API after errors.
- Guaranteeing zero charges if the user configures paid/credit routes or attaches a payment method to upstream accounts.
