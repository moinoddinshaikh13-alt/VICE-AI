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


    def test_read_only_wifi_commands_are_parsed_without_mutation(self):
        self.assertEqual(
            wc.parse_wireless_command("show my Wi-Fi status")["operation"],
            "wifi_status",
        )
        self.assertEqual(
            wc.parse_wireless_command("list saved Wi-Fi profiles")["operation"],
            "wifi_profiles",
        )

    def test_connect_uses_only_one_exact_saved_wifi_profile(self):
        with patch.object(wc, "wifi_profiles", return_value=["Home WiFi", "Office"]):
            parsed = wc.parse_wireless_command("connect to Home WiFi")
        self.assertEqual(parsed["operation"], "wifi_connect_saved_profile")
        self.assertEqual(parsed["target"], "Home WiFi")
        with patch.object(wc, "wifi_profiles", return_value=["Home WiFi", "Home WiFi"]):
            ambiguous = wc.parse_wireless_command("connect to Home WiFi")
        self.assertEqual(ambiguous["kind"], "clarification")
        with patch.object(wc, "wifi_profiles", return_value=["Office"]):
            missing = wc.parse_wireless_command("connect to Home WiFi")
        self.assertEqual(missing["kind"], "clarification")

    def test_wifi_disconnect_is_a_separate_mutating_operation(self):
        self.assertEqual(
            wc.parse_wireless_command("disconnect from Wi-Fi")["operation"],
            "wifi_disconnect",
        )

    def test_bluetooth_inventory_and_status_are_read_only_commands(self):
        self.assertEqual(
            wc.parse_wireless_command("show Bluetooth devices")["operation"],
            "bluetooth_devices",
        )
        self.assertEqual(
            wc.parse_wireless_command("check Bluetooth status")["operation"],
            "bluetooth_status",
        )

    def test_bluetooth_toggle_requires_one_exact_current_device(self):
        devices = [
            {"name": "Sony WH-1000XM5", "instance_id": "BTH\\SONY", "status": "OK"},
            {"name": "Logitech Keyboard", "instance_id": "BTH\\LOGI", "status": "OK"},
        ]
        with patch.object(wc, "bluetooth_devices", return_value=devices):
            parsed = wc.parse_wireless_command("turn off my Sony WH-1000XM5 Bluetooth")
        self.assertEqual(parsed["operation"], "bluetooth_set_enabled")
        self.assertEqual(parsed["target"], "Sony WH-1000XM5")
        self.assertEqual(parsed["destination"], "disable")
        self.assertEqual(parsed["instance_id"], "BTH\\SONY")

    def test_bluetooth_toggle_does_not_guess_missing_or_ambiguous_targets(self):
        devices = [
            {"name": "Headphones Left", "instance_id": "BTH\\LEFT", "status": "OK"},
            {"name": "Headphones Right", "instance_id": "BTH\\RIGHT", "status": "OK"},
        ]
        with patch.object(wc, "bluetooth_devices", return_value=devices):
            missing = wc.parse_wireless_command("turn off my Unknown Bluetooth")
        self.assertEqual(missing["kind"], "clarification")
        with patch.object(wc, "bluetooth_devices", return_value=devices):
            ambiguous = wc.parse_wireless_command("turn off my Headphones Bluetooth")
        self.assertEqual(ambiguous["kind"], "clarification")

    def test_unicode_bluetooth_names_are_matched(self):
        devices = [{"name": "索尼耳机", "instance_id": "BTH\\SONY", "status": "OK"}]
        with patch.object(wc, "bluetooth_devices", return_value=devices):
            parsed = wc.parse_wireless_command("disable my 索尼耳机 Bluetooth")
        self.assertEqual(parsed["operation"], "bluetooth_set_enabled")
        self.assertEqual(parsed["destination"], "disable")


    def test_generic_bluetooth_connect_is_not_misclassified_as_wifi_profile_join(self):
        with patch.object(wc, "wifi_profiles") as profiles:
            self.assertIsNone(wc.parse_wireless_command("connect to my Bluetooth headphones"))
        profiles.assert_not_called()


if __name__ == "__main__":
    unittest.main()
