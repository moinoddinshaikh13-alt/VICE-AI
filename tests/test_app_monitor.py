import json
import tempfile
import unittest
from pathlib import Path

from vice.app_monitor import AppMonitor


class AppMonitorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "app_watchlist.json"
        self.processes = [(10, "notepad.exe"), (20, "chrome.exe")]
        self.events = []
        self.monitor = AppMonitor(
            callback=self.events.append,
            watchlist_path=self.path,
            process_provider=lambda: list(self.processes),
        )
        self.addCleanup(self.temp.cleanup)

    def test_add_remove_watchlist_persists(self):
        self.assertTrue(self.monitor.add("notepad.exe"))
        self.assertFalse(self.monitor.add("NOTEPAD.EXE"))
        data = json.loads(self.path.read_text())
        self.assertEqual(data["processes"], ["notepad.exe"])
        self.assertTrue(self.monitor.remove("notepad.exe"))
        self.assertEqual(self.monitor.list_watchlist(), [])

    def test_process_name_validation(self):
        for value in ("", "../secret", "chrome.exe;calc.exe", "C:\\\\Windows\\\\x.exe", "bad name.exe"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.monitor.add(value)

    def test_monitor_reports_only_explicitly_watched_processes(self):
        self.monitor.add("notepad.exe")
        self.assertEqual(self.monitor.poll_once(), [])  # baseline
        self.processes.append((30, "notepad.exe"))
        events = self.monitor.poll_once()
        self.assertEqual(events, [{"event": "started", "pid": 30, "process": "notepad.exe"}])
        self.assertEqual(self.events, events)
        self.processes = [(10, "notepad.exe")]
        events = self.monitor.poll_once()
        self.assertEqual(events, [{"event": "exited", "pid": 30, "process": "notepad.exe"}])

    def test_running_watched_returns_only_watchlist_matches(self):
        self.monitor.add("notepad.exe")
        self.assertEqual(self.monitor.running_watched(), [(10, "notepad.exe")])

    def test_watchlist_file_format_is_validated(self):
        self.path.write_text('{"bad":true}')
        with self.assertRaises(ValueError):
            AppMonitor(watchlist_path=self.path, process_provider=lambda: [])

    def test_watchlist_size_limit_is_enforced(self):
        self.path.write_bytes(b"x" * (16 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "16 KB"):
            AppMonitor(watchlist_path=self.path, process_provider=lambda: [])

    def test_monitor_requires_nonempty_watchlist(self):
        with self.assertRaisesRegex(ValueError, "at least one process"):
            self.monitor.start(5)

    def test_monitor_interval_is_bounded(self):
        with self.assertRaises(ValueError):
            self.monitor.start(1)
        with self.assertRaises(ValueError):
            self.monitor.start(100)

    def test_monitor_start_and_stop(self):
        self.monitor.add("notepad.exe")
        self.assertTrue(self.monitor.start(5))
        self.assertFalse(self.monitor.start(5))
        self.monitor.stop()
        self.assertFalse(self.monitor.is_running())


if __name__ == "__main__":
    unittest.main()
