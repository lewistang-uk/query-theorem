"""Checks on the real MATH 50004 Multivariable Calculus catalog data."""

import unittest
from pathlib import Path

from maths_modules import Query, run_query
from maths_modules.catalog import load_module
from maths_modules.formatting import format_result
from maths_modules.search import search_catalog


ROOT = Path(__file__).resolve().parents[1] / "catalogs"


class MultivariableCalculusTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_module("MATH50004_Multivariable_Calculus", ROOT)

    def test_catalog_has_both_parts_of_the_notes(self):
        self.assertEqual(self.catalog.name, "MATH 50004 - Multivariable Calculus")
        self.assertEqual(
            [(chapter.number, chapter.title) for chapter in self.catalog.chapters],
            [(1, "Vector Calculus"), (2, "The Calculus of Variations")],
        )

    # Results use the notes' subsection numbers, such as 1.8.6, so a lookup
    # must treat any number with a dot as a result rather than a chapter.
    def test_subsection_numbers_are_looked_up_as_results(self):
        result = run_query(Query("50004", ("1.8.6", "2.3")))

        self.assertIn("Theorem 1.8.6 (Divergence theorem)", result)
        self.assertIn("Theorem 2.3 (Euler-Lagrange equation)", result)

    def test_stokes_theorem_lists_its_prerequisites(self):
        formatted = format_result(self.catalog.get_result("1.8.11"), self.catalog)

        self.assertIn("Theorem 1.8.1 (Green's theorem in the plane)", formatted)
        self.assertIn("Theorem 1.8.6 (Divergence theorem)", formatted)

    def test_named_theorems_are_found_by_search(self):
        for phrase, number in [
            ("divergence theorem", "1.8.6"),
            ("stokes theorem", "1.8.11"),
            ("isoperimetric inequality", "2.7b"),
            ("brachistochrone", "2.4"),
        ]:
            with self.subTest(phrase=phrase):
                result = run_query(Query("50004", phrase=phrase, limit=1))
                self.assertIn(" {} (".format(number), result)

    def test_latex_markup_does_not_match_queries(self):
        self.assertEqual(search_catalog(self.catalog, "mathbf frac displaystyle"), [])

    # The determinant form of curl separates rows with \\, which must reach
    # KaTeX unescaped.
    def test_matrix_row_breaks_survive_markdown(self):
        result = self.catalog.get_result("1.3.1")
        formatted = format_result(result, self.catalog, markdown=True)

        self.assertIn(r"\mathbf{k} \\ \partial/\partial x", formatted)

    def test_plain_text_prints_latex_source(self):
        formatted = format_result(self.catalog.get_result("1.8.6"), self.catalog)

        self.assertIn(r"$\displaystyle\oint_S", formatted)


if __name__ == "__main__":
    unittest.main()
