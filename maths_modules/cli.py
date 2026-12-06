"""Command-line entry point for listing and querying module catalogs."""

import argparse
from typing import Optional

from .catalog import REPOSITORY_ROOT, discover_modules, load_module
from .formatting import format_result, print_all_results


def _print_modules() -> None:
    modules = discover_modules(REPOSITORY_ROOT)
    if not modules:
        print("No module catalogs found.")
        return
    print("Available modules:")
    for module in modules:
        print("  {}: {}".format(module.slug, module.name))
    print("Use: python -m maths_modules <module> [result-number]")


def main(default_module: Optional[str] = None) -> None:
    parser = argparse.ArgumentParser(
        description="List or look up numbered results from a mathematics module."
    )
    if default_module is None:
        parser.add_argument("module", nargs="?", help="module folder name")
    parser.add_argument(
        "number",
        nargs="?",
        help="result number to look up, for example 12.10",
    )
    args = parser.parse_args()
    module_slug = default_module
    if default_module is None:
        module_slug = args.module
    if module_slug is None:
        _print_modules()
        return

    try:
        catalog = load_module(module_slug)
        if args.number is None:
            print_all_results(catalog)
        else:
            print(format_result(catalog.get_result(args.number), catalog))
    except (FileNotFoundError, KeyError, ValueError) as error:
        parser.error(str(error))
