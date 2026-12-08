"""Checks on the real MATH 40012 Linear Algebra and Groups for JMC catalog data.

The catalog holds two sets of notes. The main notes keep their own numbers.
The 2019-20 notes (Kestner and Evans) come in a linear algebra part and a
groups part that each start their own numbering, so their numbers carry the
letters "A" and "G".
"""

import unittest
from pathlib import Path

from maths_modules import Query, run_query
from maths_modules.catalog import load_module
from maths_modules.formatting import format_result
from maths_modules.search import search_catalog


ROOT = Path(__file__).resolve().parents[1] / "catalogs"
SLUG = "MATH40012_Lin_Alg_Groups_JMC"


class LinAlgGroupsJMCTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_module(SLUG, ROOT)

    def test_catalog_follows_the_chapters_of_the_notes(self):
        self.assertEqual(self.catalog.name, "MATH 40012 - Linear Algebra and Groups for JMC")
        self.assertEqual(
            [chapter.number for chapter in self.catalog.chapters],
            [1, 2, 3, 4, 5, "A2", "A3", "A4", "A5", "A6", "G1", "G2", "G3"],
        )

    def test_rank_nullity_theorem_lists_its_prerequisites(self):
        formatted = format_result(self.catalog.get_result("5.14"), self.catalog)

        self.assertIn("Lemma 4.17 (Extending a linearly independent set to a basis)", formatted)
        self.assertIn("Theorem 4.13 (All bases have size equal to the dimension)", formatted)

    def test_invertibility_criterion_lists_its_prerequisites(self):
        formatted = format_result(self.catalog.get_result("P5"), self.catalog)

        self.assertIn(
            "Lemma L10 (A square matrix is invertible if and only if its RRE form is the identity)",
            formatted,
        )
        self.assertIn(
            "Lemma L7 (Matrices with a non-trivial null vector or zero divisor are not invertible)",
            formatted,
        )

    def test_2019_notes_list_their_prerequisites(self):
        self.assertEqual(
            self.catalog.get_result("a4.2.8a").prerequisites, ("A4.2.8", "A4.2.7")
        )
        formatted = format_result(self.catalog.get_result("G2.0.2a"), self.catalog)

        self.assertIn("G2.0.2 (", formatted)

    def test_the_code_finds_every_set_of_notes(self):
        result = run_query(Query("40012", ("5.14", "A4.2.8", "g2.0.1")))

        self.assertIn("Theorem 5.14 (", result)
        self.assertIn("Theorem A4.2.8 (Rank-Nullity Theorem)", result)
        self.assertIn("Theorem G2.0.1 (Lagrange's Theorem)", result)

    def test_named_results_are_found_by_search(self):
        for phrase, number in [
            # Main notes
            ("change of basis formula", "5.16"),
            ("gaussian elimination", "P2"),
            ("unique expansion in a basis", "4.6"),
            ("dimension of a subspace", "4.18"),
            # 2019-20 linear algebra
            ("spectral theorem", "A6.5.3"),
            ("gram schmidt", "A6.4.5"),
            ("cauchy schwarz", "A6.4.2"),
            ("vandermonde", "A5.2.4b"),
            # 2019-20 groups
            ("lagrange", "G2.0.1"),
            ("fermat little theorem", "G2.0.2a"),
            ("subgroup test", "G1.3.6"),
        ]:
            with self.subTest(phrase=phrase):
                result = run_query(Query(SLUG, phrase=phrase, limit=1))
                self.assertIn(" {} (".format(number), result)

    def test_both_sets_of_notes_are_found_for_shared_results(self):
        for phrase, numbers in [
            ("rank nullity theorem", ("5.14", "A4.2.8")),
            ("steinitz exchange lemma", ("4.10", "A3.6.1")),
            ("kernel and image are subspaces", ("5.3", "A4.2.3")),
            ("inverse of a product", ("L6", "G1.1.5")),
        ]:
            with self.subTest(phrase=phrase):
                result = run_query(Query(SLUG, phrase=phrase, limit=3))
                for number in numbers:
                    self.assertIn(" {} (".format(number), result)

    # The main notes count definitions, lemmas and so on separately in
    # chapters 1-3, so those numbers carry the kind's letter: D1, L6, P2b.
    def test_kind_lettered_numbers_are_looked_up(self):
        result = run_query(Query(SLUG, ("l6", "P2b", "D1")))

        self.assertIn("Lemma L6 (Inverse of a product of matrices)", result)
        self.assertIn("Remark P2b (", result)
        self.assertIn("Definition D1 (", result)

    def test_latex_markup_does_not_match_queries(self):
        self.assertEqual(search_catalog(self.catalog, "operatorname mathbb varepsilon"), [])


if __name__ == "__main__":
    unittest.main()
