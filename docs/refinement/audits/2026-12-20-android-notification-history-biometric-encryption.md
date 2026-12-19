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

Tier 1 Run #50546875902 passed on exact source/test SHA `b744c8b80a5d971bcb5f9b877c594a0aac1ba1a8`: 1,573 Python tests, 13 skipped, compileall passed. This fast workflow does not compile Kotlin. Current-source Tier 2 validation is requested through the validation-milestone marker; Android assembleDebug/unit-test results must be checked before claiming build validation.

## Residual risks and limitations

- No physical Poco X6 Pro acceptance has been performed.
- Android Keystore hardware backing and key attestation have not been independently verified.
- The 60-second Keystore authentication window is a deliberate usability/security tradeoff.
- A biometric enrollment change invalidates the key and can make existing notification history unreadable.
- Windows Hello step-up for sensitive local desktop actions, active Windows database encryption, network-change recovery, REL-012 long-session HP Victus acceptance, final release artifact inspection and independent security review remain open.

