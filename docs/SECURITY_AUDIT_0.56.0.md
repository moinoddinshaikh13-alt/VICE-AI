# VICE AI security audit snapshot — 0.56.0-dev

Date: 2026-11-27  
Scope: source-level review of the 0.56.0-dev increment and carried-forward security boundaries. This is not a penetration test or certification.

## Improved in 0.56.0-dev
- Authenticated companion request nonces are stored in SQLite under a unique `(device_id, nonce)` key.
- The nonce insert is atomic, so concurrent identical requests cannot both be accepted.
- Expired nonce records are pruned against the 180-second timestamp window.
- The existing in-memory replay guard remains active as an additional layer.
- Focused tests cover restart-persistent replay rejection, per-device scope, malformed values and stale timestamps.
- Full Python regression suite: 86 passed, 0 failed.

## Existing protections
- Companion server defaults to loopback; LAN binding requires explicit opt-in.
- HTTPS uses TLS 1.2 or newer and Android validates a pinned certificate fingerprint.
- Pairing uses a one-use, short-lived code with per-client/global attempt limits.
- Paired-device tokens are stored as hashes on the PC and in Android Keystore-encrypted storage on the phone.
- Requests use HMAC authentication and timestamp validation.
- Companion request workers and file transfers are bounded; transfers verify SHA-256.
- Remote PC app launch requires a device-bound, expiring, one-use approval.

## Open risks — do not use as a production security guarantee
- SQLite database content and ZIP backups are still unencrypted at rest.
- TLS private-key ACLs on Windows are not yet programmatically hardened or verified.
- DNS rebinding/TOCTOU hardening remains incomplete in browser networking.
- Notification history and browser persistent profile data have separate storage protections that need review.
- Data inventory, retention and complete deletion controls are incomplete.
- Dependency lockfile, SBOM and automated vulnerability scanning are not complete.
- Local model prompt injection from documents and websites remains a residual risk.
- LAN mode still requires careful Windows Firewall configuration; router port forwarding must not be used.
- No independent penetration test, fuzzing campaign or external security review has been performed.

## Validation limitations
- Python tests run in this environment; Android Gradle build and physical Android tests were not run.
- Windows GUI, ACL, Wi-Fi, Bluetooth, brightness and multi-monitor behavior require testing on the target Windows PC.
- The local development database was not migrated or modified by these tests.

## Release decision
**Development only. Not stable, not production-ready, and not suitable for highly sensitive or regulated data.**
