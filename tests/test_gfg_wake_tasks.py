import os
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from vice.gfg_wake_tasks import (
    _local_start_boundary, _task_name, build_gfg_wake_task_xml,
)


class GFGWakeTaskTests(unittest.TestCase):
    def test_task_name_is_numeric_and_stable(self):
        self.assertEqual(_task_name(12), r"\\VICE AI GFG Class 12")
        with self.assertRaises(ValueError):
            _task_name(0)
        with self.assertRaises(ValueError):
            _task_name("../12")

    def test_local_boundary_converts_the_instant_to_machine_local_time(self):
        value = "2099-12-15T12:30:00+00:00"
        expected = datetime.fromisoformat(value).astimezone().replace(tzinfo=None).isoformat(timespec="seconds")
        self.assertEqual(_local_start_boundary(value), expected)

    @patch("vice.gfg_wake_tasks.os.name", "posix")
    def test_task_registration_is_windows_only(self):
        with self.assertRaises(RuntimeError):
            build_gfg_wake_task_xml(1, "2099-12-15T12:30:00+00:00", user_sid="S-1-5-21-1")

    @unittest.skipUnless(os.name == "nt", "Task Scheduler XML is Windows-only")
    def test_generated_task_xml_is_wake_enabled_and_least_privilege(self):
        from xml.etree import ElementTree as ET
        with patch("vice.gfg_wake_tasks._current_user_sid", return_value="S-1-5-21-1"), \
             patch("vice.gfg_wake_tasks.Path.is_file", return_value=True):
            xml = build_gfg_wake_task_xml(4, "2099-12-15T12:30:00+00:00")
        root = ET.fromstring(xml)
        ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
        self.assertEqual(root.findtext("t:Principals/t:Principal/t:LogonType", namespaces=ns), "InteractiveToken")
        self.assertEqual(root.findtext("t:Principals/t:Principal/t:RunLevel", namespaces=ns), "LeastPrivilege")
        self.assertEqual(root.findtext("t:Settings/t:WakeToRun", namespaces=ns), "true")
        self.assertEqual(root.findtext("t:Settings/t:DisallowStartIfOnBatteries", namespaces=ns), "false")
        self.assertIn("vice.gfg_wake_task", root.findtext("t:Actions/t:Exec/t:Arguments", namespaces=ns))


if __(os.name == "nt", "Task Scheduler XML is Windows-only")
    def test_generated_task_xml_is_wake_enabled_and_least_privilege(self):
        from xml.etree import ElementTree as ET
        with patch("vice.gfg_wake_tasks._current_user_sid", return_value="S-1-5-21-1"), \
             patch("vice.gfg_wake_tasks.Path.is_file", return_value=True):
            xml = build_gfg_wake_task_xml(4, "2099-12-15T12:30:00+00:00")
        root = ET.fromstring(xml)
        ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
        self.assertEqual(root.findtext("t:Principals/t:Principal/t:LogonType", namespaces=ns), "InteractiveToken")
        self.assertEqual(root.findtext("t:Principals/t:Principal/t:RunLevel", namespaces=ns), "LeastPrivilege")
        self.assertEqual(root.findtext("t:Settings/t:WakeToRun", namespaces=ns), "true")
        self.assertEqual(root.findtext("t:Settings/t:DisallowStartIfOnBatteries", namespaces=ns), "false")
        self.assertIn("vice.gfg_wake_task", root.findtext("t:Actions/t:Exec/t:Arguments", namespaces=ns))


if __name__ == "__main__":
    unittest.main()