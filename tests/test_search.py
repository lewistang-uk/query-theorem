"""The TF-IDF search: tokenizing, plural handling, ranking and limits."""

import unittest

from maths_modules.catalog import discover_modules, find_module, load_module
from maths_modules.search import (
    expand_query,
    generic_terms,
    search_catalog,
    search_modules,
    tokenize,
)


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


class GenericWordTests(unittest.TestCase):
    """Words like "theorem" break ties instead of matching on their own."""

    def numbers(self, module, phrase):
        catalog = find_module(module)
        return [r.number for _, r in search_catalog(catalog, phrase, len(catalog.results))]

    def test_results_matching_only_generic_words_are_left_out(self):
        # Without the rule, every theorem in the module matched "theorem".
        self.assertEqual(self.numbers("50003", "spectral theorem"), ["15.5"])

    def test_every_kind_of_result_is_a_generic_word(self):
        kinds = {r.kind for catalog in discover_modules() for r in catalog.results}
        for kind in kinds:
            with self.subTest(kind=kind):
                self.assertLessEqual(set(tokenize(kind)), generic_terms())

    def test_plurals_and_shorthands_of_kinds_count_as_generic(self):
        words = expand_query(tokenize("theorems formulae thm defn"))
        self.assertLessEqual({"theorem", "formula", "definition"}, set(words))
        self.assertEqual(self.numbers("50003", "spectral thm"), ["15.5"])

    def test_modules_without_the_topic_have_no_matches(self):
        # Only the linear algebra modules have a spectral theorem.
        groups = search_modules(discover_modules(), "spectral theorem")
        self.assertEqual(
            {c.slug for c, _ in groups},
            {"MATH50003_Lin_Alg", "MATH40003_Lin_Alg_Groups", "MATH40012_Lin_Alg_Groups_JMC"},
        )
        self.assertEqual(self.numbers("50001", "spectral theorem"), [])

    def test_an_abbreviation_needs_every_word_it_stands_for(self):
        # Analysis II has "function" and "limit", but no moment generating
        # functions and no central limit theorem.
        for phrase in ["mgf", "clt"]:
            with self.subTest(phrase=phrase):
                self.assertEqual(self.numbers("50001", phrase), [])
                self.assertTrue(self.numbers("50010", phrase))

    def test_an_abbreviation_matches_any_of_its_meanings(self):
        abbreviation = self.numbers("50001", "ift")
        self.assertTrue(abbreviation)
        self.assertLessEqual(
            set(abbreviation),
            set(self.numbers("50001", "inverse function")) | set(self.numbers("50001", "implicit function")),
        )

    def test_a_query_of_only_generic_words_still_matches(self):
        self.assertTrue(self.numbers("50003", "lemma"))

    def test_kinds_rank_higher_among_the_topic_matches(self):
        catalog = find_module("50003")
        kinds = [r.kind for _, r in search_catalog(catalog, "jordan theorem", 4)]

        self.assertEqual(kinds, ["Theorem"] * 4)

    def test_the_kind_named_comes_first_even_against_names(self):
        # Definition 11.5 is named "Jordan canonical form", but the query
        # asks for theorems.
        catalog = find_module("50003")
        kinds = [r.kind for _, r in search_catalog(catalog, "jordan theorem", 5)]
        self.assertEqual(kinds, ["Theorem"] * 4 + ["Definition"])

        definitions = [r.kind for _, r in search_catalog(catalog, "eigenvalue definition", 2)]
        self.assertEqual(definitions, ["Definition"] * 2)

    def test_the_closest_name_comes_first(self):
        # Many Analysis II names contain "metric space", such as "Open set
        # in a metric space"; the one that is exactly that comes first.
        self.assertEqual(self.numbers("50001", "metric space")[0], "2.3")
        self.assertEqual(self.numbers("50001", "metric")[:2], ["2.1", "2.3"])

    def test_a_result_named_by_the_query_comes_first(self):
        # Formulas about divergence use the word more often than the theorem.
        self.assertEqual(self.numbers("50004", "divergence theorem")[0], "1.8.6")


class SearchModulesTests(unittest.TestCase):
    def test_groups_matches_by_module_strongest_first(self):
        groups = search_modules(discover_modules(), "heine borel", 2)

        self.assertEqual(groups[0][0].slug, "MATH50001_Analysis_II")
        self.assertEqual(groups[0][1][0][1].number, "2.142")
        self.assertTrue(all(len(matches) <= 2 for _, matches in groups))

    def test_modules_without_matches_are_left_out(self):
        groups = search_modules(discover_modules(), "brachistochrone")

        self.assertEqual([catalog.slug for catalog, _ in groups], ["MATH50004_Multivariable_Calculus"])


class SynonymTests(unittest.TestCase):
    def top(self, module, phrase):
        return search_catalog(find_module(module), phrase, 1)[0][1].number

    def test_british_and_american_spellings_match(self):
        self.assertEqual(tokenize("diagonalisable neighbourhood"), tokenize("diagonalizable neighborhood"))
        self.assertEqual(tokenize("triangularisation"), tokenize("triangularization"))

    def test_common_misspellings_are_corrected(self):
        self.assertEqual(self.top("50003", "cauchy schwartz"), "14.4")

    def test_abbreviations_find_the_named_result(self):
        for module, phrase, number in [
            ("50001", "ivt", "2.197"),
            ("50001", "hb", "2.142"),
            ("50001", "bw", "2.150"),
            ("50003", "jnf", "11.5"),
            ("50003", "rcf", "12.12"),
            ("50013", "clt", "8.1"),
            ("50013", "wlln", "8.14"),
        ]:
            with self.subTest(phrase=phrase):
                self.assertEqual(self.top(module, phrase), number)

    def test_alternative_names_are_searched_too(self):
        self.assertEqual(self.top("50003", "jordan normal form"), "11.5")
        self.assertEqual(self.top("50003", "schur decomposition"), "6.2")

    def test_expansion_keeps_the_original_terms(self):
        self.assertEqual(expand_query(["mgf"]), ["mgf", "moment", "generating", "function"])
        self.assertEqual(expand_query(["compact"]), ["compact"])


if __name__ == "__main__":
    unittest.main()
