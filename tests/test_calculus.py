"""Checks on the real MATH 40004 Calculus and Applications catalog data.

The module's notes come in two parts that each start their own numbering,
so Part II's numbers carry the letter "B". The typed Part I notes stop
after chapter 4; chapters 5-20 come from handwritten notes and follow the
typed notes' contents list.
"""

import unittest
from pathlib import Path

from maths_modules import Query, run_query
from maths_modules.catalog import load_module
from maths_modules.formatting import format_result
from maths_modules.search import search_catalog


ROOT = Path(__file__).resolve().parents[1] / "catalogs"
SLUG = "MATH40004_Calculus"


class CalculusTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_module(SLUG, ROOT)

    def test_catalog_follows_the_chapters_of_each_part(self):
        self.assertEqual(self.catalog.name, "MATH 40004 - Calculus and Applications")
        self.assertEqual(
            [chapter.number for chapter in self.catalog.chapters],
            list(range(1, 21)) + ["B{}".format(number) for number in range(1, 11)],
        )

    def test_the_code_finds_both_parts(self):
        result = run_query(Query("40004", ("3.7", "b2.1")))

        self.assertIn("Theorem 3.7 (", result)
        self.assertIn("Theorem B2.1 (", result)

    def test_mean_value_theorem_uses_rolle(self):
        formatted = format_result(self.catalog.get_result("3.7"), self.catalog)

        self.assertIn("3.6 (Rolle's Theorem)", formatted)

    def test_handwritten_chapters_list_their_prerequisites(self):
        self.assertEqual(self.catalog.get_result("16.3").prerequisites, ("16.2", "10.2"))
        formatted = format_result(self.catalog.get_result("5.18"), self.catalog)

        self.assertIn("3.6 (Rolle's Theorem)", formatted)

    def test_energy_theorem_lists_its_prerequisites(self):
        self.assertEqual(
            self.catalog.get_result("B2.2").prerequisites, ("B2.0c", "B2.0j", "B2.1")
        )

    def test_named_results_are_found_by_search(self):
        for phrase, number in [
            # Part I
            ("rolle", "3.6"),
            ("mean value theorem", "3.7"),
            ("intermediate value theorem", "3.10"),
            ("chain rule", "2.8"),
            ("squeeze theorem", "1.7"),
            ("cauchy mean value theorem", "5.18"),
            ("riemann sum", "7.1"),
            ("fundamental theorem of calculus", "8.3"),
            ("pappus", "12.11"),
            ("ratio test", "13.11"),
            ("radius of convergence", "14.3"),
            ("taylor's theorem with remainder", "16.2"),
            ("riemann lebesgue", "20.5"),
            ("parseval", "20.11"),
            # Part II
            ("convolution theorem", "B2.1"),
            ("integrating factor", "B4.0b"),
            ("wronskian", "B5.2"),
            ("characteristic equation", "B5.3b"),
            ("saddle-node bifurcation", "B8.2b"),
            ("classification of stationary points", "B10.3b"),
        ]:
            with self.subTest(phrase=phrase):
                result = run_query(Query(SLUG, phrase=phrase, limit=1))
                self.assertIn(" {} (".format(number), result)

    def test_latex_markup_does_not_match_queries(self):
        self.assertEqual(search_catalog(self.catalog, "mathrm frac dfrac mathbf"), [])


if __name__ == "__main__":
    unittest.main()
