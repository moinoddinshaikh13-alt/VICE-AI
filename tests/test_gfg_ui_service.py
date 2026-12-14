import unittest
from unittest.mock import Mock

from vice.supplied_ui.gfg_ui_service import GFGService


class GFGServiceEmergencyStopTests(unittest.TestCase):
    def test_emergency_stop_cancels_browser_and_invalidates_session_verification(self):
        service = GFGService.__new__(GFGService)
        service.browser = Mock()
        service.companion = Mock()
        service.session_verified = True

        result = service.emergency_stop()

        service.browser.cancel.assert_called_once_with()
        self.assertFalse(service.session_verified)
        self.assertIn("paused", result["message"].lower())

    def test_resume_resets_browser_cancel_but_requires_signin_reverification(self):
        service = GFGService.__new__(GFGService)
        service.browser = Mock()
        service.session_verified = True

        result = service.resume()

        service.browser.resume.assert_called_once_with()
        self.assertFalse(service.session_verified)
        self.assertIn("verification", result["message"].lower())

    def test_emergency_stop_without_open_browser_is_safe(self):
        service = GFGService.__new__(GFGService)
        service.browser = None
        service.companion = None
        service.session_verified = False

        result = service.emergency_stop()

        self.assertIn("paused", result["message"].lower())


if __name__ == "__main__":
    unittest.main()
