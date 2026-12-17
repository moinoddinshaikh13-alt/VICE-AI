import sqlite3
import unittest
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

from vice.gfg_scheduler import (
    DuplicateGFGSchedule, schedule_gfg_class, get_gfg_schedule,
    list_gfg_schedules, cancel_gfg_schedule, claim_due_gfg_classes,
    set_gfg_schedule_state,
)


class GFGClassSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute("""CREATE TABLE gfg_class_schedules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            instance_id TEXT NOT NULL UNIQUE,
            course_name TEXT NOT NULL,
            class_title TEXT NOT NULL,
            scheduled_start_utc TEXT NOT NULL,
            display_offset TEXT NOT NULL,
            status TEXT NOT NULL,
            enabled INTEGER NOT NULL,
            workflow_run_id INTEGER,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""")
        self.conn.commit()

        @contextmanager
        def fake_db():
            try:
                yield self.conn
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        self.db_patch = patch("vice.gfg_scheduler.database._db", fake_db)
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)

    def tearDown(self):
        self.conn.close()

    def test_schedule_normalizes_offset_and_persists_original_offset(self):
        schedule_id = schedule_gfg_class(
            "Python DSA", "Queues", "2099-12-15T18:00:00+05:30"
        )
        item = get_gfg_schedule(schedule_id)
        self.assertEqual(item["scheduled_start_utc"], "2099-12-15T12:30:00+00:00")
        self.assertEqual(item["display_offset"], "+0530")
        self.assertEqual(item["status"], "scheduled")

    def test_duplicate_class_instance_is_rejected_across_offsets(self):
        schedule_gfg_class("Python", "Queues", "2099-12-15T18:00:00+05:30")
        with self.assertRaisesRegex(DuplicateGFGSchedule, "already scheduled"):
            schedule_gfg_class(" python ", " queues ", "2099-12-15T12:30:00+00:00")

    def test_schedule_requires_explicit_timezone_and_bounded_names(self):
        with self.assertRaisesRegex(ValueError, "timezone offset"):
            schedule_gfg_class("Python", "Queues", "2099-12-15T18:00:00")
        with self.assertRaises(ValueError):
            schedule_gfg_class("", "Queues", "2099-12-15T18:00:00+05:30")

    def test_past_class_start_is_rejected(self):
        past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        with self.assertRaisesRegex(ValueError, "must be in the future"):
            schedule_gfg_class("Python", "Queues", past)

    def test_due_claim_is_atomic_and_only_claims_once(self):
        schedule_id = schedule_gfg_class(
            "Python", "Queues", "2099-12-15T18:00:00+05:30"
        )
        now = datetime(2099, 12, 15, 13, 0, tzinfo=timezone.utc)
        due = claim_due_gfg_classes(now=now)
        self.assertEqual([item["id"] for item in due], [schedule_id])
        self.assertEqual(claim_due_gfg_classes(now=now), [])
        self.assertEqual(get_gfg_schedule(schedule_id)["status"], "due")

    def test_future_schedule_is_not_claimed(self):
        schedule_id = schedule_gfg_class(
            "Python", "Queues", "2099-12-15T18:00:00+05:30"
        )
        now = datetime(2099, 12, 15, 11, 0, tzinfo=timezone.utc)
        self.assertEqual(claim_due_gfg_classes(now=now), [])
        self.assertEqual(get_gfg_schedule(schedule_id)["status"], "scheduled")

    def test_cancel_is_terminal_for_reminder_claiming(self):
        schedule_id = schedule_gfg_class(
            "Python", "Queues", "2099-12-15T18:00:00+05:30"
        )
        self.assertTrue(cancel_gfg_schedule(schedule_id))
        self.assertFalse(cancel_gfg_schedule(schedule_id))
        self.assertEqual(claim_due_gfg_classes(
            now=datetime(2026, 12, 16, tzinfo=timezone.utc)
        ), [])

    def test_schedule_state_links_workflow_run(self):
        schedule_id = schedule_gfg_class(
            "Python", "Queues", "2099-12-15T18:00:00+05:30"
        )
        self.assertTrue(set_gfg_schedule_state(schedule_id, "preparing", workflow_run_id=22))
        item = get_gfg_schedule(schedule_id)
        self.assertEqual(item["workflow_run_id"], 22)
        self.assertEqual(item["status"], "preparing")

    def test_schedule_state_transitions_reject_terminal_restarts(self):
        schedule_id = schedule_gfg_class(
            "Python", "Queues", "2099-12-15T18:00:00+05:30"
        )
        self.assertTrue(set_gfg_schedule_state(schedule_id, "preparing"))
        self.assertTrue(set_gfg_schedule_state(schedule_id, "class_found"))
        with self.assertRaisesRegex(ValueError, "class_found -> preparing"):
            set_gfg_schedule_state(schedule_id, "preparing")
        self.assertEqual(get_gfg_schedule(schedule_id)["status"], "class_found")

    def test_cancelled_schedule_cannot_be_reopened(self):
        schedule_id = schedule_gfg_class(
            "Python", "Queues", "2099-12-15T18:00:00+05:30"
        )
        self.assertTrue(cancel_gfg_schedule(schedule_id))
        with self.assertRaisesRegex(ValueError, "cancelled -> preparing"):
            set_gfg_schedule_state(schedule_id, "preparing")

    def test_state_update_returns_false_for_unknown_schedule(self):
        self.assertFalse(set_gfg_schedule_state(999999, "preparing"))

    def test_list_is_bounded_and_ordered(self):
        first = schedule_gfg_class("Python", "A", "2099-12-15T18:00:00+05:30")
        second = schedule_gfg_class("Python", "B", "2099-12-16T18:00:00+05:30")
        self.assertEqual([x["id"] for x in list_gfg_schedules()], [first, second])


if __name__ == "__main__":
    unittest.main()
