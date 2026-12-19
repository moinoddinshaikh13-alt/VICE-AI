import unittest
from unittest.mock import patch

from vice import power_profiles


class PowerProfileTests(unittest.TestCase):
    def test_reads_active_scheme_guid(self):
        with patch.object(power_profiles.sys, "platform", "win32"), patch.object(
            power_profiles, "_run_powercfg",
            return_value="Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced)",
        ):
            self.assertEqual(
                power_profiles.get_active_power_scheme(),
                "381b4222-f694-41f0-9685-ff5bb260df2e",
            )

    def test_activates_builtin_power_saver_and_returns_previous_plan(self):
        previous = "381b4222-f694-41f0-9685-ff5bb260df2e"
        outputs = [
            f"Power Scheme GUID: {previous} (Balanced)",
            f"Power Schemes (* Active)\n-------------------\nPower Scheme GUID: {previous} (Balanced)\nPower Scheme GUID: {power_profiles.POWER_SAVER_GUID} (Power saver)",
            "",
            f"Power Scheme GUID: {power_profiles.POWER_SAVER_GUID} (Power saver)",
        ]
        with patch.object(power_profiles.sys, "platform", "win32"), patch.object(
            power_profiles, "_run_powercfg", side_effect=outputs
        ) as run:
            self.assertEqual(power_profiles.activate_power_saver(), previous)
        self.assertEqual(run.call_args_list[-2].args[0], ["/setactive", power_profiles.POWER_SAVER_GUID])

    def test_does_not_change_plan_when_power_saver_is_already_active(self):
        active = power_profiles.POWER_SAVER_GUID
        with patch.object(power_profiles.sys, "platform", "win32"), patch.object(
            power_profiles, "_run_powercfg",
            side_effect=[
                f"Power Scheme GUID: {active} (Power saver)",
                f"Power Scheme GUID: {active} (Power saver)",
            ],
        ) as run:
            self.assertEqual(power_profiles.activate_power_saver(), active)
        self.assertEqual(run.call_count, 2)

    def test_missing_power_saver_scheme_is_reported_without_mutation(self):
        previous = "381b4222-f694-41f0-9685-ff5bb260df2e"
        with patch.object(power_profiles.sys, "platform", "win32"), patch.object(
            power_profiles, "_run_powercfg",
            side_effect=[
                f"Power Scheme GUID: {previous} (Balanced)",
                f"Power Scheme GUID: {previous} (Balanced)",
            ],
        ) as run:
            with self.assertRaisesRegex(power_profiles.PowerProfileUnavailable, "not available"):
                power_profiles.activate_power_saver()
        self.assertEqual(run.call_count, 2)

    def test_restores_saved_power_plan_and_verifies_readback(self):
        previous = "381b4222-f694-41f0-9685-ff5bb260df2e"
        with patch.object(power_profiles.sys, "platform", "win32"), patch.object(
            power_profiles, "_run_powercfg",
            side_effect=[
                f"Power Scheme GUID: {power_profiles.POWER_SAVER_GUID} (Power saver)",
                "",
                f"Power Scheme GUID: {previous} (Balanced)",
            ],
        ) as run:
            self.assertTrue(power_profiles.restore_power_scheme(previous))
        self.assertEqual(run.call_args_list[1].args[0], ["/setactive", previous])

    def test_invalid_saved_guid_is_rejected_before_command(self):
        with patch.object(power_profiles, "_run_powercfg") as run:
            with self.assertRaises(ValueError):
                power_profiles.restore_power_scheme("power saver")
        run.assert_not_called()

    def test_failed_readback_attempts_to_restore_previous_plan(self):
        previous = "381b4222-f694-41f0-9685-ff5bb260df2e"
        outputs = [
            f"Power Scheme GUID: {previous} (Balanced)",
            f"Power Scheme GUID: {previous} (Balanced)\nPower Scheme GUID: {power_profiles.POWER_SAVER_GUID} (Power saver)",
            "",
            f"Power Scheme GUID: {previous} (Balanced)",
            "",
        ]
        with patch.object(power_profiles.sys, "platform", "win32"), patch.object(
            power_profiles, "_run_powercfg", side_effect=outputs
        ) as run:
            with self.assertRaisesRegex(power_profiles.PowerProfileUnavailable, "read-back"):
                power_profiles.activate_power_saver()
        self.assertEqual(run.call_args_list[-1].args[0], ["/setactive", previous])


if __name__ == "__main__":
    unittest.main()
