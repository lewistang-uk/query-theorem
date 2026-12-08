"""Load, validate and locate data-driven theorem catalogs.

Each mathematics module is a folder in ``catalogs/`` (for example
``catalogs/MATH50003_Lin_Alg``) containing a ``catalog.json`` file. This module turns
that JSON into immutable ``ModuleCatalog`` objects, rejects malformed or
inconsistent data with a ``CatalogError``, and finds a module from a
five-digit code or a folder name.

A catalog can also list other module codes under ``aliases``, for a module
whose content another module shares: MATH50003 Linear Algebra and Numerical
Analysis contains MATH50012 Linear Algebra for JMC, so the 50003 catalog
lists 50012, and either code finds it.
"""

import json
import re
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Dict, List, Tuple, Union

from .errors import CatalogError, InvalidQueryError, NotFoundError
from .latex import check_math


# The repository root is one level above this package, and every module's
# folder is in its catalogs/ folder.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
CATALOGS_ROOT = REPOSITORY_ROOT / "catalogs"
CATALOG_FILENAME = "catalog.json"
# Increase this when the JSON format changes in a way older code cannot read.
SUPPORTED_SCHEMA_VERSION = 1
# An all-digit identifier is a module code such as "50003", not a folder name.
MODULE_CODE_PATTERN = re.compile(r"[0-9]+")
# A full module code: the department's letters and the five-digit number, as
# in "MATH50003". Folder names start with one.
FULL_CODE_PATTERN = re.compile(r"([A-Za-z]+)([0-9]{5})")
# A chapter number in a module whose notes come in parts: the part's capital
# letter and the chapter's number in that part's notes, such as "G2".
PART_CHAPTER_PATTERN = re.compile(r"[A-Z][0-9]+")


def _normalize_part_letter(number: str) -> str:
    """Capitalize a leading part letter, so "g2.1" is read as "G2.1"."""
    return number[:1].upper() + number[1:] if number[:1].isalpha() else number


@dataclass(frozen=True)
class Result:
    """One numbered theorem, proposition, corollary or lemma.

    ``number`` is a string such as ``"12.10"``, so that it is not confused
    with a float (where 12.1 and 12.10 would be equal). ``name`` is empty for
    unnamed results. ``prerequisites`` holds the numbers of results in the
    same catalog that this one directly depends on.
    """

    number: str
    kind: str
    name: str
    description: str
    prerequisites: Tuple[str, ...] = ()

    @property
    def label(self) -> str:
        """Return the result's kind and number, e.g. ``Theorem 12.6``."""
        return "{} {}".format(self.kind, self.number)


@dataclass(frozen=True)
class Chapter:
    """A numbered chapter and its results, in lecture-note order."""

    # An integer, or for a module whose notes come in parts, a capital
    # letter naming the part and an integer, such as "G2" (see README.md).
    number: Union[int, str]
    title: str
    results: Tuple[Result, ...]


