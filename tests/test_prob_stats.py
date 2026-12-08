"""Checks on the real MATH 40005 Probability and Statistics catalog data.

The module's notes come in two parts that each start their own numbering,
so the Statistics numbers carry the letter "S". The Probability notes begin
at chapter 2.
"""

import unittest
from pathlib import Path

from maths_modules import Query, run_query
from maths_modules.catalog import load_module
from maths_modules.formatting import format_result
from maths_modules.search import search_catalog


ROOT = Path(__file__).resolve().parents[1] / "catalogs"
SLUG = "MATH40005_Prob_Stats"


class ProbabilityAndStatisticsTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_module(SLUG, ROOT)

    def test_catalog_follows_the_chapters_of_each_part(self):
        self.assertEqual(self.catalog.name, "MATH 40005 - Probability and Statistics")
        self.assertEqual(
            [chapter.number for chapter in self.catalog.chapters],
            list(range(2, 15)) + ["S{}".format(number) for number in range(1, 11)],
        )

    def test_the_code_finds_both_parts(self):
        result = run_query(Query("40005", ("5.4.1", "s1.3.4")))

        self.assertIn("Theorem 5.4.1 (Bayes' rule)", result)
        self.assertIn("Theorem S1.3.4 (Chebyshev's Inequality)", result)

    def test_chebyshev_uses_markov(self):
        formatted = format_result(self.catalog.get_result("S1.3.4"), self.catalog)

        self.assertIn("S1.3.1 (Markov's Inequality)", formatted)

    def test_bias_variance_decomposition_lists_its_prerequisites(self):
        self.assertEqual(
            self.catalog.get_result("S1.5.24").prerequisites,
            ("S1.1.5", "S1.5.19", "S1.5.23"),
        )

    def test_named_results_are_found_by_search(self):
        for phrase, number in [
            # Probability
            ("bayes rule", "5.4.1"),
            ("poisson distribution", "7.4.10"),
            ("moment generating function", "13.2.1"),
            ("probability generating function", "13.1.1"),
            # Statistics
            ("chebyshev inequality", "S1.3.4"),
            ("markov inequality", "S1.3.1"),
            ("sample variance", "S1.2.2"),
            ("p-value", "S4.2"),
            ("two-sample t-test", "S4.7.4a"),
            ("bonferroni", "S5.1.1a"),
            ("covariance", "S6.1"),
            ("maximum likelihood estimator", "S8.5"),
        ]:
            with self.subTest(phrase=phrase):
                result = run_query(Query(SLUG, phrase=phrase, limit=1))
                self.assertIn(" {} (".format(number), result)

    def test_latex_markup_does_not_match_queries(self):
        self.assertEqual(search_catalog(self.catalog, "mathrm frac mathbb mathbf"), [])


if __name__ == "__main__":
    unittest.main()
