import unittest
from email.message import Message
from unittest.mock import patch

from vice import safe_http


def headers(content_type="text/plain", location=None, content_length=None):
    msg = Message()
    msg["Content-Type"] = content_type
    if location:
        msg["Location"] = location
    if content_length is not None:
        msg["Content-Length"] = str(content_length)
    return msg


class SafeHTTPTests(unittest.TestCase):
    def test_blocks_private_dns_answers(self):
        records = [(None, None, None, None, ("192.168.1.10", 443))]
        with patch("vice.safe_http.socket.getaddrinfo", return_value=records):
            with self.assertRaises(safe_http.UnsafePublicURL):
                safe_http.validate_public_url("https://example.test")

    def test_blocks_mixed_public_and_private_dns_answers(self):
        records = [
            (None, None, None, None, ("8.8.8.8", 443)),
            (None, None, None, None, ("10.0.0.1", 443)),
        ]
        with patch("vice.safe_http.socket.getaddrinfo", return_value=records):
            with self.assertRaises(safe_http.UnsafePublicURL):
                safe_http.validate_public_url("https://example.test")

    def test_pins_request_to_validated_numeric_ip(self):
        records = [(None, None, None, None, ("93.184.216.34", 443))]
        with patch("vice.safe_http.socket.getaddrinfo", return_value=records), \
             patch("vice.safe_http._request_one", return_value=(200, headers(), b"ok")) as request:
            result = safe_http.safe_http_get("https://example.test/file", accepted_types={"text/plain"})
        self.assertEqual(result["body"], b"ok")
        self.assertEqual(request.call_args.args[3], "93.184.216.34")
        self.assertEqual(request.call_args.args[1], "example.test")

    def test_redirect_revalidates_and_repins_new_host(self):
        def resolve(host, port, type):
            ip = "93.184.216.34" if host == "example.test" else "1.1.1.1"
            return [(None, None, None, None, (ip, port))]
        responses = [
            (302, headers(location="https://cdn.example.test/file"), b""),
            (200, headers(), b"download"),
        ]
        with patch("vice.safe_http.socket.getaddrinfo", side_effect=resolve), \
             patch("vice.safe_http._request_one", side_effect=responses) as request:
            result = safe_http.safe_http_get("https://example.test/start", accepted_types={"text/plain"})
        self.assertEqual(result["body"], b"download")
        self.assertEqual(request.call_args_list[0].args[3], "93.184.216.34")
        self.assertEqual(request.call_args_list[1].args[3], "1.1.1.1")

    def test_redirect_to_private_ip_is_blocked_before_second_request(self):
        records = [(None, None, None, None, ("93.184.216.34", 443))]
        with patch("vice.safe_http.socket.getaddrinfo", return_value=records), \
             patch("vice.safe_http._request_one", return_value=(302, headers(location="http://127.0.0.1/"), b"")) as request:
            with self.assertRaises(safe_http.UnsafePublicURL):
                safe_http.safe_http_get("https://example.test/start")
        request.assert_called_once()

    def test_https_downgrade_is_blocked(self):
        records = [(None, None, None, None, ("93.184.216.34", 443))]
        with patch("vice.safe_http.socket.getaddrinfo", return_value=records), \
             patch("vice.safe_http._request_one", return_value=(302, headers(location="http://example.test/"), b"")):
            with self.assertRaisesRegex(safe_http.UnsafePublicURL, "downgrade"):
                safe_http.safe_http_get("https://example.test/start")

    def test_only_default_scheme_port_is_allowed(self):
        with self.assertRaises(safe_http.UnsafePublicURL):
            safe_http.validate_public_url("https://8.8.8.8:80/")
        with self.assertRaises(safe_http.UnsafePublicURL):
            safe_http.validate_public_url("http://8.8.8.8:443/")

    def test_response_size_limit_validated(self):
        with self.assertRaises(ValueError):
            safe_http.safe_http_get("https://8.8.8.8/", max_bytes=100 * 1024 * 1024 + 1)

    def test_rejects_url_control_characters_and_backslash(self):
        for value in ("https://example.com/\\nheader", "https://example.com\\\\@8.8.8.8/"):
            with self.subTest(value=value), self.assertRaises(safe_http.UnsafePublicURL):
                safe_http.validate_public_url(value)


if __name__ == "__main__":
    unittest.main()