@dataclass(frozen=True)
class ModuleCatalog:
    """A whole module: its folder name (``slug``), title and chapters.

    The class is frozen and holds only tuples, so it can never change after
    loading. That makes it safe to cache the derived lookups below with
    ``cached_property`` and to use catalogs as keys in the search index
    cache. Cached values are not dataclass fields, so they do not affect
    equality or hashing.
    """

    slug: str
    name: str
    chapters: Tuple[Chapter, ...]
    # Other modules this catalog covers, as (five-digit code, module name)
    # pairs, in the catalog's own department; ``find_module`` finds the
    # catalog by any of these codes too.
    aliases: Tuple[Tuple[str, str], ...] = ()

    @property
    def department(self) -> str:
        """The department letters that start the folder name, e.g. "MATH"."""
        match = FULL_CODE_PATTERN.match(self.slug)
        return match.group(1).upper() if match else ""

    @property
    def code(self) -> str:
        """The full module code from the folder name, e.g. "MATH50003"."""
        match = FULL_CODE_PATTERN.match(self.slug)
        return match.group(0).upper() if match else self.slug

    @property
    def title(self) -> str:
        """The module's name without its code, e.g. "Linear Algebra"."""
        code, separator, title = self.name.partition(" - ")
        return title if separator else self.name

    @property
    def alias_codes(self) -> Tuple[Tuple[str, str], ...]:
        """The aliases with full codes, e.g. ("MATH50012", "... for JMC")."""
        return tuple((self.department + code, name) for code, name in self.aliases)

    @cached_property
    def results(self) -> Tuple[Result, ...]:
        """All results in catalog order."""
        return tuple(result for chapter in self.chapters for result in chapter.results)

    @cached_property
    def results_by_number(self) -> Dict[str, Result]:
        """Map each result number to its result."""
        return {result.number: result for result in self.results}

    @cached_property
    def chapters_by_number(self) -> Dict[int, Chapter]:
        """Map each chapter number to its chapter."""
        return {chapter.number: chapter for chapter in self.chapters}

    @cached_property
    def chapters_by_result_number(self) -> Dict[str, Chapter]:
        """Map each result number to the chapter containing it."""
        return {
            result.number: chapter
            for chapter in self.chapters
            for result in chapter.results
        }

    @cached_property
    def dependents(self) -> Dict[str, Tuple[Result, ...]]:
        """Map each result number to the results that list it as a prerequisite.

        This is the reverse of ``Result.prerequisites``, in catalog order.
        Results that nothing depends on map to an empty tuple.
        """
        users: Dict[str, List[Result]] = {result.number: [] for result in self.results}
        for result in self.results:
            for prerequisite in result.prerequisites:
                users[prerequisite].append(result)
        return {number: tuple(results) for number, results in users.items()}

    def all_prerequisites(self, number: str) -> Tuple[Result, ...]:
        """Return every result ``number`` depends on, directly or not.

        The results are in catalog order, which is the order the notes
        prove them in. Raises ``NotFoundError`` for an unknown number.
        """
        needed = set()
        pending = list(self.get_result(number).prerequisites)
        while pending:
            prerequisite = pending.pop()
            if prerequisite not in needed:
                needed.add(prerequisite)
                pending.extend(self.results_by_number[prerequisite].prerequisites)
        return tuple(result for result in self.results if result.number in needed)

    def get_result(self, number: str) -> Result:
        """Return the result with this number, or raise ``NotFoundError``.

        A part letter may be typed in either case: "g2.1" finds "G2.1".
        """
        normalized_number = _normalize_part_letter(number.strip())
        try:
            return self.results_by_number[normalized_number]
        except KeyError:
            # "from None" hides the internal KeyError from the traceback; the
            # user only needs to know the number is unknown.
            raise NotFoundError(
                "No theorem, proposition, corollary, or lemma numbered {}.".format(
                    normalized_number
                )
            ) from None

    def get_chapter(self, number: Union[int, str]) -> Chapter:
        """Return the chapter with this number, or raise ``NotFoundError``.

        ``number`` may be an integer or text: "12", or "g2" for "G2".
        """
        if isinstance(number, str):
            number = number.strip()
            number = int(number) if number.isdigit() else _normalize_part_letter(number)
        try:
            return self.chapters_by_number[number]
        except KeyError:
            raise NotFoundError("No chapter numbered {}.".format(number)) from None


# The _parse_* helpers check one JSON object each. ``context`` describes where
# that object is (file, chapter and result position), so an error message can
# point straight at the bad entry.


def _require_string(data: dict, key: str, context: str) -> str:
    """Return ``data[key]``, or raise ``CatalogError`` if it is not a string."""
    value = data.get(key)
    if not isinstance(value, str):
        raise CatalogError("{} must contain a string '{}'.".format(context, key))
    return value


def _require_text(data: dict, key: str, context: str) -> str:
    """Like ``_require_string``, for text that may contain ``$...$`` math."""
    value = _require_string(data, key, context)
    try:
        check_math(value)
    except ValueError as error:
        raise CatalogError("{} '{}' {}.".format(context, key, error)) from None
    return value


