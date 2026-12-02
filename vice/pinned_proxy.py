"""Loopback HTTP proxy that pins browser connections to validated public IPs.

Chromium's own DNS resolution is not trusted for destination enforcement. HTTP
requests and HTTPS CONNECT tunnels are resolved here, checked as a complete
DNS answer set, and connected to a numeric address so a later DNS answer cannot
change the socket destination.
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import select
import socket
import threading
from urllib.parse import urlsplit

from .safe_http import UnsafePublicURL, validate_public_url

CONNECT_TIMEOUT_SECONDS = 12
SOCKET_IDLE_TIMEOUT_SECONDS = 120
_ALLOWED_METHODS = {"GET", "HEAD", "OPTIONS"}
_HOP_BY_HOP = {
    "connection", "proxy-connection", "proxy-authorization",
    "proxy-authenticate", "keep-alive", "te", "trailer",
    "transfer-encoding", "upgrade", "expect",
}


class PinnedHTTPProxy:
    """Small loopback-only HTTP/CONNECT proxy with connection-time DNS pinning."""

    def __init__(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, _format, *_args):
                return

            def _target(self, url):
                return validate_public_url(url)

            def _open_pinned(self, host, port, addresses):
                last_error = None
                for address in addresses:
                    try:
                        connection = socket.create_connection(
                            (address, port), timeout=CONNECT_TIMEOUT_SECONDS
                        )
                        connection.settimeout(SOCKET_IDLE_TIMEOUT_SECONDS)
                        return connection
                    except OSError as exc:
                        last_error = exc
                raise ConnectionError("No validated public address accepted a connection.") from last_error

            def _relay(self, upstream):
                client = self.connection
                client.settimeout(SOCKET_IDLE_TIMEOUT_SECONDS)
                upstream.settimeout(SOCKET_IDLE_TIMEOUT_SECONDS)
                sockets = (client, upstream)
                try:
                    while True:
                        readable, _, exceptional = select.select(
                            sockets, (), sockets, SOCKET_IDLE_TIMEOUT_SECONDS
                        )
                        if exceptional or not readable:
                            return
                        for source in readable:
                            data = source.recv(65536)
                            if not data:
                                return
                            destination = upstream if source is client else client
                            destination.sendall(data)
                except (OSError, TimeoutError):
                    return
                finally:
                    try:
                        upstream.close()
                    except OSError:
                        pass

            def _send_proxy_error(self, code, message):
                self.close_connection = True
                try:
                    self.send_error(code, message)
                except (BrokenPipeError, ConnectionError, OSError):
                    pass

            def do_CONNECT(self):
                upstream = None
                try:
                    authority = self.path.strip()
                    if not authority or len(authority) > 260 or "@" in authority or "/" in authority or "\\" in authority:
                        raise UnsafePublicURL("Invalid CONNECT authority.")
                    parsed_authority = urlsplit("https://" + authority + "/")
                    if (
                        parsed_authority.netloc != authority
                        or parsed_authority.path != "/"
                        or parsed_authority.query
                        or parsed_authority.fragment
                    ):
                        raise UnsafePublicURL("Invalid CONNECT authority.")
                    safe, host, port, addresses = self._target("https://" + authority + "/")
                    if port != 443:
                        raise UnsafePublicURL("Only public HTTPS CONNECT on port 443 is allowed.")
                    upstream = self._open_pinned(host, port, addresses)
                    self.send_response(200, "Connection Established")
                    self.end_headers()
                    self.wfile.flush()
                    self.close_connection = True
                    self._relay(upstream)
                except UnsafePublicURL as exc:
                    if upstream:
                        upstream.close()
                    self._send_proxy_error(403, str(exc))
                except (OSError, ConnectionError, ValueError) as exc:
                    if upstream:
                        upstream.close()
                    self._send_proxy_error(502, type(exc).__name__)

            def _reject_method(self):
                self._send_proxy_error(405, "HTTP method is not allowed by VICE.")

            def _forward_http(self):
                upstream = None
                try:
                    if self.command.upper() not in _ALLOWED_METHODS:
                        self._send_proxy_error(405, "HTTP method is not allowed by VICE.")
                        return
                    content_lengths = self.headers.get_all("Content-Length", [])
                    if (
                        len(content_lengths) > 1
                        or any(value.strip() not in {"", "0"} for value in content_lengths)
                        or self.headers.get_all("Transfer-Encoding")
                        or self.headers.get_all("Expect")
                    ):
                        self._send_proxy_error(400, "Request bodies and ambiguous framing are not allowed.")
                        return
                    safe, host, port, addresses = self._target(self.path)
                    parsed = urlsplit(safe)
                    upstream = self._open_pinned(host, port, addresses)
                    path = parsed.path or "/"
                    if parsed.query:
                        path += "?" + parsed.query
                    request = [f"{self.command.upper()} {path} {self.request_version}\r\n"]
                    connection_tokens = set()
                    for value in self.headers.get_all("Connection", []):
                        connection_tokens.update(
                            token.strip().lower() for token in value.split(",") if token.strip()
                        )
                    for name, value in self.headers.items():
                        lowered = name.lower()
                        if lowered in _HOP_BY_HOP or lowered == "host" or lowered in connection_tokens:
                            continue
                        if any(char in value for char in "\r\n\x00"):
                            raise ValueError("Invalid request header.")
                        request.append(f"{name}: {value}\r\n")
                    request.append(f"Host: {parsed.netloc}\r\n")
                    request.append("Connection: close\r\n\r\n")
                    upstream.sendall("".join(request).encode("iso-8859-1"))
                    self.close_connection = True
                    upstream.settimeout(SOCKET_IDLE_TIMEOUT_SECONDS)
                    self.connection.settimeout(SOCKET_IDLE_TIMEOUT_SECONDS)
                    while True:
                        chunk = upstream.recv(65536)
                        if not chunk:
                            break
                        self.connection.sendall(chunk)
                except UnsafePublicURL as exc:
                    self._send_proxy_error(403, str(exc))
                except (OSError, ConnectionError, ValueError) as exc:
                    self._send_proxy_error(502, type(exc).__name__)
                finally:
                    if upstream:
                        try:
                            upstream.close()
                        except OSError:
                            pass

            do_GET = _forward_http
            do_HEAD = _forward_http
            do_OPTIONS = _forward_http
            do_POST = _reject_method
            do_PUT = _reject_method
            do_PATCH = _reject_method
            do_DELETE = _reject_method
            do_TRACE = _reject_method

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = None
        self._closed = False

    @property
    def proxy_url(self):
        host, port = self._server.server_address
        return f"http://{host}:{port}"

    def start(self):
        if self._closed:
            raise RuntimeError("Pinned browser proxy has already been stopped.")
        if self._thread is None:
            self._thread = threading.Thread(
                target=self._server.serve_forever,
                kwargs={"poll_interval": 0.25},
                name="VICE-pinned-browser-proxy",
                daemon=True,
            )
            self._thread.start()
        return self.proxy_url

    def stop(self):
        if self._closed:
            return
        if self._thread is not None:
            self._server.shutdown()
            self._thread.join(timeout=3)
            self._thread = None
        self._server.server_close()
        self._closed = True
