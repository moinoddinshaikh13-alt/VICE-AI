"""Cryptographic step-up verification for paired companion devices."""
from __future__ import annotations

import base64
import binascii

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec


_MAX_PUBLIC_KEY_BYTES = 1024
_MAX_SIGNATURE_BYTES = 1024


def normalize_step_up_public_key(value: str) -> str:
    """Validate and canonicalize a DER-encoded P-256 public key."""
    if not isinstance(value, str) or not value or len(value) > 2048:
        raise ValueError("A valid biometric step-up public key is required.")
    try:
        raw = base64.b64decode(value, validate=True)
        if not raw or len(raw) > _MAX_PUBLIC_KEY_BYTES:
            raise ValueError("Biometric step-up public key size is invalid.")
        key = serialization.load_der_public_key(raw)
    except (ValueError, TypeError, binascii.Error) as exc:
        raise ValueError("Biometric step-up public key is malformed.") from exc
    if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(key.curve, ec.SECP256R1):
        raise ValueError("Biometric step-up key must use the P-256 elliptic curve.")
    canonical = key.public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return base64.b64encode(canonical).decode("ascii")


def step_up_message(device_id: str, action_id: str, fingerprint: str, challenge: str) -> bytes:
    """Build the exact, action/device/challenge-bound message signed after biometric consent."""
    values = (device_id, action_id, fingerprint, challenge)
    if any(not isinstance(value, str) or not value or len(value) > 256 for value in values):
        raise ValueError("Biometric step-up challenge fields are invalid.")
    if len(fingerprint) != 64 or any(char not in "0123456789abcdef" for char in fingerprint):
        raise ValueError("Action fingerprint is invalid.")
    return ("VICE-STEP-UP-V1\n" + "\n".join(values)).encode("utf-8")


def verify_step_up_signature(public_key_text: str, signature_text: str, message: bytes) -> bool:
    """Verify one bounded ECDSA/SHA-256 signature against the paired phone key."""
    try:
        canonical = normalize_step_up_public_key(public_key_text)
        public_key = serialization.load_der_public_key(base64.b64decode(canonical, validate=True))
        if not isinstance(signature_text, str) or not signature_text or len(signature_text) > 2048:
            return False
        signature = base64.b64decode(signature_text, validate=True)
        if not signature or len(signature) > _MAX_SIGNATURE_BYTES:
            return False
        public_key.verify(signature, message, ec.ECDSA(hashes.SHA256()))
        return True
    except (ValueError, TypeError, binascii.Error, InvalidSignature):
        return False
