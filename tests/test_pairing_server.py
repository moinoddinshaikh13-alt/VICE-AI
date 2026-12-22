import base64
import http.client
import io
import json
import secrets
import hashlib
import time
import ssl
import tempfile
import threading
import socket
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from http.server import ThreadingHTTPServer

from vice import database
from vice.pairing import request_signature, token_hash
from vice.pairing_server import (
    VicePairingServer, BoundedThreadingHTTPServer, ChatSessionLimitError,
    CHAT_SESSION_IDLE_TTL_SECONDS, MAX_CHAT_SESSIONS,
    MAX_GENERAL_REQUESTS_PER_MINUTE, MAX_ACTION_REQUESTS_PER_MINUTE,
    MAX_UPLOADS_PER_HOUR, UploadStorageQuotaExceeded,
    MalformedRequestBody, RequestBodyTooLarge,
)
from vice.tls import ensure_certificate
from vice.step_up_auth import step_up_message

class PairingServerIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch("vice.database.database_path", return_value=Path(self.temp.name) / "pairing.db")
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.temp.cleanup)
        database.initialize()

        self.step_up_private_keys = {}
        self.owner = VicePairingServer("127.0.0.1", 0, upload_dir=Path(self.temp.name) / "uploads")
        self.code = self.owner.manager.create_pairing_code()
        self.owner.pair_code = self.code
        cert, key, self.fingerprint = ensure_certificate(
            Path(self.temp.name) / "server.pem",
            Path(self.temp.name) / "server-key.pem",
            "127.0.0.1"
        )
        self.server = BoundedThreadingHTTPServer(("127.0.0.1", 0), self.owner._handler())
        # Production workers are daemonized; tests must wait for each request
        # handler to finish before deleting its SQLite database on Windows.
        self.server.daemon_threads = False
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(str(cert), str(key))
        self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.server.server_address[1]
        self.addCleanup(self.stop_server)

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        ctx = ssl._create_unverified_context()
        conn = http.client.HTTPSConnection("127.0.0.1", self.port, context=ctx, timeout=15)
        payload = (json.dumps(body).encode() if isinstance(body, (dict, list)) else body) if body is not None else None
        conn.request(method, path, body=payload, headers=headers or {})
        response = conn.getresponse()
        raw = response.read()
        status = response.status
        conn.close()
        return status, json.loads(raw.decode())

    def test_shutdown_cancels_pending_phone_actions(self):
        proposal = self.owner.broker.propose_open("notepad", ["notepad.exe"])
        self.owner.pending_actions[proposal.action_id] = {
            "device_id": "paired-device",
            "expires_at": time.monotonic() + 60,
        }
        self.assertEqual(len(self.owner.broker._pending), 1)
        cancelled = self.owner._cancel_pending_actions()
        self.assertEqual(cancelled, 1)
        self.assertEqual(self.owner.pending_actions, {})
        self.assertEqual(self.owner.broker._pending, {})
        self.assertTrue(self.owner.broker.emergency_stopped)

    def test_phone_chat_is_isolated_from_desktop_and_other_paired_devices(self):
        first_id, first_token = self.pair_device()
        second_code = self.owner.manager.create_pairing_code()
        self.owner.pair_code = second_code
        second_body, second_private = self.pair_payload(second_code, "Second phone")
        status, second = self.request("POST", "/v1/pair", second_body, {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        second_id, second_token = second["device_id"], second["token"]
        self.step_up_private_keys[second_id] = second_private

        desktop_conversation = database.create_conversation("Desktop chat")
        database.add_message("user", "desktop-only context", desktop_conversation)
        before = database.recent_messages(10, desktop_conversation)

        class FakeClient:
            def __init__(self, *_args):
                self.model = "local"
            def chat(self, messages, _system):
                return " | ".join(item["content"] for item in messages)

        config = {
            "ollama_base_url": "http://127.0.0.1:11434",
            "model": "local",
            "system_prompt": "test",
            "request_timeout_seconds": 10,
            "semantic_memory_enabled": False,
        }

        def send_chat(device_id, token, message):
            body = json.dumps({"message": message}).encode()
            headers = self.auth_headers("POST", "/v1/chat", body, device_id, token,
                                        {"Content-Type": "application/json"})
            return self.request("POST", "/v1/chat", body, headers)

        from types import SimpleNamespace
        clock_values = iter([10.0, 10.0, 12.0, 12.0, 14.0, 14.0])
        fake_clock = SimpleNamespace(monotonic=lambda: next(clock_values))
        with patch("vice.pairing_server.load_config", return_value=config), \
             patch("vice.pairing_server.OllamaClient", FakeClient), \
             patch("vice.pairing_server.select_model_for_request", return_value="local"), \
             patch("vice.pairing_server.search_memories", return_value=[]), \
             patch("vice.pairing_server.time", fake_clock):
            status, first_reply = send_chat(first_id, first_token, "phone one secret context")
            self.assertEqual(status, 200)
            status, second_reply = send_chat(second_id, second_token, "phone two separate context")
            self.assertEqual(status, 200)
            status, followup = send_chat(first_id, first_token, "continue phone one")
            self.assertEqual(status, 200)

        self.assertNotIn("desktop-only context", first_reply["answer"])
        self.assertNotIn("phone one secret context", second_reply["answer"])
        self.assertIn("phone one secret context", followup["answer"])
        self.assertNotIn("phone two separate context", followup["answer"])
        self.assertEqual(database.recent_messages(10, desktop_conversation), before)
        self.assertEqual(len(self.owner.chat_sessions[first_id]), 4)
        self.assertEqual(len(self.owner.chat_sessions[second_id]), 2)

    def test_inflight_phone_chat_response_is_suppressed_after_unpair(self):
        device_id, token = self.pair_device()
        body = json.dumps({"message":"private in-flight phone message"}).encode()
        chat_headers = self.auth_headers(
            "POST", "/v1/chat", body, device_id, token,
            {"Content-Type":"application/json"},
        )
        entered = threading.Event()
        release = threading.Event()
        response = {}

        class BlockingClient:
            def __init__(self, *_args):
                self.model = "local"

            def chat(self, _messages, _system):
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("test did not release the in-flight chat")
                return "private in-flight answer"

        config = {
            "ollama_base_url":"http://127.0.0.1:11434",
            "model":"local",
            "system_prompt":"test",
            "request_timeout_seconds":10,
            "semantic_memory_enabled":False,
        }

        def send_chat():
            response["chat"] = self.request("POST", "/v1/chat", body, chat_headers)

        with patch("vice.pairing_server.load_config", return_value=config), \
             patch("vice.pairing_server.OllamaClient", BlockingClient), \
             patch("vice.pairing_server.select_model_for_request", return_value="local"), \
             patch("vice.pairing_server.search_memories", return_value=[]):
            chat_thread = threading.Thread(target=send_chat)
            chat_thread.start()
            try:
                self.assertTrue(entered.wait(3), "phone chat did not reach local inference")
                unpair_body = b"{}"
                unpair_headers = self.auth_headers(
                    "POST", "/v1/unpair", unpair_body, device_id, token,
                    {"Content-Type":"application/json"},
                )
                status, result = self.request(
                    "POST", "/v1/unpair", unpair_body, unpair_headers
                )
                self.assertEqual(status, 200)
                self.assertTrue(result["ok"])
            finally:
                release.set()
                chat_thread.join(timeout=5)

        self.assertFalse(chat_thread.is_alive())
        self.assertEqual(response["chat"][0], 401)
        self.assertNotIn(device_id, self.owner.chat_sessions)
        self.assertNotIn(device_id, self.owner.chat_session_locks)
        self.assertNotIn(device_id, self.owner.chat_session_last_used)

    def test_inactive_chat_sessions_expire_without_restarting_service(self):
        now = time.monotonic()
        active_lock = threading.Lock()
        active_lock.acquire()
        self.owner.chat_sessions = {"stale-device": [], "active-device": []}
        self.owner.chat_session_locks = {
            "stale-device": threading.Lock(),
            "active-device": active_lock,
        }
        self.owner.chat_session_last_used = {
            "stale-device": now - CHAT_SESSION_IDLE_TTL_SECONDS - 1,
            "active-device": now - CHAT_SESSION_IDLE_TTL_SECONDS - 1,
        }
        try:
            session, lock = self.owner._chat_session_for("new-device")
            self.assertEqual(session, [])
            self.assertFalse(lock.locked())
            self.assertNotIn("stale-device", self.owner.chat_sessions)
            self.assertIn("active-device", self.owner.chat_sessions)
            self.assertIn("new-device", self.owner.chat_sessions)
        finally:
            active_lock.release()

    def test_chat_session_limit_does_not_evict_recent_sessions(self):
        for index in range(MAX_CHAT_SESSIONS):
            self.owner._chat_session_for(f"recent-device-{index}")
        with self.assertRaises(ChatSessionLimitError):
            self.owner._chat_session_for("one-too-many")

    def _read_body_for_test(self, header_pairs, payload, limit=8):
        handler = object.__new__(self.owner._handler())
        headers = Message()
        for name, value in header_pairs:
            headers.add_header(name, value)
        handler.headers = headers
        handler.rfile = io.BytesIO(payload)
        return handler._read_body(limit)

    def test_request_body_parser_rejects_ambiguous_and_malformed_framing(self):
        self.assertEqual(
            self._read_body_for_test([("Content-Length", "3")], b"abc"),
            b"abc",
        )
        malformed = [
            ([("Content-Length", "abc")], b""),
            ([("Content-Length", "-1")], b""),
            ([("Content-Length", "+1")], b"x"),
            ([("Content-Length", "4")], b"abc"),
            ([("Content-Length", "1"), ("Content-Length", "1")], b"x"),
            ([("Transfer-Encoding", "chunked")], b"0\r\n\r\n"),
        ]
        for headers, body in malformed:
            with self.subTest(headers=headers):
                with self.assertRaises(MalformedRequestBody):
                    self._read_body_for_test(headers, body)
        with self.assertRaises(RequestBodyTooLarge):
            self._read_body_for_test([("Content-Length", "9")], b"x" * 9, limit=8)

    def test_pair_then_authenticated_ping_then_revoke(self):
        pair_body, pair_private = self.pair_payload(self.code, "Test Android")
        status, pair = self.request("POST", "/v1/pair", pair_body, {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(self.owner.pair_code, None)
        device_id, token = pair["device_id"], pair["token"]
        self.step_up_private_keys[device_id] = pair_private
        self.assertEqual(database.get_paired_device(device_id)["token_hash"], token_hash(token))
        self.assertTrue(database.get_paired_device(device_id)["step_up_public_key"])

        timestamp = int(__import__("time").time())
        nonce = secrets.token_urlsafe(24)
        signature = request_signature(token, "GET", "/v1/ping", timestamp, nonce, b"")
        headers = {
            "X-Vice-Device": device_id,
            "X-Vice-Token": token,
            "X-Vice-Timestamp": str(timestamp),
            "X-Vice-Nonce": nonce,
            "X-Vice-Signature": signature,
        }
        status, result = self.request("GET", "/v1/ping", headers=headers)
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])

        # Replaying the exact signed request must be rejected.
        status, _ = self.request("GET", "/v1/ping", headers=headers)
        self.assertEqual(status, 401)

        self.assertTrue(database.revoke_paired_device(device_id))
        timestamp = int(__import__("time").time())
        nonce = secrets.token_urlsafe(24)
        headers["X-Vice-Timestamp"] = str(timestamp)
        headers["X-Vice-Nonce"] = nonce
        headers["X-Vice-Signature"] = request_signature(token, "GET", "/v1/ping", timestamp, nonce, b"")
        status, _ = self.request("GET", "/v1/ping", headers=headers)
        self.assertEqual(status, 401)


    def auth_headers(self, method, path, body, device_id, token, extra=None):
        timestamp = int(time.time())
        nonce = secrets.token_urlsafe(24)
        signature = request_signature(token, method, path, timestamp, nonce, body)
        headers = {
            "X-Vice-Device": device_id,
            "X-Vice-Token": token,
            "X-Vice-Timestamp": str(timestamp),
            "X-Vice-Nonce": nonce,
            "X-Vice-Signature": signature,
        }
        if extra:
            headers.update(extra)
        return headers

    def pair_payload(self, code, device_name):
        private_key = ec.generate_private_key(ec.SECP256R1())
        public_key = private_key.public_key().public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        return {
            "code": code,
            "device_name": device_name,
            "step_up_public_key": base64.b64encode(public_key).decode("ascii"),
        }, private_key

    def approval_payload(self, device_id, proposal, private_key=None):
        key = private_key or self.step_up_private_keys[device_id]
        message = step_up_message(
            device_id, proposal["action_id"], proposal["fingerprint"],
            proposal["step_up_challenge"],
        )
        signature = key.sign(message, ec.ECDSA(hashes.SHA256()))
        return {
            "action_id": proposal["action_id"],
            "fingerprint": proposal["fingerprint"],
            "step_up_signature": base64.b64encode(signature).decode("ascii"),
        }

    def pair_device(self):
        body, private_key = self.pair_payload(self.code, "Test Android")
        status, pair = self.request("POST", "/v1/pair", body, {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.step_up_private_keys[pair["device_id"]] = private_key
        return pair["device_id"], pair["token"]

    def test_authenticated_unpair_revokes_token_and_cleans_device_state(self):
        device_id, token = self.pair_device()
        proposal = self.owner.broker.propose_open("notepad", ["notepad.exe"])
        self.owner.pending_actions[proposal.action_id] = {
            "device_id": device_id,
            "expires_at": time.monotonic() + 60,
        }
        self.owner.chat_sessions[device_id] = ["private phone context"]
        self.owner.chat_session_locks[device_id] = threading.Lock()
        self.owner.chat_session_last_used[device_id] = time.monotonic()
        self.owner.chat_last_request[device_id] = time.monotonic()
        self.assertTrue(self.owner._consume_request_rate_limit(device_id, "/v1/ping"))

        body = b"{}"
        headers = self.auth_headers(
            "POST", "/v1/unpair", body, device_id, token,
            {"Content-Type": "application/json"},
        )
        status, result = self.request("POST", "/v1/unpair", body, headers)
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])
        self.assertIn("revoked", result["message"].casefold())
        self.assertTrue(database.get_paired_device(device_id)["revoked_at"])
        self.assertNotIn(proposal.action_id, self.owner.pending_actions)
        self.assertNotIn(proposal.action_id, self.owner.broker._pending)
        self.assertNotIn(device_id, self.owner.chat_sessions)
        self.assertNotIn(device_id, self.owner.chat_session_locks)
        self.assertNotIn(device_id, self.owner.chat_session_last_used)
        self.assertNotIn(device_id, self.owner.chat_last_request)
        self.assertFalse(any(key[0] == device_id for key in self.owner.request_rate_windows))

        ping_headers = self.auth_headers("GET", "/v1/ping", b"", device_id, token)
        status, _ = self.request("GET", "/v1/ping", headers=ping_headers)
        self.assertEqual(status, 401)

    def test_unpair_database_failure_does_not_log_private_exception_details(self):
        device_id, token = self.pair_device()
        body = b"{}"
        headers = self.auth_headers(
            "POST", "/v1/unpair", body, device_id, token,
            {"Content-Type": "application/json"},
        )
        secret = "db-private-path-and-token"
        with patch(
            "vice.pairing_server.database.revoke_paired_device",
            side_effect=RuntimeError(secret),
        ), self.assertLogs("vice.pairing_server", level="WARNING") as captured:
            status, result = self.request("POST", "/v1/unpair", body, headers)
        self.assertEqual(status, 500)
        self.assertFalse(result["ok"])
        rendered = "\\n".join(captured.output)
        self.assertNotIn(secret, rendered)
        self.assertNotIn("Traceback", rendered)
        self.assertNotIn(secret, str(result))

    def test_unpair_waits_for_inflight_approval_before_reporting_revocation(self):
        device_id, token = self.pair_device()
        body = json.dumps({"operation":"open_app","app":"notepad"}).encode()
        propose_headers = self.auth_headers(
            "POST", "/v1/action/propose", body, device_id, token,
            {"Content-Type":"application/json"},
        )
        with patch("vice.pairing_server.discover_applications", return_value={"notepad":["notepad.exe"]}):
            status, proposal = self.request("POST", "/v1/action/propose", body, propose_headers)
        self.assertEqual(status, 200)
        approve_body = json.dumps(self.approval_payload(device_id, proposal)).encode()
        approve_headers = self.auth_headers(
            "POST", "/v1/action/approve", approve_body, device_id, token,
            {"Content-Type":"application/json"},
        )
        unpair_body = b"{}"
        unpair_headers = self.auth_headers(
            "POST", "/v1/unpair", unpair_body, device_id, token,
            {"Content-Type":"application/json"},
        )
        entered = threading.Event()
        release = threading.Event()
        responses = {}

        def slow_execute(_proposal, cancel_event=None):
            self.assertIsNotNone(cancel_event)
            self.assertFalse(cancel_event.is_set())
            entered.set()
            if not release.wait(5):
                raise TimeoutError("test did not release the approved action")
            return "Launch verified"

        def approve():
            responses["approve"] = self.request(
                "POST", "/v1/action/approve", approve_body, approve_headers
            )

        def unpair():
            responses["unpair"] = self.request(
                "POST", "/v1/unpair", unpair_body, unpair_headers
            )

        with patch("vice.pairing_server.execute_approved", side_effect=slow_execute):
            approve_thread = threading.Thread(target=approve)
            approve_thread.start()
            self.assertTrue(entered.wait(3), "approval did not reach the executor")
            unpair_thread = threading.Thread(target=unpair)
            unpair_thread.start()
            time.sleep(0.1)
            self.assertTrue(
                unpair_thread.is_alive(),
                "unpair must wait until the already-started approved action finishes",
            )
            release.set()
            approve_thread.join(timeout=5)
            unpair_thread.join(timeout=5)

        self.assertFalse(approve_thread.is_alive())
        self.assertFalse(unpair_thread.is_alive())
        self.assertEqual(responses["approve"][0], 200)
        self.assertEqual(responses["unpair"][0], 200)
        self.assertTrue(database.get_paired_device(device_id)["revoked_at"])
        self.assertNotIn(proposal["action_id"], self.owner.pending_actions)
        self.assertNotIn(proposal["action_id"], self.owner.broker._pending)

    def test_authenticated_request_rate_limits_are_per_device_and_route_class(self):
        device_a = "paired-device-a"
        device_b = "paired-device-b"
        for _ in range(MAX_GENERAL_REQUESTS_PER_MINUTE):
            self.assertTrue(self.owner._consume_request_rate_limit(device_a, "/v1/ping"))
        self.assertFalse(self.owner._consume_request_rate_limit(device_a, "/v1/ping"))
        self.assertTrue(self.owner._consume_request_rate_limit(device_b, "/v1/ping"))

        for _ in range(MAX_ACTION_REQUESTS_PER_MINUTE):
            self.assertTrue(self.owner._consume_request_rate_limit(device_a, "/v1/action/propose"))
        self.assertFalse(self.owner._consume_request_rate_limit(device_a, "/v1/action/approve"))

        for _ in range(MAX_UPLOADS_PER_HOUR):
            self.assertTrue(self.owner._consume_request_rate_limit(device_a, "/v1/transfers/upload"))
        self.assertFalse(self.owner._consume_request_rate_limit(device_a, "/v1/transfers/upload"))

    def test_upload_storage_quota_preserves_existing_files_and_never_overwrites(self):
        folder = self.owner.upload_dir
        folder.mkdir(parents=True, exist_ok=True)
        existing = folder / "existing-transfer.bin"
        existing.write_bytes(b"123456")
        body = b"abc"
        handler = object.__new__(self.owner._handler())
        handler.headers = {
            "X-Vice-SHA256": hashlib.sha256(body).hexdigest(),
            "X-Vice-Filename": "incoming.txt",
        }

        with patch("vice.pairing_server.MAX_UPLOAD_STORAGE_BYTES", 8):
            with self.assertRaises(UploadStorageQuotaExceeded):
                handler._save_upload({"device_id":"test-device","device_name":"test"}, body)

        self.assertEqual(existing.read_bytes(), b"123456")
        self.assertEqual([item.name for item in folder.iterdir()], ["existing-transfer.bin"])

    def test_authenticated_rate_limit_returns_http_429(self):
        device_id, token = self.pair_device()
        headers = self.auth_headers("GET", "/v1/ping", b"", device_id, token)
        with patch.object(self.owner, "_consume_request_rate_limit", return_value=False):
            status, result = self.request("GET", "/v1/ping", headers=headers)
        self.assertEqual(status, 429)
        self.assertEqual(result["error"], "rate_limited")

    def test_upload_quota_returns_http_507_and_preserves_existing_transfer(self):
        device_id, token = self.pair_device()
        folder = self.owner.upload_dir
        folder.mkdir(parents=True, exist_ok=True)
        existing = folder / "existing-transfer.bin"
        existing.write_bytes(b"123456")
        body = b"abc"
        headers = self.auth_headers(
            "POST", "/v1/transfers/upload", body, device_id, token,
            {
                "Content-Type":"application/octet-stream",
                "X-Vice-SHA256":hashlib.sha256(body).hexdigest(),
                "X-Vice-Filename":"incoming.txt",
            },
        )
        with patch("vice.pairing_server.MAX_UPLOAD_STORAGE_BYTES", 8):
            status, result = self.request("POST", "/v1/transfers/upload", body, headers)
        self.assertEqual(status, 507)
        self.assertEqual(result["error"], "upload_storage_quota_exceeded")
        self.assertEqual(existing.read_bytes(), b"123456")
        self.assertEqual([item.name for item in folder.iterdir()], ["existing-transfer.bin"])

    def test_concurrent_uploads_cannot_overcommit_shared_storage_quota(self):
        body = b"1234"
        handlers = []
        for name in ("first.bin", "second.bin"):
            handler = object.__new__(self.owner._handler())
            handler.headers = {
                "X-Vice-SHA256": hashlib.sha256(body).hexdigest(),
                "X-Vice-Filename": name,
            }
            handler._send = lambda _status, _payload: None
            handlers.append(handler)

        results = []
        def upload(handler):
            try:
                handler._save_upload({"device_id":"test-device","device_name":"test"}, body)
                results.append("saved")
            except UploadStorageQuotaExceeded:
                results.append("quota")

        with patch("vice.pairing_server.MAX_UPLOAD_STORAGE_BYTES", 6), \
             patch("vice.pairing_server.database.log_event"):
            threads = [threading.Thread(target=upload, args=(handler,)) for handler in handlers]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=5)

        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertCountEqual(results, ["saved", "quota"])
        files = [item for item in self.owner.upload_dir.iterdir() if item.is_file() and not item.is_symlink()]
        self.assertEqual(sum(item.stat().st_size for item in files), len(body))
        self.assertEqual(len(files), 1)

    def test_app_launch_requires_explicit_phone_approval(self):
        device_id, token = self.pair_device()
        body = json.dumps({"operation":"open_app","app":"notepad"}).encode()
        headers = self.auth_headers("POST", "/v1/action/propose", body, device_id, token,
                                    {"Content-Type":"application/json"})
        with patch("vice.pairing_server.discover_applications", return_value={"notepad":["notepad.exe"]}), \
             patch("vice.pairing_server.execute_approved", return_value="Launch verified") as execute:
            status, proposal = self.request("POST", "/v1/action/propose", body, headers)
            self.assertEqual(status, 200)
            execute.assert_not_called()

            approve_body = json.dumps(self.approval_payload(device_id, proposal)).encode()
            approve_headers = self.auth_headers("POST", "/v1/action/approve", approve_body, device_id, token,
                                                {"Content-Type":"application/json"})
            status, result = self.request("POST", "/v1/action/approve", approve_body, approve_headers)
            self.assertEqual(status, 200)
            self.assertEqual(result["result"], "Launch verified")
            execute.assert_called_once()

            # A second approval cannot replay the same action.
            replay_headers = self.auth_headers("POST", "/v1/action/approve", approve_body, device_id, token,
                                               {"Content-Type":"application/json"})
            status, _ = self.request("POST", "/v1/action/approve", approve_body, replay_headers)
            self.assertEqual(status, 409)

    def test_action_approval_requires_valid_biometric_step_up_signature(self):
        device_id, token = self.pair_device()
        body = json.dumps({"operation":"open_app", "app":"notepad"}).encode()
        headers = self.auth_headers("POST", "/v1/action/propose", body, device_id, token,
                                    {"Content-Type":"application/json"})
        with patch("vice.pairing_server.discover_applications", return_value={"notepad":["notepad.exe"]}), \
             patch("vice.pairing_server.execute_approved", return_value="Launch verified") as execute:
            status, proposal = self.request("POST", "/v1/action/propose", body, headers)
            self.assertEqual(status, 200)
            invalid = {
                "action_id": proposal["action_id"],
                "fingerprint": proposal["fingerprint"],
                "step_up_signature": base64.b64encode(b"not-a-signature").decode("ascii"),
            }
            invalid_body = json.dumps(invalid).encode()
            invalid_headers = self.auth_headers("POST", "/v1/action/approve", invalid_body, device_id, token,
                                                {"Content-Type":"application/json"})
            status, _ = self.request("POST", "/v1/action/approve", invalid_body, invalid_headers)
            self.assertEqual(status, 409)
            execute.assert_not_called()
            self.assertIn(proposal["action_id"], self.owner.pending_actions)

            valid_body = json.dumps(self.approval_payload(device_id, proposal)).encode()
            valid_headers = self.auth_headers("POST", "/v1/action/approve", valid_body, device_id, token,
                                               {"Content-Type":"application/json"})
            status, result = self.request("POST", "/v1/action/approve", valid_body, valid_headers)
            self.assertEqual(status, 200)
            self.assertEqual(result["result"], "Launch verified")
            execute.assert_called_once()

    def test_pairing_rejects_missing_or_malformed_step_up_public_key_without_consuming_code(self):
        status, result = self.request(
            "POST", "/v1/pair",
            {"code": self.code, "device_name": "Missing key"},
            {"Content-Type": "application/json"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(result["error"], "invalid_request")
        self.assertEqual(self.owner.pair_code, self.code)
        malformed, _ = self.pair_payload(self.code, "Malformed key")
        malformed["step_up_public_key"] = "not-base64!"
        status, _ = self.request("POST", "/v1/pair", malformed, {"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        self.assertEqual(self.owner.pair_code, self.code)

    def test_action_cannot_be_approved_by_another_paired_phone(self):
        first_id, first_token = self.pair_device()
        second_code = self.owner.manager.create_pairing_code()
        self.owner.pair_code = second_code
        second_body, second_private = self.pair_payload(second_code, "Second phone")
        status, second = self.request("POST", "/v1/pair", second_body, {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        second_id, second_token = second["device_id"], second["token"]
        self.step_up_private_keys[second_id] = second_private

        body = json.dumps({"operation":"open_app","app":"notepad"}).encode()
        headers = self.auth_headers("POST", "/v1/action/propose", body, first_id, first_token,
                                    {"Content-Type":"application/json"})
        with patch("vice.pairing_server.discover_applications", return_value={"notepad":["notepad.exe"]}):
            status, proposal = self.request("POST", "/v1/action/propose", body, headers)
            self.assertEqual(status, 200)
        approve_body = json.dumps(
            self.approval_payload(second_id, proposal, self.step_up_private_keys[second_id])
        ).encode()
        headers = self.auth_headers("POST", "/v1/action/approve", approve_body, second_id, second_token,
                                    {"Content-Type":"application/json"})
        status, _ = self.request("POST", "/v1/action/approve", approve_body, headers)
        self.assertEqual(status, 409)


    def test_expired_phone_approval_is_rejected_without_execution(self):
        device_id, token = self.pair_device()
        body = json.dumps({"operation":"open_app", "app":"notepad"}).encode()
        headers = self.auth_headers("POST", "/v1/action/propose", body, device_id, token,
                                    {"Content-Type":"application/json"})
        with patch("vice.pairing_server.discover_applications", return_value={"notepad":["notepad.exe"]}), \
             patch("vice.pairing_server.time.monotonic", return_value=100.0):
            status, proposal = self.request("POST", "/v1/action/propose", body, headers)
        self.assertEqual(status, 200)
        approve_body = json.dumps(self.approval_payload(device_id, proposal)).encode()
        approve_headers = self.auth_headers("POST", "/v1/action/approve", approve_body, device_id, token,
                                            {"Content-Type":"application/json"})
        with patch("vice.pairing_server.time.monotonic", return_value=161.0), \
             patch("vice.pairing_server.execute_approved") as execute:
            status, result = self.request("POST", "/v1/action/approve", approve_body, approve_headers)
        self.assertEqual(status, 409)
        self.assertIn("expired", result["detail"].lower())
        execute.assert_not_called()
        self.assertNotIn(proposal["action_id"], self.owner.pending_actions)

    def test_phone_rejection_cancels_pending_action(self):
        device_id, token = self.pair_device()
        body = json.dumps({"operation":"open_app", "app":"notepad"}).encode()
        headers = self.auth_headers("POST", "/v1/action/propose", body, device_id, token,
                                    {"Content-Type":"application/json"})
        with patch("vice.pairing_server.discover_applications", return_value={"notepad":["notepad.exe"]}):
            status, proposal = self.request("POST", "/v1/action/propose", body, headers)
        self.assertEqual(status, 200)
        reject_body = json.dumps({"action_id": proposal["action_id"]}).encode()
        reject_headers = self.auth_headers("POST", "/v1/action/reject", reject_body, device_id, token,
                                           {"Content-Type":"application/json"})
        with patch("vice.pairing_server.execute_approved") as execute:
            status, result = self.request("POST", "/v1/action/reject", reject_body, reject_headers)
        self.assertEqual(status, 200)
        self.assertIn("rejected", result["message"].lower())
        execute.assert_not_called()
        self.assertNotIn(proposal["action_id"], self.owner.pending_actions)

    def test_emergency_stop_winning_after_biometric_approval_blocks_phone_launch(self):
        device_id, token = self.pair_device()
        body = json.dumps({"operation":"open_app", "app":"notepad"}).encode()
        propose_headers = self.auth_headers(
            "POST", "/v1/action/propose", body, device_id, token,
            {"Content-Type":"application/json"},
        )
        with patch("vice.pairing_server.discover_applications", return_value={"notepad":["notepad.exe"]}):
            status, proposal = self.request("POST", "/v1/action/propose", body, propose_headers)
        self.assertEqual(status, 200)

        approve_body = json.dumps(self.approval_payload(device_id, proposal)).encode()
        approve_headers = self.auth_headers(
            "POST", "/v1/action/approve", approve_body, device_id, token,
            {"Content-Type":"application/json"},
        )
        original_approve = self.owner.broker.approve

        def approve_then_stop_and_resume(action_id, fingerprint):
            approved = original_approve(action_id, fingerprint)
            # Reproduce Emergency Stop and Resume winning after policy approval
            # but before execution receives its cancellation token.
            self.owner.broker.stop()
            self.owner.broker.resume()
            return approved

        with patch.object(self.owner.broker, "approve", side_effect=approve_then_stop_and_resume), \
             patch("vice.agent.launch_application") as launch:
            status, result = self.request(
                "POST", "/v1/action/approve", approve_body, approve_headers
            )

        self.assertEqual(status, 409)
        self.assertEqual(result["error"], "action_failed")
        launch.assert_not_called()
        self.assertFalse(self.owner.broker.emergency_stopped)
        self.assertNotIn(proposal["action_id"], self.owner.pending_actions)

    def test_companion_emergency_stop_blocks_new_actions(self):
        device_id, token = self.pair_device()
        stop_body = b"{}"
        headers = self.auth_headers("POST", "/v1/emergency/stop", stop_body, device_id, token,
                                    {"Content-Type":"application/json"})
        status, result = self.request("POST", "/v1/emergency/stop", stop_body, headers)
        self.assertEqual(status, 200)
        self.assertTrue(owner_stopped := self.owner.broker.emergency_stopped)
        self.assertTrue(owner_stopped)

        body = json.dumps({"operation":"open_app","app":"notepad"}).encode()
        headers = self.auth_headers("POST", "/v1/action/propose", body, device_id, token,
                                    {"Content-Type":"application/json"})
        with patch("vice.pairing_server.discover_applications", return_value={"notepad":["notepad.exe"]}):
            status, _ = self.request("POST", "/v1/action/propose", body, headers)
        self.assertEqual(status, 409)

        resume_headers = self.auth_headers("POST", "/v1/emergency/resume", stop_body, device_id, token,
                                           {"Content-Type":"application/json"})
        status, _ = self.request("POST", "/v1/emergency/resume", stop_body, resume_headers)
        self.assertEqual(status, 200)
        self.assertFalse(self.owner.broker.emergency_stopped)

    def test_phone_to_pc_upload_checks_hash_and_uses_generated_path(self):
        device_id, token = self.pair_device()
        content = b"VICE secure transfer test\\x00payload"
        digest = hashlib.sha256(content).hexdigest()
        headers = self.auth_headers("POST", "/v1/transfers/upload", content, device_id, token, {
            "Content-Type":"application/octet-stream",
            "X-Vice-Filename":"test report.txt",
            "X-Vice-SHA256":digest
        })
        status, result = self.request("POST", "/v1/transfers/upload", content, headers)
        self.assertEqual(status, 200)
        saved = self.owner.upload_dir / result["saved_as"]
        self.assertEqual(saved.read_bytes(), content)
        self.assertEqual(result["sha256"], digest)
        self.assertTrue(saved.name.startswith(result["transfer_id"] + "_"))
        self.assertNotIn("/", result["saved_as"])


    def test_stale_partial_upload_cleanup_only_removes_old_vice_temp_files(self):
        folder = self.owner.upload_dir
        folder.mkdir(parents=True, exist_ok=True)
        old_temp = folder / ("." + "a" * 32 + ".uploading")
        recent_temp = folder / ("." + "b" * 32 + ".uploading")
        unrelated = folder / ".user.uploading"
        completed = folder / ("c" * 32 + "_complete.txt")
        for item in (old_temp, recent_temp, unrelated, completed):
            item.write_bytes(b"test")
        old_time = time.time() - 3 * 24 * 60 * 60
        __import__("os").utime(old_temp, (old_time, old_time))
        removed = self.owner._cleanup_stale_uploads(max_age_seconds=24 * 60 * 60)
        self.assertEqual(removed, 1)
        self.assertFalse(old_temp.exists())
        self.assertTrue(recent_temp.exists())
        self.assertTrue(unrelated.exists())
        self.assertTrue(completed.exists())

    def test_upload_cleanup_refuses_symlink_transfer_folder(self):
        link = Path(self.temp.name) / "uploads-link"
        target = Path(self.temp.name) / "uploads-target"
        target.mkdir()
        try:
            link.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        self.owner.upload_dir = link
        with self.assertRaises(ValueError):
            self.owner._cleanup_stale_uploads()
        self.assertTrue(target.exists())

    def test_share_listing_does_not_leak_local_filesystem_errors(self):
        device_id, token = self.pair_device()
        headers = self.auth_headers("GET", "/v1/transfers/list", b"", device_id, token)
        with patch.object(self.owner, "_list_shared_files", side_effect=OSError("C:/Users/private/secret-folder")):
            status, result = self.request("GET", "/v1/transfers/list", headers=headers)
        self.assertEqual(status, 500)
        self.assertNotIn("C:/Users/private", result["detail"])
        self.assertIn("shared folder is unavailable", result["detail"])

    def test_upload_does_not_leak_filesystem_errors(self):
        device_id, token = self.pair_device()
        content = b"file bytes"
        digest = hashlib.sha256(content).hexdigest()
        headers = self.auth_headers("POST", "/v1/transfers/upload", content, device_id, token, {
            "Content-Type":"application/octet-stream",
            "X-Vice-Filename":"safe.txt",
            "X-Vice-SHA256":digest
        })
        with patch("vice.pairing_server.os.link", side_effect=OSError("C:/Users/private/secret-folder")):
            status, result = self.request("POST", "/v1/transfers/upload", content, headers)
        self.assertEqual(status, 500)
        self.assertNotIn("C:/Users/private", result["detail"])
        self.assertIn("upload could not be saved", result["detail"])

    def test_action_failure_does_not_leak_local_exception_details(self):
        device_id, token = self.pair_device()
        body = json.dumps({"operation":"open_app","app":"notepad"}).encode()
        headers = self.auth_headers("POST", "/v1/action/propose", body, device_id, token,
                                    {"Content-Type":"application/json"})
        with patch("vice.pairing_server.discover_applications", return_value={"notepad":["notepad.exe"]}):
            status, proposal = self.request("POST", "/v1/action/propose", body, headers)
        self.assertEqual(status, 200)
        approve_body = json.dumps(self.approval_payload(device_id, proposal)).encode()
        approve_headers = self.auth_headers("POST", "/v1/action/approve", approve_body, device_id, token,
                                            {"Content-Type":"application/json"})
        with patch("vice.pairing_server.execute_approved", side_effect=OSError("C:/Users/private/secret-folder")):
            status, result = self.request("POST", "/v1/action/approve", approve_body, approve_headers)
        self.assertEqual(status, 409)
        self.assertNotIn("C:/Users/private", result["detail"])
        self.assertIn("Check VICE on the PC", result["detail"])

    def test_phone_upload_rejects_path_like_filename_even_with_valid_hash(self):
        device_id, token = self.pair_device()
        content = b"file bytes"
        digest = hashlib.sha256(content).hexdigest()
        headers = self.auth_headers("POST", "/v1/transfers/upload", content, device_id, token, {
            "Content-Type":"application/octet-stream",
            "X-Vice-Filename":"../outside.txt",
            "X-Vice-SHA256":digest
        })
        status, result = self.request("POST", "/v1/transfers/upload", content, headers)
        self.assertEqual(status, 400)
        self.assertEqual(result["error"], "upload_failed")
        self.assertFalse(self.owner.upload_dir.exists())

    def test_phone_upload_rejects_wrong_hash_and_path_filename(self):
        device_id, token = self.pair_device()
        content = b"data"
        headers = self.auth_headers("POST", "/v1/transfers/upload", content, device_id, token, {
            "Content-Type":"application/octet-stream",
            "X-Vice-Filename":"../../bad.txt",
            "X-Vice-SHA256":"0" * 64
        })
        status, result = self.request("POST", "/v1/transfers/upload", content, headers)
        self.assertEqual(status, 400)
        self.assertEqual(result["error"], "upload_failed")


    def test_pc_to_phone_transfer_only_lists_manual_share_files(self):
        device_id, token = self.pair_device()
        self.owner.share_dir.mkdir(parents=True, exist_ok=True)
        (self.owner.share_dir / "hello.txt").write_bytes(b"hello from pc")
        (self.owner.share_dir / "ignored-large.bin").write_bytes(b"x" * (25 * 1024 * 1024 + 1))
        list_headers = self.auth_headers("GET", "/v1/transfers/list", b"", device_id, token)
        status, result = self.request("GET", "/v1/transfers/list", headers=list_headers)
        self.assertEqual(status, 200)
        self.assertEqual([x["name"] for x in result["files"]], ["hello.txt"])
        file_id = result["files"][0]["file_id"]
        path = f"/v1/transfers/download/{file_id}"
        headers = self.auth_headers("GET", path, b"", device_id, token)
        conn = http.client.HTTPSConnection("127.0.0.1", self.port, context=ssl._create_unverified_context(), timeout=15)
        conn.request("GET", path, headers=headers)
        response = conn.getresponse(); data = response.read(); status = response.status; digest = response.getheader("X-Vice-SHA256")
        conn.close()
        self.assertEqual(status, 200); self.assertEqual(data, b"hello from pc")
        self.assertEqual(digest, hashlib.sha256(data).hexdigest())

    def test_pc_shared_file_id_invalidated_when_file_changes(self):
        device_id, token = self.pair_device()
        self.owner.share_dir.mkdir(parents=True, exist_ok=True)
        source = self.owner.share_dir / "changing.txt"
        source.write_bytes(b"first version")
        headers = self.auth_headers("GET", "/v1/transfers/list", b"", device_id, token)
        status, listing = self.request("GET", "/v1/transfers/list", headers=headers)
        self.assertEqual(status, 200)
        file_id = listing["files"][0]["file_id"]
        source.write_bytes(b"modified after listing")
        path = f"/v1/transfers/download/{file_id}"
        headers = self.auth_headers("GET", path, b"", device_id, token)
        conn = http.client.HTTPSConnection("127.0.0.1", self.port, context=ssl._create_unverified_context(), timeout=15)
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        status = response.status
        result = json.loads(response.read().decode())
        conn.close()
        self.assertEqual(status, 404)
        self.assertEqual(result["error"], "file_unavailable")

    def test_pairing_code_cannot_be_reused(self):
        body, private_key = self.pair_payload(self.code, "First phone")
        status, _ = self.request("POST", "/v1/pair", body, {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        status, result = self.request("POST", "/v1/pair", body, {"Content-Type": "application/json"})
        self.assertEqual(status, 401)
        self.assertEqual(result["error"], "pairing_code_invalid_or_expired")



class CompanionBindDefaultsTests(unittest.TestCase):
    def test_server_defaults_to_loopback_only(self):
        from vice.pairing_server import VicePairingServer
        server = VicePairingServer()
        self.assertEqual(server.host, "127.0.0.1")

    def test_cli_defaults_to_loopback_only(self):
        from vice import pairing_server
        with patch("sys.argv", ["vice-pairing-server"]):
            with patch.object(pairing_server.VicePairingServer, "start") as start:
                pairing_server.main()
        start.assert_called_once_with()

    def test_all_interface_binding_requires_explicit_argument(self):
        from vice import pairing_server
        with patch("sys.argv", ["vice-pairing-server", "--host", "0.0.0.0"]):
            with patch.object(pairing_server.VicePairingServer, "start") as start:
                pairing_server.main()
        start.assert_called_once_with()


class BoundedCompanionServerLoadTests(unittest.TestCase):
    def test_worker_limit_rejects_excess_connections_and_recovers_slots(self):
        from http.server import BaseHTTPRequestHandler
        entered = []
        entered_lock = threading.Lock()
        all_entered = threading.Event()
        release = threading.Event()

        class BlockingHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                with entered_lock:
                    entered.append(True)
                    if len(entered) == 2:
                        all_entered.set()
                release.wait(5)
                try:
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"ok")
                except OSError:
                    pass

            def log_message(self, *_args):
                pass

        class TwoWorkerServer(BoundedThreadingHTTPServer):
            max_workers = 2

        server = TwoWorkerServer(("127.0.0.1", 0), BlockingHandler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        sockets = []
        try:
            server_thread.start()
            for _ in range(2):
                client = socket.create_connection(server.server_address, timeout=3)
                client.settimeout(3)
                client.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
                sockets.append(client)
            self.assertTrue(all_entered.wait(3), "both worker slots should become occupied")

            excess = socket.create_connection(server.server_address, timeout=3)
            excess.settimeout(3)
            try:
                excess.sendall(b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
                try:
                    rejected_data = excess.recv(1)
                except (ConnectionAbortedError, ConnectionResetError):
                    # Windows may report an immediate server-side close as a reset;
                    # POSIX commonly reports the same rejection as EOF (b"").
                    rejected_data = b""
                self.assertEqual(
                    rejected_data, b"",
                    "an excess connection must be closed rather than spawning an unbounded worker",
                )
            finally:
                excess.close()

            release.set()
            responses = [client.recv(4096) for client in sockets]
            self.assertTrue(all(b"200" in response for response in responses))
        finally:
            release.set()
            for client in sockets:
                try:
                    client.close()
                except OSError:
                    pass
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=3)
        self.assertFalse(server_thread.is_alive())
        self.assertEqual(server._worker_slots._value, server.max_workers)

if __name__ == "__main__":
    unittest.main()
