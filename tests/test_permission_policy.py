import unittest

from vice.permission_policy import (
    DIRECT_USER_ACTIONS,
    CONFIRMATION_REQUIRED,
    requires_confirmation,
)


class PermissionPolicyTests(unittest.TestCase):
    def test_explicit_low_impact_commands_do_not_prompt_again(self):
        for operation in DIRECT_USER_ACTIONS:
            with self.subTest(operation=operation):
                self.assertFalse(requires_confirmation(operation))

    def test_file_changes_keep_confirmation(self):
        for operation in CONFIRMATION_REQUIRED:
            with self.subTest(operation=operation):
                self.assertTrue(requires_confirmation(operation))

    def test_unrequested_model_generated_action_requires_confirmation(self):
        self.assertTrue(requires_confirmation("open_application", explicitly_requested=False))
        self.assertTrue(requires_confirmation("open_url", explicitly_requested=False))

    def test_unknown_actions_default_to_confirmation(self):
        for operation in (
            "send_email", "enable_camera", "enable_microphone", "share_screen",
            "browser_join_meeting", "submit_form", "make_payment", "browser_allow_domain",
            "browser_submit_form", "browser_download", "browser_upload",
        ):
            with self.subTest(operation=operation):
                self.assertTrue(requires_confirmation(operation))


if __name__ == "__main__":
    unittest.main()
