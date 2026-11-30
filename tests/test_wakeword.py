import json
import unittest

from vice.wakeword import _has_wake_word


class WakeWordResultTests(unittest.TestCase):
    def test_detects_wake_word_in_vosk_final_result(self):
        self.assertTrue(_has_wake_word(json.dumps({"text": "hello vice"})))

    def test_detects_exact_word_not_substring(self):
        self.assertFalse(_has_wake_word(json.dumps({"text": "device"})))

    def test_detects_partial_result_before_endpoint(self):
        self.assertTrue(_has_wake_word(json.dumps({"partial": "hello vice"})))

    def test_is_case_insensitive(self):
        self.assertTrue(_has_wake_word(json.dumps({"text": "VICE"})))

    def test_empty_or_invalid_result_is_safe(self):
        self.assertFalse(_has_wake_word(""))
        self.assertFalse(_has_wake_word("not json"))
        self.assertFalse(_has_wake_word(json.dumps({"text": ""})))


if __name__ == "__main__":
    unittest.main()
