"""Checks on the real MATH 50013 Probability and Statistics for JMC catalog data."""

import unittest
from pathlib import Path

from maths_modules import Query, run_query
from maths_modules.catalog import load_module
from maths_modules.formatting import format_result
from maths_modules.search import search_catalog


ROOT = Path(__file__).resolve().parents[1] / "catalogs"


class ProbabilityStatisticsTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_module("MATH50013_Probability_and_Statistics_for_JMC", ROOT)

    def test_catalog_follows_the_chapters_of_the_notes(self):
        self.assertEqual(
            self.catalog.name, "MATH 50013 - Probability and Statistics for JMC"
        )
        # Chapter 1 of the notes is an introduction with no results.
        self.assertEqual(
            [chapter.number for chapter in self.catalog.chapters], [2, 3, 4, 5, 6, 7, 8]
        )

    # Unnumbered results in the notes get the preceding number plus a letter.
    def test_lettered_results_are_looked_up(self):
        result = run_query(Query("50013", ("2.25", "3.38e")))

        self.assertIn("Theorem 2.25 (Bayes' theorem)", result)
        self.assertIn("Proposition 3.38e (Lack of memory property)", result)

    def test_bayes_theorem_lists_its_prerequisites(self):
        formatted = format_result(self.catalog.get_result("2.25"), self.catalog)

        self.assertIn("Definition 2.14 (Conditional probability)", formatted)
        self.assertIn("Theorem 2.24 (Law of total probability)", formatted)

    def test_named_results_are_found_by_search(self):
        for phrase, number in [
            ("bayes theorem", "2.25"),
            ("law of total probability", "2.24"),
            ("markov inequality", "8.15"),
            ("jensen", "8.16"),
            ("lack of memory", "3.38e"),
            ("chi-square independence", "7.6b"),
            ("maximum likelihood", "5.1g"),
            ("central limit theorem", "8.1"),
            ("slutsky", "8.13b"),
        ]:
            with self.subTest(phrase=phrase):
                result = run_query(Query("50013", phrase=phrase, limit=1))
                self.assertIn(" {} (".format(number), result)

    def test_latex_markup_does_not_match_queries(self):
        self.assertEqual(search_catalog(self.catalog, "operatorname dfrac mathcal"), [])

    # A % inside math must be written \% or KaTeX reads it as a comment.
    def test_percent_signs_in_math_are_escaped(self):
        formatted = format_result(self.catalog.get_result("6.1b"), self.catalog, markdown=True)

        self.assertIn(r"$100(1 - \alpha)\%$", formatted)


if __name__ == "__main__":
    unittest.main()
