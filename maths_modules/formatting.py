"""Output formatting for module catalogs."""

from .catalog import ModuleCatalog, Result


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


def print_all_results(catalog: ModuleCatalog) -> None:
    """Print all numbered results in the module's catalog order."""
    for chapter in catalog.chapters:
        print("Chapter {}: {}".format(chapter.number, chapter.title))
        for result in chapter.results:
            print("  " + format_result(result, catalog))
