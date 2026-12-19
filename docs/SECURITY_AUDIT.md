# VICE AI — Security & Privacy Review

**Review snapshot:** 0.53.0-dev, 2026-11-27  
**Review type:** static source review and design inspection. No penetration test, Windows runtime test, Android build, emulator test, packet capture, dependency audit, or independent security assessment has been performed. This document is not a certification or guarantee of safety.

## Executive summary

VICE is local-first by design, uses a loopback Ollama endpoint, stores paired-device token hashes on the PC, pins the PC TLS certificate on Android, authenticates companion requests with HMAC and replay checks, and requires approval for remote app launches and supported desktop mutations. Those are meaningful controls.

VICE is **not yet suitable for highly sensitive or regulated data without additional hardening**. The most important remaining risks are plaintext local data and backups, a LAN-facing companion API, Windows private-key file permissions, incomplete lifecycle/replay/rate-limit hardening, and the possibility of prompt injection or malicious content influencing an AI model. A compromised Windows account or machine can access VICE's local data and act with the user's permissions.

## Findings matrix

| Security concern | Status in this source | Evidence / explanation | Priority |
|---|---|---|---|
| Local chat, memories, reminders and task data exposed if the PC account/profile is compromised | **PRESENT** | SQLite database is ordinary SQLite, not encrypted by VICE. It contains chat history, memories, reminders, task history, audit events and paired-device token hashes. Windows account/file-system protections are relied upon. | Critical |
| Backups expose personal data if copied or stolen | **PRESENT** | Backup ZIP contains a database snapshot and `config.json` without encryption. Paired-device rows are removed, but chat, memory, reminder and task history remain. | High |
| Companion reachable from other devices on the LAN | **PRESENT BY DESIGN** | `VicePairingServer` defaults to `0.0.0.0:8765`; HTTPS is used, but the service listens on all network interfaces. Windows Firewall rules are not created or verified by VICE. | High |
| TLS protects companion traffic | **IMPLEMENTED WITH LIMITATIONS** | TLS 1.2 minimum and Android exact SHA-256 certificate pinning. Android now checks certificate validity dates. Android hostname verification is intentionally replaced by exact certificate pinning because the generated certificate cannot know the PC's LAN IP in advance. `--rotate-certificate` now regenerates the local certificate/key; the user must verify the new fingerprint and re-pair. | Medium |
| Server private TLS key theft | **PRESENT / NOT FULLY MITIGATED** | `server-key.pem` is stored as a local PEM private key without encryption. POSIX mode 0600 is attempted off Windows; Windows ACL hardening is not implemented or verified. Malware running as the same user can likely read it. | High |
| Ollama URL config could send private prompts to a remote host through a crafted prefix URL | **FIXED IN 0.53.0-dev; NOT RUNTIME-VERIFIED** | Previous `startswith()` validation accepted deceptive hostnames such as `127.0.0.1.attacker.example`. Validation now parses the URL and accepts only exact localhost or loopback IP literals. The Ollama HTTP session disables environment proxy inheritance. | High |
| Replay of signed companion requests | **PARTIALLY MITIGATED** | HMAC, timestamp window and nonce cache exist. Nonce cache now refuses new requests when full rather than evicting still-live nonces. The nonce cache is in-memory, so server restart clears it; timestamp validation still limits the replay window to 180 seconds. | Medium |
| Pairing-code brute force | **MITIGATED, RESIDUAL DoS RISK** | Eight-digit random one-use code, five-minute expiry, per-client attempt limit and global cap added. A distributed attacker can still consume the global 64-attempt budget and prevent pairing until the service is restarted and a new code is generated. | Medium |
| Companion connection exhaustion / slow clients | **PARTIALLY MITIGATED** | Worker threads capped at eight, request queue bounded, socket idle timeout set to 20 seconds. A client can still occupy a worker by sending data within each timeout; no robust per-IP connection quota or traffic shaping is implemented. | Medium |
| Unauthorized phone access after device loss | **MITIGATED IF REVOKED** | PC stores token hashes; device revocation exists through local pairing administration. Re-pairing creates a new random token; revoke the old device first. | High |
| Token theft from Android app storage | **PARTIALLY MITIGATED** | Token encrypted using Android Keystore AES-GCM. Keystore hardware backing is device-dependent; no claim of hardware-backed storage is made. Android app backup is disabled. | Medium |
| Notification contents exposed | **OPTIONAL FEATURE / LOCAL RISK** | Notification listener is opt-in through Android settings. Captured notification content is stored in app SharedPreferences and is not forwarded to the PC in this release. Those local preferences are not encrypted by VICE. | High if enabled |
| Chat/voice data sent to a cloud AI provider | **NOT INTENDED BY CURRENT DEFAULT; VERIFY ENVIRONMENT** | Desktop Ollama config defaults to `127.0.0.1`; strict loopback URL validation was added. Android on-device speech recognition uses `createOnDeviceSpeechRecognizer` and has no cloud fallback. Actual OS speech-service behavior must be validated on the target phone. | High |
| Android chat confidentiality | **IMPLEMENTED, NOT TESTED** | New `/v1/chat` endpoint requires paired-device HMAC authentication and TLS pinning; messages are processed by local Ollama on the PC. Chat messages are persisted in the PC database. No action execution is reachable from this endpoint. | Medium |
| AI prompt injection from web pages, documents, or saved memories | **PRESENT AS RESIDUAL AI RISK** | Content is labeled untrusted and action planning is constrained, but an LLM can still be manipulated into misleading responses or unsafe proposals. Explicit approvals reduce but do not eliminate risk. | High |
| Browser access to internal network / SSRF | **PARTIALLY MITIGATED** | URL validation blocks non-public/private/loopback/reserved addresses and redirects are revalidated. DNS is resolved during validation and the browser/network stack resolves separately, leaving a DNS-rebinding / time-of-check-time-of-use residual risk. | High |
| Malicious files uploaded from phone | **PARTIALLY MITIGATED** | Upload size capped at 25 MB, filename sanitized, SHA-256 checked, no-overwrite placement used, and uploaded files are not executed. Malware/content risk remains if the user later opens the file. | Medium |
| Accidental exposure of PC files to phone | **MITIGATED BY MANUAL SHARE FOLDER** | Phone downloads only files manually placed in `Documents/ViceShare`; file list is authenticated and file IDs are opaque. Anything placed there is intentionally exposed to every active paired device. | High if sensitive files are placed there |
| Arbitrary remote shell, PowerShell, or permanent delete | **NOT EXPOSED BY CURRENT COMPANION API** | Current companion API exposes a narrow allowlist of app launch, explicit approvals, reports and bounded transfers. Desktop local controls remain policy-gated. This conclusion is based on static route review, not penetration testing. | Lower, verify later |
| Sensitive text in logs | **PARTIALLY MITIGATED** | Runtime logger is designed not to record chat or tokens. Audit event records may contain filenames, device names, transfer metadata and action details. Database/audit records are plaintext. | Medium |
| Browser cookies and saved sessions exposed | **PRESENT IF PERSISTENT PROFILE IS ENABLED** | VICE can optionally retain its own isolated Playwright browser profile. That profile may contain cookies and site state. It is separate from the normal browser profile, but it is not encrypted by VICE and should not be used for sensitive accounts. | High |
| Public website requests reveal browsing activity | **PRESENT WHEN USER REQUESTS WEB FEATURES** | `/readweb` and browser workflows connect to public websites. Those websites can see the PC network address and requested URLs/query data. This is not a hosted LLM API, but it is still external network communication. | Medium |
| Email/calendar exports expose personal content | **PRESENT AS LOCAL FILE RISK** | `.eml` and `.ics` exports are ordinary local files and are not encrypted by VICE. Store them on encrypted storage and avoid shared folders. | Medium |
| Screenshots and OCR leaking private on-screen information | **PRESENT AS USER-CONTROLLED RISK** | Screenshot capture and OCR are explicit local commands, but screenshots/OCR output may include passwords, messages, account details or confidential documents. The user must choose destination and avoid sharing the result. | High |
| Email/calendar provider access | **NOT PRESENT** | Current productivity support exports local `.eml` drafts and `.ics` calendar files. It does not log in to email/calendar providers or send email. | N/A |
| Background persistence / startup abuse | **OPT-IN ONLY** | Windows current-user Run key startup is disabled by default and asks for confirmation. It is not a privileged Windows service. | Medium |
| Dependency / supply-chain compromise | **PRESENT AS GENERAL RISK** | Requirements are version-pinned or bounded in places, but there is no complete lockfile with hashes, SBOM, signature verification or automated dependency vulnerability gate. | High |
| Data deletion completeness | **PARTIAL** | Memory deletion exists. Chat history, backups, logs, exported files, browser profile cookies and notification history are separate data stores and need separate deletion. | High |

