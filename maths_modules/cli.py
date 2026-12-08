"""Command-line entry point for listing, looking up and searching catalogs.

Run as ``python -m maths_modules`` or ``python query_statement.py``; both call
``main``. This module only reads arguments and prints. The work is done by
``run_query``, which the web app shares.
"""

import argparse
import sys
from typing import List, Optional

from .anki import anki_deck
from .catalog import Chapter, ModuleCatalog, discover_modules, find_module
from .errors import QueryError
from .formatting import format_module_list
from .query import Query, lookup, run_query
from .search import DEFAULT_LIMIT


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser that ``main`` uses."""
    parser = argparse.ArgumentParser(
        description=(
            "Look up numbered results from a mathematics module, or search one "
            "by phrase. Run with no arguments to list the modules."
        )
    )
    # Optional so that running with no arguments can list the modules.
    parser.add_argument(
        "module",
        nargs="?",
        help="module code (MATH50003, or just 50003) or module folder (MATH50003_Lin_Alg)",
    )
    parser.add_argument(
        "numbers",
        nargs="*",
        help="result numbers (12.10, G2.1) or chapter numbers (12, G2); omit to list everything",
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
        default=DEFAULT_LIMIT,
        help="maximum number of phrase-search results (default: %(default)s)",
    )
    parser.add_argument(
        "--anki",
        metavar="FILE",
        help=(
            "write the module, or the given chapters and results, as an Anki "
            "import file ('-' prints it); import it in Anki with File > Import"
        ),
    )
    return parser


def export_anki(catalog: ModuleCatalog, numbers: List[str], path: str) -> str:
    """Write an Anki import file and return a message saying what was written.

    With numbers, only those chapters and results are exported, in the order
    given; otherwise the whole module is.
    """
    if numbers:
        results = []
        for item in lookup(catalog, numbers):
            results.extend(item.results if isinstance(item, Chapter) else [item])
        # A result named twice (directly and through its chapter) is one note.
        results = list(dict.fromkeys(results))
    else:
        results = list(catalog.results)
    deck = anki_deck(catalog, results)
    if path == "-":
        sys.stdout.write(deck)
        return ""
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write(deck)
    return "Wrote {} notes to {}. Import it in Anki with File > Import.".format(
        len(results), path
    )


def main(argv: Optional[List[str]] = None) -> None:
    """Run the command line.

    ``argv`` defaults to ``sys.argv[1:]``; tests pass their own list. Errors
    the user can fix are printed as a usage error and exit with status 2.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.module is None:
            if args.match is not None:
                parser.error("A module is required for phrase search.")
            print(format_module_list(discover_modules()))
            print("Use: python -m maths_modules <module> [numbers ...] [-m PHRASE]")
            return
        if args.anki is not None:
            if args.match is not None:
                parser.error("--anki exports results by number and cannot be combined with -m.")
            message = export_anki(find_module(args.module), args.numbers, args.anki)
            if message:
                print(message)
            return
        # Query itself rejects a phrase combined with numbers.
        query = Query(args.module, tuple(args.numbers), args.match, args.limit)
        print(run_query(query))
    # Only QueryError is caught: any other exception is a bug and should keep
    # its traceback. parser.error prints the message and exits.
    except QueryError as error:
        parser.error(str(error))
