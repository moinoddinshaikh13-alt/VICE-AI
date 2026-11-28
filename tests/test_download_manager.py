import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.download_manager import download_public_file


class DownloadManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.dest = self.root / "download.bin"
        self.allowed = [str(self.root)]
        self.addCleanup(self.temp.cleanup)

    def test_download_writes_file_and_returns_hash(self):
        response = {"url": "https://example.com/file", "body": b"downloaded",
                    "content_type": "application/octet-stream"}
        with patch("vice.download_manager.safe_http_get", return_value=response) as get:
            result = download_public_file("https://example.com/file", str(self.dest), self.allowed)
        self.assertEqual(self.dest.read_bytes(), b"downloaded")
        self.assertEqual(result["bytes"], 10)
        self.assertEqual(len(result["sha256"]), 64)
        get.assert_called_once()

    def test_existing_destination_is_not_overwritten(self):
        self.dest.write_bytes(b"keep")
        with patch("vice.download_manager.safe_http_get") as get:
            with self.assertRaises(FileExistsError):
                download_public_file("https://example.com/file", str(self.dest), self.allowed)
        self.assertEqual(self.dest.read_bytes(), b"keep")
        get.assert_not_called()

    def test_destination_outside_configured_roots_rejected(self):
        outside = self.root.parent / (self.root.name + "-outside.bin")
        try:
            with patch("vice.download_manager.safe_http_get") as get:
                with self.assertRaises(PermissionError):
                    download_public_file("https://example.com/file", str(outside), self.allowed)
            get.assert_not_called()
        finally:
            outside.unlink(missing_ok=True)

    def test_empty_response_rejected(self):
        response = {"url": "https://example.com/file", "body": b"", "content_type": "text/plain"}
        with patch("vice.download_manager.safe_http_get", return_value=response):
            with self.assertRaisesRegex(ValueError, "empty download"):
                download_public_file("https://example.com/file", str(self.dest), self.allowed)
        self.assertFalse(self.dest.exists())

    def test_download_error_does_not_create_file(self):
        with patch("vice.download_manager.safe_http_get", side_effect=RuntimeError("network failure")):
            with self.assertRaisesRegex(RuntimeError, "network failure"):
                download_public_file("https://example.com/file", str(self.dest), self.allowed)
        self.assertFalse(self.dest.exists())


if __name__ == "__main__":
    unittest.main()
