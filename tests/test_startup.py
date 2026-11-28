import os
import unittest
from unittest.mock import patch

from vice.startup import startup_status, enable_startup, disable_startup


class StartupTests(unittest.TestCase):
    @patch("vice.startup.os.name", "posix")
    def test_registry_controls_are_windows_only(self):
        with self.assertRaises(RuntimeError):
            startup_status()
        with self.assertRaises(RuntimeError):
            enable_startup()
        with self.assertRaises(RuntimeError):
            disable_startup()


if __name__ == "__main__":
    unittest.main()
