import unittest

from vice.response_stream import ThinkStreamFilter, sanitize_response_text, strip_internal_thinking


class ThinkStreamFilterTests(unittest.TestCase):
    def test_removes_inline_reasoning_and_preserves_surrounding_text(self):
        self.assertEqual(
            strip_internal_thinking("Answer first. <think>private reasoning</think> Final point."),
            "Answer first. Final point.",
        )

    def test_handles_open_and_close_tags_split_at_every_boundary(self):
        chunks = ["Visible ", "<thi", "nk>hidden ", "thought</thi", "nk>", " answer."]
        filter_ = ThinkStreamFilter()
        visible = "".join(filter_.push(chunk) for chunk in chunks) + filter_.flush()
        self.assertEqual(visible, "Visible answer.")
        self.assertNotIn("hidden", visible)
        self.assertNotIn("<think>", visible)

    def test_discards_unterminated_reasoning_instead_of_leaking_it(self):
        filter_ = ThinkStreamFilter()
        visible = filter_.push("Visible text <think>private chain")
        visible += filter_.flush()
        self.assertEqual(visible, "Visible text ")

    def test_preserves_partial_tag_when_it_is_not_completed(self):
        filter_ = ThinkStreamFilter()
        visible = filter_.push("Literal marker <thi")
        visible += filter_.flush()
        self.assertEqual(visible, "Literal marker <thi")

    def test_supports_thinking_and_thought_tag_variants_and_stray_closers(self):
        self.assertEqual(
            strip_internal_thinking("A</think><thinking>private</thinking> B <thought>x</thought> C"),
            "AB C",
        )

    def test_complete_reply_sanitizer_applies_thinking_and_echo_filters(self):
        value = "Visible <thought>private</thought> text. [called read_window {target}]"
        self.assertEqual(sanitize_response_text(value), "Visible text.")

    def test_tag_matching_is_case_insensitive(self):
        self.assertEqual(
            strip_internal_thinking("A<THINK>hidden</THINK>B"),
            "AB",
        )



class EchoFilterTests(unittest.TestCase):
    def _filter(self, value, chunk_size):
        from vice.response_stream import EchoFilter
        filter_ = EchoFilter()
        visible = []
        for index in range(0, len(value), chunk_size):
            visible.append(filter_.push(value[index:index + chunk_size]))
        visible.append(filter_.flush())
        return "".join(visible)

    def test_drops_tool_protocol_echoes_without_removing_surrounding_text(self):
        value = 'Reading the page now. [called read_window {"target":"browser"}]\nIt says hi.'
        for chunk_size in (1, 2, 3, 7, 1000):
            with self.subTest(chunk_size=chunk_size):
                self.assertEqual(
                    self._filter(value, chunk_size),
                    "Reading the page now.\nIt says hi.",
                )

    def test_drops_tool_use_lines_but_preserves_ordinary_brackets_and_prose(self):
        value = "Press [Cmd] and [called] it a day. Tool use is fun.\nTool use: draw {json}\nDone."
        self.assertEqual(
            self._filter(value, 2),
            "Press [Cmd] and [called] it a day. Tool use is fun.\nDone.",
        )

    def test_non_echo_partial_prefix_does_not_leave_stale_line_state(self):
        value = "Useful [calculus\n[called read_window {target}]\nNext."
        self.assertEqual(
            self._filter(value, 1),
            "Useful [calculus\nNext.",
        )

    def test_holds_partial_echo_prefix_until_classified(self):
        self.assertEqual(self._filter("Useful text. [cal", 1), "Useful text. [cal")
        self.assertEqual(self._filter("Tool use", 2), "Tool use")


if __name__ == "__main__":
    unittest.main()
