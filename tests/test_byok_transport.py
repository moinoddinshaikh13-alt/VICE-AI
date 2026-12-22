import unittest
from unittest.mock import patch
from vice.provider_registry import get_provider
from vice.byok_transport import provider_https_post, ProviderTransportError, MAX_RESPONSE_BYTES

class FakeResponse:
    status = 200
    headers = {"Content-Length": "2", "Content-Type": "application/json; charset=utf-8", "x-request-id": "req_123"}
    def getheader(self, key):
        return self.headers.get(key)
    def read(self, n):
        return b"{}"

class FakeConnection:
    instances = []
    def __init__(self, host, ip, timeout):
        self.args=(host,ip,timeout); self.requests=[]; self.closed=False
        FakeConnection.instances.append(self)
    def request(self,*args,**kwargs): self.requests.append((args,kwargs))
    def getresponse(self): return FakeResponse()
    def close(self): self.closed=True

class RedirectResponse(FakeResponse):
    status=302
    headers={"Location":"https://evil.example/"}

class ByokTransportTests(unittest.TestCase):
    def setUp(self): FakeConnection.instances=[]
    def test_dns_pinned_tls_post_uses_compiled_host_and_never_proxy(self):
        with patch("vice.byok_transport._resolve_provider", return_value=["93.184.216.34"]), patch("vice.byok_transport._PinnedHTTPSConnection", FakeConnection):
            status, body, request_id=provider_https_post(get_provider("openai"), b'{"x":1}', "sk-test")
        self.assertEqual((status,body,request_id),(200,b"{}","req_123"))
        conn=FakeConnection.instances[0]
        self.assertEqual(conn.args[0:2],("api.openai.com","93.184.216.34"))
        args,kwargs=conn.requests[0]
        self.assertEqual(args[0:2],("POST","/v1/responses"))
        self.assertEqual(kwargs["headers"]["Host"],"api.openai.com")
        self.assertEqual(kwargs["headers"]["Authorization"],"Bearer sk-test")
        self.assertTrue(conn.closed)
    def test_private_or_mixed_dns_answers_fail_before_connection(self):
        with patch("vice.byok_transport._resolve_provider", side_effect=ProviderTransportError("blocked")), patch("vice.byok_transport._PinnedHTTPSConnection", FakeConnection):
            with self.assertRaises(ProviderTransportError):
                provider_https_post(get_provider("openai"), b"{}", "sk-test")
        self.assertEqual(FakeConnection.instances,[])
    def test_redirect_is_rejected_without_following_it(self):
        class RedirectConn(FakeConnection):
            def getresponse(self): return RedirectResponse()
        with patch("vice.byok_transport._resolve_provider", return_value=["93.184.216.34"]), patch("vice.byok_transport._PinnedHTTPSConnection", RedirectConn):
            with self.assertRaisesRegex(ProviderTransportError,"redirect"):
                provider_https_post(get_provider("openai"), b"{}", "sk-test")
        self.assertEqual(len(FakeConnection.instances),1)
    def test_rejects_oversized_body_and_invalid_key_before_dns(self):
        with patch("vice.byok_transport._resolve_provider") as resolve:
            with self.assertRaises(ProviderTransportError):
                provider_https_post(get_provider("openai"), b"x"*(MAX_RESPONSE_BYTES*2), "sk-test")
            with self.assertRaises(ProviderTransportError):
                provider_https_post(get_provider("openai"), b"{}", "bad\nkey")
        resolve.assert_not_called()
    def test_non_json_or_compressed_success_response_is_blocked(self):
        class BadResponse(FakeResponse):
            def getheader(self, key):
                if key == "Content-Type":
                    return "text/html"
                return super().getheader(key)
        class BadConnection(FakeConnection):
            def getresponse(self):
                return BadResponse()
        with patch("vice.byok_transport._resolve_provider", return_value=["93.184.216.34"]), patch(
            "vice.byok_transport._PinnedHTTPSConnection", BadConnection
        ):
            with self.assertRaisesRegex(ProviderTransportError, "response format"):
                provider_https_post(get_provider("openai"), b"{}", "sk-test")

    def test_custom_provider_object_is_rejected_before_dns(self):
        class FakeProvider:
            provider_id="openai"; host="attacker.example"; path="/v1/responses"
        with patch("vice.byok_transport._resolve_provider") as resolve:
            with self.assertRaises(ProviderTransportError):
                provider_https_post(FakeProvider(), b"{}", "sk-test")
        resolve.assert_not_called()
if __name__ == "__main__": unittest.main()