## 0.53.0-dev hardening changes

1. **Ollama destination validation:** replaced prefix matching with parsed exact loopback validation. Remote URLs, deceptive hostnames, credentials, query strings and arbitrary paths are rejected.
2. **Nonce replay cache:** live nonce entries are no longer evicted to make room for new entries. At capacity, authentication fails closed until entries expire.
3. **Pairing attempts:** per-client attempt limit plus global attempt cap reduces the easy single-client pairing-code lockout. Distributed denial-of-service remains possible.
4. **HTTP worker bound:** companion request handling is capped at eight workers, with a bounded request queue and 20-second socket timeout.
5. **Phone chat:** added a chat-only authenticated endpoint. It cannot call task planning or execute actions. It sends text to the local PC Ollama endpoint and stores conversation in the PC SQLite database.
6. **Android speech:** uses Android's on-device speech recognizer only on supported API 31+ devices. If unavailable, VICE does not fall back to cloud recognition. Raw audio is not sent to the PC; recognized text is sent after user confirmation.
7. **Certificate validity:** Android checks the pinned certificate's validity dates as well as its SHA-256 fingerprint.

## Recommended operating rules

- Use VICE only on a Windows account protected by a strong sign-in password, full-disk encryption (BitLocker/device encryption), screen lock and current security updates.
- Keep the companion service stopped when not actively pairing/transferring/using the phone. Do not expose port 8765 to the public internet. Do not configure router port forwarding.
- If using the companion, use a trusted private Wi-Fi network and create a Windows Firewall inbound rule limited to the Private profile and trusted local subnet. VICE does not configure this for you.
- Do not place confidential documents in `Documents/ViceShare` unless you intend to make them available to every active paired phone.
- Revoke a lost phone immediately using `python -m vice.pairing_admin revoke <device-id>` from the VICE project folder. Then remove the local pairing from the phone. Re-pair only after confirming the PC console's TLS fingerprint.
- Store backups, `.eml`/`.ics` exports, screenshots, OCR text and logs on encrypted storage. Do not email or upload unencrypted backup ZIPs.
- Keep the optional persistent browser profile disabled for sensitive accounts; clear its site data when no longer needed.
- Keep wake-word listening disabled when not needed. Review Android Notification access before enabling it.
- Treat screenshots, OCR output, browser pages, downloaded files and AI-generated action proposals as sensitive/untrusted.
- Do not use VICE for passwords, banking credentials, medical records, confidential work data or regulated data until encryption-at-rest, dependency integrity, threat modeling and independent testing are complete.

