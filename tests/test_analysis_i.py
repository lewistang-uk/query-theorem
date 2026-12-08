"""Checks on the real MATH40002 Analysis I catalog data.

The two terms' notes each start their own chapter numbering, so the Term 2
numbers carry the letter "T". Term 2's first four chapters review Term 1.
"""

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
        self.assertEqual(self.catalog.name, "MATH40002 - Analysis I")
        self.assertEqual(
            [chapter.number for chapter in self.catalog.chapters],
            [1, 2, 3, 4, 5] + ["T{}".format(number) for number in range(1, 24)],
        )

    def test_the_code_finds_both_terms(self):
        result = run_query(Query("MATH40002", ("2.35", "t7.1.1")))

        self.assertIn("Theorem 2.35 (Bolzano-Weierstrass Theorem)", result)
        self.assertIn("Theorem T7.1.1 (Rolle's Theorem)", result)

    def test_term_2_results_list_their_prerequisites(self):
        self.assertEqual(self.catalog.get_result("T7.1.1").prerequisites, ("T3.0.13", "T6.4.2"))
        formatted = format_result(self.catalog.get_result("T8.1.1"), self.catalog)

        self.assertIn("Theorem T7.1.1 (Rolle's Theorem)", formatted)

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
            ("sandwich rule", "2.17"),
            ("ratio test", "4.19"),
            ("leibniz test", "4.16"),
            ("heine", "5.56"),
            ("extreme value theorem", "5.50"),
            ("harmonic series", "4.9"),
            # Term 2
            ("rolle", "T7.1.1"),
            ("mean value theorem", "T8.1.1"),
            ("l'hopital", "T9.0.1"),
            ("darboux", "T8.2.1"),
            ("jensen", "T11.2.3"),
            ("inverse function theorem", "T13.0.5"),
            ("fundamental theorem of calculus", "T16.1.1"),
            ("integration by parts", "T16.3.1"),
            ("weierstrass m-test", "T21.2.1"),
            ("uniform convergence", "T20.2.1"),
        ]:
            with self.subTest(phrase=phrase):
                result = run_query(Query("MATH40002_Analysis_I", phrase=phrase, limit=1))
                self.assertIn(" {} (".format(number), result)

    def test_both_terms_are_found_for_shared_results(self):
        # Term 2 reviews Term 1's continuity results.
        result = run_query(
            Query("MATH40002_Analysis_I", phrase="intermediate value theorem", limit=3)
        )

        self.assertIn(" 5.36 (", result)
        self.assertIn(" T3.0.6 (", result)

    def test_latex_markup_does_not_match_queries(self):
        self.assertEqual(search_catalog(self.catalog, "operatorname mathbb varepsilon"), [])


if __name__ == "__main__":
    unittest.main()