def _parse_aliases(data: dict, context: str) -> Tuple[Tuple[str, str], ...]:
    """Return the optional ``aliases`` object as (code, name) pairs.

    The JSON maps each five-digit module code to that module's name, for
    example ``{"50012": "Linear Algebra for JMC"}``.
    """
    aliases = data.get("aliases", {})
    if not isinstance(aliases, dict) or not all(
        MODULE_CODE_PATTERN.fullmatch(code) and len(code) == 5 and isinstance(name, str)
        for code, name in aliases.items()
    ):
        raise CatalogError(
            "{} 'aliases' must map five-digit module codes to module names.".format(context)
        )
    return tuple(aliases.items())


def _parse_result(data: object, context: str) -> Result:
    """Build a ``Result`` from one entry of a chapter's ``results`` array."""
    if not isinstance(data, dict):
        raise CatalogError("{} must be an object.".format(context))
    # Prerequisites are optional; a result without the key has none.
    prerequisites = data.get("prerequisites", [])
    if not isinstance(prerequisites, list) or not all(
        isinstance(number, str) for number in prerequisites
    ):
        raise CatalogError(
            "{} must contain a list of prerequisite result numbers.".format(context)
        )
    return Result(
        number=_require_string(data, "number", context),
        kind=_require_string(data, "kind", context),
        name=_require_text(data, "name", context),
        description=_require_text(data, "description", context),
        prerequisites=tuple(prerequisites),
    )


def _parse_chapter(data: object, context: str) -> Chapter:
    """Build a ``Chapter``, and its results, from one ``chapters`` entry."""
    if not isinstance(data, dict):
        raise CatalogError("{} must be an object.".format(context))
    number = data.get("number")
    # bool is a subclass of int in Python, so ``true`` would otherwise pass.
    is_integer = isinstance(number, int) and not isinstance(number, bool)
    is_part_number = isinstance(number, str) and PART_CHAPTER_PATTERN.fullmatch(number)
    if not (is_integer or is_part_number):
        raise CatalogError(
            "{} must contain an integer 'number', or a part letter and an "
            "integer such as \"G2\".".format(context)
        )
    title = _require_string(data, "title", context)
    results_data = data.get("results")
    if not isinstance(results_data, list):
        raise CatalogError("{} must contain a list of results.".format(context))
    results = tuple(
        _parse_result(result, "{} result {}".format(context, index))
        for index, result in enumerate(results_data, start=1)
    )
    return Chapter(number, title, results)


def _validate_references(catalog: ModuleCatalog, catalog_path: Path) -> None:
    """Check rules that span the whole catalog rather than a single entry."""
    # A lookup dict keeps only one entry per key, so it is shorter than the
    # full tuple exactly when some number appears more than once.
    if len(catalog.chapters_by_number) != len(catalog.chapters):
        raise CatalogError("{} contains duplicate chapter numbers.".format(catalog_path))
    if len(catalog.results_by_number) != len(catalog.results):
        raise CatalogError("{} contains duplicate result numbers.".format(catalog_path))
    for result in catalog.results:
        for prerequisite in result.prerequisites:
            if prerequisite not in catalog.results_by_number:
                raise CatalogError(
                    "{} result {} refers to unknown prerequisite {}.".format(
                        catalog_path, result.number, prerequisite
                    )
                )


