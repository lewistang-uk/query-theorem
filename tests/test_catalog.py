import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from maths_modules.catalog import CatalogError, load_catalog


class CatalogTests(unittest.TestCase):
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
