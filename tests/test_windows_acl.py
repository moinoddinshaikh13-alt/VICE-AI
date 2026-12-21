import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from vice import windows_acl as acl


class WindowsACLTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "key.dpapi"
        self.path.write_bytes(b"protected")
        self.addCleanup(self.temp.cleanup)

    def test_non_windows_is_noop(self):
        with patch.object(acl.sys, "platform", "linux"), patch.object(acl.subprocess, "run") as run:
            self.assertFalse(acl.secure_current_user_acl(self.path))
            run.assert_not_called()

    def test_windows_acl_targets_current_user_and_system(self):
        result = Mock(returncode=0, stdout="processed", stderr="")
        env = {"SystemRoot": self.temp.name, "USERDOMAIN": "WORKGROUP", "USERNAME": "moin"}
        with patch.object(acl.sys, "platform", "win32"), \
             patch.dict(os.environ, env, clear=False), \
             patch.object(acl, "_icacls_executable", return_value="icacls.exe"), \
             patch.object(acl.subprocess, "run", side_effect=[result, result]) as run:
            self.assertTrue(acl.secure_current_user_acl(self.path))
        self.assertEqual(run.call_count, 2)
        reset_command = run.call_args_list[0].args[0]
        restrict_command = run.call_args_list[1].args[0]
        self.assertEqual(reset_command, ["icacls.exe", str(self.path), "/reset"])
        self.assertEqual(restrict_command[0:3], [
            "icacls.exe", str(self.path), "/inheritance:r",
        ])
        self.assertIn("WORKGROUP\\moin:F", restrict_command)
        self.assertIn("NT AUTHORITY\\SYSTEM:F", restrict_command)
        self.assertNotIn("shell", run.call_args_list[0].kwargs)
        self.assertNotIn("shell", run.call_args_list[1].kwargs)

    def test_directory_acl_sets_child_inheritance_for_user_and_system(self):
        result = Mock(returncode=0, stdout="", stderr="")
        with patch.object(acl.sys, "platform", "win32"), \
             patch.dict(os.environ, {"USERDOMAIN": "D", "USERNAME": "U"}, clear=False), \
             patch.object(acl, "_icacls_executable", return_value="icacls.exe"), \
             patch.object(acl.subprocess, "run", side_effect=[result, result]) as run:
            acl.secure_current_user_acl(self.path.parent, is_directory=True)
        self.assertEqual(run.call_count, 2)
        command = run.call_args_list[1].args[0]
        self.assertEqual(run.call_args_list[0].args[0][-1], "/reset")
        self.assertIn("D\\U:(OI)(CI)F", command)
        self.assertIn("NT AUTHORITY\\SYSTEM:(OI)(CI)F", command)

    def test_missing_windows_account_fails_closed(self):
        with patch.object(acl.sys, "platform", "win32"), \
             patch.dict(os.environ, {"USERDOMAIN": "", "USERNAME": ""}, clear=False):
            with self.assertRaises(acl.WindowsACLUnavailable):
                acl.secure_current_user_acl(self.path)

    def test_icacls_failure_is_reported(self):
        result = Mock(returncode=1, stdout="", stderr="Access is denied")
        with patch.object(acl.sys, "platform", "win32"), \
             patch.dict(os.environ, {"USERDOMAIN": "D", "USERNAME": "U"}, clear=False), \
             patch.object(acl, "_icacls_executable", return_value="icacls.exe"), \
             patch.object(acl.subprocess, "run", return_value=result) as run:
            with self.assertRaisesRegex(acl.WindowsACLUnavailable, "reset failed: Access is denied"):
                acl.secure_current_user_acl(self.path)
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0][-1], "/reset")

    def test_restrict_failure_is_reported_after_successful_reset(self):
        reset = Mock(returncode=0, stdout="", stderr="")
        restrict = Mock(returncode=1, stdout="", stderr="Access is denied")
        with patch.object(acl.sys, "platform", "win32"), \
             patch.dict(os.environ, {"USERDOMAIN": "D", "USERNAME": "U"}, clear=False), \
             patch.object(acl, "_icacls_executable", return_value="icacls.exe"), \
             patch.object(acl.subprocess, "run", side_effect=[reset, restrict]) as run:
            with self.assertRaisesRegex(acl.WindowsACLUnavailable, "restrict failed: Access is denied"):
                acl.secure_current_user_acl(self.path)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(run.call_args_list[1].args[0][2], "/inheritance:r")

    def test_symlink_target_is_rejected(self):
        link = Path(self.temp.name) / "key-link"
        try:
            link.symlink_to(self.path)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        with patch.object(acl.sys, "platform", "win32"), \
             patch.dict(os.environ, {"USERDOMAIN": "D", "USERNAME": "U"}, clear=False):
            with self.assertRaises(ValueError):
                acl.secure_current_user_acl(link)

    @unittest.skipUnless(sys.platform == "win32", "Windows-only ACL integration test")
    def test_real_icacls_removes_explicit_everyone_entries(self):
        powershell = shutil.which("powershell.exe") or shutil.which("powershell")
        if not powershell:
            self.skipTest("Windows PowerShell is unavailable")
        executable = acl._icacls_executable()
        script = r"""
$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
Write-Output ("CURRENT:" + $identity.User.Value)
$acl = Get-Acl -LiteralPath $env:VICE_ACL_TEST_PATH
foreach ($entry in $acl.Access) {
    $sid = $entry.IdentityReference.Translate([System.Security.Principal.SecurityIdentifier]).Value
    Write-Output ("ACE:" + $sid)
}
"""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            file_target = root / "private-key.dpapi"
            file_target.write_bytes(b"temporary test key")
            directory_target = root / "private-directory"
            directory_target.mkdir()

            for target, is_directory in (
                (file_target, False),
                (directory_target, True),
            ):
                seeded = subprocess.run(
                    [executable, str(target), "/grant:r", "*S-1-1-0:(F)"],
                    capture_output=True, text=True, timeout=15, check=False,
                )
                self.assertEqual(seeded.returncode, 0, seeded.stderr or seeded.stdout)

                self.assertTrue(acl.secure_current_user_acl(target, is_directory=is_directory))

                inspected = subprocess.run(
                    [powershell, "-NoProfile", "-NonInteractive", "-Command", script],
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False,
                    env={**os.environ, "VICE_ACL_TEST_PATH": str(target)},
                )
                self.assertEqual(inspected.returncode, 0, inspected.stderr or inspected.stdout)
                lines = inspected.stdout.splitlines()
                current_sid = next(
                    line.removeprefix("CURRENT:")
                    for line in lines if line.startswith("CURRENT:")
                )
                ace_sids = {
                    line.removeprefix("ACE:")
                    for line in lines if line.startswith("ACE:")
                }
                self.assertTrue(
                    ace_sids,
                    msg=f"PowerShell returned no ACL access entries: {inspected.stdout!r}",
                )
                self.assertEqual(
                    ace_sids, {current_sid, "S-1-5-18"},
                    msg=f"Unexpected protected DACL: {sddl}",
                )


if __name__ == "__main__":
    unittest.main()
