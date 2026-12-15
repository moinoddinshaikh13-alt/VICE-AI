import os
import unittest
from datetime import datetime
from unittest.mock import patch

from vice.gfg_wake_tasks import (
    _local_start_boundary, _task_name, build_gfg_wake_task_xml,
)


class GFGWakeTaskTests(unittest.TestCase):
    def test_task_name_is_numeric_and_stable(self):
        self.assertEqual(_task_name(12), r"\VICE AI GFG Class 12")
        with self.assertRaises(ValueError):
            _task_name(0)
        with self.assertRaises(ValueError):
            _task_name("../12")

    def test_local_boundary_converts_the_instant_to_machine_local_time(self):
        value = "2099-12-15T12:30:00+00:00"
        expected = datetime.fromisoformat(value).astimezone().isoformat(timespec="seconds")
        self.assertEqual(_local_start_boundary(value), expected)

    def test_bulk_enable_refreshes_existing_tasks_and_registers_missing_tasks(self):
        schedules = [
            {"id": 1, "enabled": True, "status": "scheduled", "scheduled_start_utc": "2099-01-01T10:00:00+00:00"},
            {"id": 2, "enabled": True, "status": "scheduled", "scheduled_start_utc": "2099-01-02T10:00:00+00:00"},
        ]
        with patch("vice.gfg_wake_tasks._windows_only"), \
             patch("vice.gfg_wake_tasks.gfg_wake_task_status", side_effect=[
                 {"registered": True}, {"registered": False},
             ]), \
             patch("vice.gfg_wake_tasks.register_gfg_wake_task") as register:
            from vice.gfg_wake_tasks import enable_all_gfg_wake_tasks
            self.assertEqual(enable_all_gfg_wake_tasks(schedules), [2])
        self.assertEqual(register.call_count, 2)
        register.assert_any_call(1, schedules[0]["scheduled_start_utc"])
        register.assert_any_call(2, schedules[1]["scheduled_start_utc"])

    def test_registration_is_not_reported_successful_without_task_query_verification(self):
        from types import SimpleNamespace
        from vice.gfg_wake_tasks import register_gfg_wake_task
        with patch("vice.gfg_wake_tasks._windows_only"), \
             patch("vice.gfg_wake_tasks.build_gfg_wake_task_xml", return_value="<Task />"), \
             patch("vice.gfg_wake_tasks.subprocess.run", return_value=SimpleNamespace(returncode=0)), \
             patch("vice.gfg_wake_tasks._schtasks", return_value="schtasks.exe"), \
             patch("vice.gfg_wake_tasks.gfg_wake_task_status", return_value={"registered": False}):
            with self.assertRaisesRegex(RuntimeError, "could not verify"):
                register_gfg_wake_task(7, "2099-01-01T10:00:00+00:00")

    def test_registration_succeeds_only_after_task_query_verification(self):
        from types import SimpleNamespace
        from vice.gfg_wake_tasks import register_gfg_wake_task
        with patch("vice.gfg_wake_tasks._windows_only"), \
             patch("vice.gfg_wake_tasks.build_gfg_wake_task_xml", return_value="<Task />"), \
             patch("vice.gfg_wake_tasks.subprocess.run", return_value=SimpleNamespace(returncode=0)), \
             patch("vice.gfg_wake_tasks._schtasks", return_value="schtasks.exe"), \
             patch("vice.gfg_wake_tasks.gfg_wake_task_status", return_value={"registered": True}) as status:
            result = register_gfg_wake_task(7, "2099-01-01T10:00:00+00:00")
        status.assert_called_once_with(7)
        self.assertEqual(result, r"\VICE AI GFG Class 7")

    def test_task_registration_is_windows_only(self):
        with patch("vice.gfg_wake_tasks.os.name", "posix"):
            with self.assertRaises(RuntimeError):
                build_gfg_wake_task_xml(
                    1, "2099-12-15T12:30:00+00:00",
                    user_sid="S-1-5-21-1",
                )

    def test_generated_task_xml_is_wake_enabled_and_least_privilege(self):
        from xml.etree import ElementTree as ET
        with patch("vice.gfg_wake_tasks._windows_only"), \
             patch("vice.gfg_wake_tasks.Path.is_file", return_value=True), \
             patch("vice.gfg_wake_tasks._current_user_sid", return_value="S-1-5-21-1"):
            xml = build_gfg_wake_task_xml(4, "2099-12-15T12:30:00+00:00")
        root = ET.fromstring(xml)
        self.assertEqual(root.attrib["version"], "1.3")
        ns = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
        trigger = root.find("t:Triggers/t:TimeTrigger", ns)
        self.assertEqual(
            [child.tag.rsplit("}", 1)[-1] for child in trigger],
            ["Enabled", "StartBoundary"],
        )
        self.assertEqual(
            root.findtext("t:Principals/t:Principal/t:LogonType", namespaces=ns),
            "InteractiveToken",
        )
        self.assertEqual(
            root.findtext("t:Principals/t:Principal/t:RunLevel", namespaces=ns),
            "LeastPrivilege",
        )
        self.assertEqual(
            root.findtext("t:Settings/t:WakeToRun", namespaces=ns), "true"
        )
        self.assertEqual(
            root.findtext("t:Settings/t:DisallowStartIfOnBatteries", namespaces=ns),
            "false",
        )
        self.assertEqual(
            root.findtext("t:Settings/t:RestartOnFailure/t:Interval", namespaces=ns),
            "PT1M",
        )
        self.assertEqual(
            root.findtext("t:Settings/t:RestartOnFailure/t:Count", namespaces=ns),
            "3",
        )
        self.assertIn(
            "vice.gfg_wake_task",
            root.findtext("t:Actions/t:Exec/t:Arguments", namespaces=ns),
        )


if __name__ == "__main__":
    unittest.main()
