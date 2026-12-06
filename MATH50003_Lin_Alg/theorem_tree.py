"""Compatibility entry point for the MATH 50003 linear algebra catalog."""

import sys
from pathlib import Path


MODULE_DIRECTORY = Path(__file__).resolve().parent
REPOSITORY_ROOT = MODULE_DIRECTORY.parent
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from maths_modules.catalog import Chapter, Result, load_module
from maths_modules.cli import main as run_cli
from maths_modules.formatting import (
    format_result as _format_result,
    print_all_results as _print_all_results,
)

__all__ = [
    "Chapter",
    "PREREQUISITES_BY_NUMBER",
    "Result",
    "THEOREM_TREE",
    "THEOREMS",
    "THEOREMS_BY_NUMBER",
    "format_result",
    "get_theorem_info",
    "main",
    "print_all_theorems",
]

MODULE_ID = MODULE_DIRECTORY.name
CATALOG = load_module(MODULE_ID)
THEOREM_TREE = CATALOG.chapters
THEOREMS = CATALOG.results
THEOREMS_BY_NUMBER = CATALOG.results_by_number
PREREQUISITES_BY_NUMBER = {
    result.number: result.prerequisites
    for result in THEOREMS
    if result.prerequisites
}
def get_theorem_info(number: str) -> Result:
    """Return a numbered result, raising KeyError if the number is unknown."""
    return CATALOG.get_result(number)


def format_result(result: Result) -> str:
    return _format_result(result, CATALOG)


def print_all_theorems() -> None:
    """Print the results in lecture-note order."""
    _print_all_results(CATALOG)


def main() -> None:
    run_cli(default_module=MODULE_ID)


if __name__ == "__main__":
    main()
