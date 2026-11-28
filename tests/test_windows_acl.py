import os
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
             patch.object(acl.subprocess, "run", return_value=result) as run:
            self.assertTrue(acl.secure_current_user_acl(self.path))
        command = run.call_args.args[0]
        self.assertEqual(command[0], "icacls.exe")
        self.assertIn("WORKGROUP\\moin:F", command)
        self.assertIn("NT AUTHORITY\\SYSTEM:F", command)
        self.assertNotIn("shell", run.call_args.kwargs)

    def test_directory_acl_sets_child_inheritance_for_user_and_system(self):
        result = Mock(returncode=0, stdout="", stderr="")
        with patch.object(acl.sys, "platform", "win32"), \
             patch.dict(os.environ, {"USERDOMAIN": "D", "USERNAME": "U"}, clear=False), \
             patch.object(acl, "_icacls_executable", return_value="icacls.exe"), \
             patch.object(acl.subprocess, "run", return_value=result) as run:
            acl.secure_current_user_acl(self.path.parent, is_directory=True)
        command = run.call_args.args[0]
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
             patch.object(acl.subprocess, "run", return_value=result):
            with self.assertRaisesRegex(acl.WindowsACLUnavailable, "Access is denied"):
                acl.secure_current_user_acl(self.path)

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


if __name__ == "__main__":
    unittest.main()
