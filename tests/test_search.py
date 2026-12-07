"""The TF-IDF search: tokenizing, plural handling, ranking and limits."""

import unittest

from maths_modules.catalog import load_module
from maths_modules.search import search_catalog, tokenize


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


if __name__ == "__main__":
    unittest.main()
