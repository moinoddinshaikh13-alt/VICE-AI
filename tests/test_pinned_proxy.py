import os
import socket
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from vice.pinned_proxy import PinnedHTTPProxy, UnsafePublicURL
from vice.browser_automation import BrowserAutomation


def read_until(sock, marker, limit=8192):
    data = bytearray()
    while marker not in data and len(data) < limit:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data.extend(chunk)
    return bytes(data)


def recv_exact(sock, size):
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            break
        data.extend(chunk)
    return bytes(data)


class PinnedHTTPProxyTests(unittest.TestCase):
    def setUp(self):
        self.proxy = PinnedHTTPProxy()
        self.proxy_url = self.proxy.start()
        self.host, port = self.proxy._server.server_address
        self.port = port

    def tearDown(self):
        self.proxy.stop()

    def _client(self):
        client = socket.create_connection((self.host, self.port), timeout=3)
        client.settimeout(3)
        return client

    def test_http_request_uses_validated_numeric_address(self):
        upstream, upstream_peer = socket.socketpair()
        client = self._client()
        self.addCleanup(client.close)
        self.addCleanup(upstream_peer.close)
        with patch(
            "vice.pinned_proxy.validate_public_url",
            return_value=("http://example.test/docs?q=1", "example.test", 80, ["93.184.216.34"]),
        ), patch("vice.pinned_proxy.socket.create_connection", return_value=upstream) as connect:
            client.sendall(
                b"GET http://example.test/docs?q=1 HTTP/1.1\r\n"
                b"Host: attacker.invalid\r\nConnection: keep-alive\r\n\r\n"
            )
            forwarded = read_until(upstream_peer, b"\r\n\r\n")
            self.assertIn(b"GET /docs?q=1 HTTP/1.1", forwarded)
            self.assertIn(b"Host: example.test", forwarded)
            self.assertNotIn(b"attacker.invalid", forwarded)
            connect.assert_called_once_with(("93.184.216.34", 80), timeout=12)
            upstream_peer.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok")
            upstream_peer.shutdown(socket.SHUT_WR)
            response = read_until(client, b"ok")
            self.assertIn(b"200 OK", response)
            self.assertTrue(response.endswith(b"ok"))

    def test_https_connect_pins_numeric_address_and_relays_tunnel(self):
        upstream, upstream_peer = socket.socketpair()
        client = self._client()
        self.addCleanup(client.close)
        self.addCleanup(upstream_peer.close)
        with patch(
            "vice.pinned_proxy.validate_public_url",
            return_value=("https://example.test/", "example.test", 443, ["93.184.216.34"]),
        ), patch("vice.pinned_proxy.socket.create_connection", return_value=upstream) as connect:
            client.sendall(b"CONNECT example.test:443 HTTP/1.1\r\nHost: example.test:443\r\n\r\n")
            response = read_until(client, b"\r\n\r\n")
            self.assertIn(b"200 Connection Established", response)
            connect.assert_called_once_with(("93.184.216.34", 443), timeout=12)
            client.sendall(b"client-tls-data")
            self.assertEqual(recv_exact(upstream_peer, len(b"client-tls-data")), b"client-tls-data")
            upstream_peer.sendall(b"server-tls-data")
            self.assertEqual(recv_exact(client, len(b"server-tls-data")), b"server-tls-data")

    def test_private_destination_is_rejected_before_socket_connect(self):
        client = self._client()
        self.addCleanup(client.close)
        with patch(
            "vice.pinned_proxy.validate_public_url",
            side_effect=UnsafePublicURL("private address blocked"),
        ), patch("vice.pinned_proxy.socket.create_connection") as connect:
            client.sendall(b"CONNECT 127.0.0.1:443 HTTP/1.1\r\nHost: 127.0.0.1:443\r\n\r\n")
            response = read_until(client, b"\r\n\r\n")
            self.assertIn(b"403", response)
            connect.assert_not_called()

    def test_proxy_rejects_mutating_http_methods(self):
        client = self._client()
        self.addCleanup(client.close)
        with patch("vice.pinned_proxy.validate_public_url") as validate:
            client.sendall(b"POST http://example.test/ HTTP/1.1\r\nHost: example.test\r\n\r\n")
            response = read_until(client, b"\r\n\r\n")
            self.assertIn(b"405", response)
            validate.assert_not_called()


    def test_proxy_rejects_ambiguous_request_framing(self):
        client = self._client()
        self.addCleanup(client.close)
        with patch("vice.pinned_proxy.validate_public_url") as validate:
            client.sendall(
                b"GET http://example.test/ HTTP/1.1\r\n"
                b"Host: example.test\r\n"
                b"Content-Length: 0\r\nContent-Length: 4\r\n\r\n"
            )
            response = read_until(client, b"\r\n\r\n")
            self.assertIn(b"400", response)
            validate.assert_not_called()


class _FakePage:
    def is_closed(self):
        return False

    def set_default_timeout(self, _timeout):
        pass

    def on(self, *_args):
        pass


class _FakeContext:
    def __init__(self):
        self.pages = []
        self.page = _FakePage()
        self.events = []
        self.websocket_routes = []

    def new_page(self):
        self.events.append("new_page")
        self.pages.append(self.page)
        return self.page

    def route_web_socket(self, *args):
        self.events.append("route_web_socket")
        self.websocket_routes.append(args)

    def route(self, *_args):
        pass

    def add_init_script(self, *_args):
        pass

    def close(self):
        pass


class _FakeBrowser:
    def __init__(self):
        self.context = _FakeContext()

    def new_context(self, **_kwargs):
        return self.context

    def close(self):
        pass


class _FakeChromium:
    def __init__(self):
        self.launch_kwargs = None
        self.browser = _FakeBrowser()

    def launch(self, **kwargs):
        self.launch_kwargs = kwargs
        return self.browser


class BrowserProxyIntegrationTests(unittest.TestCase):
    def test_playwright_is_launched_with_pinned_loopback_proxy(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"LOCALAPPDATA": temp}):
            automation = BrowserAutomation()
            chromium = _FakeChromium()
            automation._playwright = SimpleNamespace(chromium=chromium)
            try:
                automation._ensure_browser()
                self.assertTrue(chromium.launch_kwargs["proxy"]["server"].startswith("http://127.0.0.1:"))
                self.assertEqual(chromium.launch_kwargs["proxy"]["bypass"], "")
                self.assertIn("--disable-quic", chromium.launch_kwargs["args"])
                self.assertIn(
                    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
                    chromium.launch_kwargs["args"],
                )
                self.assertEqual(len(automation._context.websocket_routes), 1)
                pattern, handler = automation._context.websocket_routes[0]
                self.assertEqual(pattern, "**/*")
                self.assertEqual(handler, automation._block_websocket)
                self.assertLess(
                    automation._context.events.index("route_web_socket"),
                    automation._context.events.index("new_page"),
                )
            finally:
                automation.close()


if __name__ == "__main__":
    unittest.main()
