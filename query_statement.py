"""Look up a numbered result using its five-digit module code."""

import argparse
import re
from typing import List, Optional

from maths_modules.catalog import ModuleCatalog, REPOSITORY_ROOT, discover_modules
from maths_modules.formatting import format_all_results, format_lookup


def _find_module(module_number: str) -> ModuleCatalog:
    if re.fullmatch(r"[0-9]{5}", module_number) is None:
        raise ValueError("Module number must be exactly five digits.")

    module_prefix = "MATH{}".format(module_number)
    matches = [
        module
        for module in discover_modules(REPOSITORY_ROOT)
        if module.slug == module_prefix or module.slug.startswith(module_prefix + "_")
    ]
    if not matches:
        raise FileNotFoundError(
            "No module catalog found for module number {}.".format(module_number)
        )
    if len(matches) > 1:
        module_slugs = ", ".join(module.slug for module in matches)
        raise ValueError(
            "Module number {} matches multiple catalogs: {}.".format(
                module_number, module_slugs
            )
        )
    return matches[0]


def query_module(
    module_number: str,
    statement_number: Optional[str] = None,
    *additional_statement_numbers: str
) -> str:
    """Return formatted results for a module, chapter, or selected results."""
    catalog = _find_module(module_number)
    if statement_number is None:
        if additional_statement_numbers:
            raise ValueError(
                "A statement number is required before additional numbers."
            )
        return format_all_results(catalog)
    statement_numbers = (statement_number,) + additional_statement_numbers
    return "\n\n".join(
        format_lookup(number, catalog) for number in statement_numbers
    )


def query_statement(
    module_number: str, statement_number: str, *additional_statement_numbers: str
) -> str:
    """Return formatted information for one or more results or chapters."""
    return query_module(
        module_number, statement_number, *additional_statement_numbers
    )


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Look up a numbered result using its module number."
    )
    parser.add_argument(
        "module_number",
        help="five-digit module number, for example 50001",
    )
    parser.add_argument(
        "statement_numbers",
        nargs="*",
        help="one or more result numbers (1.59) or chapter numbers (12)",
    )
    args = parser.parse_args(argv)

    try:
        print(query_module(args.module_number, *args.statement_numbers))
    except (FileNotFoundError, KeyError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
