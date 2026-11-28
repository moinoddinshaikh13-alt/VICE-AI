import unittest
from vice.windows_control import ALLOWED_HOTKEYS


class WindowsControlPolicyTests(unittest.TestCase):
    def test_shortcut_allowlist_is_bounded(self):
        self.assertIn(("ctrl", "c"), ALLOWED_HOTKEYS)
        self.assertIn(("alt", "tab"), ALLOWED_HOTKEYS)
        self.assertNotIn(("ctrl", "alt", "delete"), ALLOWED_HOTKEYS)
        self.assertNotIn(("enter",), ALLOWED_HOTKEYS)


if __name__ == "__main__":
    unittest.main()
