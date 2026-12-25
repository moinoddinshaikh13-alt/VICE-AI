"""Local authenticated bridge between VICE and its opted-in browser extension.

The extension runs inside the user's real Chrome/Edge profile and uses browser
APIs to operate tabs. VICE never reads browser profile files or saved passwords.
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import Empty, Queue
from threading import Event, RLock, Thread
from time import monotonic
from urllib.parse import urlparse
import json
import os
import re
import secrets
import tempfile
import uuid


MAX_MESSAGE_BYTES = 1_000_000
DEFAULT_PORT = 47831


class _ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def _vice_data_dir() -> Path:
    root = os.environ.get("LOCALAPPDATA")
    return (Path(root) / "ViceAI") if root else (Path.home() / ".vice-ai")


class BrowserBridgeServer:
    """Authenticated loopback command queue for the VICE browser extension."""

    def __init__(self, *, host="127.0.0.1", port=DEFAULT_PORT, token=None):
        self.host = host
        self.port = int(port)
        self._token_path = _vice_data_dir() / "browser_bridge.token"
        self._token = str(token or self._load_or_create_token())
        self._commands = Queue()
        self._pending = {}
        self._lock = RLock()
        self._last_heartbeat = 0.0
        self._active_client_id = ""
        self._active_browser = ""
        self._server = None
        self._thread = None
        self._stopped = Event()

    def _load_or_create_token(self):
        self._token_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if self._token_path.is_symlink():
                self._token_path.unlink()
            token = self._token_path.read_text(encoding="ascii").strip()
            if len(token) >= 48:
                return token
        except OSError:
            pass
        token = secrets.token_urlsafe(48)
        fd, temporary_name = tempfile.mkstemp(
            prefix=".browser-bridge-", suffix=".tmp",
            dir=str(self._token_path.parent),
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(fd, "w", encoding="ascii") as stream:
                stream.write(token)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.chmod(temporary, 0o600)
            except OSError:
                pass
            os.replace(temporary, self._token_path)
            try:
                os.chmod(self._token_path, 0o600)
            except OSError:
                pass
        except BaseException:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
            raise
        return token

    @property
    def token(self):
        """Return the one-time setup secret for the explicitly installed extension."""
        return self._token

    def start(self):
        if self._server is not None:
            return self
        bridge = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_args):
                return

            def _cors(self):
                origin = self.headers.get("Origin", "")
                if origin.startswith("chrome-extension://") and len(origin) < 256:
                    self.send_header("Access-Control-Allow-Origin", origin)
                    self.send_header("Vary", "Origin")
                    self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, X-VICE-Client, X-VICE-Browser")
                    if self.headers.get("Access-Control-Request-Private-Network", "").lower() == "true":
                        self.send_header("Access-Control-Allow-Private-Network", "true")
                    self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                    self.send_header("Access-Control-Max-Age", "600")

            def _send(self, status, payload):
                raw = b"" if status == 204 else json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self._cors()
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                if raw:
                    self.wfile.write(raw)

            def _authorized(self):
                supplied = self.headers.get("Authorization", "")
                return secrets.compare_digest(supplied, "Bearer " + bridge._token)

            def do_OPTIONS(self):
                self.send_response(204)
                self._cors()
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_GET(self):
                if not self._authorized():
                    self._send(401, {"error": "unauthorized"})
                    return
                if not bridge._is_active_client(self.headers):
                    self._send(409, {"error": "another browser profile is already connected to VICE"})
                    return
                path = urlparse(self.path).path
                if path == "/v1/status":
                    self._send(200, bridge.status())
                    return
                if path != "/v1/next":
                    self._send(404, {"error": "not_found"})
                    return
                while True:
                    try:
                        command = bridge._commands.get(timeout=5)
                    except Empty:
                        self._send(204, {})
                        return
                    if command is None:
                        self._send(503, {"error": "stopped"})
                        return
                    if bridge._is_pending(command.get("id")):
                        self._send(200, command)
                        return

            def do_POST(self):
                if not self._authorized():
                    self._send(401, {"error": "unauthorized"})
                    return
                path = urlparse(self.path).path
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    size = MAX_MESSAGE_BYTES + 1
                if size < 0 or size > MAX_MESSAGE_BYTES:
                    self._send(413, {"error": "message_too_large"})
                    return
                try:
                    body = json.loads(self.rfile.read(size).decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    self._send(400, {"error": "invalid_json"})
                    return
                if path == "/v1/heartbeat":
                    accepted = bridge._register_client(self.headers)
                    self._send(200 if accepted else 409, {"ok": accepted})
                elif not bridge._is_active_client(self.headers):
                    self._send(409, {"error": "another browser profile is already connected to VICE"})
                elif path == "/v1/claim":
                    claimed = bridge._claim_command(body)
                    self._send(200 if claimed else 404, {"claimed": claimed})
                elif path == "/v1/result":
                    accepted = bridge._deliver_result(body)
                    self._send(200 if accepted else 404, {"accepted": accepted})
                else:
                    self._send(404, {"error": "not_found"})

        self._server = _ReusableThreadingHTTPServer((self.host, self.port), Handler)
        self.port = int(self._server.server_address[1])
        self._server.daemon_threads = True
        self._thread = Thread(target=self._server.serve_forever, name="VICEBrowserBridge", daemon=True)
        self._thread.start()
        return self

    def _client_values(self, headers):
        client_id = str(headers.get("X-VICE-Client", "")).strip()
        browser = str(headers.get("X-VICE-Browser", "")).strip()[:24]
        if not re.fullmatch(r"[a-f0-9-]{32,36}", client_id):
            return "", ""
        if browser not in {"Chrome", "Edge", "Chromium"}:
            browser = "Browser"
        return client_id, browser

    def _register_client(self, headers):
        client_id, browser = self._client_values(headers)
        if not client_id:
            return False
        now = monotonic()
        with self._lock:
            connected = bool(self._last_heartbeat and now - self._last_heartbeat < 45)
            if connected and self._active_client_id != client_id:
                return False
            self._active_client_id = client_id
            self._active_browser = browser
            self._last_heartbeat = now
            return True

    def _is_active_client(self, headers):
        client_id, _browser = self._client_values(headers)
        if not client_id:
            return False
        with self._lock:
            return bool(
                client_id == self._active_client_id
                and self._last_heartbeat
                and monotonic() - self._last_heartbeat < 45
            )

    def status(self):
        with self._lock:
            connected = bool(self._last_heartbeat and monotonic() - self._last_heartbeat < 45)
            browser = self._active_browser if connected else ""
        return {"connected": connected, "browser": browser, "port": self.port}

    def _is_pending(self, request_id):
        with self._lock:
            return str(request_id or "") in self._pending

    def _claim_command(self, payload):
        if not isinstance(payload, dict):
            return False
        request_id = str(payload.get("id") or "")
        with self._lock:
            pending = self._pending.get(request_id)
            if pending is None or pending["event"].is_set() or pending.get("claimed"):
                return False
            pending["claimed"] = True
            return True

    def _deliver_result(self, payload):
        if not isinstance(payload, dict):
            return False
        request_id = str(payload.get("id") or "")
        with self._lock:
            pending = self._pending.get(request_id)
            if pending is None or pending["event"].is_set():
                return False
            pending["result"] = payload.get("result")
            pending["event"].set()
            return True

    def execute(self, operation, *, timeout=20, cancel_event=None, **params):
        if self._server is None or self._stopped.is_set():
            raise RuntimeError("VICE's browser bridge is not running.")
        if cancel_event is not None and cancel_event.is_set():
            raise PermissionError("Browser action cancelled by VICE Emergency Stop.")
        request_id = str(uuid.uuid4())
        pending = {"event": Event(), "result": None, "claimed": False}
        with self._lock:
            if len(self._pending) >= 64:
                raise RuntimeError("Too many browser actions are waiting for the extension.")
            self._pending[request_id] = pending
        self._commands.put({"id": request_id, "operation": str(operation), "params": params})
        deadline = monotonic() + max(0.1, float(timeout))
        try:
            while monotonic() < deadline:
                if cancel_event is not None and cancel_event.is_set():
                    raise PermissionError("Browser action cancelled by VICE Emergency Stop.")
                if pending["event"].wait(0.1):
                    result = pending["result"]
                    if not isinstance(result, dict):
                        raise RuntimeError("Browser extension returned an invalid result.")
                    if result.get("error"):
                        raise RuntimeError(str(result["error"])[:500])
                    return result
            raise TimeoutError("VICE did not receive a response from the connected browser extension.")
        finally:
            with self._lock:
                self._pending.pop(request_id, None)

    def shutdown(self):
        self._stopped.set()
        if self._server is not None:
            try:
                self._commands.put_nowait(None)
            except Exception:
                pass
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=2)
        self._thread = None
        with self._lock:
            for pending in self._pending.values():
                pending["result"] = {"error": "VICE browser bridge shut down."}
                pending["event"].set()
            self._pending.clear()
