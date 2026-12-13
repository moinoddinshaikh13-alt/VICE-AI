"""The PySide6 launcher must import without loading Tcl/Tk."""
import subprocess
import sys
import unittest


class PySide6NoTclImportTests(unittest.TestCase):
    def test_main_module_and_v10_launcher_do_not_import_tkinter(self):
        code = (
            "import sys; "
            "import main; "
            "from vice.pyside6_v10 import run_pyside6_v10; "
            "assert 'tkinter' not in sys.modules, 'PySide6 launcher unexpectedly loaded Tcl/Tk'"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=45,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
