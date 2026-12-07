"""Look up a numbered result using its five-digit module code."""

import argparse
import re
from typing import List, Optional

from maths_modules.catalog import ModuleCatalog, REPOSITORY_ROOT, discover_modules
from maths_modules.formatting import format_all_results, format_lookup, format_result
from maths_modules.search import search_catalog

DEFAULT_SEARCH_LIMIT = 10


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


def search_by_phrase(
    module_number: str,
    phrase: str,
    show_similarity: bool = True,
    limit: int = DEFAULT_SEARCH_LIMIT,
) -> str:
    """Return the results most relevant to a phrase, best match first."""
    catalog = _find_module(module_number)
    matches = search_catalog(catalog, phrase, limit)
    if not matches:
        return "No results found for phrase: {!r}.".format(phrase)
    return "Results for phrase {!r}:\n\n{}".format(
        phrase,
        "\n\n".join(
            ("Similarity: {:.3f}\n".format(similarity) if show_similarity else "")
            + format_result(result, catalog)
            for similarity, result in matches
        ),
    )


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Look up numbered results or search by natural-language phrase."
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
    parser.add_argument(
        "-m",
        "--match",
        metavar="PHRASE",
        help="find relevant results using a natural-language phrase",
    )
    parser.add_argument(
        "-n",
        "--limit",
        type=int,
        default=DEFAULT_SEARCH_LIMIT,
        help="maximum number of phrase-search results (default: %(default)s)",
    )
    args = parser.parse_args(argv)

    if args.match is not None and args.statement_numbers:
        parser.error(
            "Natural-language phrase search cannot be combined with statement "
            "or chapter numbers."
        )

    try:
        if args.match is not None:
            result = search_by_phrase(
                args.module_number, args.match, limit=args.limit
            )
        else:
            result = query_module(args.module_number, *args.statement_numbers)
        print(result)
    except (FileNotFoundError, KeyError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
