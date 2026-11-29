import unittest

from report_ui import _extract_section


class ReportUiTests(unittest.TestCase):
    def test_extracts_markdown_headings_and_stops_at_next_heading(self):
        summary = (
            "### Overall readiness\n"
            "You are ready for a beginner-level role.\n\n"
            "### Feedback across your answers\n"
            "You explain fundamentals clearly.\n\n"
            "### Strengths\n"
            "You communicate directly."
        )

        readiness = _extract_section(
            summary,
            ["Overall readiness"],
            "missing",
        )
        cross_answer = _extract_section(
            summary,
            ["Feedback across your answers"],
            "missing",
        )

        self.assertEqual(readiness, "You are ready for a beginner-level role.")
        self.assertEqual(cross_answer, "You explain fundamentals clearly.")

    def test_extracts_bold_headings_with_inline_colons(self):
        summary = (
            "**Top 2 Strengths:**\n"
            "- You explain concepts clearly.\n\n"
            "**Top 2 Areas of Improvement:**\n"
            "- You can add a concrete example."
        )

        strengths = _extract_section(summary, ["Top 2 Strengths"], "missing")

        self.assertEqual(strengths, "- You explain concepts clearly.")


if __name__ == "__main__":
    unittest.main()
