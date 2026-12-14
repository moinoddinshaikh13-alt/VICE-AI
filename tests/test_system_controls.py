import unittest

from vice.system_controls import parse_system_control_command


class SystemControlCommandParsingTests(unittest.TestCase):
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
