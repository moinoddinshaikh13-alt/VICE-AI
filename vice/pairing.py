"""Secure first-pairing primitives for the Vice PC companion API."""
import hashlib
import hmac
import secrets
import threading
import time
import uuid
from collections import defaultdict, deque

PAIRING_CODE_TTL = 300
PAIRING_CODE_LENGTH = 8
MAX_PAIR_ATTEMPTS_PER_CLIENT = 8
MAX_PAIR_ATTEMPTS_TOTAL = 64
NONCE_WINDOW_SECONDS = 180
MAX_NONCES_PER_DEVICE = 2048

class PairingManager:
    def __init__(self):
        self._lock = threading.RLock()
        self._code = None
        self._code_expires = 0.0
        self._attempts_by_client = defaultdict(int)
        self._total_attempts = 0
        self._nonces = defaultdict(deque)

    @property
    def has_active_code(self):
        with self._lock:
            return bool(self._code and time.time() < self._code_expires)

    def create_pairing_code(self):
        with self._lock:
            # Eight decimal digits are easy to type; code is one-use and expires quickly.
            self._code = f"{secrets.randbelow(100_000_000):08d}"
            self._code_expires = time.time() + PAIRING_CODE_TTL
            self._attempts_by_client.clear()
            self._total_attempts = 0
            return self._code

    def consume_pairing_code(self, supplied, client_key="unknown"):
        with self._lock:
            if not self._code or time.time() >= self._code_expires:
                self._code = None
                return False
            key = str(client_key)[:128]
            self._attempts_by_client[key] += 1
            self._total_attempts += 1
            if (self._attempts_by_client[key] > MAX_PAIR_ATTEMPTS_PER_CLIENT
                    or self._total_attempts > MAX_PAIR_ATTEMPTS_TOTAL):
                return False
            if not isinstance(supplied, str) or not hmac.compare_digest(self._code, supplied):
                return False
            self._code = None
            self._attempts_by_client.clear()
            self._total_attempts = 0
            return True

    def accept_nonce(self, device_id, nonce, timestamp):
        now = time.time()
        if not isinstance(nonce, str) or len(nonce) < 20 or len(nonce) > 100:
            return False
        if not isinstance(timestamp, int) or abs(now - timestamp) > NONCE_WINDOW_SECONDS:
            return False
        with self._lock:
            bucket = self._nonces[device_id]
            while bucket and now - bucket[0][1] > NONCE_WINDOW_SECONDS:
                bucket.popleft()
            if any(hmac.compare_digest(n, nonce) for n, _ in bucket):
                return False
            # Never evict an unexpired nonce: eviction would make an old signed
            # request replayable while its timestamp remains inside the window.
            if len(bucket) >= MAX_NONCES_PER_DEVICE:
                return False
            bucket.append((nonce, now))
            return True

def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def request_signature(token, method, path, timestamp, nonce, body):
    body_hash = hashlib.sha256(body).hexdigest()
    message = "\n".join([method.upper(), path, str(timestamp), nonce, body_hash]).encode("utf-8")
    return hmac.new(token.encode("utf-8"), message, hashlib.sha256).hexdigest()

def verify_signature(token, supplied, method, path, timestamp, nonce, body):
    expected = request_signature(token, method, path, timestamp, nonce, body)
    return isinstance(supplied, str) and hmac.compare_digest(expected, supplied)

def new_device_credentials():
    return str(uuid.uuid4()), secrets.token_urlsafe(32)
