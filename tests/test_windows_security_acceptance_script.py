from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class WindowsSecurityAcceptanceScriptTests(unittest.TestCase):
    def test_standalone_script_bootstraps_repository_import_path(self):
        script = ROOT / "scripts" / "windows_security_acceptance.py"
        code = """
import importlib.util
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
script = root / "scripts" / "windows_security_acceptance.py"
sys.path = [
    item for item in sys.path
    if Path(item or ".").resolve() != root
]
spec = importlib.util.spec_from_file_location("vice_security_acceptance", script)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
assert str(root) in sys.path, sys.path
assert module.REPOSITORY_ROOT == root
"""
        with tempfile.TemporaryDirectory() as working_directory:
            result = subprocess.run(
                [sys.executable, "-c", code, str(ROOT)],
                cwd=working_directory,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
