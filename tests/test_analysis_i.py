"""Checks on the real MATH 40002 Analysis I catalog data."""

import unittest
from pathlib import Path

from maths_modules import Query, run_query
from maths_modules.catalog import load_module
from maths_modules.formatting import format_result
from maths_modules.search import search_catalog


ROOT = Path(__file__).resolve().parents[1] / "catalogs"


class AnalysisITests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_module("MATH40002_Analysis_I", ROOT)

    def test_catalog_follows_the_chapters_of_the_notes(self):
        self.assertEqual(self.catalog.name, "MATH 40002 - Analysis I")
        self.assertEqual(
            [chapter.number for chapter in self.catalog.chapters], [1, 2, 3, 4, 5]
        )

    def test_bolzano_weierstrass_lists_its_prerequisites(self):
        formatted = format_result(self.catalog.get_result("2.35"), self.catalog)

        self.assertIn("Proposition 2.34 (Every sequence has a monotonic subsequence)", formatted)
        self.assertIn("Theorem 2.27 (Monotone convergence theorem)", formatted)

    def test_heine_theorem_lists_its_prerequisites(self):
        formatted = format_result(self.catalog.get_result("5.56"), self.catalog)

        self.assertIn("Theorem 5.48 (Bolzano-Weierstrass characterisation of compact sets)", formatted)
        self.assertIn("Proposition 5.26 (Sequential criterion for continuous functions)", formatted)

    def test_named_results_are_found_by_search(self):
        for phrase, number in [
            ("bolzano weierstrass", "2.35"),
            ("intermediate value theorem", "5.36"),
            ("sandwich rule", "2.17"),
            ("ratio test", "4.19"),
            ("leibniz test", "4.16"),
            ("heine", "5.56"),
            ("extreme value theorem", "5.50"),
            ("harmonic series", "4.9"),
        ]:
            with self.subTest(phrase=phrase):
                result = run_query(Query("MATH40002_Analysis_I", phrase=phrase, limit=1))
                self.assertIn(" {} (".format(number), result)

    def test_latex_markup_does_not_match_queries(self):
        self.assertEqual(search_catalog(self.catalog, "operatorname mathbb varepsilon"), [])


if __name__ == "__main__":
    unittest.main()
