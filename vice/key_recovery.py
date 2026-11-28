"""Passphrase-protected recovery envelopes for VICE's 256-bit master key.

Recovery files are deliberately user-created and must be stored separately
from the PC. The passphrase is never saved. This module does not rotate keys
or automatically export recovery material.
"""
from __future__ import annotations

import base64
import json
import os
import secrets
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

_FORMAT = "vice-master-key-recovery-v1"
_AAD = b"VICE-AI master-key recovery v1"
_SALT_BYTES = 16
_NONCE_BYTES = 12
_KEY_BYTES = 32
_MAX_FILE_BYTES = 64 * 1024
_SCRYPT_N = 2**15
_SCRYPT_R = 8
_SCRYPT_P = 1


def _derive(passphrase: str, salt: bytes, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P) -> bytes:
    if not isinstance(passphrase, str) or len(passphrase) < 12:
        raise ValueError("Recovery passphrase must contain at least 12 characters.")
    if len(passphrase) > 1024:
        raise ValueError("Recovery passphrase is too long.")
    if n != _SCRYPT_N or r != _SCRYPT_R or p != _SCRYPT_P:
        raise ValueError("Unsupported recovery KDF parameters.")
    return Scrypt(salt=salt, length=_KEY_BYTES, n=n, r=r, p=p).derive(passphrase.encode("utf-8"))


def export_recovery_file(master_key: bytes, destination, passphrase: str) -> Path:
    """Write a new encrypted recovery envelope without overwriting any file."""
    if not isinstance(master_key, bytes) or len(master_key) != _KEY_BYTES:
        raise ValueError("VICE master key must be exactly 32 bytes.")
    salt = secrets.token_bytes(_SALT_BYTES)
    nonce = secrets.token_bytes(_NONCE_BYTES)
    wrapping_key = _derive(passphrase, salt)
    ciphertext = AESGCM(wrapping_key).encrypt(nonce, master_key, _AAD)
    payload = {
        "format": _FORMAT,
        "kdf": "scrypt",
        "n": _SCRYPT_N,
        "r": _SCRYPT_R,
        "p": _SCRYPT_P,
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    if len(raw) > _MAX_FILE_BYTES:
        raise ValueError("Recovery envelope exceeds the supported size limit.")
    path = Path(destination).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise FileExistsError("Recovery file already exists. VICE will not overwrite recovery files.")
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return path


def import_recovery_file(source, passphrase: str) -> bytes:
    """Decrypt and authenticate a recovery envelope; never returns partial data."""
    path = Path(source).expanduser()
    if not path.is_file() or path.stat().st_size <= 0 or path.stat().st_size > _MAX_FILE_BYTES:
        raise ValueError("Recovery file is missing, empty or too large.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Recovery file is malformed.") from exc
    expected = {"format", "kdf", "n", "r", "p", "salt", "nonce", "ciphertext"}
    if not isinstance(payload, dict) or set(payload) != expected:
        raise ValueError("Recovery file has an unsupported structure.")
    if payload["format"] != _FORMAT or payload["kdf"] != "scrypt":
        raise ValueError("Unsupported recovery file format.")
    try:
        salt = base64.b64decode(payload["salt"], validate=True)
        nonce = base64.b64decode(payload["nonce"], validate=True)
        ciphertext = base64.b64decode(payload["ciphertext"], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("Recovery file contains invalid encoded data.") from exc
    if len(salt) != _SALT_BYTES or len(nonce) != _NONCE_BYTES or len(ciphertext) != _KEY_BYTES + 16:
        raise ValueError("Recovery file has invalid cryptographic field lengths.")
    wrapping_key = _derive(passphrase, salt, payload["n"], payload["r"], payload["p"])
    try:
        master_key = AESGCM(wrapping_key).decrypt(nonce, ciphertext, _AAD)
    except Exception as exc:
        raise ValueError("Recovery authentication failed. Check the passphrase or file integrity.") from exc
    if len(master_key) != _KEY_BYTES:
        raise ValueError("Recovered VICE master key has an invalid length.")
    return master_key
