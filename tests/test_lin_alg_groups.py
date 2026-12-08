"""Checks on the real MATH 40003 Linear Algebra and Groups catalog data.

The module's notes come in three parts that each start their own numbering,
so the catalog keeps each part's numbers and puts a letter before those of
the later parts: Term 1 as printed, Term 2 linear algebra with "L", and
Groups with "G".
"""

import unittest
from pathlib import Path

from maths_modules import Query, run_query
from maths_modules.catalog import load_module
from maths_modules.formatting import format_result
from maths_modules.search import search_catalog


ROOT = Path(__file__).resolve().parents[1] / "catalogs"
SLUG = "MATH40003_Lin_Alg_Groups"


class LinearAlgebraAndGroupsTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_module(SLUG, ROOT)

    def test_catalog_follows_the_chapters_of_each_part(self):
        self.assertEqual(self.catalog.name, "MATH 40003 - Linear Algebra and Groups")
        self.assertEqual(
            [chapter.number for chapter in self.catalog.chapters],
            [1, 2, 3, 4, "L4", "L5", "L6", "G1", "G2", "G3", "G4"],
        )

    def test_the_code_finds_the_whole_module(self):
        result = run_query(Query("40003", ("g2.1", "L6.5.4")))

        self.assertIn("Theorem G2.1 (Lagrange's Theorem)", result)
        self.assertIn("Theorem L6.5.4 (", result)

    def test_a_part_letter_chapter_is_looked_up(self):
        result = run_query(Query(SLUG, ("G2",)))

        self.assertIn("Lagrange", result)

    # Term 1

    def test_rank_nullity_is_in_term_1_numbering(self):
        self.assertEqual(self.catalog.get_result("4.20").name, "Rank-Nullity Theorem")
        self.assertEqual(self.catalog.chapters_by_result_number["4.20"].number, 4)

    # Groups

    def test_order_of_an_element_divides_group_order_lists_its_prerequisites(self):
        formatted = format_result(self.catalog.get_result("G2.2"), self.catalog)

        self.assertIn("Theorem G1.20 (Powers of an element of finite order)", formatted)
        self.assertIn("Theorem G2.1 (Lagrange's Theorem)", formatted)

    def test_determinant_formula_lists_its_prerequisites(self):
        formatted = format_result(self.catalog.get_result("G4.20"), self.catalog)

        self.assertIn("Theorem G4.18 (The sign is a homomorphism; sign of a cycle)", formatted)
        self.assertIn("Remark G4.19 (Even and odd permutations; alternating group)", formatted)

    # Term 2 linear algebra

    def test_product_formula_lists_its_prerequisites(self):
        formatted = format_result(self.catalog.get_result("L5.2.3"), self.catalog)

        self.assertIn(
            "Lemma L5.2.1 (Determinant of an elementary matrix times a matrix)",
            formatted,
        )
        self.assertIn("Lemma L5.2.2 (Singular products)", formatted)

    def test_spectral_theorem_lists_its_prerequisites(self):
        formatted = format_result(self.catalog.get_result("L6.5.4"), self.catalog)

        self.assertIn("Corollary L6.4.6 (Existence of orthonormal bases)", formatted)
        self.assertIn(
            "Corollary L6.5.2 (A real symmetric matrix has a real eigenvalue)",
            formatted,
        )

    def test_named_results_are_found_by_search(self):
        for phrase, number in [
            # Term 1
            ("rank nullity", "4.20"),
            ("steinitz exchange lemma", "3.23"),
            ("dimension formula sum of subspaces", "3.39"),
            ("dual basis", "4.42"),
            ("reduced row echelon form", "2.38"),
            ("row rank equals column rank", "3.49"),
            # Groups
            ("lagrange", "G2.1"),
            ("fermat little theorem", "G2.2b"),
            ("subgroup test", "G1.16"),
            ("disjoint cycle", "G4.6"),
            ("sign of a permutation", "G4.17"),
            ("dihedral group", "G4.13"),
            ("euler totient", "G1.22b"),
            ("groups of prime order", "G2.4"),
            # Term 2 linear algebra
            ("basis change formula", "L4.4.4"),
            ("vandermonde", "L5.2.5b"),
            ("cramer", "L5.3.3"),
            ("characteristic polynomial", "L6.2.1"),
            ("cauchy schwarz", "L6.4.2"),
            ("gram schmidt", "L6.4.5"),
            ("spectral theorem", "L6.5.4"),
        ]:
            with self.subTest(phrase=phrase):
                result = run_query(Query(SLUG, phrase=phrase, limit=1))
                self.assertIn(" {} (".format(number), result)

    def test_latex_markup_does_not_match_queries(self):
        self.assertEqual(
            search_catalog(self.catalog, "operatorname mathbb varepsilon mathrm frac varphi"),
            [],
        )


if __name__ == "__main__":
    unittest.main()
