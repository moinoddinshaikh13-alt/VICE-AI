"""Per-request consent receipts bound to the exact minimized payload."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import hmac
import json
import time
import secrets
import threading

MAX_MESSAGES = 8
MAX_MESSAGE_CHARS = 8000
MAX_TOTAL_CHARS = 16000
RECEIPT_TTL_SECONDS = 120
_USED_RECEIPTS = {}
_RECEIPT_LOCK = threading.RLock()

@dataclass(frozen=True)
class ConsentReceipt:
    provider_id: str
    model_id: str
    payload_digest: str
    created_at: float
    data_classes: tuple[str, ...]
    nonce: str

def minimize_messages(messages, *, include_recent=False):
    if not isinstance(messages, (list, tuple)):
        raise ValueError("Conversation context must be a list.")
    valid = []
    # By default only the current user message leaves the device.
    selected = list(messages[-MAX_MESSAGES:]) if include_recent else list(messages[-1:])
    total = 0
    for item in selected:
        if not isinstance(item, dict) or item.get("role") not in {"user", "assistant"}:
            continue
        content = item.get("content")
        if not isinstance(content, str):
            continue
        content = content.strip()
        if not content:
            continue
        if len(content) > MAX_MESSAGE_CHARS:
            raise ValueError("A selected cloud message exceeds the 8,000-character limit.")
        if total + len(content) > MAX_TOTAL_CHARS:
            raise ValueError("The selected cloud payload exceeds the 16,000-character limit.")
        if not content:
            break
        valid.append({"role": item["role"], "content": content})
        total += len(content)
    if not valid or valid[-1]["role"] != "user":
        raise ValueError("The cloud payload must end with the current user message.")
    return valid

def payload_digest(provider_id, model_id, messages, max_output_tokens):
    canonical = json.dumps({
        "provider": provider_id, "model": model_id,
        "messages": messages, "max_output_tokens": int(max_output_tokens),
        "store": False, "tools": None,
    }, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()

def issue_consent(provider_id, model_id, messages, max_output_tokens, *, include_recent=False, now=None):
    selected = minimize_messages(messages, include_recent=include_recent)
    classes = ["current message"]
    if len(selected) > 1:
        classes.append("selected recent conversation turns")
    return selected, ConsentReceipt(
        provider_id=str(provider_id), model_id=str(model_id),
        payload_digest=payload_digest(provider_id, model_id, selected, max_output_tokens),
        created_at=float(time.time() if now is None else now),
        data_classes=tuple(classes), nonce=secrets.token_urlsafe(24),
    )

def validate_consent(receipt, provider_id, model_id, messages, max_output_tokens, *, now=None):
    current = float(time.time() if now is None else now)
    if not isinstance(receipt, ConsentReceipt):
        raise PermissionError("A per-request cloud consent receipt is required.")
    if receipt.provider_id != provider_id or receipt.model_id != model_id:
        raise PermissionError("The consent receipt does not match this provider/model.")
    if current < receipt.created_at or current - receipt.created_at > RECEIPT_TTL_SECONDS:
        raise PermissionError("The cloud consent preview expired; review the payload again.")
    expected = payload_digest(provider_id, model_id, messages, max_output_tokens)
    if not hmac.compare_digest(receipt.payload_digest, expected):
        raise PermissionError("The cloud payload changed after preview; consent is invalid.")
    with _RECEIPT_LOCK:
        for nonce, expiry in list(_USED_RECEIPTS.items()):
            if expiry < current:
                _USED_RECEIPTS.pop(nonce, None)
        if receipt.nonce in _USED_RECEIPTS:
            raise PermissionError("This cloud consent was already used; review the request again.")
        _USED_RECEIPTS[receipt.nonce] = receipt.created_at + RECEIPT_TTL_SECONDS
    return True
