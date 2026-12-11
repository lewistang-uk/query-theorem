"""Running queries end to end, and parsing the web app's one-line queries."""

import unittest

from maths_modules import InvalidQueryError, NotFoundError, Query, parse_query, run_query


class RunQueryTests(unittest.TestCase):
    def test_single_result(self):
        result = run_query(Query("50001", ("1.59",)))

        self.assertIn("Theorem 1.59 (Inverse Function Theorem)", result)

    def test_result_includes_prerequisites(self):
        result = run_query(Query("50003", ("12.10",)))

        self.assertIn("Primary Decomposition Theorem", result)
        self.assertIn("Prerequisites:", result)

    def test_multiple_results_keep_requested_order(self):
        result = run_query(Query("50003", ("12.4", "9.2", "12.15")))

        positions = [
            result.index("Proposition 12.4"),
            result.index("Proposition 9.2"),
            result.index("Proposition 12.15"),
        ]
        self.assertEqual(sorted(positions), positions)
        # Three results are separated by exactly two blank lines.
        self.assertEqual(2, result.count("\n\n"))

    def test_whole_module(self):
        result = run_query(Query("50003"))

        self.assertIn("Chapter 12: Cyclic Decomposition and Rational Canonical Form", result)
        self.assertIn("Theorem 12.10 (Rational Canonical Form Theorem)", result)

    def test_module_folder_name_is_accepted(self):
        self.assertEqual(
            run_query(Query("50003", ("12.10",))),
            run_query(Query("math50003_lin_alg", ("12.10",))),
        )

    def test_whole_chapter(self):
        result = run_query(Query("50003", ("12",)))

        self.assertIn("Chapter 12: Cyclic Decomposition and Rational Canonical Form", result)
        self.assertIn("Proposition 12.4", result)
        self.assertIn("Theorem 12.10 (Rational Canonical Form Theorem)", result)
        self.assertNotIn("Theorem 13.", result)

    def test_phrase_search_ranks_relevant_results(self):
        result = run_query(Query("50003", phrase="cyclic decomposition"))

        self.assertTrue(result.startswith("Results for phrase 'cyclic decomposition':"))
        self.assertLess(
            result.index("Theorem 12.6 (Cyclic Decomposition Theorem)"),
            result.index("Corollary 12.7 ("),
        )
        self.assertIn("Similarity:", result)

    def test_phrase_search_respects_limit(self):
        result = run_query(Query("50003", phrase="jordan normal form", limit=1))

        self.assertIn("Definition 11.5 (Jordan canonical form)", result)
        self.assertEqual(1, result.count("Prerequisites:"))

    def test_phrase_search_works_for_every_module(self):
        result = run_query(Query("50001", phrase="composition of continuous maps"))

        self.assertIn("(Composition of continuous maps)", result)

    def test_phrase_of_only_stopwords_finds_nothing(self):
        self.assertEqual(
            "No results found for phrase: 'what is the'.",
            run_query(Query("50003", phrase="what is the")),
        )

    def test_phrase_search_can_hide_similarity_scores(self):
        result = run_query(
            Query("50003", phrase="cyclic decomposition"), show_similarity=False
        )

        self.assertIn("Theorem 12.6 (Cyclic Decomposition Theorem)", result)
        self.assertNotIn("Similarity:", result)

    def test_empty_phrase_is_rejected(self):
        with self.assertRaisesRegex(InvalidQueryError, "cannot be empty"):
            run_query(Query("50003", phrase="   "))

    def test_phrase_cannot_be_combined_with_numbers(self):
        with self.assertRaisesRegex(InvalidQueryError, "cannot be combined"):
            Query("50003", ("12.6",), phrase="cyclic")

    def test_module_code_must_have_five_digits(self):
        with self.assertRaisesRegex(InvalidQueryError, "exactly five digits"):
            run_query(Query("5001", ("1.59",)))

    def test_unknown_module_is_reported(self):
        with self.assertRaisesRegex(NotFoundError, "No module catalog"):
            run_query(Query("99999", ("1.1",)))

    def test_unknown_result_is_reported_without_quotes(self):
        with self.assertRaises(NotFoundError) as error:
            run_query(Query("50001", ("99.99",)))

        self.assertEqual(
            "No theorem, proposition, corollary, or lemma numbered 99.99.",
            str(error.exception),
        )

    def test_unknown_chapter_is_reported(self):
        with self.assertRaisesRegex(NotFoundError, "No chapter numbered 99"):
            run_query(Query("50003", ("99",)))


class ParseQueryTests(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(Query("50003", ("12.6", "12.4")), parse_query(" 50003 12.6  12.4 "))

    def test_module_alone(self):
        self.assertEqual(Query("50003"), parse_query("50003"))

    def test_phrase_with_quotes(self):
        self.assertEqual(
            Query("50003", phrase="cyclic decomposition"),
            parse_query('50003 -m "cyclic decomposition"'),
        )

    def test_phrase_with_apostrophe(self):
        self.assertEqual(
            Query("50003", phrase="Sylvester's law"),
            parse_query("50003 --match Sylvester's law"),
        )

    def test_missing_phrase(self):
        with self.assertRaisesRegex(InvalidQueryError, "natural-language search"):
            parse_query("50003 -m")

    def test_flag_after_numbers(self):
        with self.assertRaisesRegex(InvalidQueryError, "natural-language search"):
            parse_query("50003 12.6 -m cyclic")

    def test_empty(self):
        with self.assertRaisesRegex(InvalidQueryError, "Enter a module number"):
            parse_query("   ")


if __name__ == "__main__":
    unittest.main()
