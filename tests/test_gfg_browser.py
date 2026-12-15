import unittest
from unittest.mock import Mock

from vice.gfg_browser import GFGBrowserCompanion, GFGBrowserError


class GFGBrowserCompanionTests(unittest.TestCase):
    def setUp(self):
        self.browser = Mock()
        self.adapter = GFGBrowserCompanion(self.browser)

    def test_persistent_session_requires_explicit_confirmation(self):
        with self.assertRaises(PermissionError):
            self.adapter.enable_persistent_session(confirmed=False)
        self.browser.set_persistence.assert_not_called()

    def test_persistent_session_uses_vice_owned_profile(self):
        self.browser._profile_path = "VICE_PROFILE"
        result = self.adapter.enable_persistent_session(confirmed=True)
        self.browser.set_persistence.assert_called_once_with(True)
        self.browser.set_gfg_mode.assert_called_once_with(True)
        self.assertTrue(result["persistent"])
        self.assertEqual(result["profile"], "VICE_PROFILE")

    def test_open_dashboard_uses_official_gfg_origin(self):
        self.browser.status.return_value = {"open": True, "url": "https://www.geeksforgeeks.org/", "persistent": False}
        self.browser.unexpected_popups.return_value = []
        self.browser.inspect.return_value = {"url": "https://www.geeksforgeeks.org/", "title": "GeeksforGeeks", "text": "Welcome", "elements": []}
        result = self.adapter.open_dashboard()
        self.browser.set_gfg_mode.assert_called_once_with(True)
        self.browser.navigate.assert_called_once_with("https://www.geeksforgeeks.org/")
        self.assertEqual(result["state"], "PAGE_INSPECTED")


    def test_manual_login_opens_one_exact_same_site_signin_link(self):
        self.browser.status.return_value = {
            "open": True, "url": "https://www.geeksforgeeks.org/", "persistent": True,
        }
        self.browser.inspect.side_effect = [
            {"url": "https://www.geeksforgeeks.org/", "title": "Home", "text": "",
             "elements": [{"id": "v3", "tag": "a", "label": "Sign in",
                           "href": "https://www.geeksforgeeks.org/login/",
                           "click_allowed": False}]},
            {"url": "https://www.geeksforgeeks.org/login/", "title": "Login", "text": "Sign in",
             "elements": [{"id": "v1", "type": "password"}]},
        ]
        self.browser.enable_gfg_manual_auth.return_value = {
            "host": "www.geeksforgeeks.org", "path": "/login/",
            "credentials_read_by_vice": False,
        }
        result = self.adapter.enable_manual_login()
        self.browser.navigate.assert_called_once_with("https://www.geeksforgeeks.org/login/")
        self.browser.enable_gfg_manual_auth.assert_called_once_with()
        self.assertEqual(result["state"], "MANUAL_LOGIN_ENABLED")


    def test_manual_login_falls_back_to_official_auth_subdomain_when_home_has_no_login_link(self):
        self.browser.status.return_value = {
            "open": True, "url": "https://www.geeksforgeeks.org/", "persistent": True,
        }
        self.browser.inspect.side_effect = [
            {"url": "https://www.geeksforgeeks.org/", "title": "Home", "text": "Courses", "elements": []},
            {"url": "https://auth.geeksforgeeks.org/", "title": "Login", "text": "Sign In",
             "elements": [{"id": "v1", "type": "password"}]},
        ]
        self.browser.enable_gfg_manual_auth.return_value = {
            "host": "auth.geeksforgeeks.org", "path": "/", "credentials_read_by_vice": False,
        }
        result = self.adapter.enable_manual_login()
        self.browser.navigate.assert_called_once_with("https://auth.geeksforgeeks.org/")
        self.browser.enable_gfg_manual_auth.assert_called_once_with()
        self.assertEqual(result["state"], "MANUAL_LOGIN_ENABLED")

    def test_inspection_redacts_query_strings_and_does_not_return_page_body(self):
        self.browser.status.return_value = {
            "open": True, "url": "https://www.geeksforgeeks.org/courses/?token=private",
            "persistent": True,
        }
        self.browser.unexpected_popups.return_value = []
        self.browser.inspect.return_value = {
            "url": "https://www.geeksforgeeks.org/courses/?token=private",
            "title": "Courses", "text": "PRIVATE ACCOUNT DETAILS",
            "elements": [{
                "id": "v1", "tag": "a", "label": "Python DSA",
                "href": "https://www.geeksforgeeks.org/course/python/?session=secret",
                "click_allowed": True,
            }],
        }
        result = self.adapter.inspect()
        self.assertNotIn("text", result)
        self.assertNotIn("PRIVATE ACCOUNT DETAILS", str(result))
        self.assertEqual(result["url"], "https://www.geeksforgeeks.org/courses/")
        self.assertEqual(result["links"][0]["destination"], "https://www.geeksforgeeks.org/course/python/")


    def test_unexpected_popup_result_redacts_current_page_query(self):
        self.browser.status.return_value = {
            "open": True, "url": "https://www.geeksforgeeks.org/dashboard/?session=private",
            "persistent": True,
        }
        self.browser.unexpected_popups.return_value = [{"url": "https://ads.example/"}]
        result = self.adapter.inspect()
        self.assertEqual(result["url"], "https://www.geeksforgeeks.org/dashboard/")
        self.assertNotIn("private", str(result))

    def test_inspection_stops_on_unexpected_popup(self):
        self.browser.status.return_value = {"open": True, "url": "https://www.geeksforgeeks.org/", "persistent": True}
        self.browser.unexpected_popups.return_value = [{"url": "https://ads.example/"}]
        result = self.adapter.inspect()
        self.browser.inspect.assert_not_called()
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")

    def test_authentication_required_detected_from_password_field(self):
        self.browser.status.return_value = {"open": True, "url": "https://www.geeksforgeeks.org/login/", "persistent": True}
        self.browser.unexpected_popups.return_value = []
        self.browser.inspect.return_value = {"url": "https://www.geeksforgeeks.org/login/", "title": "Login", "text": "Sign in", "elements": [{"id": "v1", "type": "password"}]}
        self.assertEqual(self.adapter.inspect()["state"], "AUTHENTICATION_REQUIRED")

    def test_open_course_requires_exact_unique_gfg_link(self):
        self.browser.status.return_value = {"open": True, "url": "https://www.geeksforgeeks.org/courses/", "persistent": True}
        self.browser.unexpected_popups.return_value = []
        self.browser.inspect.return_value = {"url": "https://www.geeksforgeeks.org/courses/", "title": "Courses", "text": "Python DSA", "elements": [{"id": "v1", "tag": "a", "label": "Python DSA", "href": "https://www.geeksforgeeks.org/courses/python-dsa/", "click_allowed": True}]}
        result = self.adapter.open_course("Python DSA")
        self.browser.click.assert_called_once_with("v1", "Python DSA", "https://www.geeksforgeeks.org/courses/python-dsa/")
        self.assertEqual(result["state"], "PAGE_INSPECTED")

    def test_external_course_link_is_rejected(self):
        self.browser.status.return_value = {"open": True, "url": "https://www.geeksforgeeks.org/courses/", "persistent": True}
        self.browser.unexpected_popups.return_value = []
        self.browser.inspect.return_value = {"url": "https://www.geeksforgeeks.org/courses/", "title": "Courses", "text": "Python DSA", "elements": [{"id": "v1", "tag": "a", "label": "Python DSA", "href": "https://evil.example/course", "click_allowed": True}]}
        with self.assertRaises(GFGBrowserError):
            self.adapter.open_course("Python DSA")

    def test_explicit_schedule_offset_is_used_instead_of_host_timezone(self):
        from datetime import datetime, timedelta, timezone
        self.browser.status.return_value = {"open": True, "url": "https://www.geeksforgeeks.org/courses/python/", "persistent": True}
        self.browser.unexpected_popups.return_value = []
        self.browser.inspect.return_value = {
            "url": "https://www.geeksforgeeks.org/courses/python/", "title": "Python",
            "text": "Queues - Live Class on 15 Dec 2026 at 6:00 PM", "elements": [],
        }
        self.browser.inspect_gfg_scheduled_class.return_value = {"matched": True, "date_matches": ["15 dec 2026"], "time_matches": ["06:00 pm"]}
        scheduled = datetime(2026, 12, 15, 18, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
        result = self.adapter.inspect_scheduled_class("Queues - Live Class", scheduled)
        self.assertEqual(result["state"], "CLASS_DETAILS_MATCHED")

    def test_schedule_date_matching_accepts_gfg_live_card_compact_date(self):
        from datetime import datetime, timedelta, timezone
        self.browser.status.return_value = {
            "open": True,
            "url": "https://www.geeksforgeeks.org/batch/dsa-with-java-i2it-2026?tab=Live",
            "persistent": True,
        }
        self.browser.unexpected_popups.return_value = []
        self.browser.inspect.return_value = {
            "url": "https://www.geeksforgeeks.org/batch/dsa-with-java-i2it-2026?tab=Live",
            "title": "Placement Training Program",
            "text": "I2IT_java_Lecture 25: Stack Fundamentals & Implementation "
                    "10:00 AM | Dec 15,2026 (IST) Upcoming",
            "elements": [],
        }
        self.browser.inspect_gfg_scheduled_class.return_value = {
            "matched": True,
            "date_matches": ["dec 15,2026"],
            "time_matches": ["10:00 am"],
        }
        result = self.adapter.inspect_scheduled_class(
            "I2IT_java_Lecture 25: Stack Fundamentals & Implementation",
            datetime(2026, 12, 15, 10, 0, tzinfo=timezone(timedelta(hours=5, minutes=30))),
        )
        self.assertTrue(result["title_match"])
        self.assertTrue(result["date_matches"])
        self.assertTrue(result["time_matches"])
        self.assertEqual(result["state"], "CLASS_DETAILS_MATCHED")

    def test_class_title_matching_rejects_partial_word_matches(self):
        from datetime import datetime, timezone
        self.browser.status.return_value = {"open": True, "url": "https://www.geeksforgeeks.org/courses/python/", "persistent": True}
        self.browser.unexpected_popups.return_value = []
        self.browser.inspect.return_value = {
            "url": "https://www.geeksforgeeks.org/courses/python/", "title": "Python",
            "text": "Queueing - Live Class on 15 Dec 2026 at 6:00 PM", "elements": [],
        }
        result = self.adapter.inspect_scheduled_class(
            "Queue", datetime(2026, 12, 15, 18, 0, tzinfo=timezone.utc)
        )
        self.assertFalse(result["title_match"])
        self.assertEqual(result["state"], "NEEDS_USER_ACTION")

    def test_scheduled_class_requires_title_date_and_time(self):
        from datetime import datetime, timezone
        self.browser.status.return_value = {"open": True, "url": "https://www.geeksforgeeks.org/courses/python/", "persistent": True}
        self.browser.unexpected_popups.return_value = []
        self.browser.inspect.return_value = {"url": "https://www.geeksforgeeks.org/courses/python/", "title": "Python", "text": "Queues - Live Class on 15 Dec 2026 at 6:00 PM", "elements": []}
        self.browser.inspect_gfg_scheduled_class.side_effect = [
            {"matched": True, "date_matches": ["15 dec 2026"], "time_matches": ["06:00 pm"]},
            {"matched": False, "date_matches": ["15 dec 2026"], "time_matches": []},
        ]
        result = self.adapter.inspect_scheduled_class("Queues - Live Class", datetime(2026, 12, 15, 18, 0, tzinfo=timezone.utc))
        self.assertEqual(result["state"], "CLASS_DETAILS_MATCHED")
        result = self.adapter.inspect_scheduled_class("Queues - Live Class", "2026-12-15T18:01:00+00:00")
        self.assertNotEqual(result["state"], "CLASS_DETAILS_MATCHED")



    def test_join_privacy_and_session_methods_delegate_to_scoped_browser_api(self):
        self.browser.join_gfg_class.return_value = {"clicked": True, "label": "Join Class"}
        self.browser.inspect_gfg_privacy.return_value = {
            "camera_enabled": False, "microphone_muted": True,
        }
        self.browser.inspect_gfg_session.return_value = {
            "room_visible": True, "session_indicator": True,
        }
        self.assertTrue(self.adapter.join_scheduled_class("Queues")["clicked"])
        self.assertFalse(self.adapter.verify_privacy()["camera_enabled"])
        self.assertTrue(self.adapter.inspect_session("Queues")["room_visible"])
        self.browser.join_gfg_class.assert_called_once_with("Queues")
        self.browser.inspect_gfg_session.assert_called_once_with("Queues")

    def test_recovery_url_strips_query_and_fragment(self):
        self.browser.status.return_value = {
            "open": True,
            "url": "https://www.geeksforgeeks.org/classroom/123/?session=private#player",
        }
        self.assertEqual(
            self.adapter.current_class_url(),
            "https://www.geeksforgeeks.org/classroom/123/",
        )

    def test_recovery_rejects_urls_with_query_or_fragment(self):
        with self.assertRaisesRegex(GFGBrowserError, "without query or fragment"):
            self.adapter.reopen_class_url(
                "https://www.geeksforgeeks.org/classroom/123/?token=secret"
            )

if __name__ == "__main__":
    unittest.main()
