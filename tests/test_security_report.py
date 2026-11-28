import unittest
from unittest.mock import patch

from vice.security_report import build_security_report


class SecurityReportTests(unittest.TestCase):
    @patch("vice.security_report.database.list_paired_devices", return_value=[
        {"device_name": "Test phone", "revoked_at": None, "last_seen_at": "today", "device_id": "secret-id", "token_hash": "must-not-appear"}
    ])
    @patch("vice.security_report.list_backups", return_value=[])
    @patch("vice.security_report.startup_status", return_value={"enabled": False, "command": "secret command"})
    def test_report_shows_status_but_not_credentials(self, _startup, _backups, _devices):
        report = build_security_report(emergency_stopped=True, wake_enabled=False)
        self.assertIn("ACTIVE", report)
        self.assertIn("Test phone", report)
        self.assertNotIn("must-not-appear", report)
        self.assertNotIn("secret-id", report)
        self.assertNotIn("secret command", report)


if __name__ == "__main__":
    unittest.main()
