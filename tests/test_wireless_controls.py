import base64
import json
import sys
import unittest
from unittest.mock import patch, Mock

from vice import wireless_controls as wc


class WirelessControlTests(unittest.TestCase):
    def test_non_windows_is_rejected_before_running_commands(self):
        with patch.object(wc.sys, "platform", "linux"), patch.object(wc.subprocess, "run") as run:
            with self.assertRaises(wc.WirelessControlUnavailable):
                wc.wifi_status()
            run.assert_not_called()

    def test_wifi_profiles_parser_returns_names_only(self):
        output = (
            "Profiles on interface Wi-Fi:\n"
            "Group policy profiles (read only)\n"
            "---------------------------------\n"
            "    <None>\n"
            "User profiles\n"
            "-------------\n"
            "    All User Profile     : HomeNetwork\n"
            "    All User Profile     : Campus WiFi\n"
        )
        with patch.object(wc, "_run", return_value=output):
            self.assertEqual(wc.wifi_profiles(), ["HomeNetwork", "Campus WiFi"])

    def test_wifi_connect_refuses_unsaved_profile(self):
        with patch.object(wc, "_run", return_value="All User Profile : Home") as run:
            with self.assertRaises(PermissionError):
                wc.wifi_connect_saved_profile("AttackerNetwork")
            run.assert_called_once_with(["netsh", "wlan", "show", "profiles"])

    def test_wifi_connect_uses_argument_list_and_saved_profile(self):
        output = "All User Profile : Home"
        with patch.object(wc, "_run", side_effect=[output, "Connection request was completed successfully."]) as run:
            result = wc.wifi_connect_saved_profile("Home")
        self.assertIn("accepted", result)
        self.assertEqual(run.call_args_list[1].args[0], ["netsh", "wlan", "connect", "name=Home"])

    def test_profile_name_rejects_control_characters(self):
        with patch.object(wc, "_run", return_value="All User Profile : Home"):
            with self.assertRaises(ValueError):
                wc.wifi_connect_saved_profile("Home\nnetsh wlan disconnect")

    def test_bluetooth_inventory_parses_single_and_multiple_devices(self):
        payload = [
            {"FriendlyName": "Headphones", "InstanceId": "BTH\\DEV_A", "Status": "OK", "Class": "Bluetooth"},
            {"FriendlyName": "Keyboard", "InstanceId": "BTH\\DEV_B", "Status": "Error", "Class": "Bluetooth"},
        ]
        with patch.object(wc, "_run", return_value=json.dumps(payload)):
            devices = wc.bluetooth_devices()
        self.assertEqual([x["name"] for x in devices], ["Headphones", "Keyboard"])

    def test_bluetooth_enable_requires_current_exact_inventory_match(self):
        payload = [{"FriendlyName": "Headphones", "InstanceId": "BTH\\DEV_A", "Status": "OK"}]
        with patch.object(wc, "_run", return_value=json.dumps(payload)) as run:
            with self.assertRaises(PermissionError):
                wc.set_bluetooth_device_enabled("BTH\\NOT_LISTED", True)
        run.assert_called_once()

    def test_bluetooth_enable_uses_encoded_fixed_command(self):
        payload = [{"FriendlyName": "Headphones", "InstanceId": "BTH\\DEV_A", "Status": "OK"}]
        with patch.object(wc, "_run", side_effect=[json.dumps(payload), ""]) as run:
            result = wc.set_bluetooth_device_enabled("BTH\\DEV_A", True)
        self.assertIn("accepted", result)
        command = run.call_args_list[1].args[0]
        self.assertEqual(command[:3], ["powershell.exe", "-NoProfile", "-NonInteractive"])
        self.assertEqual(command[3], "-EncodedCommand")
        script = base64.b64decode(command[4]).decode("utf-16le")
        self.assertIn("Enable-PnpDevice", script)
        self.assertIn("BTH\\DEV_A", script)

    def test_bluetooth_instance_id_quotes_are_escaped(self):
        payload = [{"FriendlyName": "Device", "InstanceId": "BTH\\DEV'X", "Status": "OK"}]
        with patch.object(wc, "_run", side_effect=[json.dumps(payload), ""]) as run:
            wc.set_bluetooth_device_enabled("BTH\\DEV'X", False)
        command = run.call_args_list[1].args[0]
        script = base64.b64decode(command[4]).decode("utf-16le")
        self.assertIn("BTH\\DEV''X", script)


if __name__ == "__main__":
    unittest.main()
