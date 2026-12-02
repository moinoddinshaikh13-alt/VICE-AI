import unittest

import main as desktop_main


class DesktopUiRuntimeTests(unittest.TestCase):
    def test_device_drawer_python_version_dependency_is_available(self):
        # ViceApp._build() reads this when constructing the device information drawer.
        self.assertTrue(desktop_main.platform.python_version())


if __name__ == "__main__":
    unittest.main()
