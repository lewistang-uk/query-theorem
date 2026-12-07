"""Describe, parse and run queries; shared by the command line and web app."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from .catalog import REPOSITORY_ROOT, ModuleCatalog, find_module
from .errors import InvalidQueryError
from .formatting import Item, format_catalog, format_items, format_search
from .search import DEFAULT_LIMIT, search_catalog

CHAPTER_NUMBER_PATTERN = re.compile(r"[0-9]+")
MATCH_FLAGS = ("-m", "--match")
MATCH_USAGE = 'Use natural-language search as: 50003 -m "your phrase".'
_MATCH_QUERY = re.compile(r"^\s*(\S+)\s+(?:-m|--match)(?:\s+(.*?))?\s*$")


@dataclass(frozen=True)
class Query:
    """A module plus either result/chapter numbers or a search phrase.

    With neither numbers nor a phrase, the query asks for the whole module.
    """

    module: str
    numbers: Tuple[str, ...] = ()
    phrase: Optional[str] = None
    limit: int = DEFAULT_LIMIT

    def __post_init__(self) -> None:
        if self.phrase is not None and self.numbers:
            raise InvalidQueryError(
                "Natural-language phrase search cannot be combined with "
                "statement or chapter numbers."
            )


def lookup(catalog: ModuleCatalog, numbers: Iterable[str]) -> List[Item]:
    """Return chapters (``12``) and results (``12.10``) in the order given."""
    items: List[Item] = []
    for number in numbers:
        number = number.strip()
        if CHAPTER_NUMBER_PATTERN.fullmatch(number):
            items.append(catalog.get_chapter(int(number)))
        else:
            items.append(catalog.get_result(number))
    return items


def run_query(
    query: Query,
    markdown: bool = False,
    show_similarity: bool = True,
    modules_root: Path = REPOSITORY_ROOT,
) -> str:
    """Run a query and return its formatted output."""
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
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def parse_query(text: str) -> Query:
    """Parse one line such as ``50003 12.6 12.4`` or ``50003 -m "phrase"``.

    Unlike shell-style parsing, the phrase may contain unmatched apostrophes,
    as in ``50003 -m Sylvester's law``.
    """
    match = _MATCH_QUERY.match(text)
    if match is not None:
        phrase = _strip_quotes(match.group(2) or "")
        if not phrase.strip():
            raise InvalidQueryError(MATCH_USAGE)
        return Query(match.group(1), phrase=phrase)

    parts = text.split()
    if any(part in MATCH_FLAGS for part in parts):
        raise InvalidQueryError(MATCH_USAGE)
    if not parts:
        raise InvalidQueryError(
            "Enter a module number, optionally followed by chapter or result numbers."
        )
    return Query(parts[0], tuple(parts[1:]))
