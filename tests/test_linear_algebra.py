"""Checks on the real MATH 50003 Linear Algebra catalog data."""

import unittest
from pathlib import Path

from maths_modules.catalog import load_module
from maths_modules.formatting import format_result


ROOT = Path(__file__).resolve().parents[1] / "catalogs"


class LinearAlgebraTests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_module("MATH50003_Lin_Alg", ROOT)

    def test_catalog_loads_with_resolvable_prerequisites(self):
        self.assertEqual(self.catalog.name, "MATH 50003 - Linear Algebra")
        self.assertEqual(len(self.catalog.results), 106)
        self.assertEqual(self.catalog.get_result("12.10").prerequisites, ("10.1", "12.7"))
        self.assertTrue(
            all(
                prerequisite in self.catalog.results_by_number
                for result in self.catalog.results
                for prerequisite in result.prerequisites
            )
        )

    def test_catalog_includes_all_numbered_definitions(self):
        definitions = [
            result.number for result in self.catalog.results
            if result.kind == "Definition"
        ]

        self.assertEqual(
            definitions,
            [
                "1.1", "1.5", "2.4", "3.1", "4.1", "4.5", "7.4",
                "8.2", "8.4", "8.6", "9.1", "10.2", "11.1", "11.5",
                "11.13", "12.1", "12.3", "12.12", "13.1", "13.3",
                "13.6", "14.1", "14.3", "14.5", "14.8", "14.12",
                "14.16", "15.2", "16.1", "16.3", "16.5", "16.8",
                "16.16", "16.19", "16.24",
            ],
        )

    def test_result_format_includes_prerequisite_names(self):
        formatted = format_result(self.catalog.get_result("12.10"), self.catalog)

        self.assertIn("Theorem 10.1 (Primary Decomposition Theorem)", formatted)
        self.assertIn("Corollary 12.7", formatted)


if __name__ == "__main__":
    unittest.main()
