"""Inline LaTeX: splitting, validation, Markdown escaping and search."""

import unittest
from tempfile import TemporaryDirectory

from maths_modules import find_module, format_result
from maths_modules.catalog import Result, discover_modules, load_catalog
from maths_modules.errors import CatalogError
from maths_modules.latex import check_math, split_math, strip_latex_commands
from maths_modules.search import tokenize

from test_catalog import chapter, write_catalog


class SplitMathTests(unittest.TestCase):
    def test_math_segments_keep_their_dollar_signs(self):
        self.assertEqual(
            split_math(r"If $x_i > 0$ then $\nabla f$."),
            [
                (False, "If "),
                (True, "$x_i > 0$"),
                (False, " then "),
                (True, r"$\nabla f$"),
                (False, "."),
            ],
        )

    def test_text_without_math_is_one_segment(self):
        self.assertEqual(split_math("No math here."), [(False, "No math here.")])

    def test_unmatched_dollar_is_rejected(self):
        check_math(r"Balanced $a$ and $b$.")
        with self.assertRaisesRegex(ValueError, "unmatched"):
            check_math(r"Missing the end: $\nabla f.")

    def test_strip_latex_commands_keeps_arguments(self):
        self.assertEqual(
            strip_latex_commands(r"\operatorname{curl}\mathbf{A}").split(),
            ["{curl}", "{A}"],
        )


class MarkdownMathTests(unittest.TestCase):
    def setUp(self):
        self.catalog = find_module("50003")

    def format_markdown(self, description):
        result = Result("9.9", "Formula", "", description)
        return format_result(result, self.catalog, markdown=True)

    def test_math_is_not_escaped(self):
        formatted = self.format_markdown(r"Here $|\nabla f|^2 = a_i b_i$ holds.")

        self.assertIn(r"$|\nabla f|^2 = a_i b_i$", formatted)

    def test_text_outside_math_is_still_escaped(self):
        formatted = self.format_markdown(r"T* and $x_i$ and |y|.")

        self.assertIn(r"T\* and $x_i$ and \|y\|.", formatted)

    def test_matrix_row_breaks_survive(self):
        # Matrix rows are separated by \\, which Markdown escaping outside
        # math would turn into a single backslash.
        formatted = self.format_markdown(r"$\begin{vmatrix} a & b \\ c & d \end{vmatrix}$")

        self.assertIn(r"a & b \\ c & d", formatted)

    def test_plain_text_prints_latex_source(self):
        result = Result("9.9", "Formula", "", r"Here $\oint_S f\,dS$ holds.")

        self.assertIn(r"$\oint_S f\,dS$", format_result(result, self.catalog))


class LatexSearchTests(unittest.TestCase):
    def test_latex_commands_are_not_search_terms(self):
        self.assertEqual(
            tokenize(r"The $\operatorname{curl}\mathbf{A} = \frac{\partial A_3}{\partial y}$"),
            ["curl"],
        )


class CatalogMathValidationTests(unittest.TestCase):
    def test_unmatched_dollar_in_description_is_rejected(self):
        broken = chapter(1, "1.1")
        broken["results"][0]["description"] = r"Let $x > 0."
        with TemporaryDirectory() as directory:
            path = write_catalog(directory, [broken])

            with self.assertRaisesRegex(CatalogError, "'description' has an unmatched"):
                load_catalog(path)

    def test_every_catalog_has_balanced_math(self):
        # Loading validates every name and description, so loading every
        # module is the whole check.
        self.assertTrue(discover_modules())


if __name__ == "__main__":
    unittest.main()
