import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.diagnostics import (
    OPTIONAL_CAPABILITIES,
    _capability_is_optional,
    _check,
    format_diagnostics,
    run_diagnostics,
)


class LocalDiagnosticsReportTests(unittest.TestCase):
    def test_optional_missing_capabilities_are_not_reported_as_core_failures(self):
        results = [
            _check("Configuration", True, "Required settings present."),
            _check(
                "Desktop keyboard automation (pyautogui)", False,
                "Optional capability is not installed.", optional=True,
            ),
            _check(
                "SQLCipher database encryption", False,
                "Optional capability is not installed.", optional=True,
            ),
        ]

        report = format_diagnostics(results)

        self.assertIn("[OPTIONAL] Desktop keyboard automation", report)
        self.assertIn("[OPTIONAL] SQLCipher database encryption", report)
        self.assertIn("1/3 checks OK.", report)
        self.assertIn("2 optional capability/capabilities not ready.", report)
        self.assertIn("No required checks need attention.", report)
        self.assertNotIn("[NEEDS ATTENTION] Desktop keyboard automation", report)

    def test_report_groups_missing_features_by_existing_installers(self):
        results = [
            _check(label, False, "Not installed.", optional=True)
            for label in (
                "Desktop keyboard automation (pyautogui)",
                "Window title detection (pygetwindow)",
                "Excel workbooks (openpyxl)",
                "Browser automation (playwright)",
                "Windows audio volume (pycaw)",
                "Display brightness (screen_brightness_control)",
                "Image OCR (pytesseract)",
                "Image processing (Pillow)",
                "Windows toast notifications (winotify)",
                "SQLCipher database encryption",
            )
        ]

        report = format_diagnostics(results)

        for installer in (
            "install_desktop.bat",
            "install_document_extras.bat",
            "install_browser.bat",
            "install_system_extras_pinned.bat",
            "install_notifications.bat",
            "install_security_extras.bat",
        ):
            self.assertIn(installer, report)
        self.assertIn("Tesseract OCR engine", report)
        self.assertIn("does not enable database encryption", report)
        self.assertIn("Diagnostics are local; no report was uploaded.", report)

    def test_all_optional_capabilities_have_explicit_module_mapping(self):
        self.assertEqual(len(OPTIONAL_CAPABILITIES), 10)
        self.assertTrue(all(item.get("module") for item in OPTIONAL_CAPABILITIES.values()))

    def test_sqlcipher_is_required_only_when_encryption_is_enabled(self):
        self.assertTrue(_capability_is_optional(
            "SQLCipher database encryption", {"database_encryption_enabled": False}
        ))
        self.assertTrue(_capability_is_optional(
            "SQLCipher database encryption", {}
        ))
        self.assertFalse(_capability_is_optional(
            "SQLCipher database encryption", {"database_encryption_enabled": True}
        ))
        self.assertTrue(_capability_is_optional(
            "Browser automation (playwright)", {"database_encryption_enabled": True}
        ))

    def test_missing_sqlcipher_when_encryption_is_enabled_includes_recovery_guidance(self):
        report = format_diagnostics([
            _check(
                "SQLCipher database encryption", False,
                "Encryption is enabled but the driver is missing.",
            )
        ])

        self.assertIn("[NEEDS ATTENTION] SQLCipher database encryption", report)
        self.assertIn("install_security_extras.bat", report)
        self.assertIn("Encryption is already configured.", report)
        self.assertNotIn("Keep encryption OFF", report)

    def test_invalid_json_root_is_reported_without_crashing_or_contacting_ollama(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "config.json"
            config_path.write_text(json.dumps(["not", "an", "object"]), encoding="utf-8")
            voice = {"checks": [], "listen": False, "wake_word": False, "speak": False}
            with (
                patch("vice.diagnostics.CONFIG_PATH", config_path),
                patch("vice.diagnostics.ROOT", root),
                patch("vice.diagnostics.inspect_voice_setup", return_value=voice),
                patch("vice.diagnostics.sys.platform", "win32"),
                patch("vice.diagnostics.importlib.util.find_spec", return_value=object()),
                patch("vice.diagnostics.urllib.request.urlopen") as urlopen,
            ):
                results = run_diagnostics()

        configuration = next(item for item in results if item["check"] == "Configuration")
        database = next(item for item in results if item["check"] == "Local database")
        self.assertEqual(configuration["status"], "NEEDS ATTENTION")
        self.assertIn("JSON object", configuration["detail"])
        self.assertEqual(database["status"], "NEEDS ATTENTION")
        urlopen.assert_not_called()

    def test_required_failures_remain_needs_attention(self):
        report = format_diagnostics([
            _check("Configuration", False, "Missing required setting.")
        ])

        self.assertIn("[NEEDS ATTENTION] Configuration", report)
        self.assertIn("1 required check(s) need attention.", report)


if __name__ == "__main__":
    unittest.main()
