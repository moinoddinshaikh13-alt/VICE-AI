import unittest

from vice.response_stream import ThinkStreamFilter, strip_internal_thinking


class ThinkStreamFilterTests(unittest.TestCase):
    def test_removes_inline_reasoning_and_preserves_surrounding_text(self):
        self.assertEqual(
            strip_internal_thinking("Answer first. <think>private reasoning</think> Final point."),
            "Answer first.  Final point.",
        )

    def test_handles_open_and_close_tags_split_at_every_boundary(self):
        chunks = ["Visible ", "<thi", "nk>hidden ", "thought</thi", "nk>", " answer."]
        filter_ = ThinkStreamFilter()
        visible = "".join(filter_.push(chunk) for chunk in chunks) + filter_.flush()
        self.assertEqual(visible, "Visible  answer.")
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

    def test_tag_matching_is_case_insensitive(self):
        self.assertEqual(
            strip_internal_thinking("A<THINK>hidden</THINK>B"),
            "AB",
        )


if __name__ == "__main__":
    unittest.main()
