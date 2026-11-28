import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.database import initialize, log_event, list_audit_events


class AuditEventTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "audit.db"
        self.patch = patch("vice.database.database_path", return_value=self.db)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.addCleanup(self.temp.cleanup)
        initialize()

    def test_returns_newest_events_first_and_preserves_fields(self):
        log_event("action-1", "proposed", "open notepad")
        log_event("action-2", "approved", "copy file")
        events = list_audit_events(1)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["action_id"], "action-2")
        self.assertEqual(events[0]["event"], "approved")
        self.assertEqual(events[0]["details"], "copy file")
        self.assertTrue(events[0]["created_at"])

    def test_limit_is_strictly_bounded(self):
        for invalid in (0, 201, -1, True, "5", 1.5):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    list_audit_events(invalid)

    def test_empty_audit_returns_empty_list(self):
        self.assertEqual(list_audit_events(), [])


if __name__ == "__main__":
    unittest.main()
