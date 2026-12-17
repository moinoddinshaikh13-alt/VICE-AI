import unittest
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from vice.schedule_parser import parse_schedule


class ScheduleParserTests(unittest.TestCase):
    def setUp(self):
        self.local = timezone(timedelta(hours=5, minutes=30))
        self.now = datetime(2026, 12, 2, 8, 0, tzinfo=self.local)

    def test_relative_minutes(self):
        result = parse_schedule("in 20 minutes", self.now)
        self.assertEqual(result["due_at"], "2026-12-02T02:50:00+00:00")
        self.assertIn("08:20 AM", result["local_display"])

    def test_relative_hours_and_days(self):
        hours = parse_schedule("in 2 hours", self.now)
        days = parse_schedule("in 1 day", self.now)
        self.assertEqual(datetime.fromisoformat(hours["due_at"]), datetime(2026, 12, 2, 4, 30, tzinfo=timezone.utc))
        self.assertEqual(datetime.fromisoformat(days["due_at"]), datetime(2026, 12, 3, 2, 30, tzinfo=timezone.utc))

    def test_tomorrow_at_local_time(self):
        result = parse_schedule("tomorrow at 9am", self.now)
        self.assertEqual(result["due_at"], "2026-12-03T03:30:00+00:00")
        self.assertIn("09:00 AM", result["local_display"])

    def test_today_at_24_hour_time(self):
        result = parse_schedule("today at 18:45", self.now)
        self.assertEqual(result["due_at"], "2026-12-02T13:15:00+00:00")

    def test_iso_requires_explicit_offset(self):
        result = parse_schedule("2026-12-04T09:00:00+05:30", self.now)
        self.assertEqual(result["due_at"], "2026-12-04T03:30:00+00:00")
        with self.assertRaises(ValueError):
            parse_schedule("2026-12-04T09:00:00", self.now)

    def test_relative_day_is_elapsed_duration_across_spring_forward(self):
        now = datetime(2026, 3, 7, 12, 0, tzinfo=ZoneInfo("America/New_York"))
        result = parse_schedule("in 1 day", now)
        self.assertEqual(result["due_at"], "2026-03-08T17:00:00+00:00")
        self.assertEqual(result["utc_offset"], "-0400")

    def test_relative_hour_can_cross_fall_back_fold(self):
        now = datetime(2026, 11, 1, 1, 30, tzinfo=ZoneInfo("America/New_York"), fold=0)
        result = parse_schedule("in 1 hour", now)
        self.assertEqual(result["due_at"], "2026-11-01T06:30:00+00:00")
        self.assertEqual(result["utc_offset"], "-0500")

    def test_explicit_iana_timezone_uses_dst_rules(self):
        now = datetime(2026, 3, 7, 12, 0, tzinfo=ZoneInfo("America/New_York"))
        result = parse_schedule("tomorrow at 9am America/New_York", now)
        self.assertEqual(result["due_at"], "2026-03-08T13:00:00+00:00")
        self.assertEqual(result["timezone"], "America/New_York")
        self.assertEqual(result["utc_offset"], "-0400")

    def test_nonexistent_spring_forward_time_is_rejected(self):
        now = datetime(2026, 3, 7, 12, 0, tzinfo=ZoneInfo("America/New_York"))
        with self.assertRaisesRegex(ValueError, "does not exist"):
            parse_schedule("tomorrow at 2:30am America/New_York", now)

    def test_ambiguous_fall_back_time_requires_explicit_offset(self):
        now = datetime(2026, 10, 31, 12, 0, tzinfo=ZoneInfo("America/New_York"))
        with self.assertRaisesRegex(ValueError, "occurs twice"):
            parse_schedule("tomorrow at 1:30am America/New_York", now)

    def test_unknown_iana_timezone_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown IANA timezone"):
            parse_schedule("tomorrow at 9am Mars/Olympus", self.now)

    def test_rejects_past_and_ambiguous_schedules(self):
        for expression in ("today at 7am", "tomorrow", "soon", "in zero minutes", "in 0 hours"):
            with self.subTest(expression=expression):
                with self.assertRaises(ValueError):
                    parse_schedule(expression, self.now)

    def test_rejects_invalid_times_and_large_durations(self):
        for expression in ("tomorrow at 25:00", "tomorrow at 9:75", "in 400 days", "in 13pm"):
            with self.subTest(expression=expression):
                with self.assertRaises(ValueError):
                    parse_schedule(expression, self.now)

    def test_rejects_naive_reference_clock(self):
        with self.assertRaises(ValueError):
            parse_schedule("in 20 minutes", datetime(2026, 12, 2, 8, 0))


if __name__ == "__main__":
    unittest.main()
