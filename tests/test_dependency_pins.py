import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DependencyPinTests(unittest.TestCase):
    def _pins(self, filename):
        lines = [
            line.strip() for line in (ROOT / filename).read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertTrue(lines)
        for line in lines:
            self.assertIn("==", line, f"{filename} contains a non-exact dependency pin: {line}")
            self.assertNotIn(">=", line)
            self.assertNotIn("<=", line)
        return lines

    def test_core_dependencies_are_exactly_pinned(self):
        pins = self._pins("requirements.txt")
        self.assertIn("requests==2.34.2", pins)
        self.assertIn("pypdf==7.2.0", pins)
        self.assertIn("python-docx==1.2.0", pins)
        self.assertIn("cryptography==50.0.2", pins)
        self.assertIn("psutil==7.2.2", pins)
        self.assertIn("tzdata==2026.6", pins)

    def test_system_dependencies_are_exactly_pinned(self):
        pins = self._pins("system-requirements-pinned.txt")
        self.assertNotIn("psutil==7.2.2", pins)
        self.assertIn("Pillow==13.0.0", pins)

    def test_optional_security_and_notification_dependencies_are_pinned(self):
        self.assertEqual(self._pins("security-requirements.txt"), ["sqlcipher3==0.6.5"])
        self.assertEqual(self._pins("notification-requirements.txt"), ["winotify==1.1.0"])

    def test_audit_and_lock_generation_workflows_exist(self):
        self.assertTrue((ROOT / "audit_dependencies.bat").is_file())
        self.assertTrue((ROOT / "lock_dependencies.bat").is_file())
        self.assertTrue((ROOT / "pyproject.toml").is_file())


if __name__ == "__main__":
    unittest.main()
