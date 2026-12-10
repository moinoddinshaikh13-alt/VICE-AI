import unittest
from vice.speech_text import prepare_speech_text


class SpeechTextTests(unittest.TestCase):
    def test_emojis_are_removed_without_losing_words(self):
        self.assertEqual(prepare_speech_text("I'm VICE! 😊 How can I help?"), "I'm VICE. How can I help.")

    def test_markdown_and_percentages_are_normalized(self):
        result = prepare_speech_text("## Summary\n- **Battery** is 14%.\n- *Ready*.")
        self.assertIn("Battery is 14 percent.", result)
        self.assertIn("Ready.", result)
        self.assertNotIn("##", result)

    def test_code_is_referred_to_in_chat(self):
        result = prepare_speech_text("Here is code:\n```python\nprint('hi')\n```")
        self.assertIn("Code example is shown in the chat.", result)

    def test_urls_are_not_spoken_character_by_character(self):
        self.assertIn("link shown in the chat", prepare_speech_text("Visit https://example.com"))

    def test_arithmetic_operators_are_spoken(self):
        self.assertIn("25 times 16", prepare_speech_text("25*16"))
        self.assertIn("250 plus 150 equals 400", prepare_speech_text("250 + 150 = 400"))
        self.assertIn("10 minus 6", prepare_speech_text("10 - 6"))
        self.assertIn("8 divided by 2", prepare_speech_text("8/2"))

    def test_empty_input(self):
        self.assertEqual(prepare_speech_text(""), "")


if __name__ == "__main__":
    unittest.main()
