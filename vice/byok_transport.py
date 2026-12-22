"""Single-attempt HTTPS POST to compiled provider hosts with DNS pinning."""
from __future__ import annotations
import http.client
import ipaddress
import re
import socket
import ssl
import threading

MAX_REQUEST_BYTES = 256 * 1024
MAX_RESPONSE_BYTES = 1_000_000
CONNECT_TIMEOUT = 10
READ_TIMEOUT = 45

class ProviderTransportError(RuntimeError):
    pass

def _resolve_provider(host, port=443):
    try:
        records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise ProviderTransportError("The approved provider host could not be resolved.") from None
    addresses = sorted({record[4][0] for record in records})
    if not addresses:
        raise ProviderTransportError("The approved provider host returned no addresses.")
    for address in addresses:
        try:
            parsed = ipaddress.ip_address(address.split("%", 1)[0])
        except ValueError:
            raise ProviderTransportError("The provider DNS response was invalid.") from None
        if not parsed.is_global or parsed.is_multicast or parsed.is_reserved or parsed.is_unspecified:
            raise ProviderTransportError("The provider DNS response included a non-public address.")
    return addresses

class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, ip, timeout):
        super().__init__(host, 443, timeout=timeout, context=ssl.create_default_context())
        self._ip = ip
    def connect(self):
        raw = socket.create_connection((self._ip, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
            self.sock.settimeout(READ_TIMEOUT)
        except Exception:
            raw.close()
            raise

def provider_https_post(provider, body, api_key, *, timeout=CONNECT_TIMEOUT, cancel_event=None):
    """Send one request only; never redirect, retry, proxy, or accept a custom URL."""
    if provider.provider_id != "openai" or provider.host != "api.openai.com" or provider.path != "/v1/responses":
        raise ProviderTransportError("Provider endpoint is not in the compiled transport allowlist.")
    if not isinstance(body, bytes) or not body or len(body) > MAX_REQUEST_BYTES:
        raise ProviderTransportError("Provider request exceeded the allowed size.")
    if not isinstance(api_key, str) or not api_key or len(api_key.encode("utf-8")) > 2048 or any(ord(ch) < 33 or ord(ch) > 126 for ch in api_key):
        raise ProviderTransportError("Stored provider credential is invalid.")
    addresses = _resolve_provider(provider.host, 443)
    # Exactly one address and one POST attempt. A failed/ambiguous request is
    # never retried because the provider may already have billed it.
    ip = addresses[0]
    connection = _PinnedHTTPSConnection(provider.host, ip, max(1, min(float(timeout), 30)))
    watcher_stop = threading.Event()
    watcher = None
    if cancel_event is not None:
        if cancel_event.is_set():
            raise ProviderTransportError("Cloud request cancelled before transmission.")
        def watch_cancellation():
            while not watcher_stop.wait(0.1):
                if cancel_event.is_set():
                    connection.close()
                    return
        watcher = threading.Thread(target=watch_cancellation, name="VICE-BYOK-Cancel", daemon=True)
        watcher.start()
    headers = {
        "Host": provider.host,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": "Bearer " + api_key,
        "User-Agent": "VICE-AI-BYOK/1",
        "Connection": "close",
    }
    try:
        if cancel_event is not None and cancel_event.is_set():
            raise ProviderTransportError("Cloud request cancelled before transmission.")
        connection.request("POST", provider.path, body=body, headers=headers)
        response = connection.getresponse()
        if response.status in {301, 302, 303, 307, 308}:
            raise ProviderTransportError("The provider attempted a redirect; it was blocked.")
        if 200 <= response.status < 300:
            content_type = (response.getheader("Content-Type") or "").split(";", 1)[0].strip().casefold()
            content_encoding = (response.getheader("Content-Encoding") or "identity").strip().casefold()
            if content_type != "application/json" or content_encoding not in {"", "identity"}:
                raise ProviderTransportError("The provider returned an unsupported response format; it was blocked.")
        length = response.getheader("Content-Length")
        if length:
            try:
                if int(length) < 0 or int(length) > MAX_RESPONSE_BYTES:
                    raise ProviderTransportError("Provider response exceeded the allowed size.")
            except ValueError:
                raise ProviderTransportError("Provider response length was invalid.") from None
        payload = response.read(MAX_RESPONSE_BYTES + 1)
        if len(payload) > MAX_RESPONSE_BYTES:
            raise ProviderTransportError("Provider response exceeded the allowed size.")
        request_id = response.getheader("x-request-id") or response.getheader("openai-request-id") or ""
        if not re.fullmatch(r"req_[A-Za-z0-9_-]{1,120}", request_id):
            request_id = ""
        return response.status, payload, request_id
    except ProviderTransportError:
        raise
    except (OSError, ssl.SSLError, http.client.HTTPException, TimeoutError):
        raise ProviderTransportError("The provider connection failed or timed out. Billing outcome may be unknown; VICE did not retry.") from None
    finally:
        watcher_stop.set()
        connection.close()
        if watcher is not None:
            watcher.join(timeout=0.2)
