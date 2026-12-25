import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from vice.browser_bridge import BrowserBridgeServer


class BrowserBridgeServerTests(unittest.TestCase):
    def setUp(self):
        self.bridge = BrowserBridgeServer(port=0, token="test-token-" + ("x" * 48)).start()
        self.base = f"http://127.0.0.1:{self.bridge.port}"
        self.client_id = "a" * 32
        self.addCleanup(self.bridge.shutdown)
        self.request("/v1/heartbeat", method="POST", payload={}, token=self.bridge.token)

    def request(self, path, *, method="GET", payload=None, token=None, client_id=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {}
        if token is not None:
            headers["Authorization"] = "Bearer " + token
            headers["X-VICE-Client"] = client_id or self.client_id
            headers["X-VICE-Browser"] = "Chrome"
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = Request(self.base + path, data=data, headers=headers, method=method)
        return urlopen(req, timeout=3)

    def test_unauthenticated_requests_are_rejected(self):
        with self.assertRaises(HTTPError) as caught:
            self.request("/v1/status")
        self.assertEqual(caught.exception.code, 401)

    def test_extension_command_and_result_round_trip(self):
        result_box = {}

        def issue():
            result_box["value"] = self.bridge.execute(
                "tabs.list", timeout=3, include_private=False
            )

        worker = threading.Thread(target=issue)
        worker.start()
        command = json.loads(self.request(
            "/v1/next", token=self.bridge.token
        ).read().decode("utf-8"))
        self.assertEqual(command["operation"], "tabs.list")
        self.assertEqual(command["params"], {"include_private": False})
        claim = self.request(
            "/v1/claim", method="POST", token=self.bridge.token,
            payload={"id": command["id"]},
        )
        self.assertEqual(json.loads(claim.read().decode("utf-8")), {"claimed": True})
        response = self.request(
            "/v1/result", method="POST", token=self.bridge.token,
            payload={"id": command["id"], "result": {"tabs": [{"id": 3}]}},
        )
        self.assertEqual(json.loads(response.read().decode("utf-8")), {"accepted": True})
        worker.join(timeout=3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(result_box["value"], {"tabs": [{"id": 3}]})

    def test_stale_result_cannot_complete_another_command(self):
        response = self.request(
            "/v1/result", method="POST", token=self.bridge.token,
            payload={"id": "not-pending", "result": {"ok": True}},
        )
        self.assertEqual(json.loads(response.read().decode("utf-8")), {"accepted": False})

    def test_expired_command_cannot_be_claimed(self):
        with self.assertRaises(TimeoutError):
            self.bridge.execute("tabs.list", timeout=0.1)
        command = self.bridge._commands.get_nowait()
        self.assertFalse(self.bridge._is_pending(command["id"]))
        self.assertFalse(self.bridge._claim_command({"id": command["id"]}))

    def test_second_browser_profile_cannot_take_over_an_active_connection(self):
        with self.assertRaises(HTTPError) as caught:
            self.request(
                "/v1/heartbeat", method="POST", payload={}, token=self.bridge.token,
                client_id="b" * 32,
            )
        self.assertEqual(caught.exception.code, 409)

    def test_status_reports_loopback_port_and_connection_state(self):
        status = json.loads(self.request("/v1/status", token=self.bridge.token).read().decode("utf-8"))
        self.assertEqual(status["port"], self.bridge.port)
        self.assertFalse(status["connected"])


if __name__ == "__main__":
    unittest.main()
