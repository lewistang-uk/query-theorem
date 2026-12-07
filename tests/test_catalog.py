"""Catalog validation and module lookup, using small temporary catalogs."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from maths_modules.catalog import find_module, load_catalog
from maths_modules.errors import CatalogError, InvalidQueryError, NotFoundError


def write_catalog(directory, chapters):
    """Write a minimal valid catalog.json into ``directory``; return its path."""
    path = Path(directory) / "catalog.json"
    path.write_text(
        json.dumps({"schema_version": 1, "name": "Test Module", "chapters": chapters}),
        encoding="utf-8",
    )
    return path


def chapter(number, *result_numbers):
    """Return chapter JSON with one unnamed theorem per result number."""
    return {
        "number": number,
        "title": "Chapter {}".format(number),
        "results": [
            {"number": result, "kind": "Theorem", "name": "", "description": "A result."}
            for result in result_numbers
        ],
    }


class CatalogTests(unittest.TestCase):
    def test_unknown_prerequisite_is_rejected(self):
        broken = chapter(1, "1.1")
        broken["results"][0]["prerequisites"] = ["9.9"]
        with TemporaryDirectory() as directory:
            path = write_catalog(directory, [broken])

            with self.assertRaisesRegex(CatalogError, "unknown prerequisite 9.9"):
                load_catalog(path)

    def test_duplicate_chapter_numbers_are_rejected(self):
        with TemporaryDirectory() as directory:
            path = write_catalog(directory, [chapter(1, "1.1"), chapter(1, "1.2")])

            with self.assertRaisesRegex(CatalogError, "duplicate chapter numbers"):
                load_catalog(path)

    def test_duplicate_result_numbers_are_rejected(self):
        with TemporaryDirectory() as directory:
            path = write_catalog(directory, [chapter(1, "1.1", "1.1")])

            with self.assertRaisesRegex(CatalogError, "duplicate result numbers"):
                load_catalog(path)


class FindModuleTests(unittest.TestCase):
    def test_module_code_and_folder_name_find_the_same_catalog(self):
        self.assertEqual(find_module("50003"), find_module("MATH50003_Lin_Alg"))

    def test_folder_name_is_case_insensitive(self):
        self.assertEqual("MATH50001_Analysis_II", find_module("math50001_analysis_ii").slug)

    def test_ambiguous_module_code_is_rejected(self):
        with TemporaryDirectory() as directory:
            for slug in ("MATH12345_A", "MATH12345_B"):
                (Path(directory) / slug).mkdir()
                write_catalog(Path(directory) / slug, [chapter(1, "1.1")])

            with self.assertRaisesRegex(InvalidQueryError, "matches multiple catalogs"):
                find_module("12345", Path(directory))

    def test_unknown_module_is_reported(self):
        with self.assertRaisesRegex(NotFoundError, "No module catalog found for module 'nope'"):
            find_module("nope")


if __name__ == "__main__":
    unittest.main()
