import unittest

from vice.wake_acknowledgements import (
    INITIAL_GREETING,
    WAKE_ACKNOWLEDGEMENTS,
    WakeAcknowledgementPicker,
)


class WakeAcknowledgementPickerTests(unittest.TestCase):
    def test_first_wake_uses_full_initial_greeting(self):
        picker = WakeAcknowledgementPicker(chooser=lambda choices: choices[0])
        self.assertEqual(picker.next(), "Hello sir. How can I help you today?")
        self.assertEqual(INITIAL_GREETING, "Hello sir. How can I help you today?")

    def test_following_wakes_rotate_short_acknowledgements_without_immediate_repeat(self):
        picker = WakeAcknowledgementPicker(chooser=lambda choices: choices[0])
        self.assertEqual(picker.next(), INITIAL_GREETING)
        first = picker.next()
        second = picker.next()
        self.assertIn(first, WAKE_ACKNOWLEDGEMENTS)
        self.assertIn(second, WAKE_ACKNOWLEDGEMENTS)
        self.assertNotEqual(first, second)

    def test_all_acknowledgements_are_short_and_nonempty(self):
        self.assertGreaterEqual(len(WAKE_ACKNOWLEDGEMENTS), 20)
        self.assertTrue(all(value.strip() and len(value) <= 80 for value in WAKE_ACKNOWLEDGEMENTS))


if __name__ == "__main__":
    unittest.main()
