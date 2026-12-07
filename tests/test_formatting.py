"""Plain-text and Markdown rendering, including Markdown escaping."""

import unittest

from maths_modules import find_module, format_catalog, format_result
from maths_modules.formatting import format_module_list, format_search


class FormattingTests(unittest.TestCase):
    def setUp(self):
        self.catalog = find_module("50003")

    # Proposition 15.1 mentions the adjoint "T*", which Markdown would read as
    # the start of italics unless it is escaped.
    def test_text_is_not_escaped(self):
        formatted = format_result(self.catalog.get_result("15.1"), self.catalog)

        self.assertIn("adjoint T* satisfying", formatted)

    def test_markdown_escapes_catalog_text(self):
        formatted = format_result(
            self.catalog.get_result("15.1"), self.catalog, markdown=True
        )

        self.assertIn(r"adjoint T\* satisfying", formatted)

    def test_markdown_bolds_result_names_and_chapter_titles(self):
        formatted = format_catalog(self.catalog, markdown=True)

        self.assertIn("Theorem 12.6 (**Cyclic Decomposition Theorem**):", formatted)
        self.assertIn("Chapter 12: **Cyclic Decomposition and Rational Canonical Form**", formatted)

    def test_markdown_uses_hard_line_breaks(self):
        formatted = format_result(
            self.catalog.get_result("12.10"), self.catalog, markdown=True
        )

        # Two trailing spaces are Markdown's hard line break.
        self.assertIn("  \n  Prerequisites:", formatted)

    def test_search_without_matches(self):
        self.assertEqual(
            "No results found for phrase: 'xyz'.",
            format_search("xyz", [], self.catalog),
        )


    def test_module_list_shows_aliases_under_their_catalog(self):
        listing = format_module_list([find_module("50003"), find_module("50013")])

        self.assertIn(
            "  MATH50003_Lin_Alg: MATH 50003 - Linear Algebra\n"
            "    also MATH 50012 - Linear Algebra for JMC\n"
            "  MATH50013_",
            listing,
        )


if __name__ == "__main__":
    unittest.main()
