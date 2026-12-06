import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from maths_modules.catalog import CatalogError, load_catalog, load_module
from maths_modules.formatting import format_result


ROOT = Path(__file__).resolve().parents[1]


class CatalogTests(unittest.TestCase):
    def test_existing_module_loads_with_resolvable_prerequisites(self):
        catalog = load_module("MATH50003_Lin_Alg", ROOT)

        self.assertEqual(catalog.name, "MATH 50003 - Linear Algebra")
        self.assertEqual(len(catalog.results), 71)
        self.assertEqual(catalog.get_result("12.10").prerequisites, ("10.1", "12.7"))
        self.assertTrue(
            all(
                prerequisite in catalog.results_by_number
                for result in catalog.results
                for prerequisite in result.prerequisites
            )
        )

    def test_result_format_includes_prerequisite_names(self):
        catalog = load_module("MATH50003_Lin_Alg", ROOT)

        formatted = format_result(catalog.get_result("12.10"), catalog)

        self.assertIn("Theorem 10.1 (Primary Decomposition Theorem)", formatted)
        self.assertIn("Corollary 12.7", formatted)

    def test_unknown_prerequisite_is_rejected(self):
        with TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "catalog.json"
            path.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "name": "Test Module",
                        "chapters": [
                            {
                                "number": 1,
                                "title": "Chapter 1",
                                "results": [
                                    {
                                        "number": "1.1",
                                        "kind": "Theorem",
                                        "name": "",
                                        "description": "A test result.",
                                        "prerequisites": ["9.9"],
                                    }
                                ],
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(CatalogError, "unknown prerequisite 9.9"):
                load_catalog(path)


if __name__ == "__main__":
    unittest.main()
