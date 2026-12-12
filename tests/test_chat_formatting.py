import unittest

from vice.chat_formatting import markdown_segments


class MarkdownFormattingTests(unittest.TestCase):
    def test_heading_and_bold_are_formatted_without_markers(self):
        self.assertEqual(
            markdown_segments("## Status\nThis is **ready**."),
            [("Status\n", "heading"), ("This is ", "message"), ("ready", "bold"), (".", "message"), ("\n", "message")],
        )

    def test_lists_keep_order_and_become_readable(self):
        self.assertEqual(
            markdown_segments("- first\n2) second"),
            [("• ", "message"), ("first", "message"), ("\n", "message"),
             ("2. ", "message"), ("second", "message"), ("\n", "message")],
        )

    def test_inline_code_and_italic(self):
        self.assertEqual(
            markdown_segments("Use `/help` and *carefully*."),
            [("Use ", "message"), ("/help", "inline_code"), (" and ", "message"),
             ("carefully", "italic"), (".", "message"), ("\n", "message")],
        )

    def test_fenced_code_block_is_preserved(self):
        self.assertEqual(
            markdown_segments("```python\nprint('VICE')\n```"),
            [("print('VICE')\n", "code")],
        )

    def test_unclosed_code_fence_keeps_remaining_text_as_code(self):
        self.assertEqual(markdown_segments("```\nline"), [("line\n", "code")])


if __name__ == "__main__":
    unittest.main()
