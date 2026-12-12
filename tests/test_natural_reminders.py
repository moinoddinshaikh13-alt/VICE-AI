import unittest

from vice.natural_reminders import is_reminder_request, parse_natural_reminder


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
