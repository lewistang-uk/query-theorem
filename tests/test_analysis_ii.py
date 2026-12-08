"""Checks on the real MATH 50001 Analysis II catalog data."""

import unittest
from pathlib import Path

from maths_modules.catalog import load_module
from maths_modules.formatting import format_result


ROOT = Path(__file__).resolve().parents[1] / "catalogs"


class AnalysisIITests(unittest.TestCase):
    def setUp(self):
        self.catalog = load_module("MATH50001_Analysis_II", ROOT)

    def test_catalog_contains_both_chapters_in_note_order(self):
        self.assertEqual(self.catalog.name, "MATH 50001 - Analysis II")
        self.assertEqual([chapter.number for chapter in self.catalog.chapters], [1, 2])
        self.assertEqual(len(self.catalog.results), 70)
        # Compare numbers as (chapter, result) integer pairs, so that 1.10
        # sorts after 1.9 rather than before it.
        self.assertEqual(
            [tuple(map(int, result.number.split("."))) for result in self.catalog.results],
            sorted(
                tuple(map(int, result.number.split(".")))
                for result in self.catalog.results
            ),
        )
        self.assertEqual(self.catalog.results[0].number, "1.5")
        self.assertEqual(self.catalog.results[-1].number, "2.203")

    def test_number_lookup_includes_the_result_and_its_prerequisites(self):
        result = self.catalog.get_result("2.142")

        self.assertEqual(result.name, "Heine-Borel Theorem")
        self.assertEqual(
            result.prerequisites,
            ("2.141", "2.135", "2.137", "2.134"),
        )
        self.assertIn(
            "Lemma 2.141 (Compact metric spaces are bounded)",
            format_result(result, self.catalog),
        )

    def test_all_prerequisite_references_resolve(self):
        result_numbers = self.catalog.results_by_number

        for result in self.catalog.results:
            for prerequisite in result.prerequisites:
                self.assertIn(prerequisite, result_numbers, result.number)


if __name__ == "__main__":
    unittest.main()
