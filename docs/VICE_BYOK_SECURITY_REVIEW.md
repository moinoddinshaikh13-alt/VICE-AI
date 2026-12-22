# VICE BYOK Security Review — Initial Text-Only Provider

**Status:** Implementation and internal source review complete; comprehensive Windows/Linux validation pending.  
**Date:** 22 December 2026  
**Branch:** `vice-reset`  
**Reviewed source commit:** `5d6d0da2c120aa34765bc80b0cb842f560e77694`  
**Scope:** BYOK-01 through BYOK-06 for one explicit OpenAI text-only chat route. No API key was used during development or CI.

## Executive decision

The initial BYOK implementation is restricted to one reviewed provider/model pair: OpenAI Responses API with `gpt-6-luna`. Local Ollama remains the default. The cloud path is disabled on fresh installs, requires an explicit Settings switch, requires the user to select OpenAI in the chat composer, and requires a fresh, exact-payload approval for every request.

The cloud response is plain text only. It has no tools, function calls, local action authority, browser access, file access, microphone access, screenshot access, memory retrieval or background execution. A provider-generated function/tool item is rejected. There is no silent fallback to Ollama and no automatic retry.

The internal source review found no key serialization to config, SQLite, prompts, logs, backups or exports. The key is read from the current user's Windows Credential Manager only after request consent and budget preflight.

## Data flow and boundaries

1. **Credential storage:** `vice/credential_vault.py` uses Windows Credential Manager Generic Credentials. The key is not stored in the VICE database or configuration. Non-Windows production construction fails closed.
2. **Explicit activation:** `byok_enabled` defaults to `false`. Settings only enables the reviewed OpenAI provider/model when an OpenAI credential exists. Deleting the stored key disables cloud use. Provider-side revocation remains the user's responsibility.
3. **Request selection:** the composer defaults to Local. Cloud use is initiated only when the user selects OpenAI for a chat turn. Voice, Android, summaries, memory, document analysis, planning and background workflows do not use this adapter.
4. **Payload minimization:** the first adapter sends only the current user message. No previous chat turns, system prompt, saved memories, documents, files, screenshots, audio, browser state or local runtime context is included. Messages are bounded to 8,000 characters and the selected payload to 16,000 characters; oversized input is rejected, not silently truncated.
5. **Per-request consent:** the UI shows the exact text payload, provider, model, maximum output and estimated cost. A checkbox is required for that request. The receipt is SHA-256 bound to provider/model/payload/output cap, expires after 120 seconds and is single-use. Changing the payload invalidates it.
6. **Budget preflight:** VICE estimates input tokens conservatively at four tokens per character, adds a 50% estimate margin, includes the maximum output allowance, and atomically reserves the estimated amount in the local ledger before sending.
7. **Credential and transport:** only after consent and reservation does VICE read the key. It is placed only in the HTTPS Authorization header. The request body contains model, plain-text messages, output cap and `store:false`; no tools are declared.
8. **Response boundary:** only a completed Responses API result with assistant text output is accepted. Reasoning metadata is not surfaced. Tool/function calls, non-text content, malformed JSON, non-JSON/compressed responses, redirects and oversized responses are rejected.
9. **Accounting:** actual input/output usage is reconciled to the local ledger. Missing usage or ambiguous network outcomes retain the full reservation. A request is never retried automatically.
10. **Deletion:** BYOK usage metadata has its own category in Tools → Data Protection. The user can delete it independently. Normal VICE database backups can contain usage metadata, but never contain the API key or prompt content from the ledger.

## Implemented controls

| Threat | Control |
|---|---|
| Arbitrary endpoint / SSRF | Provider and path are compiled allowlists; caller-supplied URLs are rejected |
| DNS rebinding / private IP | Every DNS answer must be global; a numeric address is pinned for the connection |
| TLS interception | Default certificate-verifying SSL context; original provider hostname is used for SNI and certificate validation |
| Redirect to attacker | All redirects are blocked; no redirect following |
| Proxy environment leakage | Direct pinned socket connection; no environment proxy inheritance |
| Replay / stale consent | Payload-bound SHA-256 receipt, 120-second expiry, single-use nonce |
| Context over-sharing | Current message only; system/history/memory/file/audio/image/browser data excluded |
| Credential leakage | Windows Credential Manager; Authorization header only; no body/URL/config/DB/log/backup serialization |
| Tool/action injection | No tools in request; any non-text/function output rejected; cloud path bypasses no local broker because it never invokes action routing |
| Cost overrun | Per-request, daily and monthly preflight caps; output token cap; serialized SQLite reservation; ambiguous outcomes retain spend |
| Duplicate billing | Single POST attempt, no retry, no redirect, no automatic fallback |
| Response abuse | 256 KiB request cap; 1 MiB response cap; JSON-only uncompressed success response; bounded timeout and cancellation |
| Data retention | Usage metadata only in ledger; category-scoped user deletion; no prompt/key columns |

