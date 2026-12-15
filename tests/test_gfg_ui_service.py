import unittest
from unittest.mock import Mock, patch

from vice.supplied_ui.gfg_ui_service import GFGService, GFGTaskWorker
from vice.cancellation import EmergencyStopCoordinator


class GFGTaskWorkerShutdownTests(unittest.TestCase):
    def test_stop_cancels_active_browser_without_disabling_saved_schedule_consent(self):
        worker = GFGTaskWorker()
        browser = Mock()
        service = Mock()
        service.browser = browser
        worker._service = service

        worker.stop()

        self.assertTrue(worker._stopping.is_set())
        browser.cancel.assert_called_once_with()
        service.save_config_updates.assert_not_called()


class GFGServiceSessionVerificationTests(unittest.TestCase):

    def test_signin_result_reports_isolated_browser_engine(self):
        service = GFGService()
        browser = Mock()
        browser.status.return_value = {"browser_engine": "chrome"}
        companion = Mock()
        companion.open_dashboard.return_value = {
            "state": "AUTHENTICATION_REQUIRED",
            "message": "Sign in manually.",
        }
        companion.enable_persistent_session = Mock()
        companion.enable_manual_login.return_value = {"message": "Sign in manually."}
        with patch("vice.supplied_ui.gfg_ui_service.BrowserAutomation", return_value=browser), \
             patch("vice.supplied_ui.gfg_ui_service.GFGBrowserCompanion", return_value=companion):
            result = service.prepare_signin()

        self.assertEqual(result["browser_engine"], "chrome")
        self.assertIn("Google Chrome (VICE profile)", result["message"])

    def test_prepare_signin_opens_auth_when_homepage_is_not_verified_dashboard(self):
        service = GFGService()
        browser = Mock()
        browser.status.return_value = {"browser_engine": "chrome"}
        companion = Mock()
        companion.open_dashboard.return_value = {"state": "PAGE_INSPECTED"}
        companion.enable_manual_login.return_value = {
            "state": "MANUAL_LOGIN_ENABLED", "message": "Sign in manually."
        }
        with patch("vice.supplied_ui.gfg_ui_service.BrowserAutomation", return_value=browser), \
             patch("vice.supplied_ui.gfg_ui_service.GFGBrowserCompanion", return_value=companion):
            result = service.prepare_signin()
        companion.enable_manual_login.assert_called_once_with()
        self.assertEqual(result["state"], "AUTHENTICATION_REQUIRED")
        self.assertIn("Sign in manually.", result["message"])

    def test_new_service_starts_with_no_in_memory_session_authorization(self):
        self.assertFalse(GFGService().session_verified)

    def test_new_signin_attempt_invalidates_previous_verification(self):
        service = GFGService()
        service.session_verified = True
        browser = Mock()
        browser._persistent = True
        companion = Mock()
        companion.open_dashboard.return_value = {"state": "AUTHENTICATION_REQUIRED"}
        with patch("vice.supplied_ui.gfg_ui_service.BrowserAutomation", return_value=browser), \
             patch("vice.supplied_ui.gfg_ui_service.GFGBrowserCompanion", return_value=companion):
            result = service.prepare_signin()
        self.assertEqual(result["state"], "AUTHENTICATION_REQUIRED")
        self.assertFalse(service.session_verified)

    def test_auto_join_rechecks_live_profile_and_rejects_stale_memory_flag(self):
        service = GFGService()
        service.session_verified = True
        probe = Mock()
        probe._persistent = True
        companion = Mock()
        companion.open_dashboard.return_value = {"state": "AUTHENTICATION_REQUIRED"}
        with patch("vice.supplied_ui.gfg_ui_service.load_config", return_value={
                "gfg_wake_to_run_enabled": True, "windows_notifications_enabled": True}), \
             patch("vice.supplied_ui.gfg_ui_service.BrowserAutomation", return_value=probe), \
             patch("vice.supplied_ui.gfg_ui_service.GFGBrowserCompanion", return_value=companion), \
             patch("vice.supplied_ui.gfg_ui_service.save_config_updates") as save:
            with self.assertRaisesRegex(RuntimeError, "could not be re-verified"):
                service.set_auto_join_enabled(True)
        self.assertFalse(service.session_verified)
        probe.shutdown.assert_called_once_with()
        save.assert_not_called()

    def test_auto_join_requires_live_signed_in_dashboard_before_opt_in(self):
        service = GFGService()
        service.session_verified = True
        probe = Mock()
        probe._persistent = True
        companion = Mock()
        companion.open_dashboard.return_value = {"state": "DASHBOARD_OR_COURSES"}
        with patch("vice.supplied_ui.gfg_ui_service.load_config", return_value={
                "gfg_wake_to_run_enabled": True, "windows_notifications_enabled": True}), \
             patch("vice.supplied_ui.gfg_ui_service.BrowserAutomation", return_value=probe), \
             patch("vice.supplied_ui.gfg_ui_service.GFGBrowserCompanion", return_value=companion), \
             patch("vice.supplied_ui.gfg_ui_service.find_spec", return_value=object()), \
             patch("vice.supplied_ui.gfg_ui_service.save_config_updates") as save:
            result = service.set_auto_join_enabled(True)
        self.assertIn("enabled", result["message"].lower())
        save.assert_called_once_with({"gfg_auto_join_enabled": True})
        probe.shutdown.assert_called_once_with()


class GFGServiceEmergencyStopTests(unittest.TestCase):
    def test_emergency_stop_cancels_browser_and_invalidates_session_verification(self):
        service = GFGService.__new__(GFGService)
        service.browser = Mock()
        service.companion = Mock()
        service.session_verified = True
        service.coordinator = EmergencyStopCoordinator()

        result = service.emergency_stop()

        service.browser.cancel.assert_called_once_with()
        self.assertFalse(service.session_verified)
        self.assertIn("paused", result["message"].lower())

    def test_resume_resets_browser_cancel_but_requires_signin_reverification(self):
        service = GFGService.__new__(GFGService)
        service.browser = Mock()
        service.session_verified = True
        service.coordinator = EmergencyStopCoordinator()
        service.coordinator.stop()

        result = service.resume()

        service.browser.resume.assert_called_once_with()
        self.assertFalse(service.session_verified)
        self.assertIn("verification", result["message"].lower())

    def test_emergency_stop_without_open_browser_is_safe(self):
        service = GFGService.__new__(GFGService)
        service.browser = None
        service.companion = None
        service.session_verified = False
        service.coordinator = EmergencyStopCoordinator()

        result = service.emergency_stop()

        self.assertIn("paused", result["message"].lower())


if __name__ == "__main__":
    unittest.main()
