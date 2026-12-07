"""The command line: arguments, output and error reporting."""

import io
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from maths_modules.cli import main


ROOT = Path(__file__).resolve().parents[1]


def run_main(*argv):
    """Run the CLI with these arguments and return what it printed."""
    output = io.StringIO()
    with redirect_stdout(output):
        main(list(argv))
    return output.getvalue()


class CliTests(unittest.TestCase):
    def run_main_expecting_error(self, *argv):
        """Run the CLI, expect it to exit, and return (exit code, stderr)."""
        error_output = io.StringIO()
        with redirect_stderr(error_output):
            with self.assertRaises(SystemExit) as context:
                main(list(argv))
        return context.exception.code, error_output.getvalue()

    def test_no_arguments_lists_modules(self):
        output = run_main()

        self.assertIn("MATH50001_Analysis_II: MATH 50001 - Analysis II", output)
        self.assertIn("MATH50003_Lin_Alg: MATH 50003 - Linear Algebra", output)

    def test_prints_results_in_requested_order(self):
        output = run_main("50003", "12.4", "9.2", "12.15")

        positions = [
            output.index("Proposition 12.4"),
            output.index("Proposition 9.2"),
            output.index("Proposition 12.15"),
        ]
        self.assertEqual(sorted(positions), positions)

    def test_accepts_module_folder_name(self):
        self.assertEqual(run_main("50003", "12"), run_main("MATH50003_Lin_Alg", "12"))

    def test_phrase_search(self):
        output = run_main("50003", "-m", "cyclic decomposition", "-n", "1")

        self.assertIn("Theorem 12.6 (Cyclic Decomposition Theorem)", output)
        self.assertEqual(1, output.count("Similarity:"))

    def test_phrase_search_cannot_be_combined_with_numbers(self):
        code, error = self.run_main_expecting_error("50003", "12.6", "-m", "cyclic")

        self.assertEqual(2, code)
        self.assertIn("cannot be combined", error)

    def test_phrase_search_needs_a_module(self):
        code, error = self.run_main_expecting_error("-m", "cyclic")

        self.assertEqual(2, code)
        self.assertIn("module is required", error)

    def test_errors_are_reported_without_quotes(self):
        _, error = self.run_main_expecting_error("50001", "99.99")

        self.assertIn("error: No theorem", error)

    def test_query_statement_script_and_package_agree(self):
        # Run both as real subprocesses, since the point is that the two ways
        # of starting the program find the same code.
        def run(*command):
            return subprocess.run(
                [sys.executable, *command, "50003", "12.10"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=True,
            ).stdout

        self.assertEqual(run("query_statement.py"), run("-m", "maths_modules"))


if __name__ == "__main__":
    unittest.main()
