import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from maths_modules.cli import main as module_cli_main
from query_statement import main, query_module, query_statement


class QueryTests(unittest.TestCase):
    def test_query_uses_module_code_and_statement_number(self):
        result = query_statement("50001", "1.59")

        self.assertIn("Theorem 1.59 (Inverse Function Theorem)", result)

    def test_query_supports_other_module_catalogs(self):
        result = query_statement("50003", "12.10")

        self.assertIn("Primary Decomposition Theorem", result)
        self.assertIn("Prerequisites:", result)

    def test_query_returns_multiple_results_in_requested_order(self):
        result = query_module("50003", "12.4", "9.2", "12.15")

        result_positions = [
            result.index("Proposition 12.4"),
            result.index("Proposition 9.2"),
            result.index("Proposition 12.15"),
        ]
        self.assertEqual(sorted(result_positions), result_positions)
        self.assertEqual(2, result.count("\n\n"))

    def test_query_returns_all_results_for_a_module(self):
        result = query_module("50003")

        self.assertIn("Chapter 12: Cyclic Decomposition and Rational Canonical Form", result)
        self.assertIn("Theorem 12.10 (Rational Canonical Form Theorem)", result)

    def test_module_query_matches_module_cli_output(self):
        output = io.StringIO()
        with patch("sys.argv", ["maths_modules", "MATH50003_Lin_Alg"]):
            with redirect_stdout(output):
                module_cli_main()

        self.assertEqual(query_module("50003") + "\n", output.getvalue())

    def test_query_returns_all_results_for_a_chapter(self):
        result = query_statement("50003", "12")

        self.assertIn("Chapter 12: Cyclic Decomposition and Rational Canonical Form", result)
        self.assertIn("Proposition 12.4", result)
        self.assertIn("Theorem 12.10 (Rational Canonical Form Theorem)", result)
        self.assertNotIn("Theorem 13.", result)

    def test_root_command_prints_the_query_result(self):
        output = io.StringIO()
        with redirect_stdout(output):
            main(["50001", "1.59"])

        self.assertIn("Theorem 1.59", output.getvalue())

    def test_root_command_prints_chapter_results(self):
        output = io.StringIO()
        with redirect_stdout(output):
            main(["50003", "12"])

        self.assertIn("Chapter 12:", output.getvalue())
        self.assertIn("Theorem 12.10", output.getvalue())

    def test_root_command_accepts_multiple_results_in_requested_order(self):
        output = io.StringIO()
        with redirect_stdout(output):
            main(["50003", "12.4", "9.2", "12.15"])

        result = output.getvalue()
        result_positions = [
            result.index("Proposition 12.4"),
            result.index("Proposition 9.2"),
            result.index("Proposition 12.15"),
        ]
        self.assertEqual(sorted(result_positions), result_positions)

    def test_module_code_must_have_five_digits(self):
        with self.assertRaisesRegex(ValueError, "exactly five digits"):
            query_statement("5001", "1.59")

    def test_unknown_module_is_reported(self):
        with self.assertRaisesRegex(FileNotFoundError, "No module catalog"):
            query_statement("99999", "1.1")

    def test_unknown_statement_is_reported(self):
        with self.assertRaisesRegex(KeyError, "No theorem"):
            query_statement("50001", "99.99")

    def test_unknown_chapter_is_reported(self):
        with self.assertRaisesRegex(KeyError, "No chapter numbered 99"):
            query_statement("50003", "99")


if __name__ == "__main__":
    unittest.main()
