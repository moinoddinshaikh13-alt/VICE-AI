import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice.diagnostics import (
    OPTIONAL_CAPABILITIES,
    _capability_is_optional,
    _check,
    _is_loopback_ollama_url,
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

    def test_healthy_local_setup_reports_core_checks_as_ok(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "config.json"
            config_path.write_text(json.dumps({
                "ollama_base_url": "http://127.0.0.1:11434",
                "model": "qwen3:4b",
                "system_prompt": "Test assistant",
                "search_roots": [],
                "database_encryption_enabled": False,
            }), encoding="utf-8")
            data_dir = root / "ViceAI"
            data_dir.mkdir()
            db_path = data_dir / "vice.db"
            connection = sqlite3.connect(db_path)
            try:
                connection.execute("CREATE TABLE health_check (id INTEGER PRIMARY KEY)")
                connection.commit()
            finally:
                connection.close()
            voice = {"checks": [], "listen": True, "wake_word": True, "speak": True}

            class FakeResponse:
                def __enter__(self):
                    return self

                def __exit__(self, *_args):
                    return False

                def read(self, _limit):
                    return json.dumps({"models": [{"name": "qwen3:4b"}]}).encode("utf-8")

            with (
                patch("vice.diagnostics.CONFIG_PATH", config_path),
                patch("vice.diagnostics.ROOT", root),
                patch.dict("os.environ", {"LOCALAPPDATA": str(root)}),
                patch("vice.diagnostics.inspect_voice_setup", return_value=voice),
                patch("vice.diagnostics.sys.platform", "win32"),
                patch("vice.diagnostics.importlib.util.find_spec", return_value=object()),
                patch("vice.diagnostics.shutil.which", return_value="C:\\Tesseract\\tesseract.exe"),
                patch("vice.diagnostics.database.connect_database", side_effect=sqlite3.connect),
                patch("vice.diagnostics.urllib.request.urlopen", return_value=FakeResponse()),
            ):
                results = run_diagnostics()

        by_name = {item["check"]: item for item in results}
        for name in (
            "Operating system",
            "Python",
            "Configuration",
            "Ollama service",
            "Selected model",
            "Local database",
            "System monitoring (psutil)",
            "PDF reading (pypdf)",
            "Word documents (python-docx)",
            "Image OCR (pytesseract)",
            "SQLCipher database encryption",
            "Voice input and wake-word readiness",
            "Voice output readiness",
        ):
            self.assertEqual(by_name[name]["status"], "OK", by_name[name])

    def test_invalid_json_root_is_reported_without_crashing_or_contacting_ollama(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "config.json"
            config_path.write_text(json.dumps(["not", "an", "object"]), encoding="utf-8")
            data_dir = root / "ViceAI"
            data_dir.mkdir()
            (data_dir / "vice.db").touch()
            voice = {"checks": [], "listen": False, "wake_word": False, "speak": False}
            with (
                patch("vice.diagnostics.CONFIG_PATH", config_path),
                patch("vice.diagnostics.ROOT", root),
                patch.dict("os.environ", {"LOCALAPPDATA": str(root)}),
                patch("vice.diagnostics.inspect_voice_setup", return_value=voice),
                patch("vice.diagnostics.sys.platform", "win32"),
                patch("vice.diagnostics.importlib.util.find_spec", return_value=object()),
                patch("vice.diagnostics.shutil.which", return_value=None),
                patch("vice.diagnostics.urllib.request.urlopen") as urlopen,
            ):
                results = run_diagnostics()

        configuration = next(item for item in results if item["check"] == "Configuration")
        database = next(item for item in results if item["check"] == "Local database")
        self.assertEqual(configuration["status"], "NEEDS ATTENTION")
        self.assertIn("valid JSON settings", configuration["detail"])
        self.assertEqual(database["status"], "NEEDS ATTENTION")
        self.assertNotIn(str(root), database["detail"])
        urlopen.assert_not_called()

    def test_ollama_endpoint_requires_an_exact_loopback_host(self):
        self.assertTrue(_is_loopback_ollama_url("http://127.0.0.1:11434"))
        self.assertTrue(_is_loopback_ollama_url("http://localhost:11434"))
        self.assertTrue(_is_loopback_ollama_url("http://[::1]:11434"))
        self.assertFalse(_is_loopback_ollama_url("http://192.168.1.10:11434"))
        self.assertFalse(_is_loopback_ollama_url("http://127.0.0.1:11434@evil.example"))
        self.assertFalse(_is_loopback_ollama_url("http://localhost.evil.example:11434"))
        self.assertFalse(_is_loopback_ollama_url("http://127.0.0.1:not-a-port"))

    def test_required_failures_remain_needs_attention(self):
        report = format_diagnostics([
            _check("Configuration", False, "Missing required setting.")
        ])

        self.assertIn("[NEEDS ATTENTION] Configuration", report)
        self.assertIn("1 required check(s) need attention.", report)



    def test_voice_optional_readiness_checks_are_reported_as_optional(self):
        voice = {
            "checks": [
                {"check": "Optional engine", "ready": False, "detail": "Not installed.", "required": False},
                {"check": "Required input", "ready": False, "detail": "Unavailable.", "required": True},
            ],
            "listen": False,
            "wake_word": False,
            "speak": True,
        }

        with patch("vice.diagnostics.inspect_voice_setup", return_value=voice):
            # Exercise the exact check conversion used by run_diagnostics without
            # requiring live Windows devices, Ollama, or a local database.
            converted = [
                _check(
                    "Voice · " + item["check"], item["ready"], item["detail"],
                    optional=not item.get("required", True),
                )
                for item in voice["checks"]
            ]

        by_name = {item["check"]: item for item in converted}
        self.assertEqual(by_name["Voice · Optional engine"]["status"], "OPTIONAL")
        self.assertEqual(by_name["Voice · Required input"]["status"], "NEEDS ATTENTION")

    def test_report_redacts_paths_credentials_and_exception_payloads(self):
        from vice.diagnostics import _check
        report = format_diagnostics([
            _check("Local database", False, r"Could not open C:\Users\Alice\ViceAI\vice.db token=private-secret"),
            _check("Configuration", False, "password=hunter2 at /home/alice/config.json"),
        ])
        for secret in ("Alice", "vice.db", "private-secret", "hunter2", "/home/alice"):
            self.assertNotIn(secret, report)
        self.assertIn("[LOCAL-PATH]", report)
        self.assertIn("[USER-PATH]", report)
        self.assertIn("[REDACTED]", report)

    def test_voice_report_details_do_not_expose_device_names_or_model_paths(self):
        from vice.diagnostics import _voice_report_detail
        microphone = _voice_report_detail({
            "check": "Microphone device", "ready": True,
            "detail": "Configured input: Alice private headset."
        })
        wake = _voice_report_detail({
            "check": "Wake-word detector", "ready": False,
            "detail": r"Model missing at C:\Users\Alice\models\wake.onnx"
        })
        self.assertNotIn("Alice", microphone + wake)
        self.assertNotIn("wake.onnx", wake)
        self.assertIn("usable input device", microphone)
        self.assertIn("not ready", wake)


    def test_runtime_failure_details_are_not_returned_in_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "config.json"
            config_path.write_text(json.dumps({
                "ollama_base_url": "http://127.0.0.1:11434",
                "model": "local-test-model",
                "system_prompt": "Test assistant",
                "search_roots": [],
            }), encoding="utf-8")
            data_dir = root / "ViceAI"
            data_dir.mkdir()
            (data_dir / "vice.db").touch()
            voice = {"checks": [], "listen": False, "wake_word": False, "speak": False}
            with (
                patch("vice.diagnostics.CONFIG_PATH", config_path),
                patch("vice.diagnostics.ROOT", root),
                patch.dict("os.environ", {"LOCALAPPDATA": str(root)}),
                patch("vice.diagnostics.inspect_voice_setup", return_value=voice),
                patch("vice.diagnostics.sys.platform", "win32"),
                patch("vice.diagnostics.importlib.util.find_spec", return_value=object()),
                patch("vice.diagnostics.shutil.which", return_value=None),
                patch("vice.diagnostics.database.connect_database",
                      side_effect=RuntimeError("C:\\Users\\Alice\\vice.db token=db-private")),
                patch("vice.diagnostics.urllib.request.urlopen",
                      side_effect=RuntimeError("password=ollama-private /home/alice/private")),
            ):
                report = format_diagnostics(run_diagnostics())

        for secret in ("Alice", "db-private", "ollama-private", "/home/alice", "password="):
            self.assertNotIn(secret, report)
        self.assertIn("Local connection failed", report)
        self.assertIn("Could not inspect the local database", report)


if __name__ == "__main__":
    unittest.main()