def load_catalog(path: Path) -> ModuleCatalog:
    """Load a catalog JSON file and validate its structure and references."""
    catalog_path = Path(path)
    try:
        data = json.loads(catalog_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise CatalogError(
            "Invalid JSON in {}: {}".format(catalog_path, error)
        ) from error

    if not isinstance(data, dict):
        raise CatalogError("{} must contain a JSON object.".format(catalog_path))
    if data.get("schema_version") != SUPPORTED_SCHEMA_VERSION:
        raise CatalogError(
            "{} uses unsupported schema version {!r}; expected {}.".format(
                catalog_path, data.get("schema_version"), SUPPORTED_SCHEMA_VERSION
            )
        )
    name = _require_string(data, "name", str(catalog_path))
    chapters_data = data.get("chapters")
    if not isinstance(chapters_data, list):
        raise CatalogError("{} must contain a list of chapters.".format(catalog_path))

    chapters = tuple(
        _parse_chapter(chapter, "{} chapter {}".format(catalog_path, index))
        for index, chapter in enumerate(chapters_data, start=1)
    )
    # The folder name, not anything in the JSON, is the module's identifier.
    catalog = ModuleCatalog(
        catalog_path.parent.name,
        name,
        chapters,
        _parse_aliases(data, str(catalog_path)),
    )
    _validate_references(catalog, catalog_path)
    return catalog


def module_slugs(modules_root: Path = CATALOGS_ROOT) -> List[str]:
    """Return the names of folders under ``modules_root`` that hold a catalog.

    Only folder names are read; no catalog is loaded, so this stays cheap
    even when there are many modules.
    """
    root = Path(modules_root)
    if not root.is_dir():
        raise NotFoundError("Module directory does not exist: {}".format(root))
    return sorted(
        (
            path.name
            for path in root.iterdir()
            if path.is_dir() and (path / CATALOG_FILENAME).is_file()
        ),
        key=str.lower,
    )


def load_module(slug: str, modules_root: Path = CATALOGS_ROOT) -> ModuleCatalog:
    """Load the catalog at ``<modules_root>/<slug>/catalog.json``."""
    catalog_path = Path(modules_root) / slug / CATALOG_FILENAME
    if not catalog_path.is_file():
        raise NotFoundError(
            "No module catalog found for {!r} at {}.".format(slug, catalog_path)
        )
    return load_catalog(catalog_path)


def find_module(identifier: str, modules_root: Path = CATALOGS_ROOT) -> ModuleCatalog:
    """Load a module by code (``MATH50003`` or ``50003``) or folder name.

    Codes and folder names match case-insensitively. A full code matches
    the folder ``<code>`` or any folder starting with ``<code>_``, and any
    catalog of the same department that lists the number in its
    ``aliases``. A bare five-digit number does the same in every department.

    A code that matches more than one catalog is rejected rather than
    resolved by a rule, because it names a module split across catalogs:
    once Numerical Analysis has its own catalog listing 50003, the code 50003
    will cover two catalogs, and the user should choose 50012 or 50016.
    """
    identifier = identifier.strip()
    slugs = module_slugs(modules_root)
    full_code = FULL_CODE_PATTERN.fullmatch(identifier)
    if MODULE_CODE_PATTERN.fullmatch(identifier) or full_code:
        # A short or long run of digits is almost certainly a typo for a
        # module code, so say so instead of reporting an unknown folder.
        if not full_code and len(identifier) != 5:
            raise InvalidQueryError("Module number must be exactly five digits.")
        department, number = (
            (full_code.group(1).upper(), full_code.group(2)) if full_code else ("", identifier)
        )

        def is_code(code: str) -> bool:
            # A bare number names that number in any department.
            match = FULL_CODE_PATTERN.fullmatch(code)
            return bool(match) and match.group(2) == number and (
                not department or match.group(1).upper() == department
            )

        matches = [slug for slug in slugs if is_code(slug.split("_", 1)[0])]
        # Aliases live inside the JSON, so finding them means loading every
        # catalog. That is a few small files, and it is the only way to
        # notice a code that is one folder's own and another catalog's alias.
        for slug in slugs:
            if slug not in matches and any(
                is_code(code) for code, _ in load_module(slug, modules_root).alias_codes
            ):
                matches.append(slug)
        # ``description`` names the identifier in error messages below.
        description = "module number {}".format(identifier.upper())
    else:
        matches = [slug for slug in slugs if slug.lower() == identifier.lower()]
        description = "module {!r}".format(identifier)

    if not matches:
        raise NotFoundError("No module catalog found for {}.".format(description))
    # Two folders such as MATH50003_A and MATH50003_B make a code ambiguous.
    if len(matches) > 1:
        raise InvalidQueryError(
            "{} matches multiple catalogs: {}.".format(
                description[0].upper() + description[1:], ", ".join(matches)
            )
        )
    return load_module(matches[0], modules_root)


def discover_modules(modules_root: Path = CATALOGS_ROOT) -> Tuple[ModuleCatalog, ...]:
    """Load every catalog under ``modules_root``, sorted by folder name."""
    return tuple(load_module(slug, modules_root) for slug in module_slugs(modules_root))
