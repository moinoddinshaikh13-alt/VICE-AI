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


class BackgroundSchedulerStartupTests(unittest.TestCase):
    @patch("vice.startup.os.name", "posix")
    def test_background_worker_registry_controls_are_windows_only(self):
        from vice.startup import (
            scheduler_worker_status, enable_scheduler_worker, disable_scheduler_worker,
        )
        for operation in (scheduler_worker_status, enable_scheduler_worker, disable_scheduler_worker):
            with self.subTest(operation=operation.__name__):
                with self.assertRaises(RuntimeError):
                    operation()

    @unittest.skipUnless(os.name == "nt", "Windows interpreter layout only")
    def test_current_install_contains_worker_interpreter_and_entrypoint(self):
        from vice.startup import _scheduler_worker_paths
        pythonw, entrypoint = _scheduler_worker_paths()
        self.assertTrue(pythonw.is_file())
        self.assertTrue(entrypoint.is_file())

    def test_app_startup_command_preserves_virtual_environment_interpreter(self):
        from pathlib import Path
        from vice.startup import _startup_command

        executable = str(Path("VICE") / ".venv" / "Scripts" / "python.exe")
        base_python = Path("C:/Python312/python.exe")

        def fake_resolve(path, *args, **kwargs):
            if path.name.lower() == "python.exe":
                return base_python
            return path

        with patch("vice.startup.sys.executable", executable), \
             patch("vice.startup.ROOT", Path("VICE")), \
             patch("vice.startup.Path.absolute", autospec=True, side_effect=lambda path, *a, **k: path), \
             patch("vice.startup.Path.resolve", autospec=True, side_effect=fake_resolve), \
             patch("vice.startup.Path.is_file", return_value=True):
            command = _startup_command()
        self.assertIn(executable.lower(), command.lower())
        self.assertIn("launch_vice.py", command.lower())
        self.assertNotIn(str(base_python).lower(), command.lower())

    def test_worker_command_uses_hidden_python_and_repository_entrypoint(self):
        from pathlib import Path
        from vice.startup import _scheduler_worker_command
        executable = str(Path("VICE") / ".venv" / "Scripts" / "python.exe")
        expected_pythonw = str(Path(executable).with_name("pythonw.exe"))
        with patch("vice.startup.sys.executable", executable), \
             patch("vice.startup.ROOT", Path("VICE")), \
             patch("vice.startup.Path.absolute", autospec=True, side_effect=lambda path, *a, **k: path), \
             patch("vice.startup.Path.resolve", autospec=True, side_effect=lambda path, *a, **k: path), \
             patch("vice.startup.Path.is_file", return_value=True):
            command = _scheduler_worker_command()
        self.assertIn(expected_pythonw.lower(), command.lower())
        self.assertIn("scheduler_worker.py", command.lower())


if __name__ == "__main__":
    unittest.main()
