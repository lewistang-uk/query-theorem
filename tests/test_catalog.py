"""Catalog validation and module lookup, using small temporary catalogs."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from maths_modules.catalog import discover_modules, find_module, load_catalog
from maths_modules.errors import CatalogError, InvalidQueryError, NotFoundError


def write_catalog(directory, chapters, aliases=None):
    """Write a minimal valid catalog.json into ``directory``; return its path."""
    data = {"schema_version": 1, "name": "Test Module", "chapters": chapters}
    if aliases is not None:
        data["aliases"] = aliases
    path = Path(directory) / "catalog.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def write_module(root, slug, aliases=None):
    """Create the folder ``root/slug`` holding a one-result catalog."""
    folder = Path(root) / slug
    folder.mkdir()
    write_catalog(folder, [chapter(1, "1.1")], aliases)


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

    def test_aliases_are_loaded_in_order(self):
        with TemporaryDirectory() as directory:
            path = write_catalog(
                directory, [chapter(1, "1.1")], {"50012": "A for JMC", "50016": "B"}
            )

            self.assertEqual(
                load_catalog(path).aliases, (("50012", "A for JMC"), ("50016", "B"))
            )

    def test_malformed_aliases_are_rejected(self):
        for aliases in (["50012"], {"5012": "Short code"}, {"50012": 3}):
            with self.subTest(aliases=aliases), TemporaryDirectory() as directory:
                path = write_catalog(directory, [chapter(1, "1.1")], aliases)

                with self.assertRaisesRegex(CatalogError, "'aliases' must map"):
                    load_catalog(path)


class PartNumberTests(unittest.TestCase):
    """Modules whose notes come in parts prefix numbers with a part letter."""

    def load(self, chapters):
        with TemporaryDirectory() as directory:
            return load_catalog(write_catalog(directory, chapters))

    def test_part_letters_keep_each_part_s_own_numbers(self):
        catalog = self.load([chapter(1, "1.1"), chapter("G1", "G1.1")])

        self.assertEqual(catalog.get_chapter("g1").number, "G1")
        self.assertEqual(catalog.get_chapter("1").number, 1)
        self.assertEqual(catalog.get_result("g1.1").number, "G1.1")
        self.assertEqual(catalog.get_result("1.1").number, "1.1")

    def test_other_chapter_numbers_are_rejected(self):
        for number in ["G", "g1", "GG1", "1.5", True]:
            with self.subTest(number=number):
                with self.assertRaisesRegex(CatalogError, "part letter"):
                    self.load([chapter(number, "1.1")])


class DependencyTests(unittest.TestCase):
    """The reverse and transitive views of prerequisites, on real data."""

    def setUp(self):
        self.catalog = find_module("50001")

    def test_dependents_reverse_prerequisites(self):
        used_by = [result.number for result in self.catalog.dependents["2.142"]]

        self.assertEqual(used_by, ["2.159"])
        self.assertEqual(self.catalog.dependents["2.203"], ())

    def test_all_prerequisites_follows_chains_in_catalog_order(self):
        # Bolzano-Weierstrass uses 2.137 and 2.149, which use 2.133, 2.136
        # and 2.147 in turn.
        numbers = [result.number for result in self.catalog.all_prerequisites("2.150")]

        self.assertEqual(numbers, ["2.133", "2.136", "2.137", "2.147", "2.149"])

    def test_all_prerequisites_rejects_unknown_numbers(self):
        with self.assertRaises(NotFoundError):
            self.catalog.all_prerequisites("9.99")

    def test_chapter_of_each_result(self):
        chapter = self.catalog.chapters_by_result_number["1.59"]

        self.assertEqual(chapter.title, "Differentiation in higher dimensions")


class FindModuleTests(unittest.TestCase):
    def test_module_code_and_folder_name_find_the_same_catalog(self):
        self.assertEqual(find_module("50003"), find_module("MATH50003_Lin_Alg"))

    def test_full_code_finds_the_catalog_in_any_case(self):
        for code in ("MATH50003", "math50003", "MATH50012"):
            with self.subTest(code=code):
                self.assertEqual(find_module(code).slug, "MATH50003_Lin_Alg")
        self.assertEqual(find_module("MATH50003").code, "MATH50003")
        self.assertEqual(find_module("MATH50003").title, "Linear Algebra")

    def test_codes_keep_their_department(self):
        with TemporaryDirectory() as directory:
            write_module(directory, "MATH12345_A", {"54321": "A for JMC"})
            write_module(directory, "COMP12345_B")

            self.assertEqual(find_module("COMP12345", Path(directory)).slug, "COMP12345_B")
            self.assertEqual(find_module("MATH54321", Path(directory)).slug, "MATH12345_A")
            with self.assertRaises(NotFoundError):
                find_module("COMP54321", Path(directory))
            # The number alone names it in every department.
            with self.assertRaisesRegex(InvalidQueryError, "matches multiple catalogs"):
                find_module("12345", Path(directory))

    def test_folder_name_is_case_insensitive(self):
        self.assertEqual("MATH50001_Analysis_II", find_module("math50001_analysis_ii").slug)

    def test_ambiguous_module_code_is_rejected(self):
        with TemporaryDirectory() as directory:
            for slug in ("MATH12345_A", "MATH12345_B"):
                (Path(directory) / slug).mkdir()
                write_catalog(Path(directory) / slug, [chapter(1, "1.1")])

            with self.assertRaisesRegex(InvalidQueryError, "matches multiple catalogs"):
                find_module("12345", Path(directory))

    def test_alias_finds_the_catalog(self):
        with TemporaryDirectory() as directory:
            write_module(directory, "MATH12345_A", {"54321": "A for JMC"})

            self.assertEqual("MATH12345_A", find_module("54321", Path(directory)).slug)

    # A module split across two catalogs: its code is one folder's own and
    # the other's alias, so neither catalog is the answer on its own.
    def test_code_shared_by_a_folder_and_an_alias_is_ambiguous(self):
        with TemporaryDirectory() as directory:
            write_module(directory, "MATH12345_A")
            write_module(directory, "MATH54321_B", {"12345": "A and B"})

            with self.assertRaisesRegex(
                InvalidQueryError, "matches multiple catalogs: MATH12345_A, MATH54321_B"
            ):
                find_module("12345", Path(directory))

    def test_real_module_codes_find_their_catalogs(self):
        # A module whose notes come in several parts (such as Linear Algebra
        # and Groups) has a catalog per part, so its code names them all and
        # the user must choose one by folder name.
        catalogs_by_code = {}
        for catalog in discover_modules():
            codes = [catalog.slug[4:9]] + [code for code, _ in catalog.aliases]
            for code in codes:
                catalogs_by_code.setdefault(code, []).append(catalog.slug)
        for code, slugs in catalogs_by_code.items():
            with self.subTest(code=code):
                if len(slugs) == 1:
                    self.assertEqual(find_module(code).slug, slugs[0])
                else:
                    with self.assertRaisesRegex(InvalidQueryError, "matches multiple catalogs"):
                        find_module(code)
                for slug in slugs:
                    self.assertEqual(find_module(slug).slug, slug)

    def test_jmc_module_codes_find_the_shared_catalogs(self):
        for code, slug in [
            ("50017", "MATH50001_Analysis_II"),
            ("50012", "MATH50003_Lin_Alg"),
            ("50015", "MATH50004_Multivariable_Calculus"),
        ]:
            with self.subTest(code=code):
                self.assertEqual(find_module(code).slug, slug)

    def test_unknown_module_is_reported(self):
        with self.assertRaisesRegex(NotFoundError, "No module catalog found for module 'nope'"):
            find_module("nope")


if __name__ == "__main__":
    unittest.main()
