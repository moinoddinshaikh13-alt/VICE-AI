# Android notification-history biometric encryption — security addendum

**Date:** 2026-12-20  
**Repository:** `moinoddinshaikh13-alt/VICE-AI`  
**Branch:** `feature/vice-complete-refinement`  
**Source/test checkpoint:** `b744c8b80a5d971bcb5f9b877c594a0aac1ba1a8`

## Scope and result

This addendum records a source-level hardening of the Android companion's optional local notification history. It is not an independent security audit, emulator test, or physical Poco acceptance.

## Data protection design

- Each notification is encrypted independently with a fresh AES-256-GCM data key and 12-byte nonce.
- The per-record AES data key is wrapped using RSA-OAEP with SHA-256 and MGF1-SHA1.
- The RSA key pair is generated in Android Keystore. The private key requires strong biometric authentication, has a 60-second authorization window, and is invalidated when biometrics are re-enrolled.
- Background notification capture uses the public key only. It can encrypt and append records without decrypting existing history or prompting the user.
- Viewing history requires a BiometricPrompt CryptoObject backed by the Keystore decryption cipher. Decrypted UI content is automatically hidden after 60 seconds.
- Notification content remains on the phone and is not forwarded to the PC.

## Migration and failure behavior

Legacy plaintext SharedPreferences and the previous AES-GCM history are migrated only after the new encrypted representation has been committed. The old AES key is deleted only after the new encrypted representation is durably saved. If migration fails, the old stored data is preserved. If biometric enrollment invalidates the RSA key, existing history may become inaccessible; VICE does not silently delete it.

## Regression coverage and validation

Android unit tests cover legacy AES helper behavior, RSA envelope round-trip, unique per-record keys/nonces, ciphertext tamper detection, unsupported record versions and plaintext size limits.

Tier 1 Run #50546875902 passed on exact source/test SHA `b744c8b80a5d971bcb5f9b877c594a0aac1ba1a8`: 1,573 Python tests, 13 skipped, compileall passed. Comprehensive current-HEAD Tier 2 Run #50547122550 passed 13/13 jobs on `d0595202bd7ee516de4634c182e6570134ea97bc`, including Android assembleDebug/unit tests and Windows clean-install/package smoke. The package smoke ran 1,573 tests in 177.741 seconds. Phase 1 test package: [artifact](https://github.com/moinoddinshaikh13-alt/VICE-AI/actions/runs/50547122550/artifacts/17334230494), 2,186,577 bytes, SHA-256 `70b17a0b1655f32a29dd713af5afaca8ff89b8d110aef22f234d708eb5646a46`.

## Residual risks and limitations

- No physical Poco X6 Pro acceptance has been performed.
- Android Keystore hardware backing and key attestation have not been independently verified.
- The 60-second Keystore authentication window is a deliberate usability/security tradeoff.
- A biometric enrollment change invalidates the key and can make existing notification history unreadable.
- Windows Hello step-up for sensitive local desktop actions, active Windows database encryption, network-change recovery, REL-012 long-session HP Victus acceptance, physical Poco/HP Victus acceptance, final release-candidate artifact inspection and independent security review remain open.



## Current-HEAD CI evidence — 2026-12-20

Run #50547122550 passed 13/13 jobs on exact milestone HEAD `d0595202bd7ee516de4634c182e6570134ea97bc`. The current Android build and unit-test job passed, as did the full Linux/Windows matrix, Windows SQLCipher/DPAPI/ACL, dependency audits/SBOM and clean-install/package smoke. This validates build/test evidence for the notification-history biometric change; it does not establish physical Poco behavior, hardware-backed key attestation, Windows Hello local desktop step-up or independent security certification.
