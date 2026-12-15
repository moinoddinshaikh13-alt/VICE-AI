import unittest

from vice.system_controls import parse_system_control_command


class SystemControlCommandParsingTests(unittest.TestCase):
    def test_visible_window_resolution_rejects_ambiguous_titles(self):
        from unittest.mock import patch
        from vice.system_controls import resolve_visible_window
        with patch("vice.system_controls.list_visible_windows", return_value=[
            {"title": "Notepad", "hwnd": 10, "pid": 100},
            {"title": "Notepad", "hwnd": 11, "pid": 101},
        ]):
            with self.assertRaisesRegex(RuntimeError, "More than one"):
                resolve_visible_window("Notepad")

    def test_window_close_is_supported_but_only_as_a_normal_close_request(self):
        import inspect
        from vice.system_controls import window_action
        source = inspect.getsource(window_action)
        self.assertIn('"close"', source)
        self.assertIn("window.close()", source)

    def test_explicit_volume_percentage_commands(self):
        cases = (
            ("set volume to 35 percent", "35"),
            ("set the master volume at 80%", "80"),
            ("volume 0", "0"),
        )
        for request, expected in cases:
            with self.subTest(request=request):
                self.assertEqual(
                    parse_system_control_command(request),
                    {"operation": "system_volume", "target": expected},
                )

    def test_explicit_brightness_percentage_commands(self):
        cases = (
            ("set brightness to 70", "70"),
            ("set screen brightness to 45 percent", "45"),
            ("brightness at 100%", "100"),
        )
        for request, expected in cases:
            with self.subTest(request=request):
                self.assertEqual(
                    parse_system_control_command(request),
                    {"operation": "system_brightness", "target": expected},
                )

    def test_out_of_range_percentages_are_not_mutation_requests(self):
        for request in (
            "set volume to 101",
            "set volume to 200 percent",
            "set brightness to 101",
            "set screen brightness to 150%",
        ):
            with self.subTest(request=request):
                self.assertIsNone(parse_system_control_command(request))

    def test_questions_and_non_commands_are_not_system_mutations(self):
        for request in (
            "what is volume",
            "explain screen brightness",
            "how do I change the volume",
            "volume up",
            "make the brightness better",
        ):
            with self.subTest(request=request):
                self.assertIsNone(parse_system_control_command(request))


if __name__ == "__main__":
    unittest.main()
