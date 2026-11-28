import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from vice.browser import UnsafeURL, validate_public_url, _TextExtractor
from vice.policy import PolicyBroker
from vice.agent import execute_approved
from vice.database import initialize

class BrowserSafetyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_patch = patch("vice.database.database_path", return_value=Path(self.temp.name) / "test.db")
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.addCleanup(self.temp.cleanup)
        initialize()
        self.broker = PolicyBroker()

    def test_rejects_localhost_and_private_ip(self):
        for url in ("http://localhost/", "http://127.0.0.1/", "http://192.168.1.2/", "http://[::1]/"):
            with self.subTest(url=url), self.assertRaises(UnsafeURL):
                validate_public_url(url)

    def test_rejects_unsupported_schemes_credentials_and_ports(self):
        for url in ("file:///etc/passwd", "https://user:pass@example.com", "https://example.com:8443/"):
            with self.subTest(url=url), self.assertRaises(UnsafeURL):
                validate_public_url(url)

    def test_resolves_domain_and_blocks_private_dns_answer(self):
        private = [(None, None, None, None, ("10.0.0.4", 443))]
        with patch("vice.browser.socket.getaddrinfo", return_value=private):
            with self.assertRaises(UnsafeURL):
                validate_public_url("https://example.test")

    def test_public_literal_is_normalized(self):
        self.assertEqual(validate_public_url("https://8.8.8.8"), "https://8.8.8.8/")

    def test_html_extractor_omits_scripts_and_styles(self):
        parser = _TextExtractor()
        parser.feed("<html><title>Demo</title><body><h1>Hello</h1><script>ignore()</script><p>Useful text</p></body></html>")
        self.assertIn("Hello", "".join(parser.parts))
        self.assertIn("Useful text", "".join(parser.parts))
        self.assertNotIn("ignore", "".join(parser.parts))
        self.assertEqual(" ".join(parser.title_parts).strip(), "Demo")

    def test_browser_read_requires_public_validated_url_and_approval(self):
        with patch("vice.browser.validate_public_url", return_value="https://example.com/"):
            proposal = self.broker.propose_browser_read("https://example.com/")
        approved = self.broker.approve(proposal.action_id, proposal.fingerprint)
        expected = {"url": "https://example.com/", "title": "Example", "text": "Example page", "truncated": False}
        with patch("vice.browser.validate_public_url", return_value="https://example.com/"), patch("vice.browser.read_public_page", return_value=expected):
            result = execute_approved(approved)
        self.assertIn("Example page", result)
        self.assertIn("did not click links", result)

if __name__ == "__main__":
    unittest.main()
