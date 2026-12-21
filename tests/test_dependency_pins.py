import re
import tomllib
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


    def test_core_manifests_are_identical(self):
        self.assertEqual(
            self._pins("requirements.txt"),
            self._pins("requirements-core.txt"),
        )

    def test_test_extra_matches_requirements_test_manifest(self):
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        extra = pyproject["project"]["optional-dependencies"]["tests"]
        manifest = self._pins("requirements-test.txt")

        def normalize(requirement):
            return re.split(r"[<=>\\[]", requirement.strip().lower(), 1)[0].replace("_", "-")

        self.assertEqual({normalize(item) for item in extra}, {normalize(item) for item in manifest})
        exact_extra = {
            normalize(item): re.search(r"==([^; ]+)", item).group(1)
            for item in extra if "==" in item
        }
        exact_manifest = {
            normalize(item): re.search(r"==([^; ]+)", item).group(1)
            for item in manifest if "==" in item
        }
        for name, version in exact_manifest.items():
            if name in exact_extra:
                self.assertEqual(exact_extra[name], version, f"{name} differs between test dependency declarations")

    def test_security_tool_pin_is_patched_and_consistent(self):
        self.assertIn("uv==0.13.4", self._pins("dev-security-requirements.txt"))
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertIn("uv==0.13.4", pyproject["project"]["optional-dependencies"]["dev-security"])

    def test_flexible_system_pillow_range_accepts_pinned_version(self):
        flexible = (ROOT / "system-requirements.txt").read_text(encoding="utf-8")
        pinned = self._pins("system-requirements-pinned.txt")
        self.assertIn("Pillow>=11,<14", flexible)
        self.assertIn("Pillow==13.0.0", pinned)

    def test_audit_and_lock_generation_workflows_exist(self):
        self.assertTrue((ROOT / "audit_dependencies.bat").is_file())
        self.assertTrue((ROOT / "lock_dependencies.bat").is_file())
        self.assertTrue((ROOT / "pyproject.toml").is_file())


if __name__ == "__main__":
    unittest.main()
