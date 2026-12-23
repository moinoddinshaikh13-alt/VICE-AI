import unittest

from vice.transliteration import romanize_hindi_text


class HindiRomanizationTests(unittest.TestCase):
    def test_romanizes_mixed_hinglish_and_applies_known_voice_vocabulary(self):
        source = "हैलो वाइस क्या कर रहे हो? मेरा नाम मोइन है, और तुम मेरे पर्सनल एसिस्टेंट हो."
        expected = "Hello VICE kya kar rahe ho? mera naam Moin hai, aur tum mere personal assistant ho."
        self.assertEqual(romanize_hindi_text(source), expected)

    def test_preserves_existing_english_words_punctuation_and_spacing(self):
        source = "नमस्ते VICE, open Notepad.  अभी!"
        expected = "namaste VICE, open Notepad.  abhi!"
        self.assertEqual(romanize_hindi_text(source), expected)

    def test_leaves_plain_english_unchanged(self):
        source = "Hello VICE, open Notepad."
        self.assertEqual(romanize_hindi_text(source), source)

    def test_preserves_code_switched_hinglish_sentence(self):
        self.assertEqual(
            romanize_hindi_text("कल meeting at 5 बजे है"),
            "kal meeting at 5 baje hai",
        )

    def test_unknown_hindi_words_are_phonetically_transliterated_not_translated(self):
        self.assertEqual(romanize_hindi_text("परिश्रम"), "parishram")
        self.assertEqual(romanize_hindi_text("दुनिया"), "duniya")

    def test_handles_conjuncts_and_final_schwa(self):
        self.assertEqual(romanize_hindi_text("नमस्ते"), "namaste")
        self.assertEqual(romanize_hindi_text("कर"), "kar")


if __name__ == "__main__":
    unittest.main()
