"""Output formatting for module catalogs."""

import re

from .catalog import Chapter, ModuleCatalog, Result


def format_result(result: Result, catalog: ModuleCatalog) -> str:
    label = "{} {}".format(result.kind, result.number)
    if result.name:
        label += " ({})".format(result.name)
    formatted = "{}: {}".format(label, result.description)
    results_by_number = catalog.results_by_number
    if result.prerequisites:
        prerequisites = ", ".join(
            "{} {}".format(results_by_number[number].kind, number)
            + (
                " ({})".format(results_by_number[number].name)
                if results_by_number[number].name
                else ""
            )
            for number in result.prerequisites
        )
    else:
        prerequisites = "None among the numbered results"
    return "{}\n  Prerequisites: {}".format(formatted, prerequisites)


def format_chapter(chapter: Chapter, catalog: ModuleCatalog) -> str:
    lines = ["Chapter {}: {}".format(chapter.number, chapter.title)]
    lines.extend(
        "  " + format_result(result, catalog) for result in chapter.results
    )
    return "\n".join(lines)


def format_lookup(number: str, catalog: ModuleCatalog) -> str:
    normalized_number = number.strip()
    if re.fullmatch(r"[0-9]+", normalized_number):
        chapter = catalog.get_chapter(int(normalized_number))
        return format_chapter(chapter, catalog)
    return format_result(catalog.get_result(number), catalog)


def format_all_results(catalog: ModuleCatalog) -> str:
    """Return all module results in the same order used by the CLI."""
    return "\n".join(
        format_chapter(chapter, catalog) for chapter in catalog.chapters
    )


def print_all_results(catalog: ModuleCatalog) -> None:
    """Print all numbered results in the module's catalog order."""
    formatted = format_all_results(catalog)
    if formatted:
        print(formatted)
