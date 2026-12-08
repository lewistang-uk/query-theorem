"""The TF-IDF search: tokenizing, plural handling, ranking and limits."""

import unittest

from maths_modules.catalog import discover_modules, load_module
from maths_modules.search import search_catalog, search_modules, tokenize


class SearchTests(unittest.TestCase):
    def test_tokenize_drops_stopwords_and_normalizes_plurals(self):
        self.assertEqual(
            ["eigenvalue", "matrix", "basis", "property"],
            tokenize("The eigenvalues of matrices, bases and properties"),
        )

    def test_plural_query_matches_singular_text(self):
        catalog = load_module("MATH50003_Lin_Alg")
        # Plural folding should make the two searches identical.
        singular = [r.number for _, r in search_catalog(catalog, "eigenvalue")]
        plural = [r.number for _, r in search_catalog(catalog, "eigenvalues")]

        self.assertEqual(singular, plural)

    def test_results_are_limited_and_sorted(self):
        catalog = load_module("MATH50003_Lin_Alg")
        matches = search_catalog(catalog, "linear map matrix basis", limit=5)
        scores = [similarity for similarity, _ in matches]

        self.assertEqual(5, len(matches))
        self.assertEqual(sorted(scores, reverse=True), scores)

    def test_limit_must_be_positive(self):
        catalog = load_module("MATH50003_Lin_Alg")
        with self.assertRaisesRegex(ValueError, "at least 1"):
            search_catalog(catalog, "matrix", limit=0)


class SearchModulesTests(unittest.TestCase):
    def test_groups_matches_by_module_strongest_first(self):
        groups = search_modules(discover_modules(), "heine borel", 2)

        self.assertEqual(groups[0][0].slug, "MATH50001_Analysis_II")
        self.assertEqual(groups[0][1][0][1].number, "2.142")
        self.assertTrue(all(len(matches) <= 2 for _, matches in groups))

    def test_modules_without_matches_are_left_out(self):
        groups = search_modules(discover_modules(), "brachistochrone")

        self.assertEqual([catalog.slug for catalog, _ in groups], ["MATH50004_Multivariable_Calculus"])


if __name__ == "__main__":
    unittest.main()
