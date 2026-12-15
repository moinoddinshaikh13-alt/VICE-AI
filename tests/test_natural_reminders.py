import unittest

from datetime import datetime, timedelta, timezone

from vice.natural_reminders import (
    is_reminder_request, parse_natural_reminder,
    is_timer_alarm_request, parse_timer_alarm,
)


class NaturalReminderParsingTests(unittest.TestCase):
    def test_parses_schedule_before_reminder_content(self):
        self.assertEqual(
            parse_natural_reminder("Remind me in 20 minutes to submit assignment"),
            {"schedule": "in 20 minutes", "content": "submit assignment"},
        )

    def test_parses_reminder_content_before_schedule(self):
        self.assertEqual(
            parse_natural_reminder("Remind me to submit assignment tomorrow at 9am"),
            {"schedule": "tomorrow at 9am", "content": "submit assignment"},
        )

    def test_parses_timezone_suffix_and_voice_prefix(self):
        self.assertEqual(
            parse_natural_reminder("Hey VICE, remind me tomorrow at 9am Asia/Kolkata to attend class"),
            {"schedule": "tomorrow at 9am Asia/Kolkata", "content": "attend class"},
        )

    def test_parses_iso_datetime(self):
        self.assertEqual(
            parse_natural_reminder("Remind me 2026-12-13T09:30+05:30 to submit the form"),
            {"schedule": "2026-12-13T09:30+05:30", "content": "submit the form"},
        )

    def test_recognizes_reminder_requests_that_need_clarification(self):
        self.assertTrue(is_reminder_request("Remind me to study"))
        self.assertTrue(is_reminder_request("Hey VICE, remind me tomorrow"))
        self.assertFalse(is_reminder_request("What does a reminder mean?"))

    def test_parses_timer_as_existing_one_time_reminder(self):
        self.assertTrue(is_timer_alarm_request("set a timer for 10 minutes"))
        self.assertEqual(
            parse_timer_alarm("set a timer for 10 minutes to boil eggs"),
            {"kind": "timer", "schedule": "in 10 minutes", "content": "Timer: boil eggs"},
        )
        self.assertEqual(
            parse_timer_alarm("start timer in 2 hours"),
            {"kind": "timer", "schedule": "in 2 hours", "content": "Timer finished"},
        )

    def test_alarm_uses_next_local_occurrence_without_guessing_am_pm(self):
        local = timezone(timedelta(hours=5, minutes=30))
        before_alarm = datetime(2026, 12, 15, 6, 0, tzinfo=local)
        after_alarm = datetime(2026, 12, 15, 8, 0, tzinfo=local)
        self.assertEqual(
            parse_timer_alarm("set an alarm for 7am", before_alarm),
            {"kind": "alarm", "schedule": "today at 7am", "content": "Alarm"},
        )
        self.assertEqual(
            parse_timer_alarm("set an alarm for 7am to wake up", after_alarm),
            {"kind": "alarm", "schedule": "tomorrow at 7am", "content": "Alarm: wake up"},
        )

    def test_incomplete_or_ambiguous_timer_alarm_needs_clarification(self):
        self.assertTrue(is_timer_alarm_request("set a timer"))
        self.assertIsNone(parse_timer_alarm("set a timer"))
        self.assertIsNone(parse_timer_alarm("set an alarm for 7"))

    def test_parses_natural_gfg_class_schedule(self):
        from vice.natural_reminders import parse_natural_gfg_schedule, is_gfg_schedule_request
        request = "Hey VICE, schedule my GeeksforGeeks class for Python DSA called Graph Traversal tomorrow at 9am"
        self.assertTrue(is_gfg_schedule_request(request))
        self.assertEqual(
            parse_natural_gfg_schedule(request),
            {
                "course": "Python DSA",
                "class_title": "Graph Traversal",
                "schedule": "tomorrow at 9am",
            },
        )

    def test_natural_gfg_schedule_requires_course_title_and_exact_time(self):
        from vice.natural_reminders import parse_natural_gfg_schedule, is_gfg_schedule_request
        self.assertTrue(is_gfg_schedule_request("schedule GFG class for Python DSA"))
        self.assertIsNone(parse_natural_gfg_schedule("schedule GFG class for Python DSA"))
        self.assertIsNone(parse_natural_gfg_schedule(
            "schedule GFG class for Python DSA called Graphs sometime tomorrow"
        ))
        self.assertIsNone(parse_natural_gfg_schedule(
            "schedule GFG class for Python DSA called Graphs tomorrow at 9am | unexpected"
        ))

    def test_rejects_vague_repeating_and_incomplete_requests(self):
        for request in (
            "Remind me later",
            "Remind me every day to study",
            "Remind me tomorrow at 9am",
            "Remind me to study sometime tomorrow",
            "",
        ):
            with self.subTest(request=request):
                self.assertIsNone(parse_natural_reminder(request))


if __name__ == "__main__":
    unittest.main()