## Required security work before stable release

- Encrypt local database and backups at rest with a user-controlled key and recovery process; avoid storing the key beside the database.
- Apply and verify restrictive Windows ACLs to the pairing private key, database, logs, exports and backups.
- Persist replay nonces or design a restart-safe replay defense; add robust per-IP and per-device rate limiting.
- Improve certificate/device-token rotation UX and automate safe recovery after revocation.
- Harden browser DNS resolution against rebinding and ensure the actual connection uses the validated address.
- Add a complete data inventory, deletion UI, retention settings and export warnings.
- Add dependency lockfile hashes, SBOM, vulnerability scanning and signed release artifacts.
- Run Windows and Android integration tests, fuzz API inputs, test malicious files and conduct an independent security review.

## Scope and confidence

This is a source-based review of the checked-in VICE project files. It does not establish that the machine, Windows account, router, Ollama installation, Python environment, Android OS, speech recognition service or third-party dependencies are uncompromised. New 0.53.0-dev changes have not been tested or compiled. Any “fixed” status above means a code change was made, not that the fix has passed verification.

## Follow-up — public web and Playwright DNS pinning (2026-12-02, 0.85.0-dev)

This addendum records newer source changes; it does not replace the historical 0.53.0-dev review above and is not an independent security assessment.

- The direct public-page reader uses `vice.safe_http`: it resolves the hostname, rejects the entire answer set if any address is non-public, opens the socket to a validated numeric IP, and revalidates redirects before each new connection.
- The integrated branch now adds `vice.pinned_proxy.PinnedHTTPProxy`, a loopback-only HTTP/CONNECT proxy for Playwright. It validates each requested destination at connection time and opens the upstream socket using a validated numeric IP. HTTPS uses a CONNECT tunnel, leaving SNI and certificate validation with Chromium.
- Playwright in-memory and persistent contexts are configured to use this proxy. QUIC is disabled and the Chromium non-proxied WebRTC UDP policy is restricted. The existing route guard continues to reject non-HTTP(S), non-public destinations, unapproved main-frame domains, WebSockets and non-GET/HEAD/OPTIONS requests.
- Proxy regression tests cover numeric-IP socket pinning, HTTPS tunnel relay, private-address rejection, Host-header replacement, disallowed methods, ambiguous request framing, and Playwright proxy configuration.
- Latest source commit: `b14f259d3db9cb4638f90f74376f91cbfc41c3c0`. CI runs [#733](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46871311675) and [#734](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/46871324066) are currently queued. This addendum must not be read as a CI pass.
- Remaining validation: complete the queued CI matrix, verify real Chromium navigation/redirects on target Windows 11, test DNS changes between route validation and proxy connection, and obtain independent review of proxy parsing, connection lifecycle and non-HTTP network paths.

The residual DNS-rebinding finding is therefore **mitigated in source but not yet closed**. Do not use this change as a substitute for the independent security review or target-device acceptance.


## 2026-12-20 addendum — Android notification-history biometric protection

**Scope:** Source-level review of `ViceNotificationStore.kt`, `ViceNotificationListener.kt`, `MainActivity.kt` and `ViceNotificationStoreTest.kt`. This is not an independent security audit, Android emulator test, or physical Poco acceptance.

**Implemented controls:** Each notification is encrypted with a fresh AES-GCM data key and 12-byte nonce. The data key is wrapped with RSA-OAEP using SHA-256 and a 3072-bit Android Keystore RSA key pair. The private key is configured for strong-biometric user authentication with a 60-second authorization window and invalidation when biometrics are re-enrolled. Viewing history requires a BiometricPrompt CryptoObject backed by the Keystore decryption cipher. The plaintext list is hidden after 60 seconds. The notification listener uses the public key to encrypt incoming records and does not decrypt prior history. The app does not forward notification contents to the PC.

**Migration behavior:** Legacy plaintext preferences and the previous AES-GCM history are migrated to the new per-record format only after the new encrypted representation has been committed. The old AES key is deleted only after successful encrypted persistence. Failed migration preserves the previous stored representation. If biometric enrollment invalidates the RSA private key, existing history may become inaccessible but is not silently deleted.

**Regression evidence:** RSA envelope round-trip, fresh wrapped keys/nonces, ciphertext tamper detection, unsupported-version rejection, size limits and legacy AES helper behavior are covered by Android unit tests. Tier 1 Run #50546875902 passed 1,573 Python tests (13 skipped) and compileall on source/test SHA `b744c8b80a5d971bcb5f9b877c594a0aac1ba1a8`. Tier 1 does not compile Kotlin. Current-source Tier 2 has been requested; its Android assembleDebug/unit-test result must be checked before claiming Android build validation.

**Residual risks:** No physical Poco test has been performed. Android Keystore hardware backing/attestation has not been independently verified. The 60-second authorization window is a deliberate usability/security tradeoff. Windows Hello for sensitive local desktop actions, Windows active-database encryption, network-change recovery, REL-012 target-device acceptance and independent review remain open.
