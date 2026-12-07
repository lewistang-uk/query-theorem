"""Command-line entry point for listing, looking up and searching catalogs."""

import argparse
from typing import List, Optional

from .catalog import discover_modules
from .errors import QueryError
from .formatting import format_module_list
from .query import Query, run_query
from .search import DEFAULT_LIMIT


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Look up numbered results from a mathematics module, or search one "
            "by phrase. Run with no arguments to list the modules."
        )
    )
    parser.add_argument(
        "module",
        nargs="?",
        help="five-digit module number (50003) or module folder (MATH50003_Lin_Alg)",
    )
    parser.add_argument(
        "numbers",
        nargs="*",
        help="result numbers (12.10) or chapter numbers (12); omit to list everything",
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
    return parser


def main(argv: Optional[List[str]] = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.module is None:
            if args.match is not None:
                parser.error("A module is required for phrase search.")
            print(format_module_list(discover_modules()))
            print("Use: python -m maths_modules <module> [numbers ...] [-m PHRASE]")
            return
        query = Query(args.module, tuple(args.numbers), args.match, args.limit)
        print(run_query(query))
    except QueryError as error:
        parser.error(str(error))
