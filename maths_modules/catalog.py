"""Load, validate and locate data-driven theorem catalogs."""

import json
import re
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Dict, List, Tuple

from .errors import CatalogError, InvalidQueryError, NotFoundError


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
CATALOG_FILENAME = "catalog.json"
SUPPORTED_SCHEMA_VERSION = 1
MODULE_CODE_PATTERN = re.compile(r"[0-9]+")


@dataclass(frozen=True)
class Result:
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
    number: int
    title: str
    results: Tuple[Result, ...]


@dataclass(frozen=True)
class ModuleCatalog:
    slug: str
    name: str
    chapters: Tuple[Chapter, ...]

    @cached_property
    def results(self) -> Tuple[Result, ...]:
        """All results in catalog order."""
        return tuple(result for chapter in self.chapters for result in chapter.results)

    @cached_property
    def results_by_number(self) -> Dict[str, Result]:
        return {result.number: result for result in self.results}

    @cached_property
    def chapters_by_number(self) -> Dict[int, Chapter]:
        return {chapter.number: chapter for chapter in self.chapters}

    def get_result(self, number: str) -> Result:
        normalized_number = number.strip()
        try:
            return self.results_by_number[normalized_number]
        except KeyError:
            raise NotFoundError(
                "No theorem, proposition, corollary, or lemma numbered {}.".format(
                    normalized_number
                )
            ) from None

    def get_chapter(self, number: int) -> Chapter:
        try:
            return self.chapters_by_number[number]
        except KeyError:
            raise NotFoundError("No chapter numbered {}.".format(number)) from None


def _require_string(data: dict, key: str, context: str) -> str:
    value = data.get(key)
    if not isinstance(value, str):
        raise CatalogError("{} must contain a string '{}'.".format(context, key))
    return value


def _parse_result(data: object, context: str) -> Result:
    if not isinstance(data, dict):
        raise CatalogError("{} must be an object.".format(context))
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
        name=_require_string(data, "name", context),
        description=_require_string(data, "description", context),
        prerequisites=tuple(prerequisites),
    )


def _parse_chapter(data: object, context: str) -> Chapter:
    if not isinstance(data, dict):
        raise CatalogError("{} must be an object.".format(context))
    number = data.get("number")
    if not isinstance(number, int) or isinstance(number, bool):
        raise CatalogError("{} must contain an integer 'number'.".format(context))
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
    catalog = ModuleCatalog(catalog_path.parent.name, name, chapters)
    _validate_references(catalog, catalog_path)
    return catalog


def module_slugs(modules_root: Path = REPOSITORY_ROOT) -> List[str]:
    """Return the names of folders under ``modules_root`` that hold a catalog."""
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


def load_module(slug: str, modules_root: Path = REPOSITORY_ROOT) -> ModuleCatalog:
    """Load the catalog at ``<modules_root>/<slug>/catalog.json``."""
    catalog_path = Path(modules_root) / slug / CATALOG_FILENAME
    if not catalog_path.is_file():
        raise NotFoundError(
            "No module catalog found for {!r} at {}.".format(slug, catalog_path)
        )
    return load_catalog(catalog_path)


def find_module(identifier: str, modules_root: Path = REPOSITORY_ROOT) -> ModuleCatalog:
    """Load a module by five-digit code (``50003``) or folder name.

    Folder names match case-insensitively. A code matches the folder
    ``MATH<code>`` or any folder starting with ``MATH<code>_``.
    """
    identifier = identifier.strip()
    slugs = module_slugs(modules_root)
    if MODULE_CODE_PATTERN.fullmatch(identifier):
        if len(identifier) != 5:
            raise InvalidQueryError("Module number must be exactly five digits.")
        prefix = "MATH" + identifier
        matches = [
            slug for slug in slugs if slug == prefix or slug.startswith(prefix + "_")
        ]
        description = "module number {}".format(identifier)
    else:
        matches = [slug for slug in slugs if slug.lower() == identifier.lower()]
        description = "module {!r}".format(identifier)

    if not matches:
        raise NotFoundError("No module catalog found for {}.".format(description))
    if len(matches) > 1:
        raise InvalidQueryError(
            "{} matches multiple catalogs: {}.".format(
                description[0].upper() + description[1:], ", ".join(matches)
            )
        )
    return load_module(matches[0], modules_root)


def discover_modules(modules_root: Path = REPOSITORY_ROOT) -> Tuple[ModuleCatalog, ...]:
    """Load every catalog under ``modules_root``, sorted by folder name."""
    return tuple(load_module(slug, modules_root) for slug in module_slugs(modules_root))
