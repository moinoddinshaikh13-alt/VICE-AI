import unittest

from vice.dictation import copy_text_to_clipboard


class FakeClipboard:
    def __init__(self):
        self.value = None
        self.updated = False

    def clipboard_clear(self):
        self.value = ""

    def clipboard_append(self, text):
        self.value += text

    def update_idletasks(self):
        self.updated = True


class DictationClipboardTests(unittest.TestCase):
    def test_copies_verbatim_unicode_transcript_without_rewriting(self):
        clipboard = FakeClipboard()
        text = "Hello, नमस्ते! Open the second tab."
        self.assertEqual(copy_text_to_clipboard(clipboard, text), len(text))
        self.assertEqual(clipboard.value, text)
        self.assertTrue(clipboard.updated)

    def test_empty_transcript_is_not_copied(self):
        clipboard = FakeClipboard()
        with self.assertRaisesRegex(ValueError, "no recognized"):
            copy_text_to_clipboard(clipboard, "  ")
        self.assertIsNone(clipboard.value)

    def test_oversized_transcript_is_rejected_without_truncation(self):
        clipboard = FakeClipboard()
        with self.assertRaisesRegex(ValueError, "safety limit"):
            copy_text_to_clipboard(clipboard, "x" * 80_001)
        self.assertIsNone(clipboard.value)


if __name__ == "__main__":
    unittest.main()
