"""Direct public-Internet HTTP GET with DNS pinning and redirect revalidation.

No environment proxies are used. Every redirect is re-resolved and every
resolved address must be globally routable before a socket is opened.
"""
from __future__ import annotations

import http.client
import ipaddress
import socket
import ssl
from urllib.parse import urljoin, urlsplit, urlunsplit

MAX_REDIRECTS = 5
TIMEOUT = 12
USER_AGENT = "ViceLocal/0.1"


class UnsafePublicURL(ValueError):
    pass


def resolve_public_addresses(host: str, port: int):
    if not host or "%" in host:
        raise UnsafePublicURL("Invalid hostname or scoped IP address.")
    try:
        literal = ipaddress.ip_address(host)
        addresses = [str(literal)]
    except ValueError:
        try:
            records = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise UnsafePublicURL(f"Could not resolve host: {host}") from exc
        addresses = list(dict.fromkeys(record[4][0] for record in records))
    if not addresses:
        raise UnsafePublicURL("Hostname did not resolve to an address.")
    parsed = []
    for address in addresses:
        try:
            item = ipaddress.ip_address(address.split("%", 1)[0])
        except ValueError as exc:
            raise UnsafePublicURL("DNS returned an invalid IP address.") from exc
        if not item.is_global or item.is_multicast or item.is_unspecified or item.is_reserved:
            raise UnsafePublicURL("Private, loopback, link-local, reserved and non-public IPs are blocked.")
        parsed.append(str(item))
    return parsed


def validate_public_url(url: str):
    if not isinstance(url, str) or not url or len(url) > 2048:
        raise UnsafePublicURL("URL is missing or too long.")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in url) or "\\" in url:
        raise UnsafePublicURL("URL contains control characters or a backslash.")
    try:
        parsed = urlsplit(url.strip())
        port = parsed.port
    except ValueError as exc:
        raise UnsafePublicURL("URL contains an invalid port or authority.") from exc
    scheme = parsed.scheme.lower()
    if scheme not in {"http", "https"} or not parsed.hostname:
        raise UnsafePublicURL("Only absolute HTTP/HTTPS URLs are supported.")
    if parsed.username or parsed.password:
        raise UnsafePublicURL("URLs containing embedded credentials are not allowed.")
    expected_port = 443 if scheme == "https" else 80
    if port is not None and port != expected_port:
        raise UnsafePublicURL("Only the default port for the selected HTTP/HTTPS scheme is supported.")
    host = parsed.hostname.rstrip(".").lower()
    if not host or host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
        raise UnsafePublicURL("Local network hostnames are not allowed.")
    effective_port = port or (443 if scheme == "https" else 80)
    addresses = resolve_public_addresses(host, effective_port)
    # Canonical host, retain brackets around IPv6 literals.
    netloc_host = f"[{host}]" if ":" in host else host
    netloc = netloc_host
    if port is not None:
        netloc += f":{port}"
    safe = urlunsplit((scheme, netloc, parsed.path or "/", parsed.query, ""))
    return safe, host, effective_port, addresses


def _request_one(url, host, port, ip, timeout, max_bytes):
    parsed = urlsplit(url)
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query
    headers = {
        "Host": parsed.netloc,
        "User-Agent": USER_AGENT,
        "Accept": "*/*",
        "Connection": "close",
    }
    if parsed.scheme == "https":
        connection = _PinnedHTTPSConnection(host, port, ip, timeout=timeout)
    else:
        connection = _PinnedHTTPConnection(host, port, ip, timeout=timeout)
    try:
        connection.request("GET", path, headers=headers)
        response = connection.getresponse()
        length = response.getheader("Content-Length")
        if length:
            try:
                if int(length) > max_bytes:
                    raise ValueError("Response exceeds the configured download size limit.")
            except ValueError as exc:
                if "configured" in str(exc):
                    raise
                raise ValueError("Server returned an invalid Content-Length.") from exc
        body = response.read(max_bytes + 1)
        if len(body) > max_bytes:
            raise ValueError("Response exceeds the configured download size limit.")
        return response.status, response.headers, body
    finally:
        connection.close()


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host, port, ip, timeout):
        super().__init__(host, port, timeout=timeout)
        self._pinned_ip = ip

    def connect(self):
        self.sock = socket.create_connection((self._pinned_ip, self.port), self.timeout)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, port, ip, timeout):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._pinned_ip = ip

    def connect(self):
        raw = socket.create_connection((self._pinned_ip, self.port), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def safe_http_get(url: str, max_bytes=2_000_000, timeout=TIMEOUT, accepted_types=None):
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or not 1 <= max_bytes <= 100 * 1024 * 1024:
        raise ValueError("Response size limit must be between 1 byte and 100 MB.")
    current = url
    for redirect_count in range(MAX_REDIRECTS + 1):
        safe, host, port, addresses = validate_public_url(current)
        parsed = urlsplit(safe)
        last_error = None
        result = None
        for ip in addresses:
            try:
                result = _request_one(safe, host, port, ip, max(1, min(float(timeout), 30)), max_bytes)
                break
            except (OSError, ssl.SSLError, http.client.HTTPException) as exc:
                last_error = exc
        if result is None:
            raise ConnectionError(f"Could not connect to the validated public host: {type(last_error).__name__ if last_error else 'unknown error'}")
        status, headers, body = result
        if status in {301, 302, 303, 307, 308}:
            location = headers.get("Location")
            if not location:
                raise ValueError("Redirect response did not include a Location header.")
            if redirect_count >= MAX_REDIRECTS:
                raise UnsafePublicURL("Too many redirects.")
            next_url = urljoin(safe, location)
            next_safe, _, _, _ = validate_public_url(next_url)
            if parsed.scheme == "https" and urlsplit(next_safe).scheme != "https":
                raise UnsafePublicURL("HTTPS-to-HTTP redirect downgrade is blocked.")
            current = next_safe
            continue
        if status < 200 or status >= 300:
            raise ValueError(f"Public server returned HTTP status {status}.")
        content_type = headers.get_content_type().lower()
        if accepted_types is not None and content_type not in accepted_types:
            raise ValueError(f"Unsupported response content type: {content_type}")
        return {
            "url": safe,
            "status": status,
            "headers": headers,
            "content_type": content_type,
            "charset": headers.get_content_charset() or "utf-8",
            "body": body,
        }
    raise UnsafePublicURL("Redirect processing did not complete.")