## Provider, model and pricing review

- Provider: `openai`; fixed host `api.openai.com`; fixed path `/v1/responses`.
- Model: `gpt-6-luna`; fixed allowlist; no arbitrary model IDs.
- Pricing version: 22 December 2026; local table is valid only until 22 March 2027. After that date cloud use is blocked until the rate table is reviewed again.
- Standard text rates used: USD $0.10 / 1M input tokens and $0.50 / 1M output tokens.
- Official model/API reference: https://developers.openai.com/api/docs/models/gpt-6-luna
- The request does not explicitly enable prompt caching, tools, images, audio, batch, fast or regional processing.

## Hard budget semantics and limitations

Fresh-install defaults are $0.10 per request, $1.00 per UTC day and $5.00 per UTC month. Users may lower or raise these values in Settings; configuration validation enforces per-request ≤ daily ≤ monthly. The ledger stores integer micro-USD and uses a SQLite `BEGIN IMMEDIATE` reservation to prevent concurrent local requests from both passing the same remaining balance.

These are **VICE-side preflight limits based on reviewed standard rates and conservative token estimates**, not a provider-enforced billing cap. Provider-side price changes before the review-expiry date, taxes, account-level fees, unusual billing adjustments or provider metering differences can make the invoice differ. The provider invoice remains authoritative. If a request times out or usage cannot be reconciled, VICE retains the full reservation and blocks further spend accordingly; it does not refund an uncertain charge or retry.

## Red-team and regression evidence

The new regression suites cover:

- public/private mixed DNS answers and endpoint substitution;
- redirect rejection, response type/size bounds, one-attempt/no-retry behavior and cancellation;
- API key absent from JSON body, URL, configuration and local usage ledger;
- consent payload tampering, expiry and replay;
- default current-message-only context and system/tool message exclusion;
- hard request/day/month budget reservation and ambiguous outcomes;
- provider function/tool output rejection and no local action execution;
- disabled-feature no-key-read/no-egress behavior;
- real Windows Credential Manager round-trip in disposable CI profiles;
- BYOK ledger inventory/deletion and backup schema compatibility.

Fast Validation run [#51107564495](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/51107564495) passed 2,020 tests with 19 expected skips and the Sherpa real-model smoke. The latest content-type enforcement, secret-ledger assertion and model-specific pricing-source test are included in source commit `5d6d0da2c120aa34765bc80b0cb842f560e77694`; Fast Validation #51107564495 passed on that exact commit. Comprehensive Linux/Windows, Android and package/installer validation is the next gate.

## Residual risks and explicit non-claims

- No live API key or live provider request was used. Provider account entitlement, project key permissions, actual invoice and provider-side data controls have not been validated with a user's account.
- Python immutable strings cannot be reliably zeroized. The key's lifetime is scoped to the request function and it is never intentionally logged, but process-memory forensic recovery cannot be ruled out.
- Credential Manager protects secrets within the Windows user profile; malware running as that same user may still access them.
- The local usage ledger is stored in the VICE database. It contains metadata, not prompts or keys. If database encryption is disabled, the ledger inherits the database's existing at-rest protection level.
- The user must review OpenAI API terms, retention and organization/project policies before sending private text. VICE cannot control provider-side processing.
- Physical installed-app acceptance on the user's Windows device and a user-initiated real API smoke test remain manual release checks.
- This is an internal implementation review, not an independent third-party penetration test.

## Acceptance decision

**BYOK-01 through BYOK-05 are implemented in source. BYOK-06 internal source review and red-team coverage are implemented; final CI acceptance is pending the comprehensive run.** Cloud remains opt-in and no API key has been requested or stored by this work.
