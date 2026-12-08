"""Describe, parse and run queries; shared by the command line and web app.

A query names a module and asks for one of three things: the whole module,
particular chapters and results, or a phrase search. The command line builds
a ``Query`` from its arguments, and the web app builds one with
``parse_query``. Both then call ``run_query``, so they behave the same way.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from .catalog import CATALOGS_ROOT, ModuleCatalog, find_module
from .errors import InvalidQueryError, NotFoundError
from .formatting import Item, format_catalog, format_items, format_search
from .search import DEFAULT_LIMIT, search_catalog

# A number without a dot ("12", or "G2" with a part letter) means a whole
# chapter; "12.10" and "G2.1" are results.
CHAPTER_NUMBER_PATTERN = re.compile(r"[A-Za-z]?[0-9]+")
MATCH_FLAGS = ("-m", "--match")
MATCH_USAGE = 'Use natural-language search as: 50003 -m "your phrase".'
# "<module> -m <phrase>", where everything after the flag is the phrase.
# Group 1 is the module; group 2 is the phrase, or None if it is missing.
_MATCH_QUERY = re.compile(r"^\s*(\S+)\s+(?:-m|--match)(?:\s+(.*?))?\s*$")


@dataclass(frozen=True)
class Query:
    """A module plus either result/chapter numbers or a search phrase.

    With neither numbers nor a phrase, the query asks for the whole module.
    ``module`` is a five-digit code or a folder name, as ``find_module``
    accepts. ``limit`` only applies to phrase searches.

    As a frozen dataclass it cannot change after it is checked in
    ``__post_init__``, and two queries with the same fields compare equal.
    """

    module: str
    numbers: Tuple[str, ...] = ()
    phrase: Optional[str] = None
    limit: int = DEFAULT_LIMIT

    def __post_init__(self) -> None:
        # Validate on creation, so an impossible Query can never exist.
        if self.phrase is not None and self.numbers:
            raise InvalidQueryError(
                "Natural-language phrase search cannot be combined with "
                "statement or chapter numbers."
            )


def lookup(catalog: ModuleCatalog, numbers: Iterable[str]) -> List[Item]:
    """Return chapters (``12``) and results (``12.10``) in the order given.

    Raises ``NotFoundError`` for the first number that does not exist.
    """
    items: List[Item] = []
    for number in numbers:
        number = number.strip()
        if CHAPTER_NUMBER_PATTERN.fullmatch(number):
            try:
                items.append(catalog.get_chapter(number))
            except NotFoundError:
                # Notes that count each kind separately give results numbers
                # like "L6" (Lemma 6), which look like a part's chapter.
                if not number[:1].isalpha():
                    raise
                try:
                    items.append(catalog.get_result(number))
                except NotFoundError:
                    raise NotFoundError("No chapter or result numbered {}.".format(number)) from None
        else:
            items.append(catalog.get_result(number))
    return items


def run_query(
    query: Query,
    markdown: bool = False,
    show_similarity: bool = True,
    modules_root: Path = CATALOGS_ROOT,
) -> str:
    """Run a query and return its formatted output.

    ``markdown`` and ``show_similarity`` are passed through to the
    formatting functions. ``modules_root`` lets tests point at a temporary
    folder of catalogs. Raises a ``QueryError`` subclass for anything the
    user can fix.
    """
    catalog = find_module(query.module, modules_root)
    if query.phrase is not None:
        matches = search_catalog(catalog, query.phrase, query.limit)
        return format_search(
            query.phrase, matches, catalog, show_similarity, markdown
        )
    if query.numbers:
        return format_items(lookup(catalog, query.numbers), catalog, markdown)
    return format_catalog(catalog, markdown)


def _strip_quotes(text: str) -> str:
    """Remove one pair of matching quotes around ``text``, if present.

    People type ``-m "a phrase"`` out of command-line habit. The quotes
    would not change the search, but they would appear in the heading.
    """
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def parse_query(text: str) -> Query:
    """Parse one line such as ``50003 12.6 12.4`` or ``50003 -m "phrase"``.

    Unlike shell-style parsing, the phrase may contain unmatched apostrophes,
    as in ``50003 -m Sylvester's law``.
    """
    # Phrase searches are matched with a regex rather than split on spaces,
    # so the phrase keeps its own spacing and punctuation.
    match = _MATCH_QUERY.match(text)
    if match is not None:
        phrase = _strip_quotes(match.group(2) or "")
        if not phrase.strip():
            raise InvalidQueryError(MATCH_USAGE)
        return Query(match.group(1), phrase=phrase)

    parts = text.split()
    # A flag anywhere else, as in "50003 12.6 -m cyclic", is a mistake.
    if any(part in MATCH_FLAGS for part in parts):
        raise InvalidQueryError(MATCH_USAGE)
    if not parts:
        raise InvalidQueryError(
            "Enter a module number, optionally followed by chapter or result numbers."
        )
    return Query(parts[0], tuple(parts[1:]))
