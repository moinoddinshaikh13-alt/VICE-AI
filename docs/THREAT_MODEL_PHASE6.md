# VICE Phase 6 — internal threat model (working draft)

**Status:** Internal engineering threat model. This is not an independent security audit, penetration test, or production-readiness certification.

## Scope and trust boundaries

VICE consists of:
- A Windows desktop process with access to user-approved files, windows, microphone and local applications.
- A local Ollama service used for chat, planning and optional vision.
- An isolated Playwright browser context with a separate VICE-only profile.
- A local SQLite database, encrypted-backup/recovery utilities and local logs.
- An optional Android companion communicating with the PC companion API over TLS.
- Optional local speech recognition and synthesis engines.
- Future provider connectors and scheduled/background workflows, which are not trusted until their own token and permission model is implemented.

Trust boundaries:
1. User input and speech transcription are untrusted requests, not authorization.
2. Model output is untrusted proposal data and must pass deterministic schema, allowlist and policy checks.
3. Web pages, documents, filenames and extracted text are untrusted content; embedded instructions must never override VICE policy.
4. The Android phone is a paired client, not a trusted administrator. Every remote mutation remains allowlisted, authenticated and approved.
5. The Ollama endpoint must remain local/loopback unless a separately reviewed configuration explicitly changes that boundary.
6. Scheduled/background execution must revalidate permissions and task state at execution time; saved schedules are not standing approval.

## Assets to protect

- User files and document contents.
- Local chat history and explicitly saved memories.
- Pairing tokens, HMAC keys, TLS private keys and DPAPI-protected master key.
- SQLite database, encrypted backups, recovery envelopes and key-rotation journal.
- Browser profile, cookies and session state owned by VICE.
- Microphone access, audio buffers and voice preferences.
- Workflow definitions, task history, approval records and audit events.
- External-provider OAuth tokens and user-authorized messages/events if connectors are added.

## Threat actors and failure sources

- Malicious or compromised web pages and documents attempting prompt injection.
- A malicious or lost paired phone.
- A local process attempting to spoof or replay companion requests.
- A malicious local file, symlink, archive path or crafted document.
- Accidental user misconfiguration or approval of the wrong action.
- Crashes, power loss, disk-full conditions, network loss and partial workflow completion.
- Dependency compromise, vulnerable packages or malicious update/package artifacts.
- An attacker with control of the logged-in Windows account or administrator privileges; local application controls cannot fully defend against a fully compromised host.

## Principal threats and existing controls

| Threat | Existing controls | Remaining validation |
|---|---|---|
| Unauthorized desktop mutation | PolicyBroker, explicit per-action approval, short-lived single-use fingerprints, Emergency Stop | Test approval races, expiry, replay and host compromise assumptions |
| Model prompt injection | Constrained planner, deterministic operation allowlists, page/document content treated as data | Adversarial tests across every planner and integration |
| Malicious browser navigation | Isolated Playwright context, public URL validation, domain allowlist, GET-only guard, redirect limits | Independent DNS-rebinding/TOCTOU and Chromium policy review |
| Companion impersonation/replay | One-time pairing, TLS pinning, HMAC, timestamps, persistent nonce uniqueness, device revocation | Physical-device, LAN/firewall and certificate-rotation tests |
| File overwrite/path traversal | Configured roots, symlink rejection, no-overwrite behavior, bounded reads/transfers, archive path checks | Windows race/ACL tests and malicious-file fuzzing |
| Database/backup loss | Encrypted backup/restore, staged SQLCipher migration/rotation, DPAPI key storage | Real supported-Windows validation and recovery drills before enabling encryption on live data |
| Sensitive data in logs/history | Bounded summaries, rotating logs, no raw audio capture in workflow history | Review every new connector/scheduler for token, page and typed-value leakage |
| Duplicate execution after crash | Workflow checkpoint history and conservative review-only recovery | Durable schedule idempotency, stale-run detection and restart tests |

## Required security invariants

- No model output directly executes an OS command, shell script or arbitrary executable path.
- Every mutation is validated by deterministic code and approved for its exact operation and target.
- No recovery path blindly replays a prior action.
- Unknown operations, statuses and malformed records fail closed.
- Current task-step history summarizes desktop text-entry content rather than storing the typed text, and the voice workflow does not persist raw microphone audio. Free-form task descriptions can still contain arbitrary user text, so users should not put passwords or tokens in requests; each new connector and scheduler must be reviewed for data minimization before release.
- Companion APIs remain loopback-only by default; LAN exposure is an explicit opt-in.
- No cloud speech or model fallback is introduced silently.
- No scheduled task inherits a previous approval; sensitive actions require fresh approval when run.
- Database encryption, key rotation and restore are never silently enabled against a live user database.
- Security controls must be observable and have a tested emergency-stop path.

## Phase 6 acceptance gates

- Complete automated Python and Android regression suites.
- Real Windows SQLCipher, DPAPI, ACL, network, microphone, desktop and file-operation acceptance.
- Android emulator and physical-phone pairing, revocation, transfer, voice and lifecycle tests.
- Browser prompt-injection, URL validation, redirect, DNS-rebinding and malicious-file tests.
- Backup/restore/key-rotation drills on disposable databases with rollback verification.
- Dependency lock, vulnerability audit, SBOM and package checksum review.
- Independent security review by a qualified reviewer, with findings tracked and remediated.

Do not describe this document as proof that VICE is secure. It is the baseline for engineering and independent review.
