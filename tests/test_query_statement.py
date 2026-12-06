import io
import unittest
from contextlib import redirect_stdout

from query_statement import main, query_statement


class QueryStatementTests(unittest.TestCase):
    def test_query_uses_module_code_and_statement_number(self):
        result = query_statement("50001", "1.59")

        self.assertIn("Theorem 1.59 (Inverse Function Theorem)", result)

    def test_query_supports_other_module_catalogs(self):
        result = query_statement("50003", "12.10")

        self.assertIn("Primary Decomposition Theorem", result)
        self.assertIn("Prerequisites:", result)

    def test_root_command_prints_the_query_result(self):
        output = io.StringIO()
        with redirect_stdout(output):
            main(["50001", "1.59"])

        self.assertIn("Theorem 1.59", output.getvalue())

    def test_module_code_must_have_five_digits(self):
        with self.assertRaisesRegex(ValueError, "exactly five digits"):
            query_statement("5001", "1.59")

    def test_unknown_module_is_reported(self):
        with self.assertRaisesRegex(FileNotFoundError, "No module catalog"):
            query_statement("99999", "1.1")

    def test_unknown_statement_is_reported(self):
        with self.assertRaisesRegex(KeyError, "No theorem"):
            query_statement("50001", "99.99")


if __name__ == "__main__":
    unittest.main()
