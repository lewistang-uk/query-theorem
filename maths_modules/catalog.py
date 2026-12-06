"""Load and validate data-driven theorem catalogs."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
CATALOG_FILENAME = "catalog.json"
SUPPORTED_SCHEMA_VERSION = 1


class CatalogError(ValueError):
    """Raised when a module catalog is malformed or internally inconsistent."""


@dataclass(frozen=True)
class Result:
    number: str
    kind: str
    name: str
    description: str
    prerequisites: Tuple[str, ...] = ()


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

    @property
    def results(self) -> Tuple[Result, ...]:
        return tuple(result for chapter in self.chapters for result in chapter.results)

    @property
    def results_by_number(self) -> Dict[str, Result]:
        return {result.number: result for result in self.results}

    def get_result(self, number: str) -> Result:
        normalized_number = number.strip()
        try:
            return self.results_by_number[normalized_number]
        except KeyError:
            raise KeyError(
                "No theorem, proposition, corollary, or lemma numbered {}.".format(
                    normalized_number
                )
            ) from None

    def get_chapter(self, number: int) -> Chapter:
        for chapter in self.chapters:
            if chapter.number == number:
                return chapter
        raise KeyError("No chapter numbered {}.".format(number))


def _require_string(data: dict, key: str, context: str) -> str:
    value = data.get(key)
    if not isinstance(value, str):
        raise CatalogError("{} must contain a string '{}'.".format(context, key))
    return value


def _parse_result(data: dict, context: str) -> Result:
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

    module_name = _require_string(data, "name", str(catalog_path))
    chapter_data = data.get("chapters")
    if not isinstance(chapter_data, list):
        raise CatalogError("{} must contain a list of chapters.".format(catalog_path))

    chapters = []
    for chapter_index, item in enumerate(chapter_data):
        context = "{} chapter {}".format(catalog_path, chapter_index + 1)
        if not isinstance(item, dict):
            raise CatalogError("{} must be an object.".format(context))
        number = item.get("number")
        title = _require_string(item, "title", context)
        results_data = item.get("results")
        if not isinstance(number, int) or isinstance(number, bool):
            raise CatalogError("{} must contain an integer 'number'.".format(context))
        if not isinstance(results_data, list):
            raise CatalogError("{} must contain a list of results.".format(context))
        results = tuple(
            _parse_result(result, "{} result {}".format(context, result_index + 1))
            for result_index, result in enumerate(results_data)
        )
        chapters.append(Chapter(number, title, results))

    catalog = ModuleCatalog(catalog_path.parent.name, module_name, tuple(chapters))
    results_by_number = catalog.results_by_number
    if len(results_by_number) != len(catalog.results):
        raise CatalogError("{} contains duplicate result numbers.".format(catalog_path))
    for result in catalog.results:
        for prerequisite in result.prerequisites:
            if prerequisite not in results_by_number:
                raise CatalogError(
                    "{} result {} refers to unknown prerequisite {}.".format(
                        catalog_path, result.number, prerequisite
                    )
                )
    return catalog


def load_module(slug: str, modules_root: Path = REPOSITORY_ROOT) -> ModuleCatalog:
    """Load a module catalog from ``<modules_root>/<slug>/catalog.json``."""
    catalog_path = Path(modules_root) / slug / CATALOG_FILENAME
    if not catalog_path.is_file():
        raise FileNotFoundError(
            "No module catalog found for {!r} at {}.".format(slug, catalog_path)
        )
    return load_catalog(catalog_path)


def discover_modules(modules_root: Path = REPOSITORY_ROOT) -> Tuple[ModuleCatalog, ...]:
    """Return catalogs from immediate subdirectories of the module root."""
    root = Path(modules_root)
    if not root.is_dir():
        raise FileNotFoundError("Module directory does not exist: {}".format(root))
    catalogs = [
        load_catalog(path / CATALOG_FILENAME)
        for path in sorted(root.iterdir(), key=lambda item: item.name.lower())
        if path.is_dir() and (path / CATALOG_FILENAME).is_file()
    ]
    return tuple(catalogs)
