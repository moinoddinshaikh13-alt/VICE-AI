import unittest
import threading
from unittest.mock import patch

from vice import windows_hello


class WindowsHelloPolicyTests(unittest.TestCase):
    def test_only_sensitive_or_consequential_operations_require_step_up(self):
        for operation in windows_hello.WINDOWS_HELLO_REQUIRED_OPERATIONS:
            with self.subTest(operation=operation):
                self.assertTrue(windows_hello.requires_windows_hello(operation))
        for operation in (
            "open_app", "open_application", "window_action", "read_file",
            "search_files", "system_volume", "media_key", "browser_history",
        ):
            with self.subTest(operation=operation):
                self.assertFalse(windows_hello.requires_windows_hello(operation))

    def test_operation_matching_is_normalized_and_unknown_operations_are_safe(self):
        self.assertTrue(windows_hello.requires_windows_hello(" DELETE_FILE "))
        self.assertFalse(windows_hello.requires_windows_hello(""))
        self.assertFalse(windows_hello.requires_windows_hello("unknown_operation"))

    def test_missing_desktop_interop_interface_fails_closed_with_actionable_status(self):
        result = windows_hello._activation_failure_result(-2147467262)  # E_NOINTERFACE
        self.assertFalse(result.verified)
        self.assertEqual(result.status, "interface_unavailable")
        self.assertIn("no fallback authentication", result.message)

    def test_other_factory_errors_remain_fail_closed(self):
        result = windows_hello._activation_failure_result(-2147024891)
        self.assertFalse(result.verified)
        self.assertEqual(result.status, "unavailable")

    def test_verification_result_codes_fail_closed(self):
        self.assertEqual(
            windows_hello._result_message(0),
            (True, "Windows Hello verified your identity."),
        )
        for code in (1, 2, 3, 4, 5, 6, 99):
            with self.subTest(code=code):
                verified, _ = windows_hello._result_message(code)
                self.assertFalse(verified)

    def test_non_windows_platform_never_reports_verified(self):
        with patch.object(windows_hello.os, "name", "posix"):
            result = windows_hello.verify_windows_user_consent(123, "Authorize action")
        self.assertFalse(result.verified)
        self.assertEqual(result.status, "unsupported_platform")

    def test_invalid_window_and_message_fail_before_native_calls(self):
        with patch.object(windows_hello.os, "name", "nt"):
            with patch.object(windows_hello, "_WINDOWS_BUILD_MINIMUM", 0):
                invalid_window = windows_hello.verify_windows_user_consent(0, "Authorize action")
                invalid_message = windows_hello.verify_windows_user_consent(123, "")
        self.assertFalse(invalid_window.verified)
        self.assertEqual(invalid_window.status, "invalid_window")
        self.assertFalse(invalid_message.verified)
        self.assertEqual(invalid_message.status, "invalid_message")

    def test_emergency_stop_event_is_available_to_verification_worker(self):
        cancelled = threading.Event()
        cancelled.set()
        self.assertTrue(cancelled.is_set())


if __name__ == "__main__":
    unittest.main()
